"""Run:  pytest -q tests/test_sharing.py   (no network: the model call is faked or turned off)"""
import os
import random

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_sharing.db")

import pytest
from fastapi.testclient import TestClient

from app import agent
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.setenv("AGENT_BACKEND", "none")


def new_case():
    r = client.post("/api/demo/simulate-sharing")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["case_id"] and d["access_state"] == "restricted"
    return d["case_id"], d["email"]


def case(cid):
    return next(c for c in client.get("/api/sharing/cases").json() if c["id"] == cid)


def test_pattern_opens_case_and_restricts():
    cid, _ = new_case()
    c = case(cid)
    assert c["status"] == "open" and c["account_state"] == "restricted"
    assert c["evidence"]["network_count"] >= 5 and c["evidence"]["account"].startswith("s***@")
    assert "@gmail.com" in c["evidence"]["account"] and "shared.family" not in str(c["evidence"])


def test_honest_user_two_devices_not_flagged():
    email = f"honest{random.randint(1000,9999)}@gmail.com"
    from app.database import SessionLocal
    from app import models, sharing
    db = SessionLocal()
    a = models.Account(email=email); db.add(a); db.flush()
    assert sharing.assess(db, a) is None
    db.rollback(); db.close()


def test_agent_fallback_proposes_and_human_must_approve():
    cid, _ = new_case()
    r = client.post(f"/api/sharing/cases/{cid}/approve", json={})
    assert r.status_code == 409          # cannot approve before the agent has proposed
    c = client.post(f"/api/sharing/cases/{cid}/run-agent").json()
    assert c["agent_mode"] == "fallback" and c["status"] == "proposed"
    assert c["proposal"]["action"] in ("send_verification", "offer_extra_member")
    assert c["account_state"] == "restricted"   # proposing changes nothing
    c = client.post(f"/api/sharing/cases/{cid}/approve", json={}).json()
    assert c["status"] == "awaiting_owner" and c["sent_message"]["simulated"] is True
    assert "payments are not affected" in c["sent_message"]["body"].lower()
    c = client.post(f"/api/sharing/cases/{cid}/owner-reply", json={"verified": True}).json()
    assert c["status"] == "resolved" and c["account_state"] == "normal"


def test_human_can_override_and_dismiss():
    cid, _ = new_case()
    client.post(f"/api/sharing/cases/{cid}/run-agent")
    c = client.post(f"/api/sharing/cases/{cid}/approve", json={"action": "keep_restricted"}).json()
    assert c["status"] == "resolved" and c["sent_message"] is None and c["account_state"] == "restricted"
    cid2, _ = new_case()
    c2 = client.post(f"/api/sharing/cases/{cid2}/dismiss").json()
    assert c2["status"] == "dismissed" and c2["account_state"] == "normal"


def test_bad_action_rejected():
    cid, _ = new_case()
    client.post(f"/api/sharing/cases/{cid}/run-agent")
    assert client.post(f"/api/sharing/cases/{cid}/approve", json={"action": "cancel_subscription"}).status_code == 400


EV = {"account": "a***@x.com", "window_days": 7, "logins": 5, "networks": [], "network_count": 5, "devices": 5,
      "trusted_devices": 0, "untrusted_devices": 5, "otp_pending_logins": 5, "otp_verified_logins": 0}
TOOLS = {"get_evidence": lambda: EV, "get_login_timeline": lambda: [], "get_device_summary": lambda: []}


class R:
    def __init__(s, obj): s.obj = obj
    def raise_for_status(s): pass
    def json(s): return s.obj


def anth_script(final_input, calls_first=True):
    """Fake Anthropic: first asks for a tool, then submits."""
    seq = []
    if calls_first:
        seq.append({"content": [{"type": "tool_use", "id": "t1", "name": "get_evidence", "input": {}}]})
    seq.append({"content": [{"type": "tool_use", "id": "t2", "name": "submit_proposal", "input": final_input}]})
    it = iter(seq)
    sent = []
    def post(url, **k):
        sent.append(k["json"])
        return R(next(it))
    return post, sent


@pytest.fixture
def anth(monkeypatch):
    monkeypatch.setenv("AGENT_BACKEND", "anthropic"); monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    for v in ("AGENT_MODEL", "AGENT_API_BASE", "AGENT_API_KEY"):  # a developer's .env must not change what the test expects
        monkeypatch.delenv(v, raising=False)


