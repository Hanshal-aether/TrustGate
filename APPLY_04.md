# Patch 04 - AI agent first names by country

Copy these files over your project (same paths), then run the migration.

1. Unzip over the project root.
2. Postgres: `cd backend && alembic upgrade head` (adds accounts.country, accounts.lang, sharing_cases.agent_name).
   SQLite dev: delete the old .db file (tables are recreated).
3. `cd backend && pytest -q` -> expect 66 passed, 1 skipped.

How it works
- Customer app may send `country` ("IN") and `language` ("te") in /api/login-check. Both optional.
- No country? Optional offline GeoIP: set GEOIP_DB_PATH to a GeoLite2-Country.mmdb and `pip install geoip2`. Untested with a real file.
- Otherwise the international pool is used.
- Name is chosen once per case (deterministic from the case id) and shown as `agent_name`.
- Code (not the model) appends the closing line: `Priya, AI assistant` (+ ` at <Company>` for real tenants). The agent is always labelled AI.

Be honest about the data
- Pools come from the Faker library plus our own Indian-language lists (te, ta, kn, ml, mr, bn, gu, pa, hi).
  Have a native speaker skim the Telugu list before showing a customer.
- Countries with non-Latin scripts (JP, KR, CN, RU, ...) use short romanised lists. Message language is still English.
- Rebuild data: `pip install faker && python scripts/build_names.py`.
