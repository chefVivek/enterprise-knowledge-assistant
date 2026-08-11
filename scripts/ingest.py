"""
Ingestion script: documents -> chunks -> embeddings -> Chroma.

Run this once before starting the API (and re-run whenever files in /data
change):

    python scripts/ingest.py

What happens, step by step:

1. LOAD    — read every .md/.txt file in /data.
2. CHUNK   — split each document into overlapping ~800-character pieces.
             LLMs answer best from small, focused snippets, and embeddings
             represent short passages better than whole documents.
3. EMBED   — turn each chunk into a vector (a list of numbers) using a local
             sentence-transformers model. Chunks with similar meaning end up
             with similar vectors — that's what makes semantic search work.
4. STORE   — save chunks + vectors + metadata into Chroma, a local vector
             database persisted to ./chroma_db. At query time we embed the
             user's question the same way and fetch the nearest chunks.

Interview talking point: we store the source filename in each chunk's
metadata. That single decision is what lets the API cite its sources later.
"""

import sys
from pathlib import Path

# Allow "python scripts/ingest.py" to import the app package from the repo root.
sys.path.append(str(Path(__file__).resolve().parent.parent))

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app import config


BOILERPLATE_PREFIXES = ("**Company:**", "**Owner:**", "**Last reviewed:**")


def clean_text(text: str) -> str:
    """Remove metadata lines that repeat in every document.

    Why: lines like '**Company:** Bluepeak Software Ltd' appear in all 18
    files. Left in, they make every header chunk look similar to any query
    that mentions the company/product name, so noise outranks real content.
    Removing repeated boilerplate before embedding measurably improves
    retrieval quality.
    """
    lines = [
        line for line in text.splitlines()
        if not line.startswith(BOILERPLATE_PREFIXES)
    ]
    return "\n".join(lines)


def extract_title(text: str) -> str:
    """First markdown H1 heading, used to give each chunk document context."""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return "Untitled document"


def load_documents() -> list[Document]:
    """Read every markdown/text file in /data into a LangChain Document.

    We read files with plain Python rather than a heavyweight loader library:
    for clean UTF-8 markdown there is nothing to gain from extra dependencies.
    """
    docs: list[Document] = []
    for path in sorted(config.DATA_DIR.glob("*")):
        if path.suffix.lower() not in {".md", ".txt"}:
            continue
        text = clean_text(path.read_text(encoding="utf-8"))
        # metadata["source"] is carried through chunking, storage, and
        # retrieval — it is how answers cite the right document.
        docs.append(Document(
            page_content=text,
            metadata={"source": path.name, "title": extract_title(text)},
        ))
    return docs


def chunk_documents(docs: list[Document]) -> list[Document]:
    """Split documents into overlapping chunks.

    RecursiveCharacterTextSplitter tries to split on paragraph breaks first,
    then sentences, then words — so chunks tend to end at natural boundaries
    instead of mid-sentence.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],  # try these in order
    )
    chunks = splitter.split_documents(docs)

    # "Contextual chunk headers": prepend the document title to every chunk.
    # A chunk that says "A: Yes — 14 days, no credit card required" is
    # meaningless on its own; prefixed with 'Document: Product FAQ: Bluepeak
    # Insights' its embedding moves much closer to questions about the
    # product — a cheap trick that noticeably lifts retrieval accuracy.
    for chunk in chunks:
        title = chunk.metadata.get("title", "")
        chunk.page_content = f"Document: {title}\n\n{chunk.page_content}"
    return chunks


def build_vector_store(chunks: list[Document]) -> None:
    """Embed all chunks and persist them to the local Chroma database."""
    embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL)

    # Start fresh each run so deleted/edited files don't leave stale chunks.
    vector_store = Chroma(
        collection_name=config.COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(config.CHROMA_DIR),
    )
    vector_store.reset_collection()
    vector_store.add_documents(chunks)


def main() -> None:
    docs = load_documents()
    if not docs:
        raise SystemExit(f"No .md/.txt files found in {config.DATA_DIR}")
    print(f"Loaded {len(docs)} documents from {config.DATA_DIR}")

    chunks = chunk_documents(docs)
    print(f"Split into {len(chunks)} chunks "
          f"(size={config.CHUNK_SIZE}, overlap={config.CHUNK_OVERLAP})")

    print("Embedding chunks (first run downloads the embedding model, ~90MB)...")
    build_vector_store(chunks)
    print(f"Done. Vector store persisted to {config.CHROMA_DIR}")


if __name__ == "__main__":
    main()
