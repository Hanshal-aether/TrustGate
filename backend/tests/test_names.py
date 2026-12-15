"""Run: pytest -q tests/test_names.py"""
import os
import re

os.environ.setdefault("DATABASE_URL", "sqlite:///./test_names.db")

import pytest
from fastapi.testclient import TestClient

from app import names
from app.main import app

client = TestClient(app)
POOLS = names._pools()


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.setenv("AGENT_BACKEND", "none")


def test_deterministic():
    assert names.pick_agent_name("IN", None, "case-1") == names.pick_agent_name("IN", None, "case-1")


def test_country_pool_used():
    for cc in ("US", "DE", "BR", "IN", "JP"):
        for i in range(30):
            assert names.pick_agent_name(cc, None, f"s{i}") in POOLS[cc]


def test_telugu_hint_uses_telugu_pool_only_for_india():
    assert names.pick_agent_name("IN", "te", "x") in POOLS["IN-te"]
    assert names.pick_agent_name("US", "te", "x") in POOLS["US"]


def test_unknown_or_missing_country_falls_back():
    for c in (None, "", "ZZ"):
        assert names.pick_agent_name(c, None, "x") in POOLS["INTL"]


def test_all_names_plain_latin_letters():
    pat = re.compile(r"^[A-Za-z][A-Za-z'\- ]{1,19}$")
    bad = [n for p in POOLS.values() for n in p if not pat.match(n)]
    assert not bad, bad[:5]


def test_names_vary_across_cases():
    assert len({names.pick_agent_name("IN", "te", f"c{i}") for i in range(60)}) > 10


def test_signature_always_says_ai():
    assert names.signature("Priya") == "Priya, AI assistant"
    assert names.signature("Priya", "CloudNotes") == "Priya, AI assistant at CloudNotes"


def test_geoip_off_by_default(monkeypatch):
    monkeypatch.delenv("GEOIP_DB_PATH", raising=False)
    assert names.country_from_ip("8.8.8.8") is None


def test_end_to_end_message_signed_once_as_ai():
    r = client.post("/api/demo/simulate-sharing").json()
    cid = r["case_id"]
    run = client.post(f"/api/sharing/cases/{cid}/run-agent")
    assert run.status_code == 200, run.text
    c = next(x for x in client.get("/api/sharing/cases").json() if x["id"] == cid)
    assert c["agent_name"] and c["agent_name"] in POOLS["INTL"]  # demo accounts have no country
    p = c["proposal"]
    ap = client.post(f"/api/sharing/cases/{cid}/approve",
                     json={"action": p["action"], "subject": p["subject"], "body": p["body"]})
    assert ap.status_code == 200, ap.text
    c = next(x for x in client.get("/api/sharing/cases").json() if x["id"] == cid)
    body = c["sent_message"]["body"] if c["sent_message"] else ""
    if body:
        assert body.count("AI assistant") == 1 and body.rstrip().endswith(f"{c['agent_name']}, AI assistant")
