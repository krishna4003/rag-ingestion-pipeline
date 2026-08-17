# Design Document

## What I Built

A document ingestion pipeline for a multi-tenant RAG system. It takes structured parser output (from Azure Document Intelligence or Docling), breaks it into meaningful chunks, generates embeddings, and stores them in Qdrant for downstream retrieval.

The focus was on getting the architecture right — not just making it work, but making it work in a way that scales to millions of documents across hundreds of tenants without falling apart.

---

## High-Level Flow

```
Parser JSON (ADI or Docling)
    → Format Detection
    → Normalized Elements
    → Semantic Chunking
    → Embedding Generation
    → Qdrant Storage
    → IngestResult
```

---

## Architecture Decisions

### Parser Adapter Pattern

I went with a strategy pattern for parser adapters. Each parser format (ADI, Docling) gets its own class implementing a common interface, and a registry auto-detects which one to use based on the JSON structure.

Why: The assignment shows two different parser formats. In production, customers might use AWS Textract or Google Document AI too. Adding a new parser should be a single new file, not a refactor of existing code.

The detection is cheap — just checking for key existence (`"paragraphs"` for ADI, `"schema_name": "DoclingDocument"` for Docling).

### Per-Tenant Collections

Each tenant+collection pair gets its own Qdrant collection, named `{tenant_id}_{collection_id}`.

I considered a single shared collection with payload filtering, but per-tenant collections give you:
- Hard isolation (a filter bug can't leak data across tenants)
- Independent scaling (one heavy tenant doesn't degrade others)
- Clean lifecycle management (deleting a tenant's data = drop collection)

The downside is more collections to manage. Qdrant handles thousands fine, so this isn't a concern at the scale described in the assignment.

### Tables Are Never Split

This was a deliberate choice. Insurance benefit tables (copay schedules, deductible matrices) are self-contained semantic units. Splitting a table across chunks means the retrieval system might return "Primary Care Visit" without "$20 copay" — which is worse than useless for answer generation.

The trade-off: some table chunks will be larger than the target chunk size. I'm okay with this because table integrity matters more than uniform chunk size for this domain.

### Section Headings as Context

When chunking text, I prepend the current section heading to each text chunk. So instead of storing just "The deductible is $500 per individual", the chunk becomes "[Annual Deductible]\nThe deductible is $500 per individual".

This improves retrieval relevance significantly. Without context, a chunk like "covered at 80% after deductible" is ambiguous — could be about any service. With the heading, the embedding captures the full meaning.

### Idempotent Re-ingestion

Calling ingest twice with the same document_id deletes the old chunks before inserting new ones. This makes the system safe for retry loops and document updates without accumulating stale data.

There's a brief window where a document has zero chunks (between delete and insert). For a production system, I'd use versioned point IDs or a two-phase approach. For this scope, the simple delete-then-insert is sufficient.

### Token Counting

I'm using a word-based approximation (1 word ≈ 1.3 tokens) instead of tiktoken. tiktoken requires a Rust compiler to build, which adds friction to the dev setup. The approximation is accurate enough for chunking decisions — we're not doing anything where being off by 5-10% matters, since the chunking strategy is structural-first anyway.

In a CI/CD pipeline with pre-built wheels, I'd swap this for exact tiktoken counts.

### Bounded Concurrency

An asyncio semaphore limits concurrent ingestion to 10 (configurable). Without this, a burst of uploads from multiple tenants could exhaust the embedding API rate limit or overwhelm Qdrant connections. The semaphore provides natural backpressure.

---

## What I'd Do Next

If I had more time or this was going to production:

1. **Async task queue** — Decouple upload from processing. Large documents shouldn't block the HTTP response. I'd use something like ARQ (Redis-backed) or Celery.

2. **Streaming page processing** — Process pages as they arrive from the parser instead of buffering the entire document. Reduces memory pressure for large files.

3. **Chunk quality scoring** — Flag chunks that are suspiciously short, empty, or repetitive. Bad chunks = bad retrieval.

4. **Hybrid search** — Qdrant supports sparse vectors (BM25) alongside dense. Combining both would improve recall for keyword-heavy queries like "what is the copay for specialist visits".

5. **Observability** — OpenTelemetry traces per document, Prometheus metrics (chunks/sec, p99 latency, error rate by tenant). Critical for debugging at scale.

6. **Rate limiting per tenant** — At the API gateway level, not in the application. Prevents one tenant from starving others.

---

## Tech Stack Rationale

| Component | Choice | Why |
|-----------|--------|-----|
| Language | Python 3.11+ | Best ecosystem for ML/NLP; async support is solid |
| API | FastAPI | Async-native, auto-generates OpenAPI docs, Pydantic validation |
| Vector DB | Qdrant | Open-source, fast, rich filtering, actively maintained |
| Embeddings | OpenAI-compatible API | Swappable — works with OpenAI, Azure, local models via same interface |
| Config | pydantic-settings | Type-safe env vars with validation and defaults |
| Hashing | xxhash | Fast non-crypto hash for dedup. Don't need SHA-256 security here |
| Logging | structlog | Structured JSON logs — grep-friendly, machine-parseable |
| Retry | tenacity | Clean retry/backoff for flaky external calls |
