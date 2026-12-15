"""Run:  pytest -q tests/test_foundations.py
These tests play the attacker: company A trying to see, change or influence company B."""
import os
import random
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_foundations.db")

import pytest
from fastapi.testclient import TestClient

from app import models, retention
from app.main import app
from app.tenancy import admin_session, hash_key, new_api_key, tenant_session, startup_checks
from app.tenant_models import ApiKey, Tenant, AuditLog, Outcome

client = TestClient(app)
ADMIN = "x" * 32


@pytest.fixture(autouse=True)
def prod(monkeypatch):
    monkeypatch.setenv("TRUSTGATE_ENV", "production")
    monkeypatch.setenv("ADMIN_TOKEN", ADMIN)
    monkeypatch.setenv("AGENT_BACKEND", "none")


def make_tenant(name, shadow=False):
    db = admin_session()
    t = Tenant(name=name, shadow_mode=shadow); db.add(t); db.flush()
    key = new_api_key()
    db.add(ApiKey(tenant_id=t.id, key_hash=hash_key(key), prefix=key[:12]))
    db.commit(); tid = t.id; db.close()
    return tid, {"X-API-Key": key}


def signup(h, email, fp=None, ip=None):
    ip = ip or f"49.{random.randint(1,250)}.{random.randint(1,250)}.{random.randint(1,250)}"
    return client.post("/api/signup-check", headers=h,
                       json={"email": email, "ip_address": ip, "fingerprint": fp or uuid.uuid4().hex})


def uniq():
    # human-looking names: digit-heavy addresses are (correctly) scored as bots by the model
    first = random.choice(["asha", "ravi", "meera", "kiran", "sana", "arjun", "divya", "rohan"])
    last = "".join(random.choice("abcdefghklmnoprstuv") for _ in range(6))
    return f"{first}.{last}@gmail.com"


# ---------------------------------------------------------------- auth
def test_no_key_bad_key_revoked_key():
    assert signup({}, uniq()).status_code == 401
    assert signup({"X-API-Key": "tg_live_nope"}, uniq()).status_code == 401
    tid, h = make_tenant("RevokeCo")
    assert signup(h, uniq()).status_code == 200
    from datetime import datetime
    db = admin_session(); db.query(ApiKey).filter(ApiKey.key_hash == hash_key(h["X-API-Key"])).update({"revoked_at": datetime.utcnow()}); db.commit(); db.close()
    assert signup(h, uniq()).status_code == 401


def test_customer_key_cannot_use_console_and_demo_is_closed():
    _, h = make_tenant("NoConsole")
    for path in ("/api/dashboard/stats", "/api/sharing/cases", "/api/admin/tenants", "/api/ml/status"):
        assert client.get(path, headers=h).status_code == 403, path
        assert client.get(path).status_code == 401, path
    assert client.post("/api/demo/simulate-sharing").status_code == 404
    assert client.get("/api/paypal/status").status_code == 404
    assert client.get("/api/dashboard/stats", headers={"X-Admin-Token": "wrong" * 8}).status_code == 401
    assert client.get("/api/dashboard/stats", headers={"X-Admin-Token": ADMIN}).status_code == 200


def test_admin_cannot_use_customer_endpoints_with_admin_token():
    assert client.post("/api/signup-check", headers={"X-Admin-Token": ADMIN},
                       json={"email": uniq(), "ip_address": "1.1.1.1", "fingerprint": "f"}).status_code == 403


# ---------------------------------------------------------------- isolation
def test_same_email_in_two_companies_and_no_cross_reads():
    a, ha = make_tenant("A"); b, hb = make_tenant("B")
    email = uniq()
    assert signup(ha, email).status_code == 200
    assert signup(hb, email).status_code == 200          # per-company uniqueness, no collision
    stats_a = client.get("/api/dashboard/signups", headers={"X-Admin-Token": ADMIN, "X-Tenant-Id": a}).json()
    stats_b = client.get("/api/dashboard/signups", headers={"X-Admin-Token": ADMIN, "X-Tenant-Id": b}).json()
    assert len(stats_a) == 1 and len(stats_b) == 1 and stats_a[0]["id"] != stats_b[0]["id"]


def test_login_for_other_companys_account_is_not_found():
    a, ha = make_tenant("LA"); b, hb = make_tenant("LB")
    email = uniq()
    signup(ha, email)
    r = client.post("/api/login-check", headers=hb, json={"email": email, "ip_address": "49.1.1.1", "fingerprint": "x"})
    assert r.status_code == 404
    r = client.post("/api/login-check", headers=ha, json={"email": email, "ip_address": "49.1.1.1", "fingerprint": "x"})
    assert r.status_code == 200


