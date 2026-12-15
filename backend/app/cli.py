"""Operator commands. Run inside the backend container:
   python -m app.cli create-tenant "Acme Pvt Ltd"          -> prints tenant id (starts in SHADOW mode)
   python -m app.cli create-key TENANT_ID [label]           -> prints the API key ONCE
   python -m app.cli revoke-key KEY_PREFIX
   python -m app.cli set-mode TENANT_ID shadow|enforce
   python -m app.cli list-tenants
   python -m app.cli weekly-report TENANT_ID [days]         -> prints a one-page HTML report (save it as report.html)
   python -m app.cli retention                              -> purge old events for every tenant (run daily)
"""
import sys
from datetime import datetime

from app.audit import audit
from app.db_init import init_db
from app.retention import purge_expired
from app.tenancy import admin_session, hash_key, new_api_key, tenant_session
from app.tenant_models import ApiKey, Tenant


def main(argv):
    if len(argv) < 2:
        print(__doc__); return 1
    init_db()
    cmd, args = argv[1], argv[2:]
    db = admin_session()
    if cmd == "create-tenant":
        t = Tenant(name=args[0], shadow_mode=True)
        db.add(t); audit(db, "cli", "tenant.create", {"name": args[0]}, tenant_id=t.id); db.commit()
        print(f"tenant id: {t.id}  (shadow mode ON, retention {t.retention_days} days)")
    elif cmd == "create-key":
        if not db.get(Tenant, args[0]):
            print("unknown tenant"); return 1
        key = new_api_key()
        db.add(ApiKey(tenant_id=args[0], key_hash=hash_key(key), prefix=key[:12], label=" ".join(args[1:])))
        audit(db, "cli", "key.create", {"prefix": key[:12]}, tenant_id=args[0]); db.commit()
        print("API key (shown once, store it now):", key)
    elif cmd == "revoke-key":
        row = db.query(ApiKey).filter(ApiKey.prefix == args[0], ApiKey.revoked_at.is_(None)).first()
        if not row:
            print("no active key with that prefix"); return 1
        row.revoked_at = datetime.utcnow(); audit(db, "cli", "key.revoke", {"prefix": args[0]}, tenant_id=row.tenant_id); db.commit()
        print("revoked")
    elif cmd == "set-mode":
        t = db.get(Tenant, args[0]); t.shadow_mode = args[1] == "shadow"
        audit(db, "cli", "tenant.mode", {"mode": args[1]}, tenant_id=t.id); db.commit()
        print(f"{t.name}: {args[1]}")
    elif cmd == "list-tenants":
        for t in db.query(Tenant).order_by(Tenant.created_at):
            print(t.id, t.name, "shadow" if t.shadow_mode else "enforce", f"{t.retention_days}d", "active" if t.active else "OFF")
    elif cmd == "weekly-report":
        from app import report
        t = db.get(Tenant, args[0])
        if not t:
            print("unknown tenant"); return 1
        s = tenant_session(t.id)
        print(report.render_html(report.build_weekly(s, int(args[1]) if len(args) > 1 else 7), t.name, bool(t.shadow_mode)))
        s.close()
    elif cmd == "retention":
        for t in db.query(Tenant).all():
            s = tenant_session(t.id)
            print(t.name, purge_expired(s, t)); s.close()
    else:
        print(__doc__); return 1
    db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
