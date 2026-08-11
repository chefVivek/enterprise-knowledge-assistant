"""
FastAPI application — the HTTP front door to the assistant.

Endpoints:
  GET  /health  — liveness check (also verifies the vector store is loaded).
  POST /ask     — ask a question, get an answer + sources.

/ask supports two modes so you can demo and compare both pipelines:

  mode="agent" (default) — the tool-using agent decides whether to search
                            documents, query SQL, or both.
  mode="rag"             — plain retrieval + generation over the documents
                            (no SQL, no tool choice). Useful as a baseline.

Try it:
  curl -X POST localhost:8000/ask \
       -H 'Content-Type: application/json' \
       -d '{"question": "How many days of annual leave do I get?"}'
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app import agent, config, rag

app = FastAPI(
    title="Enterprise Knowledge Assistant",
    description=(
        "RAG + tool-using agent over fake company documents and a demo "
        "employee database. Portfolio project — not production software."
    ),
    version="1.0.0",
)


# --- Request/response models -------------------------------------------------
# Pydantic models give us validation and self-documenting OpenAPI docs at
# /docs for free — one of the main reasons to use FastAPI.

class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500,
                          examples=["How many days of annual leave do I get?"])
    mode: str = Field("agent", pattern="^(agent|rag)$",
                      description="'agent' = tool-picking agent, 'rag' = plain RAG")


class SourceInfo(BaseModel):
    document: str
    snippet: str | None = None


class AskResponse(BaseModel):
    answer: str
    sources: list[SourceInfo]
    mode: str
    tools_used: list[str] = []


# --- Endpoints ----------------------------------------------------------------

@app.get("/health")
def health() -> dict:
    """Liveness check: confirms the app is up and the vector store has data."""
    try:
        count = rag.get_vector_store()._collection.count()
    except Exception:  # pragma: no cover - defensive
        count = 0
    return {
        "status": "ok" if count > 0 else "empty_index",
        "indexed_chunks": count,
        "llm_model": config.LLM_MODEL,
        "llm_base_url": config.OPENAI_BASE_URL,
    }


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    """Answer a question with either the agent or the plain RAG pipeline."""
    # Fail fast with a helpful message if ingestion hasn't been run yet.
    if rag.get_vector_store()._collection.count() == 0:
        raise HTTPException(
            status_code=503,
            detail="Vector store is empty — run 'python scripts/ingest.py' first.",
        )

    try:
        if request.mode == "rag":
            result = rag.answer_question(request.question)
            return AskResponse(
                answer=result.answer,
                sources=[SourceInfo(**s) for s in result.sources],
                mode="rag",
            )

        result = agent.run_agent(request.question)
        return AskResponse(
            answer=result["answer"],
            sources=[SourceInfo(document=s) for s in result["sources"]],
            mode="agent",
            tools_used=result["tools_used"],
        )
    except Exception as exc:
        # Most common cause: the LLM endpoint (Ollama/OpenAI) is unreachable.
        raise HTTPException(
            status_code=502,
            detail=f"LLM call failed ({type(exc).__name__}: {exc}). "
                   f"Is your model endpoint at {config.OPENAI_BASE_URL} running?",
        ) from exc