def test_outcome_on_other_companys_event_is_rejected():
    a, ha = make_tenant("OA"); b, hb = make_tenant("OB")
    ev = signup(ha, uniq()).json()["event_id"]
    r = client.post("/api/outcomes", headers=hb, json={"event_id": ev, "label": "fraud"})
    assert r.status_code == 404
    assert client.post("/api/outcomes", headers=ha, json={"event_id": ev, "label": "fraud"}).status_code == 200


def test_velocity_counters_do_not_cross_companies():
    a, ha = make_tenant("VA"); b, hb = make_tenant("VB")
    fp = uuid.uuid4().hex
    for _ in range(6):
        signup(ha, uniq(), fp=fp, ip="54.1.2.3")
    first_b = signup(hb, uniq(), fp=fp, ip="54.1.2.3").json()
    assert not any("reused" in r or "burst" in r for r in first_b["reasons"]), first_b["reasons"]


def test_orm_session_scoping_and_cross_tenant_write_refused():
    a, _ = make_tenant("SA"); b, _ = make_tenant("SB")
    sa, sb = tenant_session(a), tenant_session(b)
    sa.add(models.Account(email="only-a@x.com")); sa.commit()
    assert sb.query(models.Account).filter(models.Account.email == "only-a@x.com").count() == 0
    assert sa.query(models.Account).filter(models.Account.email == "only-a@x.com").count() == 1
    with pytest.raises(PermissionError):
        sb.add(models.Account(email="evil@x.com", tenant_id=a)); sb.flush()
    sb.rollback()
    # bulk delete from B cannot touch A
    from sqlalchemy import delete
    sb.execute(delete(models.Account)); sb.commit()
    assert sa.query(models.Account).filter(models.Account.email == "only-a@x.com").count() == 1
    sa.close(); sb.close()


def test_session_without_tenant_refused_in_production():
    from app.database import SessionLocal
    s = SessionLocal()
    with pytest.raises(RuntimeError):
        s.query(models.Account).count()
    s.close()


# ---------------------------------------------------------------- shadow mode and report
def test_shadow_mode_never_blocks_but_records_would_have():
    _, h = make_tenant("Shadow", shadow=True)
    fp, last = uuid.uuid4().hex, None
    for _ in range(6):
        last = signup(h, f"bot{random.randint(10**6,10**7)}@mailinator.com", fp=fp, ip="54.9.9.9").json()
    assert last["decision"] == "allow" and last["shadow"] is True and last["would_have"] == "block"


def test_enforce_mode_blocks():
    _, h = make_tenant("Enforce", shadow=False)
    fp, last = uuid.uuid4().hex, None
    for _ in range(6):
        last = signup(h, f"bot{random.randint(10**6,10**7)}@mailinator.com", fp=fp, ip="54.8.8.8").json()
    assert last["decision"] == "block" and last["shadow"] is False


def test_outcome_report_numbers():
    tid, h = make_tenant("Report", shadow=True)
    assert client.get("/api/outcomes/report", headers=h).json()["precision"] is None   # nothing labeled: no fake numbers
    fp = uuid.uuid4().hex
    bots = [signup(h, f"bot{random.randint(10**6,10**7)}@mailinator.com", fp=fp, ip="54.7.7.7").json() for _ in range(6)]
    good = [signup(h, uniq()).json() for _ in range(3)]
    for b in bots[-2:]:
        client.post("/api/outcomes", headers=h, json={"event_id": b["event_id"], "label": "fraud"})
    for g in good[:2]:
        client.post("/api/outcomes", headers=h, json={"event_id": g["event_id"], "label": "legit"})
    r = client.get("/api/outcomes/report", headers=h).json()
    assert r["labeled"] == 4 and r["labeled_fraud"] == 2 and r["fraud_caught"] == 2
    assert r["recall"] == 1.0 and r["precision"] == 1.0 and r["false_positive_rate"] == 0.0


# ---------------------------------------------------------------- deletion and retention
def test_delete_subject_only_in_own_company_and_audited():
    a, ha = make_tenant("DA"); b, hb = make_tenant("DB")
    email = uniq()
    ea = signup(ha, email).json()["event_id"]; signup(hb, email)
    client.post("/api/outcomes", headers=ha, json={"event_id": ea, "label": "legit"})
    r = client.delete("/api/subject", params={"email": email}, headers=ha)
    assert r.status_code == 200 and r.json()["deleted"]["accounts"] == 1
    sa, sb = tenant_session(a), tenant_session(b)
    assert sa.query(models.SignupEvent).count() == 0 and sa.query(Outcome).count() == 0
    assert sb.query(models.SignupEvent).count() == 1 and sb.query(models.Account).count() == 1   # B untouched
    sa.close(); sb.close()
    log = client.get("/api/admin/audit", headers={"X-Admin-Token": ADMIN, "X-Tenant-Id": a}).json()
    assert any(x["action"] == "subject.delete" for x in log)
    assert email not in str(log)                          # no raw email in the audit log


