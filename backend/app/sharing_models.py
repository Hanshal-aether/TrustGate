from datetime import datetime

from sqlalchemy import Column, String, DateTime, JSON, ForeignKey, Float

from app.database import Base
from app.models import uuid7_str, TenantOwned


class SharingCase(TenantOwned, Base):
    """One suspected account-sharing case. The agent only PROPOSES; a human approves."""
    __tablename__ = "sharing_cases"
    id = Column(String, primary_key=True, default=uuid7_str)
    account_id = Column(String, ForeignKey("accounts.id"), index=True)
    status = Column(String, default="open")  # open | proposed | awaiting_owner | resolved | dismissed
    severity = Column(String, default="medium")  # low | medium | high
    evidence = Column(JSON)
    proposal = Column(JSON, nullable=True)   # {action, subject, body, reasoning, confidence}
    agent_name = Column(String, nullable=True)  # first name the AI signs with
    agent_mode = Column(String, nullable=True)  # llm | fallback
    agent_note = Column(String, nullable=True)
    approved_action = Column(String, nullable=True)
    sent_message = Column(JSON, nullable=True)  # simulated outbox
    resolution = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow)
