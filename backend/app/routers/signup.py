from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.tenancy import get_db, get_auth, require_customer, Auth
from app import models, schemas, hybrid

router = APIRouter(prefix="/api", tags=["signup"])


def run_signup_check(db: Session, payload: schemas.SignupCheckRequest, tenant_id: str, shadow: bool) -> schemas.SignupCheckResponse:
    result = hybrid.score_signup_hybrid(payload.email, payload.ip_address, payload.fingerprint, payload.user_agent, tenant_id)
    real = result["decision"]

    account = db.query(models.Account).filter(models.Account.email == payload.email).first()
    # shadow mode never creates accounts on our side as a side effect of "blocking"; real mode keeps the old rule
    if account is None and real != "block":
        account = models.Account(email=payload.email)
        db.add(account)
        db.flush()

    event = models.SignupEvent(
        account_id=account.id if account else None,
        email=payload.email,
        ip_address=payload.ip_address,
        ip_type=result["ip_type"],
        fingerprint=payload.fingerprint,
        risk_score=result["risk_score"],
        decision=real,                    # always the real call, so the pilot report can judge it
        reasons=result["reasons"],
        enforced=not shadow,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    return schemas.SignupCheckResponse(
        risk_score=result["risk_score"],
        decision="allow" if shadow else real,
        reasons=result["reasons"],
        event_id=event.id,
        rule_score=result["rule_score"],
        ml_score=result["ml_score"],
        ml_enabled=result["ml_enabled"],
        shadow=shadow,
        would_have=real if shadow else None,
    )


@router.post("/signup-check", response_model=schemas.SignupCheckResponse)
def signup_check(payload: schemas.SignupCheckRequest, db: Session = Depends(get_db), auth: Auth = Depends(require_customer)):
    return run_signup_check(db, payload, auth.tenant_id, auth.shadow)
