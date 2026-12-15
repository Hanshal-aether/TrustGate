# Patch 02: Foundations (apply on top of the Agent patch)

Adds: per-company data isolation, API keys, shadow ("watch only") mode, pilot results report,
delete-a-person's-data, retention, audit log, Postgres migrations + row-level security, rate limit, safe production checks.

## Apply (10 minutes)
1. Make sure the Agent patch (APPLY.md) is already applied.
2. Unzip this patch over your project folder. Say yes to replace files.
3. Delete any old local `backend/trustgate.db` (the table layout changed; SQLite has no migrations).
4. `docker compose up --build`. Everything works as before (dev mode, no keys needed). Tests:
   `docker compose exec backend pytest -q`   -> expect 57 passed (1 skipped if not on Postgres)
5. Commit to your PRIVATE repo. Never commit `.env`.

## Onboard a pilot company (shadow mode: we watch, we never block their users)
```
docker compose exec backend python -m app.cli create-tenant "Acme Pvt Ltd"
docker compose exec backend python -m app.cli create-key <TENANT_ID> "acme backend"     # key shown ONCE
```
Their backend calls us on each signup:
```
curl -X POST https://YOUR_API/api/signup-check -H "X-API-Key: tg_live_..." -H "Content-Type: application/json" \
  -d '{"email":"a@b.com","ip_address":"1.2.3.4","fingerprint":"abc","user_agent":"..."}'
```
They always get `decision: "allow"` while in shadow mode, plus `would_have: "block|flag|allow"` and `risk_score`.
After a few weeks they tell us what turned out fraud/legit:
```
POST /api/outcomes   {"event_id":"...","label":"fraud"}      (or "legit")
GET  /api/outcomes/report   -> caught, missed, wrongly flagged, precision, recall (null until there is data)
```
Switch to enforcing only when they agree: `python -m app.cli set-mode <TENANT_ID> enforce`.

## Other commands
- `python -m app.cli list-tenants` | `revoke-key <KEY_PREFIX>` | `retention` (run daily; deletes events older than the tenant's retention days, default 90)
- Erase a person: `DELETE /api/subject?email=...` with the customer's key (writes an audit entry without the raw email).

## Go to production (real data) checklist
1. Managed Postgres. Run once as owner: `scripts/create_app_role.sql` (change the password).
2. Env: `TRUSTGATE_ENV=production`, `ADMIN_TOKEN` (24+ random chars), `CORS_ORIGINS` (your console URL),
   `DATABASE_URL` = the `trustgate_app` role, `MIGRATE_DATABASE_URL` = owner role.
   The server REFUSES to start if these are unsafe.
3. In production: API keys required, console needs the admin token (the console asks for it once per tab), demo routes and /docs are closed.
4. Put it behind HTTPS (the host or a proxy). Add daily `retention` and daily database backups.

## What this does NOT yet do (be honest with customers)
- Not yet independently security-tested; no pen test, no SOC 2. Say "built with isolation and audit, not yet certified".
- Row-level security is only a second wall if the app connects as the non-superuser role. The docker-compose demo database user is a superuser, so RLS is bypassed there by design.
- Per-customer login for the console (right now one shared admin token). Fine for pilots, replace before many customers.
- Real email sending for the sharing agent is still simulated.
