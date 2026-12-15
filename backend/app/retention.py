"""Data retention and deletion. Both are per tenant and both write to the audit log."""
from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import models
from app.audit import audit, short_hash
from app.paypal_models import TrialSubscription
from app.sharing_models import SharingCase
from app.tenant_models import Outcome, Tenant


def purge_expired(db: Session, tenant: Tenant) -> dict:
    """Delete event-level data older than the tenant's retention window. Accounts and devices stay."""
    cutoff = datetime.utcnow() - timedelta(days=tenant.retention_days or 90)
    old_signups = select(models.SignupEvent.id).where(models.SignupEvent.created_at < cutoff)
    old_logins = select(models.LoginEvent.id).where(models.LoginEvent.created_at < cutoff)
    counts = {}
    counts["outcomes"] = db.execute(delete(Outcome).where(Outcome.signup_event_id.in_(old_signups))).rowcount
    counts["otp_challenges"] = db.execute(delete(models.OTPChallenge).where(models.OTPChallenge.login_event_id.in_(old_logins))).rowcount
    counts["login_events"] = db.execute(delete(models.LoginEvent).where(models.LoginEvent.created_at < cutoff)).rowcount
    counts["signup_events"] = db.execute(delete(models.SignupEvent).where(models.SignupEvent.created_at < cutoff)).rowcount
    counts["trials"] = db.execute(delete(TrialSubscription).where(TrialSubscription.created_at < cutoff)).rowcount
    audit(db, "system", "retention.purge", {"cutoff": cutoff.isoformat(), **counts}, tenant_id=tenant.id)
    db.commit()
    return counts


def delete_subject(db: Session, email: str, actor: str) -> dict:
    """Erase everything we hold about one email inside the current tenant."""
    acct = db.query(models.Account).filter(models.Account.email == email).first()
    signup_ids = select(models.SignupEvent.id).where(models.SignupEvent.email == email)
    counts = {"outcomes": db.execute(delete(Outcome).where(Outcome.signup_event_id.in_(signup_ids))).rowcount}
    if acct:
        login_ids = select(models.LoginEvent.id).where(models.LoginEvent.account_id == acct.id)
        counts["otp_challenges"] = db.execute(delete(models.OTPChallenge).where(models.OTPChallenge.login_event_id.in_(login_ids))).rowcount
        counts["login_events"] = db.execute(delete(models.LoginEvent).where(models.LoginEvent.account_id == acct.id)).rowcount
        counts["sharing_cases"] = db.execute(delete(SharingCase).where(SharingCase.account_id == acct.id)).rowcount
        counts["devices"] = db.execute(delete(models.Device).where(models.Device.account_id == acct.id)).rowcount
    counts["signup_events"] = db.execute(delete(models.SignupEvent).where(models.SignupEvent.email == email)).rowcount
    counts["trials"] = db.execute(delete(TrialSubscription).where(TrialSubscription.email == email)).rowcount
    if acct:
        db.execute(delete(models.Account).where(models.Account.id == acct.id))
        counts["accounts"] = 1
    audit(db, actor, "subject.delete", {"email_ref": short_hash(email), **counts})
    db.commit()
    return counts
