# RAG Ingestion Pipeline

Document ingestion service for a multi-tenant RAG platform. Takes structured parser output (Azure Document Intelligence or Docling), chunks it intelligently, generates embeddings, and stores vectors in Qdrant.

## How It Works

```
Parser JSON → Auto-detect format → Semantic chunking → Embeddings → Qdrant
```

Key behaviors:
- Supports both Azure ADI and Docling parser output formats (auto-detected)
- Tables are kept intact (never split across chunks)
- Section headings are preserved as context in text chunks
- Multi-tenant isolation via per-tenant Qdrant collections
- Idempotent — safe to re-ingest the same document

## Project Structure

```
src/
├── api.py              # FastAPI endpoints (/ingest, /health)
├── pipeline.py         # Main orchestrator
├── chunking.py         # Semantic chunking logic
├── embeddings.py       # Embedding service (mock + OpenAI-compatible)
├── vector_store.py     # Qdrant client wrapper
├── config.py           # Env-based config
├── models.py           # Pydantic models
└── parsers/
    ├── base.py         # Parser interface
    ├── registry.py     # Auto-detection
    ├── azure_adi.py    # ADI adapter
    └── docling.py      # Docling adapter

tests/                  # Unit + integration tests (35 total)
samples/                # Example parser output files for testing
```

## Setup

**Requirements:** Python 3.11+, Docker (for Qdrant)

```bash
# Create virtualenv and install
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Copy env config
cp .env.example .env
```

## Running

### Option 1: Local (recommended for development)

Start Qdrant:
```bash
docker compose up qdrant -d
```

Start the API:
```bash
python main.py
```

API available at http://localhost:8000, docs at http://localhost:8000/docs

### Option 2: Full Docker

```bash
docker compose up --build
```

## Testing

```bash
# All tests (no external services needed)
pytest -v

# With coverage
pytest --cov=src
```

Tests mock the embedding service and vector store, so they run without Docker/Qdrant.

## API Usage

### Ingest a document

```bash
curl -X POST http://localhost:8000/ingest \
  -F "file=@samples/sample_adi.json" \
  -F "document_id=doc-001" \
  -F "tenant_id=acme-corp" \
  -F "collection_id=benefits" \
  -F "document_type=benefit_book" \
  -F "tags=insurance,2024"
```

Response:
```json
{
  "document_id": "doc-001",
  "status": "success",
  "chunks_created": 5,
  "content_hash": "a1b2c3d4e5f6",
  "processing_time_ms": 12.3
}
```

### Health check

```bash
curl http://localhost:8000/health
```

## Configuration

All via environment variables (see `.env.example`):

- `EMBEDDING_PROVIDER` — `mock` for local dev (no external API needed), `openai` for production
- `QDRANT_HOST` / `QDRANT_PORT` — vector store connection
- `CHUNK_SIZE` — target tokens per chunk (default 512)
- `MAX_CONCURRENT_INGESTIONS` — concurrency limit (default 10)

## Design Decisions

See [DESIGN.md](DESIGN.md) for detailed rationale on architecture choices, trade-offs, and what I'd build next.
