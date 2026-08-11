# Enterprise Knowledge Assistant
#
#   docker build -t knowledge-assistant .
#   docker run -p 8000:8000 --env-file .env knowledge-assistant
#
# (or just: docker compose up --build — see docker-compose.yml)

FROM python:3.12-slim

# Don't buffer logs; don't write .pyc files.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install dependencies first, on their own layer, so Docker caches them and
# code-only changes rebuild in seconds instead of minutes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the application code and data.
COPY app/ app/
COPY scripts/ scripts/
COPY data/ data/

# Bake the search index into the image at BUILD time: seed the SQLite demo
# database, then chunk + embed + store the documents. This downloads the
# embedding model once, so containers start instantly with a ready index.
RUN python scripts/seed_db.py && python scripts/ingest.py

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
