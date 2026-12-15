"""Pilot endpoints: tell us what really happened, read the report, erase a person's data."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app import models, retention, report as report_mod
from app.tenancy import get_db, get_auth, Auth
from app.tenant_models import Outcome, Tenant

router = APIRouter(prefix="/api", tags=["pilot"])


class OutcomeIn(BaseModel):
    event_id: str
    label: Literal["fraud", "legit"]
    note: Optional[str] = Field(default=None, max_length=300)


@router.post("/outcomes")
def add_outcome(payload: OutcomeIn, db: Session = Depends(get_db), auth: Auth = Depends(get_auth)):
    ev = db.get(models.SignupEvent, payload.event_id)
    if ev is None:
        raise HTTPException(404, "Unknown event_id")
    row = db.query(Outcome).filter(Outcome.signup_event_id == ev.id).first()
    if row:
        row.label, row.note = payload.label, payload.note
    else:
        db.add(Outcome(signup_event_id=ev.id, label=payload.label, note=payload.note))
    db.commit()
    return {"ok": True}


def _ratio(n: int, d: int):
    return round(n / d, 3) if d else None


@router.get("/outcomes/report")
def report(db: Session = Depends(get_db), auth: Auth = Depends(get_auth)):
    """Judges our calls against what the customer later told us. Ratios are null until there is something to divide by."""
    total = db.query(models.SignupEvent).count()
    rows = (db.query(models.SignupEvent.decision, Outcome.label)
              .join(Outcome, Outcome.signup_event_id == models.SignupEvent.id).all())
    fraud = sum(1 for _, l in rows if l == "fraud")
    legit = sum(1 for _, l in rows if l == "legit")
    caught = sum(1 for d, l in rows if l == "fraud" and d in ("flag", "block"))
    false_pos = sum(1 for d, l in rows if l == "legit" and d in ("flag", "block"))
    flagged_labeled = caught + false_pos
    return {
        "signups_seen": total,
        "labeled": len(rows),
        "labeled_fraud": fraud,
        "labeled_legit": legit,
        "fraud_caught": caught,
        "fraud_missed": fraud - caught,
        "legit_wrongly_flagged": false_pos,
        "precision": _ratio(caught, flagged_labeled),
        "recall": _ratio(caught, fraud),
        "false_positive_rate": _ratio(false_pos, legit),
        "note": "Only signups the customer labeled are counted. Small numbers mean wide uncertainty.",
    }


@router.get("/report/weekly")
def weekly_report(days: int = 7, db: Session = Depends(get_db), auth: Auth = Depends(get_auth)):
    return report_mod.build_weekly(db, days)


@router.delete("/subject")
def delete_subject(email: str, db: Session = Depends(get_db), auth: Auth = Depends(get_auth)):
    return {"deleted": retention.delete_subject(db, email, actor=auth.kind)}


# ---- operator-only
from app.tenancy import require_admin  # noqa: E402
from app.tenant_models import AuditLog  # noqa: E402

admin_router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@admin_router.get("/tenants")
def tenants(db: Session = Depends(get_db)):
    return [{"id": t.id, "name": t.name, "shadow_mode": t.shadow_mode, "retention_days": t.retention_days, "active": t.active}
            for t in db.query(Tenant).order_by(Tenant.created_at).all()]


@admin_router.get("/audit")
def audit_log(limit: int = 100, db: Session = Depends(get_db)):
    tid = db.info["tenant_id"]
    rows = (db.query(AuditLog).filter(AuditLog.tenant_id == tid)
              .order_by(AuditLog.created_at.desc()).limit(min(limit, 500)).all())
    return [{"at": r.created_at.isoformat(), "actor": r.actor, "action": r.action, "detail": r.detail} for r in rows]
