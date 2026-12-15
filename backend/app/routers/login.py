from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.tenancy import get_db, require_customer
from app import models, schemas, household, sharing

router = APIRouter(prefix="/api", tags=["login"], dependencies=[Depends(require_customer)])


@router.post("/login-check", response_model=schemas.LoginCheckResponse)
def login_check(payload: schemas.LoginCheckRequest, db: Session = Depends(get_db)):
    account = db.query(models.Account).filter(models.Account.email == payload.email).first()
    if not account:
        raise HTTPException(status_code=404, detail="No account with this email. Sign up first.")

    if payload.country and not account.country:
        account.country = payload.country.strip().upper()[:2]
    if payload.language and not account.lang:
        account.lang = payload.language.strip().lower()[:5]
    if not account.country:
        from app import names
        account.country = names.country_from_ip(payload.ip_address)

    device, is_known_device = household.evaluate_login(
        db, account, payload.ip_address, payload.fingerprint
    )

    login_event = models.LoginEvent(
        account_id=account.id,
        device_id=device.id,
        ip_address=payload.ip_address,
        fingerprint=payload.fingerprint,
        is_known_device=is_known_device,
        otp_required=not is_known_device,
        status="success" if is_known_device else "otp_pending",
    )
    db.add(login_event)
    db.flush()
    sharing.assess(db, account)

    if is_known_device:
        db.commit()
        return schemas.LoginCheckResponse(
            status="success",
            is_known_device=True,
            message="Recognized device and household IP. Logged in.",
            access_state=account.access_state or "normal",
        )

    challenge = household.generate_otp(db, login_event)
    login_event.otp_id = challenge.id
    db.commit()

    # Demo-only: real product emails/push-notifies the code to the owner's
    # trusted device instead of returning it in the API response.
    return schemas.LoginCheckResponse(
        status="otp_pending",
        is_known_device=False,
        otp_id=challenge.id,
        message=f"New device/location detected. OTP sent to trusted device. (DEMO CODE: {challenge.code})",
        access_state=account.access_state or "normal",
    )


@router.post("/otp/verify")
def otp_verify(payload: schemas.OTPVerifyRequest, db: Session = Depends(get_db)):
    ok = household.verify_otp(db, payload.otp_id, payload.code)
    db.commit()
    if not ok:
        raise HTTPException(status_code=400, detail="Invalid or expired code.")
    return {"status": "verified"}
