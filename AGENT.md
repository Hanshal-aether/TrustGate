# Account-sharing agent

Flow: login events -> `sharing.assess` opens a case and RESTRICTS access (never payment) when one account shows
>= 3 networks and >= 2 unverified devices in 7 days -> `POST /api/sharing/cases/{id}/run-agent` -> the agent PROPOSES
one action plus a draft message -> a human approves (`/approve`, can edit or change the action) -> only then does
anything happen -> owner confirms (`/owner-reply`) -> restriction cleared.

Agent: `backend/app/agent.py`. Plan: free Groq now (AGENT_API_KEY), paid Claude for paying clients (ANTHROPIC_API_KEY). If both are set, Claude wins. Set `ANTHROPIC_API_KEY` (default model `claude-opus-5-5`,
override with `AGENT_MODEL`), or `AGENT_API_KEY` + `AGENT_API_BASE` for any OpenAI-compatible API (Groq, OpenRouter...).
It investigates the case by calling read-only tools (`get_evidence`, `get_login_timeline`, `get_device_summary`), then calls
`submit_proposal`. With no key, or on any error, deterministic rules are used, so the demo always works.

Scope is enforced in code: tools are read-only, masked and limited to the one case; no write tool, no payment access;
the model never writes customer text (fixed templates only, human approves); its reasoning is for the reviewer only and
is rejected if long, has links or code, or is off topic.

Demo: Console -> Sharing -> Simulate sharing -> Ask the agent -> Approve.
Note: adds `accounts.access_state`. Existing databases need `docker compose down -v` (no migrations yet).
Tests: `pytest -q tests/test_sharing.py`.
