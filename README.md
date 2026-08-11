# Enterprise Knowledge Assistant

A small but complete **Retrieval-Augmented Generation (RAG)** project: ask
questions about a (fake) company's internal documents and employee database,
and get grounded answers **with citations**.

Built with **Python, FastAPI, LangChain, ChromaDB and SQLite**. Runs entirely
for free with a local [Ollama](https://ollama.com) model, or with OpenAI by
changing two environment variables.

> Portfolio project: the "company" (Bluepeak Software Ltd) and all its
> documents and employees are fictional, generated as sample data.

## What it does

- **RAG pipeline** — your question is embedded, the most relevant document
  chunks are fetched from a Chroma vector database, and the LLM answers using
  *only* that context, citing the source files.
- **Tool-using agent** — the LLM chooses between two tools per question:
  a document search tool (the RAG retriever) and a **read-only SQL tool** over
  a small SQLite `employees` table. Policy question → documents; headcount
  question → SQL; some questions → both.
- **FastAPI app** — a `POST /ask` endpoint returning the answer, the sources,
  and which tools the agent used. Interactive docs at `/docs`.

## Architecture

```
                        ┌─────────────────────────────────────────────┐
                        │                FastAPI  /ask                │
                        └──────────────────────┬──────────────────────┘
                                               │ mode=agent (default)
                                               ▼
        offline, run once            ┌──────────────────┐
  ┌──────────────────────────┐       │   Agent (LLM)    │
  │  scripts/ingest.py       │       │ "which tool do   │
  │                          │       │  I need?"        │
  │  /data (18 markdown docs)│       └───┬──────────┬───┘
  │        │ chunk           │           │          │
  │        ▼                 │           ▼          ▼
  │   55 overlapping chunks  │   ┌──────────────┐ ┌───────────────────┐
  │        │ embed (local    │   │ doc search   │ │ SQL tool          │
  │        ▼  MiniLM model)  │   │ tool         │ │ (SELECT-only)     │
  │  ┌────────────────┐      │   └──────┬───────┘ └─────────┬─────────┘
  └─►│ Chroma vector  │◄─────────────────┘                  │
     │ DB (chroma_db/)│  top-k similar chunks     ┌─────────▼─────────┐
     └────────────────┘                           │ SQLite            │
                                                  │ (employees table) │
              chunks + rows flow back to the LLM, └───────────────────┘
              which writes the final answer with source citations
```

`mode=rag` skips the agent and does classic retrieve → generate over the
documents only — useful as a baseline to compare against.

## Key design choices (and why)

| Choice | Why |
|---|---|
| **Local embeddings** (`all-MiniLM-L6-v2` via sentence-transformers) | Free, runs on CPU, no API key needed for ingestion or retrieval. Swappable via one env var. |
| **Chroma** as the vector DB | Embedded and file-based (like "SQLite for vectors") — zero infrastructure for a demo, same API concepts as hosted vector DBs. |
| **OpenAI-compatible client for the LLM** | Ollama exposes the same API as OpenAI, so one code path serves both a free local demo and a production-grade hosted model. |
| **Chunking at ~800 chars with 150 overlap** | A chunk ≈ one policy section: big enough to carry meaning, small enough to retrieve precisely. Overlap stops facts being split across boundaries. |
| **Source filename stored in chunk metadata** | This is what makes citations possible end-to-end. |
| **Contextual chunk headers** (each chunk is prefixed with its document title; repeated boilerplate is stripped before embedding) | A chunk like "Yes — 14 days, no card required" means nothing alone; prefixed with its document title, its embedding lands near the right questions. In testing this moved a key answer from rank 8 to rank 1 in retrieval. |
| **SELECT-only SQL + read-only DB connection** | The LLM writes the SQL, so it's treated as untrusted input — two independent layers stop writes. |

## Quickstart (free, no API key)

Prerequisites: Python 3.11+, and [Ollama](https://ollama.com) installed.

```bash
# 1. Get a local LLM (~2GB download, runs on CPU)
ollama pull qwen2.5:3b

# 2. Set up the project
git clone https://github.com/<you>/enterprise-knowledge-assistant.git
cd enterprise-knowledge-assistant
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                               # defaults already point at Ollama

# 3. Build the demo database and the vector index
python scripts/seed_db.py
python scripts/ingest.py    # first run downloads the ~90MB embedding model

# 4. Run the API
uvicorn app.main:app --reload
```

Then ask a question:

```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "How many days of annual leave do I get?"}'
```

Or open <http://localhost:8000/docs> and use the interactive playground.

> **Why qwen2.5:3b?** Of the ~2GB local models tested, it was by far the most
> reliable at *tool calling* (writing complete SQL, using both tools for
> multi-part questions). llama3.2 works for plain RAG but frequently truncated
> SQL strings. Any Ollama model that supports tools can be set via `LLM_MODEL`.

### Using OpenAI instead

Edit `.env`:

```env
OPENAI_API_KEY=sk-...        # your key — this file is gitignored
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

No code changes. **Never commit `.env`** — only `.env.example` (which contains
no secrets) lives in git.

## Run with Docker

```bash
# Ollama running on your host?  Then just:
docker compose up --build
```

The image bakes in the vector index at build time (documents are chunked and
embedded during `docker build`), so the container starts ready to answer.
By default it talks to Ollama on your host machine
(`host.docker.internal:11434`); set the OpenAI variables in `.env` to use
OpenAI instead.

Without compose:

```bash
docker build -t knowledge-assistant .
docker run -p 8000:8000 --env-file .env knowledge-assistant
```

## Example questions

**1. Policy question → document search**

```json
{"question": "How many days of annual leave do I get, and how many can I carry over?"}
```

> You get 25 days of annual leave per year plus UK bank holidays (rising by
> one day per year after 3 years' service, capped at 30). You can carry over a
> maximum of 5 unused days, which must be used by 31 March.
> — sources: `hr-leave-policy.md`

**2. Structured data question → SQL tool**

```json
{"question": "How many people work in Engineering, and who is based in Manchester?"}
```

> Engineering has 5 people (including the VP). Based in Manchester: Lena
> Kowalski (Senior Backend Engineer) and Ines Farrell (Data Engineer).
> — sources: `company.sqlite (employees table)`, tools_used: `query_employee_database`

**3. Question needing both tools**

```json
{"question": "What is the home office budget, and how many employees are fully based in Manchester who might use it?"}
```

> New starters get a £300 home-office budget claimable in the first 90 days.
> 4 employees are based in Manchester.
> — sources: `hr-remote-work-policy.md`, `company.sqlite (employees table)`

**4. Honest "I don't know"**

```json
{"question": "What is the policy on bringing pet snakes to the office?"}
```

> The office guide covers dogs (floor 3, max 2 per day) but doesn't mention
> other pets — contact the Workplace team at workplace@bluepeak.example.
> — sources: `office-guide-london.md`

*(Wording will vary between models; small local models are less polished than
hosted ones.)*

## Project structure

```
app/
  main.py      FastAPI app — POST /ask, GET /health
  config.py    all settings, read from environment variables
  rag.py       retriever + RAG chain with citations
  agent.py     tool-using agent (doc search + SQL tools)
  db.py        read-only SQLite access with guardrails
data/          18 fake company documents (the knowledge base)
scripts/
  ingest.py    chunk → embed → store in Chroma
  seed_db.py   create the demo employees database
```

## Limitations (deliberate — this is a one-day portfolio build)

- No authentication, rate limiting, or streaming responses.
- Re-ingestion is full-rebuild, not incremental.
- No evaluation harness (in production you'd track retrieval hit-rate and
  answer faithfulness — e.g. with RAGAS — before changing prompts or models).
- Small local models occasionally pick the wrong tool; a hosted model
  (e.g. gpt-4o-mini) is noticeably more reliable as the agent brain.

## License

MIT — use it however you like.
