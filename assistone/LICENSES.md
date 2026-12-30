# AssistOne dependency and license inventory (Phase 3)

Direct dependencies pinned in `requirements.txt`, verified from installed distribution metadata via `scripts/license_scan.py` on `2026-12-30`.

| Package | Pinned version | Declared license | SPDX | Status |
| --- | --- | --- | --- | --- |
| fastapi | 0.115.12 | MIT License | MIT | Allowed |
| uvicorn[standard] | 0.34.2 | BSD-3-Clause | BSD-3-Clause | Allowed |
| sqlalchemy | 2.0.41 | MIT | MIT | Allowed |
| psycopg2-binary | 2.9.10 | LGPL with exceptions | LGPL-2.1-or-later WITH psycopg2-exception | Allowed |
| pydantic | 2.11.4 | MIT | MIT | Allowed |
| pydantic-settings | 2.9.1 | MIT | MIT | Allowed |
| alembic | 1.15.2 | MIT | MIT | Allowed |
| httpx | 0.28.1 | BSD-3-Clause | BSD-3-Clause | Allowed |
| cryptography | 49.0.0 | Apache-2.0 OR BSD-3-Clause | Apache-2.0 OR BSD-3-Clause | Allowed |
| tzdata | 2026.6 | Apache-2.0 | Apache-2.0 | Allowed |

Development tool: `ruff==0.16.9` (MIT).

Restricted reference: OpenMinutes (`AGPL-3.0-only`) remains research-only; no code, assets, prompts, schema, or implementation logic from it are present in this directory. No LLM provider, speech-to-text model, or weights are adopted in Phase 3.
