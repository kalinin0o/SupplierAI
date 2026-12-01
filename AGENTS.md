# SupplierAI engineering rules

- Modular monolith: Python 3.11+, FastAPI, Pydantic v2, async SQLAlchemy 2.0, PostgreSQL 16; React, TypeScript, Vite, Mantine.
- `api/` handles HTTP and dependency injection; `schemas/` owns validated request/response contracts.
- `services/` owns business use cases. Keep HTTP objects and vendor SDKs outside service logic.
- `integrations/` owns external source and LLM adapters. Validate all external data with explicit schemas before entering services or persistence. Preserve source provenance when those schemas are introduced.
- `models/` and `db/` own persistence. One async session per request/task; explicit transaction boundaries; schema changes only via reviewed Alembic migrations. Never run create_all at application startup.
- Do not invent supplier data in production APIs or present fixtures as real search results. Fixtures belong only in tests.
- Never hardcode secrets, commit `.env`, or log credentials, request bodies, raw external payloads or sensitive URL parameters. Use environment configuration and sanitized structured logs.
- Stage 1 does not implement search, scraping, LLM, ranking or authentication. Placeholder modules document boundaries; do not invent unused generic repositories, provider frameworks or speculative contracts.
- No Redis, Celery, LangGraph, Qdrant or Kubernetes without a concrete approved need.
- Add meaningful tests for behavior, validation and error paths. No real external APIs in tests. Database integration tests use an explicit dedicated TEST_DATABASE_URL and skip when unavailable.
- Run targeted checks during changes; run pytest, TypeScript typecheck, frontend build and Compose validation once at the end when available. Report skipped checks honestly.
- Read only relevant files, keep tool output bounded, avoid repeated full-repository scans and repeated builds. Preserve existing user changes. No commit or push without user authorization.