def test_retention_purges_old_events_only():
    from datetime import datetime, timedelta
    a, ha = make_tenant("RetA")
    signup(ha, uniq()); signup(ha, uniq())
    s = tenant_session(a)
    ev = s.query(models.SignupEvent).first(); ev.created_at = datetime.utcnow() - timedelta(days=200); s.commit()
    t = admin_session().get(Tenant, a)
    counts = retention.purge_expired(s, t)
    assert counts["signup_events"] == 1 and s.query(models.SignupEvent).count() == 1
    s.close()


# ---------------------------------------------------------------- guards
def test_rate_limit_and_body_size(monkeypatch):
    _, h = make_tenant("Limits")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    codes = [signup(h, uniq()).status_code for _ in range(6)]
    assert 429 in codes
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "1000")
    _, h2 = make_tenant("Big")
    r = client.post("/api/signup-check", headers=h2, content=b"x" * 70000)
    assert r.status_code == 413


def test_startup_refuses_unsafe_production(monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", "short")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///x.db")
    with pytest.raises(RuntimeError) as e:
        startup_checks()
    assert "ADMIN_TOKEN" in str(e.value) and "CORS_ORIGINS" in str(e.value) and "Postgres" in str(e.value)


def test_api_keys_stored_hashed_only():
    _, h = make_tenant("Hash")
    db = admin_session()
    stored = [k.key_hash for k in db.query(ApiKey).all()]
    assert h["X-API-Key"] not in stored and hash_key(h["X-API-Key"]) in stored
    db.close()


def test_migration_runs_on_clean_database(tmp_path, monkeypatch):
    import subprocess, sys
    url = f"sqlite:///{tmp_path}/m.db"
    code = "from alembic import command; from app.db_init import alembic_config; command.upgrade(alembic_config(),'head'); command.downgrade(alembic_config(),'base'); command.upgrade(alembic_config(),'head')"
    r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "DATABASE_URL": url}, capture_output=True, text=True, cwd=os.path.dirname(os.path.dirname(__file__)))
    assert r.returncode == 0, r.stderr


# ---------------------------------------------------------------- Postgres row-level security (skipped on SQLite)
@pytest.mark.skipif(not os.getenv("DATABASE_URL", "").startswith("postgresql"), reason="needs Postgres")
def test_database_itself_refuses_cross_tenant_even_with_raw_sql():
    from sqlalchemy import text
    from app.database import engine
    with engine.connect() as c0:
        if c0.execute(text("select rolsuper or rolbypassrls from pg_roles where rolname = current_user")).scalar():
            pytest.skip("connected as a superuser/BYPASSRLS role (docker-compose default): RLS does not apply. See scripts/create_app_role.sql")
    a, _ = make_tenant("RA"); b, _ = make_tenant("RB")
    for tid, mail in ((a, "ra@x.com"), (b, "rb@x.com")):
        s = tenant_session(tid); s.add(models.Account(email=mail)); s.commit(); s.close()
    with engine.begin() as c:
        c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": a})
        rows = c.execute(text("SELECT email FROM accounts")).scalars().all()      # no WHERE clause at all
        assert "ra@x.com" in rows and "rb@x.com" not in rows
        assert c.execute(text("DELETE FROM accounts")).rowcount >= 1               # can only delete A's rows
    with engine.begin() as c:
        c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": b})
        assert "rb@x.com" in c.execute(text("SELECT email FROM accounts")).scalars().all()
    with engine.begin() as c:                                                        # no tenant set -> sees nothing
        assert c.execute(text("SELECT count(*) FROM accounts")).scalar() == 0
    from sqlalchemy.exc import DBAPIError
    with pytest.raises(DBAPIError):                                                  # cannot insert into another tenant
        with engine.begin() as c:
            c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": a})
            c.execute(text("INSERT INTO accounts (id, email, tenant_id) VALUES ('z1','evil@x.com',:o)"), {"o": b})


# ---------------------------------------------------------------- weekly report
def test_weekly_report_counts_masks_and_isolates():
    from app import report
    a, ha = make_tenant("RepA", shadow=True); b, hb = make_tenant("RepB", shadow=True)
    for k in range(4):                                   # one inbox written 4 ways + shared device
        signup(ha, f"far.mer+t{k}@gmail.com", fp="devFARM", ip=f"54.1.1.{k}")
    signup(ha, uniq())
    signup(hb, uniq())
    s = tenant_session(a)
    r = report.build_weekly(s, 7)
    assert r["signups"] == 5 and r["extra_signups_same_inbox"] == 3          # B's signup is not counted
    assert r["repeat_inboxes"][0]["inbox"] == "f***@gmail.com" and r["repeat_inboxes"][0]["signups"] == 4
    html = report.render_html(r, "<b>Evil</b> Co", True)
    assert "far.mer" not in html and "&lt;b&gt;Evil" in html and "would have" in html      # masked + escaped
    assert client.get("/api/report/weekly", headers=ha).json()["signups"] == 5
    s.close()
