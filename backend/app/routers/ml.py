from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app import ml_scoring
from app.tenancy import require_admin

router = APIRouter(prefix="/api/ml", tags=["ml"], dependencies=[Depends(require_admin)])


class MLScoreRequest(BaseModel):
    email: str
    fingerprint: str
    user_agent: Optional[str] = None


@router.get("/status")
def ml_status():
    return ml_scoring.status()


@router.post("/score")
def ml_score(payload: MLScoreRequest):
    """Dry run: scores an event WITHOUT recording it into the velocity counters."""
    result = ml_scoring.score_event(payload.email, payload.fingerprint, payload.user_agent, record=False)
    if result is None:
        return {"ml_enabled": False, "detail": "model files not found in backend/app/model/"}
    return {"ml_enabled": True, **result}