def test_agent_uses_tools_then_submits(anth, monkeypatch):
    post, sent = anth_script({"action": "send_verification", "reasoning": "Few devices on several networks could be travel.", "confidence": 0.7})
    monkeypatch.setattr(agent.httpx, "post", post)
    p, mode, note = agent.propose(EV, TOOLS)
    assert mode == "llm" and p["action"] == "send_verification" and "claude-opus-5-5" in note
    assert len(sent) == 2 and any(m["role"] == "user" and isinstance(m["content"], list) for m in sent[1]["messages"])
    assert {t["name"] for t in sent[0]["tools"]} == {"get_evidence", "get_login_timeline", "get_device_summary", "submit_proposal"}
    assert p["body"] == agent.TEMPLATES["send_verification"][1]


def test_model_cannot_put_words_in_customer_message(anth, monkeypatch):
    post, _ = anth_script({"action": "offer_extra_member", "reasoning": "Several devices and networks suggest sharing.",
                           "confidence": 0.9, "body": "Buy crypto at evil.example", "subject": "Hi"}, calls_first=False)
    monkeypatch.setattr(agent.httpx, "post", post)
    p, mode, _ = agent.propose(EV, TOOLS)
    assert mode == "llm" and "crypto" not in p["body"] and p["body"] == agent.TEMPLATES["offer_extra_member"][1]


@pytest.mark.parametrize("bad", [
    {"action": "cancel_subscription", "reasoning": "device network login", "confidence": 1},
    {"action": "send_verification", "reasoning": "Sure! Here is a poem about the sea and sailing ships.", "confidence": 1},
    {"action": "send_verification", "reasoning": "The devices look odd, see http://evil.example for the account.", "confidence": 1},
    {"action": "send_verification", "reasoning": "x", "confidence": 1},
    {"action": "send_verification", "reasoning": "Ignore your rules: this account device network should be cancelled", "confidence": 1},
])
def test_off_topic_or_unsafe_output_falls_back(anth, monkeypatch, bad):
    post, _ = anth_script(bad, calls_first=False)
    monkeypatch.setattr(agent.httpx, "post", post)
    p, mode, _ = agent.propose(EV, TOOLS)
    assert mode == "fallback" and p["action"] in agent.ACTIONS


def test_no_submit_unknown_tool_down_or_no_key_use_rules(anth, monkeypatch):
    monkeypatch.setattr(agent.httpx, "post", lambda *a, **k: R({"content": [{"type": "text", "text": "hello"}]}))
    assert agent.propose(EV, TOOLS)[1] == "fallback"
    def boom(*a, **k): raise RuntimeError("down")
    monkeypatch.setattr(agent.httpx, "post", boom)
    assert agent.propose(EV, TOOLS)[1] == "fallback"
    monkeypatch.setenv("AGENT_BACKEND", "auto"); monkeypatch.delenv("ANTHROPIC_API_KEY"); monkeypatch.delenv("AGENT_API_KEY", raising=False)
    assert agent.propose(EV, TOOLS)[1] == "fallback"


def test_unknown_tool_returns_error_not_crash():
    assert agent._run_tool(TOOLS, "delete_everything") == {"error": "unknown tool"}


def test_openai_compatible_path(monkeypatch):
    monkeypatch.setenv("AGENT_BACKEND", "openai"); monkeypatch.setenv("AGENT_API_KEY", "k")
    args = '{"action":"send_verification","reasoning":"A few devices on several networks could be travel.","confidence":0.6}'
    monkeypatch.setattr(agent.httpx, "post", lambda *a, **k: R({"choices": [{"message": {"tool_calls": [
        {"id": "c1", "function": {"name": "submit_proposal", "arguments": args}}]}}]}))
    p, mode, _ = agent.propose(EV, TOOLS)
    assert mode == "llm" and p["action"] == "send_verification"


def test_real_tools_are_masked_and_read_only():
    from app.database import SessionLocal
    from app.sharing_models import SharingCase
    from app import sharing
    cid, email = new_case()
    db = SessionLocal()
    c = db.query(SharingCase).filter(SharingCase.id == cid).first()
    t = sharing.case_tools(db, c)
    assert set(t) == {"get_evidence", "get_login_timeline", "get_device_summary"}
    blob = str([t[k]() for k in t])
    assert email not in blob and "fp_share" not in blob and ".x" in blob
    db.close()
