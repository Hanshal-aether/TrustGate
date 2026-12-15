# Deploy TrustGate for pilots: Neon + Render (about 1 hour)

Goal: a live API address that a pilot company can call, with a real Postgres behind it.
You need free accounts on GitHub, Neon and Render. Recoverly stays separate: make a NEW Neon project.

## Step 1. Code
1. Apply the Agent patch and Patch 02 and Patch 03 over your project (their APPLY files).
2. Push to a PRIVATE GitHub repo. Never commit `.env`.

## Step 2. Database (Neon)
1. Neon -> New project -> name `trustgate`. Pick the region closest to India (Neon lists Singapore; it has no India region, so if a company asks, say "Singapore").
2. Copy the connection string from the dashboard. It looks like `postgresql://owner:PASSWORD@ep-xxx.aws.neon.tech/neondb?sslmode=require`. This is the OWNER string. Keep it secret.
3. Create the limited app role. Neon console roles BYPASS row-level security, so do NOT use them for the app. In Neon's SQL editor run `scripts/create_app_role.sql` after replacing CHANGE_ME with a long random password. Replace the database name in that file's `GRANT CONNECT` line with your database name (`neondb` by default).
   Note: I tested the role script after the tables existed, not before. If the first start says `permission denied`, run the script again after the first successful deploy.
4. Build the app connection string: same host and database, user `trustgate_app` and your new password, still ending `?sslmode=require`.

## Step 3. Backend (Render)
1. Render -> New -> Web Service -> your repo -> Root directory `backend` -> Runtime Docker.
2. Environment variables:
| Name | Value |
| --- | --- |
| `TRUSTGATE_ENV` | `production` |
| `DATABASE_URL` | the app-role string (trustgate_app) |
| `MIGRATE_DATABASE_URL` | the owner string |
| `ADMIN_TOKEN` | 32+ random characters (your console password) |
| `CORS_ORIGINS` | your console address, e.g. `https://trustgate-console.vercel.app` (not `*`) |
| `PORT` | `8000` |
| `AGENT_BACKEND` | `none` for now (turn the AI agent on later) |
3. Deploy. The first start runs the migrations. If an environment variable is unsafe the server refuses to start and the Render log tells you which.
4. Open `https://YOUR-SERVICE.onrender.com/health`. It should say healthy.
5. Redis is optional. Without `REDIS_URL` counters live in memory: fine for one instance and pilots, but they reset on restart.

## Step 4. Create the first pilot company
In Render -> your service -> Shell:
```
python -m app.cli create-tenant "Acme Pvt Ltd"
python -m app.cli create-key <TENANT_ID> "acme backend"     # prints the key ONCE: save it
```
Send the company the key and `docs/INTEGRATION.md`.

## Step 5. Test it yourself (5 minutes)
```
curl -X POST https://YOUR-SERVICE.onrender.com/api/signup-check -H "X-API-Key: <key>" -H "Content-Type: application/json" \
  -d '{"email":"test@mailinator.com","ip_address":"54.1.2.3","fingerprint":"abc"}'
```
Expect `"decision":"allow"` with `"shadow":true` and a `would_have`. Without the key you must get 401.

## Step 6. Console (optional, Vercel)
Vercel -> import the repo -> Root `frontend` -> env `VITE_API_BASE_URL` = `https://YOUR-SERVICE.onrender.com/api`. Open it; it asks for your ADMIN_TOKEN once per tab.

## Each week for each pilot
`python -m app.cli weekly-report <TENANT_ID> 7 > report.html` (run in the Render shell), download or copy the file, print to PDF, send it.

## Not covered yet, be honest with companies
No uptime promise, no backups beyond what Neon provides, no certification, speed not yet measured. Render's free tier sleeps when idle; a paid instance avoids slow first calls (check current plans).
