-- Run ONCE as the Postgres superuser, after the first deploy has created the tables.
-- The app must connect as this role. A superuser (or a role with BYPASSRLS) ignores row-level security.
-- Replace the password. Put it in DATABASE_URL, never in git.
CREATE ROLE trustgate_app LOGIN PASSWORD 'CHANGE_ME' NOSUPERUSER NOBYPASSRLS;
GRANT CONNECT ON DATABASE trustgate TO trustgate_app;
GRANT USAGE ON SCHEMA public TO trustgate_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO trustgate_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO trustgate_app;
