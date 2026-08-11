"""
The RAG (Retrieval-Augmented Generation) pipeline.

The idea in one sentence: instead of hoping the LLM memorised our company
policies (it hasn't), we LOOK UP the relevant policy text first and hand it
to the model along with the question — the model's job shrinks from
"know everything" to "read these snippets and answer".

Flow for every question:

    question ──embed──> vector search in Chroma ──top-k chunks──┐
                                                                ▼
    "Answer using ONLY this context: <chunks>  Question: ..." ──> LLM ──> answer
                                                                          + sources

Citations work because every chunk carries metadata["source"] (the filename),
which we inject into the prompt and return alongside the answer.
"""

from dataclasses import dataclass, field
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI

from app import config


@dataclass
class RagAnswer:
    """What the pipeline returns: an answer plus where it came from."""
    answer: str
    sources: list[dict] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Building blocks (cached so the model/DB are loaded once, not per request)
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    """One chat-model client for the whole app.

    ChatOpenAI speaks the OpenAI wire format; because Ollama exposes the same
    format, base_url switches us between paid OpenAI and free local models.
    """
    return ChatOpenAI(
        model=config.LLM_MODEL,
        api_key=config.OPENAI_API_KEY,
        base_url=config.OPENAI_BASE_URL,
        temperature=config.LLM_TEMPERATURE,
    )


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    """Open the Chroma collection persisted by scripts/ingest.py.

    The embedding function here MUST match the one used at ingestion time —
    vectors from different models live in different 'spaces' and are not
    comparable.
    """
    embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)
    return Chroma(
        collection_name=config.COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(config.CHROMA_DIR),
    )


def retrieve(question: str, k: int = config.RETRIEVAL_K) -> list[Document]:
    """Return the k chunks whose embeddings are closest to the question's."""
    return get_vector_store().similarity_search(question, k=k)


# ---------------------------------------------------------------------------
# Prompt
# ---------------------------------------------------------------------------
# Two deliberate instructions worth defending in an interview:
#  * "Use ONLY the context" — this is the anti-hallucination lever. The model
#    must ground its answer in retrieved text, not its own training data.
#  * "Say so if the context is not enough" — an honest "I don't know" beats a
#    confident guess in any enterprise setting.

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are the internal knowledge assistant for Bluepeak Software Ltd. "
     "Answer the employee's question using ONLY the context below.\n"
     "Rules:\n"
     "- If the context does not contain the answer, say you don't know and "
     "suggest which team to contact instead of guessing.\n"
     "- Be concise and specific (quote numbers, limits and dates exactly).\n"
     "- End your answer with a 'Sources:' line listing the source file names "
     "you actually used.\n\n"
     "Context:\n{context}"),
    ("human", "{question}"),
])


def format_context(docs: list[Document]) -> str:
    """Turn retrieved chunks into a labelled block the LLM can cite from."""
    return "\n\n---\n\n".join(
        f"[source: {doc.metadata.get('source', 'unknown')}]\n{doc.page_content}"
        for doc in docs
    )


# ---------------------------------------------------------------------------
# The pipeline
# ---------------------------------------------------------------------------

def answer_question(question: str) -> RagAnswer:
    """Retrieve relevant chunks, then generate a grounded, cited answer."""
    docs = retrieve(question)

    # LCEL: compose prompt -> model into a small chain, then run it.
    chain = RAG_PROMPT | get_llm()
    response = chain.invoke(
        {"context": format_context(docs), "question": question}
    )

    # Deduplicate sources while keeping retrieval order (best match first),
    # and include a short snippet so API callers can show evidence.
    sources: list[dict] = []
    seen: set[str] = set()
    for doc in docs:
        name = doc.metadata.get("source", "unknown")
        if name not in seen:
            seen.add(name)
            sources.append({
                "document": name,
                "snippet": doc.page_content[:200].strip() + "...",
            })

    return RagAnswer(answer=response.content, sources=sources)
