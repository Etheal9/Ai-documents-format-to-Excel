# 0006: In-Process SQLite Queue for Async Structured Extraction

Extracting batches of multi-page **Uploads** sequentially inside an HTTP request causes browser timeouts and hides progress, while adding Redis and Celery introduces heavy operational setup for a local tool. We decided to run **Structured Extraction** asynchronously via an in-process background worker loop backed by SQLite (**Extraction Status**: `queued`, `processing`, `ready`, `failed`, `unsupported`), with the frontend polling for progress.

## Considered Options
- **Synchronous HTTP request-response**: Simple, but fails or times out on large batches and blocks live per-document status updates.
- **External broker (Redis + Celery)**: Scales across machines, but violates the zero-dependency local setup goal.
