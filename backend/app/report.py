"""One-page weekly pilot report for a single company (tenant). Pure reading: changes nothing."""
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from html import escape

from sqlalchemy.orm import Session

from app import models
from app.sharing_models import SharingCase
from app.tenant_models import Outcome


def normalize_email(email: str) -> str:
    e = (email or "").strip().lower()
    if "@" not in e:
        return e
    local, domain = e.rsplit("@", 1)
    local = local.split("+", 1)[0]
    if domain in ("gmail.com", "googlemail.com"):
        local, domain = local.replace(".", ""), "gmail.com"
    return f"{local}@{domain}"


def mask(email: str) -> str:
    local, _, domain = (email or "").partition("@")
    return (local[:1] + "***@" + domain) if domain else "***"


def _reason_key(r: str) -> str:
    return re.sub(r"_\d+x", "", r)


def build_weekly(db: Session, days: int = 7, now: datetime | None = None) -> dict:
    now = now or datetime.utcnow()
    start = now - timedelta(days=max(1, min(days, 90)))
    ev = db.query(models.SignupEvent).filter(models.SignupEvent.created_at >= start).all()
    decisions = Counter(e.decision for e in ev)

    people = defaultdict(list)
    by_fp = defaultdict(set)
    reasons = Counter()
    for e in ev:
        n = normalize_email(e.email)
        people[n].append(e.email)
        if e.fingerprint:
            by_fp[e.fingerprint].add(n)
        for r in (e.reasons or []):
            if r != "no_risk_signals_detected":
                reasons[_reason_key(r)] += 1
    repeat_inboxes = {n: v for n, v in people.items() if len({x.lower() for x in v}) > 1}
    shared_devices = {f: s for f, s in by_fp.items() if len(s) >= 3}

    cases = db.query(SharingCase).filter(SharingCase.created_at >= start).all()
    labeled = (db.query(models.SignupEvent.decision, Outcome.label)
                 .join(Outcome, Outcome.signup_event_id == models.SignupEvent.id)
                 .filter(models.SignupEvent.created_at >= start).all())
    fraud = [d for d, l in labeled if l == "fraud"]
    legit = [d for d, l in labeled if l == "legit"]
    return {
        "from": start.date().isoformat(), "to": now.date().isoformat(), "days": days,
        "signups": len(ev), "would_allow": decisions.get("allow", 0), "would_flag": decisions.get("flag", 0),
        "would_block": decisions.get("block", 0),
        "extra_signups_same_inbox": sum(len(v) - 1 for v in people.values()),
        "repeat_inboxes": [{"inbox": mask(n), "signups": len(v)} for n, v in sorted(repeat_inboxes.items(), key=lambda kv: -len(kv[1]))[:5]],
        "shared_devices": [{"device_ending": str(f)[-4:], "people": len(s)} for f, s in sorted(shared_devices.items(), key=lambda kv: -len(kv[1]))[:5]],
        "top_reasons": reasons.most_common(6),
        "sharing_cases": {"opened": len(cases), "restricted_or_proposed": sum(1 for c in cases if c.status in ("proposed", "awaiting_owner")),
                          "resolved": sum(1 for c in cases if c.status == "resolved")},
        "labeled": {"fraud": len(fraud), "legit": len(legit),
                    "fraud_caught": sum(1 for d in fraud if d in ("flag", "block")),
                    "legit_wrongly_flagged": sum(1 for d in legit if d in ("flag", "block"))},
    }


def render_html(r: dict, company: str, shadow: bool = True) -> str:
    n = r["signups"]
    pct = lambda a: f"{100 * a / n:.1f}%" if n else "n/a"
    li = lambda items: "".join(f"<li>{escape(x)}</li>" for x in items) or "<li>none this period</li>"
    lab = r["labeled"]
    labeled_line = (f"{lab['fraud']} labelled fraud (we flagged {lab['fraud_caught']}), {lab['legit']} labelled legitimate "
                    f"(we wrongly flagged {lab['legit_wrongly_flagged']})") if (lab["fraud"] + lab["legit"]) else \
                   "No signups labelled yet. Send us what turned out to be fraud or legitimate and this line fills in."
    mode = ("Watch-only mode: nobody was blocked or changed. The numbers below are what we <b>would have</b> done."
            if shadow else "Enforcing mode.")
    return f"""<!doctype html><meta charset=utf-8><title>TrustGate weekly report</title>
<style>body{{font:15px/1.5 system-ui,Arial;max-width:760px;margin:28px auto;padding:0 16px;color:#1a1a1a}}
h1{{font-size:22px;margin-bottom:0}}.big{{font-size:28px;font-weight:700}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left}}.note{{background:#f5f5f0;padding:10px;border-radius:6px}}
@media print{{body{{margin:0}}}}</style>
<h1>TrustGate weekly report: {escape(company)}</h1>
<p>{r['from']} to {r['to']} ({r['days']} days). {mode}</p>
<p class=big>{r['extra_signups_same_inbox']} of {n} signups look like the same inbox again ({pct(r['extra_signups_same_inbox'])}).</p>
<table><tr><th>What we saw</th><th>Count</th></tr>
<tr><td>Signups checked</td><td>{n}</td></tr>
<tr><td>Would allow</td><td>{r['would_allow']} ({pct(r['would_allow'])})</td></tr>
<tr><td>Would flag for review</td><td>{r['would_flag']} ({pct(r['would_flag'])})</td></tr>
<tr><td>Would block</td><td>{r['would_block']} ({pct(r['would_block'])})</td></tr>
<tr><td>Account-sharing cases opened</td><td>{r['sharing_cases']['opened']}</td></tr></table>
<h3>Largest repeat inboxes (masked)</h3><ul>{li(f"{x['inbox']}: {x['signups']} signups" for x in r['repeat_inboxes'])}</ul>
<h3>Devices behind 3 or more different people</h3><ul>{li(f"device ending {x['device_ending']}: {x['people']} people" for x in r['shared_devices'])}</ul>
<h3>Most common signals</h3><ul>{li(f"{k.replace('_', ' ')}: {v}" for k, v in r['top_reasons'])}</ul>
<h3>Against what you told us</h3><p>{escape(labeled_line)}</p>
<p class=note><b>Read this carefully.</b> These are signals, not proof. Families, offices and colleges share devices and networks honestly.
TrustGate is early: its model has so far been tested on synthetic data, and this pilot is how we measure it on real signups.
Your data stays separate from every other company's, is kept for the agreed period, and is deleted on request.</p>"""
