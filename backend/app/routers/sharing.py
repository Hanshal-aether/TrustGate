from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app import agent, models, sharing
from app.tenancy import get_db, require_admin
from app.audit import audit
from app.sharing_models import SharingCase

router = APIRouter(prefix="/api/sharing", tags=["sharing"], dependencies=[Depends(require_admin)])


class ApproveBody(BaseModel):
    action: Optional[str] = None     # the human may change the agent's action
    subject: Optional[str] = None
    body: Optional[str] = None


class OwnerReply(BaseModel):
    verified: bool


def out(c: SharingCase, db: Session) -> dict:
    acct = db.query(models.Account).filter(models.Account.id == c.account_id).first()
    return {
        "id": c.id, "status": c.status, "severity": c.severity, "evidence": c.evidence,
        "proposal": c.proposal, "agent_name": c.agent_name, "agent_mode": c.agent_mode, "agent_note": c.agent_note,
        "approved_action": c.approved_action, "sent_message": c.sent_message, "resolution": c.resolution,
        "account_state": acct.access_state if acct else None,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def get_case(db: Session, case_id: str) -> SharingCase:
    c = db.query(SharingCase).filter(SharingCase.id == case_id).first()
    if not c:
        raise HTTPException(404, "No such case")
    return c


@router.get("/cases")
def list_cases(db: Session = Depends(get_db)):
    rows = db.query(SharingCase).order_by(SharingCase.created_at.desc()).limit(100).all()
    return [out(c, db) for c in rows]


@router.post("/cases/{case_id}/run-agent")
def run_agent(case_id: str, db: Session = Depends(get_db)):
    c = get_case(db, case_id)
    if c.status not in ("open", "proposed"):
        raise HTTPException(409, "This case is already being handled.")
    proposal, mode, note = agent.propose(c.evidence, sharing.case_tools(db, c))
    c.proposal, c.agent_mode, c.agent_note, c.status = proposal, mode, note, "proposed"
    c.updated_at = datetime.utcnow()
    db.commit()
    return out(c, db)


@router.post("/cases/{case_id}/approve")
def approve(case_id: str, payload: ApproveBody, db: Session = Depends(get_db)):
    c = get_case(db, case_id)
    if c.status != "proposed" or not c.proposal:
        raise HTTPException(409, "Run the agent first, then approve its proposal.")
    action = payload.action or c.proposal["action"]
    if action not in sharing.ACTIONS:
        raise HTTPException(400, "Unknown action.")
    subject = payload.subject if payload.subject is not None else c.proposal.get("subject", "")
    body = payload.body if payload.body is not None else c.proposal.get("body", "")
    sharing.apply_approval(db, c, action, subject, body)
    audit(db, "admin", "sharing.approve", {"case": c.id, "action": action, "edited": payload.body is not None or payload.subject is not None})
    db.commit()
    return out(c, db)


@router.post("/cases/{case_id}/dismiss")
def dismiss(case_id: str, db: Session = Depends(get_db)):
    c = get_case(db, case_id)
    if c.status in ("resolved", "dismissed"):
        raise HTTPException(409, "Already closed.")
    acct = db.query(models.Account).filter(models.Account.id == c.account_id).first()
    acct.access_state = "normal"
    c.status, c.resolution, c.updated_at = "dismissed", "Dismissed by a human. Restriction cleared.", datetime.utcnow()
    audit(db, "admin", "sharing.dismiss", {"case": c.id})
    db.commit()
    return out(c, db)


@router.post("/cases/{case_id}/owner-reply")
def owner_reply(case_id: str, payload: OwnerReply, db: Session = Depends(get_db)):
    c = get_case(db, case_id)
    try:
        sharing.owner_reply(db, c, payload.verified)
    except ValueError as e:
        raise HTTPException(409, str(e))
    db.commit()
    return out(c, db)
