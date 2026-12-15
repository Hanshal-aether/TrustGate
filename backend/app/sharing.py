"""
Account-sharing detection and case handling.

Rule: when one account is used from many networks by several devices that never proved
ownership, open a case and RESTRICT the account (access only, never payment).
An agent drafts what to do; a human approves; only then does anything happen.
"""
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app import models, names
from app.models import uuid7_str
from app.household import _ip_prefix
from app.sharing_models import SharingCase

WINDOW_DAYS = 7
MIN_NETWORKS = 3
MIN_UNTRUSTED = 2

ACTIONS = ("send_verification", "offer_extra_member", "keep_restricted", "clear_restriction", "escalate_human")


def mask_email(email: str) -> str:
    name, _, domain = (email or "").partition("@")
    return f"{name[:1]}***@{domain}" if domain else "***"


def mask_net(prefix: str) -> str:
    return f"{prefix}.x"


def build_evidence(db: Session, account: models.Account) -> dict:
    cutoff = datetime.utcnow() - timedelta(days=WINDOW_DAYS)
    logins = (
        db.query(models.LoginEvent)
        .filter(models.LoginEvent.account_id == account.id, models.LoginEvent.created_at >= cutoff)
        .all()
    )
    nets = sorted({_ip_prefix(e.ip_address) for e in logins if e.ip_address})
    devices = list(account.devices)
    trusted = [d for d in devices if d.is_trusted]
    return {
        "account": mask_email(account.email),
        "window_days": WINDOW_DAYS,
        "logins": len(logins),
        "networks": [mask_net(n) for n in nets],
        "network_count": len(nets),
        "devices": len(devices),
        "trusted_devices": len(trusted),
        "untrusted_devices": len(devices) - len(trusted),
        "otp_pending_logins": sum(1 for e in logins if e.status == "otp_pending"),
        "otp_verified_logins": sum(1 for e in logins if e.status == "otp_verified"),
    }


def severity_of(ev: dict) -> str:
    if ev["network_count"] >= 5 and ev["untrusted_devices"] >= 3:
        return "high"
    if ev["network_count"] >= 4:
        return "medium"
    return "low"


def assess(db: Session, account: models.Account):
    """Open a case (and restrict the account) when the sharing pattern shows. Idempotent."""
    existing = (
        db.query(SharingCase)
        .filter(SharingCase.account_id == account.id, SharingCase.status.in_(["open", "proposed", "awaiting_owner"]))
        .first()
    )
    if existing:
        return existing
    ev = build_evidence(db, account)
    if ev["network_count"] < MIN_NETWORKS or ev["untrusted_devices"] < MIN_UNTRUSTED:
        return None
    case = SharingCase(account_id=account.id, evidence=ev, severity=severity_of(ev), status="open")
    case.id = case.id or uuid7_str()
    case.agent_name = names.pick_agent_name(account.country, account.lang, seed=case.id)
    db.add(case)
    account.access_state = "restricted"
    db.flush()
    return case


def apply_approval(db: Session, case: SharingCase, action: str, subject: str, body: str):
    """Runs ONLY after a human approves. Nothing here touches payments or subscriptions."""
    if action not in ACTIONS:
        raise ValueError("unknown action")
    account = db.query(models.Account).filter(models.Account.id == case.account_id).first()
    case.approved_action = action
    case.updated_at = datetime.utcnow()
    if action == "clear_restriction":
        account.access_state = "normal"
        case.status, case.resolution = "resolved", "Restriction cleared by a human."
    elif action == "keep_restricted":
        case.status, case.resolution = "resolved", "Kept restricted by a human. No message sent."
    elif action == "escalate_human":
        case.status, case.resolution = "resolved", "Escalated to the support team."
    else:  # send_verification | offer_extra_member
        from app.tenant_models import Tenant, DEMO_TENANT_ID
        t = db.get(Tenant, account.tenant_id) if account.tenant_id != DEMO_TENANT_ID else None
        name = case.agent_name or names.pick_agent_name(account.country, account.lang, seed=case.id)
        case.agent_name = name
        body = f"{body.rstrip()}\n\n{names.signature(name, t.name if t else None)}"
        case.sent_message = {"to": account.email, "subject": subject, "body": body, "simulated": True,
                             "sent_at": datetime.utcnow().isoformat()}
        case.status = "awaiting_owner"


def owner_reply(db: Session, case: SharingCase, verified: bool):
    account = db.query(models.Account).filter(models.Account.id == case.account_id).first()
    if case.status != "awaiting_owner":
        raise ValueError("case is not waiting for the owner")
    case.updated_at = datetime.utcnow()
    if verified:
        account.access_state = "normal"
        case.status, case.resolution = "resolved", "Owner verified. Restriction cleared."
    else:
        case.status, case.resolution = "resolved", "Owner did not verify. Account stays restricted."


def case_tools(db: Session, case: SharingCase) -> dict:
    """Read-only tools the agent may call for ONE case. All data is masked. There are no write tools."""
    import hashlib

    def tag(x: str) -> str:
        return hashlib.sha256((x or "").encode()).hexdigest()[:6]

    def get_evidence() -> dict:
        return case.evidence

    def get_login_timeline() -> list:
        rows = (db.query(models.LoginEvent).filter(models.LoginEvent.account_id == case.account_id)
                .order_by(models.LoginEvent.created_at.desc()).limit(30).all())
        return [{"at": r.created_at.isoformat() if r.created_at else None, "network": mask_net(_ip_prefix(r.ip_address or "")),
                 "device": tag(r.fingerprint), "known_device": bool(r.is_known_device), "status": r.status} for r in rows]

    def get_device_summary() -> list:
        acct = db.query(models.Account).filter(models.Account.id == case.account_id).first()
        now = datetime.utcnow()
        return [{"device": tag(d.fingerprint), "trust_score": d.trust_score, "trusted": bool(d.is_trusted),
                 "first_seen_days_ago": (now - d.created_at).days if d.created_at else None,
                 "last_network": mask_net(_ip_prefix(d.last_seen_ip or ""))} for d in acct.devices]

    return {"get_evidence": get_evidence, "get_login_timeline": get_login_timeline, "get_device_summary": get_device_summary}
