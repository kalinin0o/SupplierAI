# SupplierAI engineering rules

- Modular monolith: Python 3.11+, FastAPI, Pydantic v2, async SQLAlchemy 2.0, PostgreSQL 16; React, TypeScript, Vite, Mantine.
- `api/` handles HTTP and dependency injection; `schemas/` owns validated request/response contracts.
- `services/` owns business use cases. Keep HTTP objects and vendor SDKs outside service logic.
- `integrations/` owns external source and LLM adapters. Validate all external data with explicit schemas before entering services or persistence. Preserve source provenance when those schemas are introduced.
- `models/` and `db/` own persistence. One async session per request/task; explicit transaction boundaries; schema changes only via reviewed Alembic migrations. Never run create_all at application startup.
- Do not invent supplier data in production APIs or present fixtures as real search results. Fixtures belong only in tests.
- Never hardcode secrets, commit `.env`, or log credentials, request bodies, raw external payloads or sensitive URL parameters. Use environment configuration and sanitized structured logs.
- MVP search uses only official 2GIS Places API v3.0, city_id=4504222397630173, type=branch. Keep four query categories; no LLM, RAG, website scraping, price-list imports or new services.
- 2GIS_API_KEY stays on backend as SecretStr. Never log HTTP URLs or provider error messages that may echo keys; suppress httpx/httpcore logs. Never put secrets in VITE_* variables, frontend bundles or API responses.
- Budget: at most three API calls per search (including one possible contact-permission fallback), page 1 only, page_size=10, bounded results and timeouts. Respect HTTP status AND meta.code and Retry-After. Deduplicate only by branch ID, keeping different branches of the same network.
- Relevance means query fit and card completeness, never reliability or stock. Show source rubrics and only source-supported store types. Hypermarket wholesale terms and unconfirmed product categories require explicit labels. Never invent prices, delivery, stock or minimum orders.
- Do not store or cache the 2GIS catalogue in PostgreSQL, files or between requests without reviewing the applicable licence. Only transient request processing is implemented.
- `supplier_notes` may store only user-entered cooperation terms and comments plus the external branch ID. Never copy catalogue names, addresses, contacts or rubrics into notes storage. GET is read-only, PUT atomically replaces the six nullable user fields with bounded lengths. Notes are shared in this single-user MVP, explicitly labelled as user-entered and unverified by 2GIS; they must never affect search/scoring. Fetch notes lazily when the section opens. Database tests require a separate migrated TEST_DATABASE_URL and clean up their own data.
- All automated search tests use mock HTTP. Run live smoke checks separately and sparingly; report source failures honestly.
- No Redis, Celery, LangGraph, Qdrant or Kubernetes without a concrete approved need.
- Add meaningful tests for behavior, validation and error paths. No real external APIs in tests. Database integration tests use an explicit dedicated TEST_DATABASE_URL and skip when unavailable.
- Run targeted checks during changes; run pytest, TypeScript typecheck, frontend build and Compose validation once at the end when available. Report skipped checks honestly.
- Read only relevant files, keep tool output bounded, avoid repeated full-repository scans and repeated builds. Preserve existing user changes. No commit or push without user authorization.
