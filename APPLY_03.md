# Patch 03: Weekly report + guides (apply after Patch 02)
1. Unzip over your project (replace files). 2. `pytest -q` in backend: expect 57 passed (1 skipped on SQLite).
New: `app/report.py`, `GET /api/report/weekly`, `python -m app.cli weekly-report TENANT_ID [days] > report.html`,
`docs/INTEGRATION.md` (send to a pilot's developer), `docs/DEPLOY.md` (Neon + Render + Vercel steps).
