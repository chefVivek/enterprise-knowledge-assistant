"""
Central configuration, read from environment variables.

Every setting has a sensible default so the project runs out of the box with
a local Ollama model and no API key. To use OpenAI (or any OpenAI-compatible
provider), you only change environment variables — never the code.

Interview talking point: keeping config in one module (and out of the business
logic) means the same code runs locally, in Docker, and in CI without edits.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Load a local .env file if present (never committed to git — see .gitignore).
load_dotenv()

# --- Project paths -----------------------------------------------------------
# Resolve everything relative to the repo root so it works no matter which
# directory you launch from (uvicorn, docker, scripts/...).
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"                 # the fake company documents
CHROMA_DIR = BASE_DIR / "chroma_db"          # persisted vector store (gitignored)
SQLITE_PATH = BASE_DIR / "company.sqlite"    # small demo SQL database (gitignored)

# --- LLM settings ------------------------------------------------------------
# We talk to the LLM through the OpenAI-compatible API. Ollama exposes the
# same API locally, so switching providers is just an env var change:
#
#   Ollama (default, free):  OPENAI_BASE_URL=http://localhost:11434/v1
#   OpenAI:                  OPENAI_BASE_URL=https://api.openai.com/v1
#
# The API key is ONLY ever read from the environment. Ollama ignores the key,
# so any placeholder value works when running locally.
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "ollama")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "http://localhost:11434/v1")
# qwen2.5:3b is the default because, of the small free models, it is markedly
# more reliable at tool calling (writing complete SQL, calling both tools for
# multi-part questions). Tested against llama3.2, which often truncated SQL.
LLM_MODEL = os.getenv("LLM_MODEL", "qwen2.5:3b")

# Temperature 0 = deterministic, factual answers. For a knowledge assistant we
# want repeatability, not creativity.
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0"))

# --- Embeddings --------------------------------------------------------------
# Embeddings run LOCALLY via sentence-transformers (no API key, no cost).
# all-MiniLM-L6-v2 is the classic starter model: small (~90MB), fast on CPU,
# and good enough for semantic search over a few hundred chunks.
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
)

# --- Retrieval settings ------------------------------------------------------
# How documents are split before embedding. ~800 characters keeps a chunk
# focused on one topic (a policy section) while the 150-char overlap stops
# facts being cut in half at chunk boundaries.
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))

# How many chunks the retriever hands to the LLM per question. 4 is a good
# balance: enough context to answer well, small enough not to drown the model.
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K", "4"))

# Name of the Chroma collection that stores our document chunks.
COLLECTION_NAME = "company_docs"
