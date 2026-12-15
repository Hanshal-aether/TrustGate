# TrustGate integration guide (for the company's developer)

About half a day of work. In the pilot TrustGate only WATCHES: your users are never blocked or changed.

## 1. What you need from us
- An API key (looks like `tg_live_...`). It is shown once. Keep it on your server, never in a web page or mobile app.
- The API address, e.g. `https://api.yourtrustgate.example` (we send it with the key).

## 2. Call us when someone signs up (from your SERVER)
```
POST /api/signup-check
X-API-Key: tg_live_...
Content-Type: application/json

{"email": "a@b.com", "ip_address": "49.1.2.3", "fingerprint": "device-id-123", "user_agent": "Mozilla/5.0 ..."}
```
- `email`: the address they signed up with.
- `ip_address`: the real client IP (behind a proxy, use the forwarded address, not your own server's).
- `fingerprint`: any stable ID for the browser or device. Use your own device cookie, or an open-source library such as FingerprintJS. If you have none yet, send a long-lived random cookie value. This is the most useful input after the email.
- `user_agent`: optional.

Reply (watch-only):
```
{"decision": "allow", "shadow": true, "would_have": "block", "risk_score": 85, "reasons": ["datacenter_or_vpn_ip", "..."], "event_id": "..."}
```
`decision` is always `allow` in the pilot. `would_have` is what we would have done (`allow`, `flag` or `block`). Store `event_id` next to your user record: you need it in step 4.

Python:
```python
import requests
def check_signup(email, ip, device_id, ua):
    try:
        r = requests.post(f"{API}/api/signup-check", timeout=2,
                          headers={"X-API-Key": KEY},
                          json={"email": email, "ip_address": ip, "fingerprint": device_id, "user_agent": ua})
        return r.json() if r.ok else None
    except requests.RequestException:
        return None          # NEVER block signups because we are slow or down
```
Node: same body with `fetch(url, {method:"POST", headers:{"X-API-Key":KEY,"Content-Type":"application/json"}, body: JSON.stringify(...), signal: AbortSignal.timeout(2000)})`.

## 3. Rules to keep your product safe
- Use a short timeout (2 seconds) and ignore errors. If TrustGate is down, signups continue as normal.
- Call it after you create the account, or in a background job. It must never slow your signup page.
- Send only the four fields above. We do not need names, phone numbers, passwords or payment data.

## 4. Tell us what turned out true (this is how we measure accuracy)
When you later find a signup was fraud (trial abuse, chargeback, fake) or was a normal customer:
```
POST /api/outcomes   {"event_id": "...", "label": "fraud"}     # or "legit"
```
Even 20 labels help. Without them we can only describe patterns, not measure accuracy.

## 5. What you get back
- Every week: a one-page report (repeat signups, shared devices, what we would have blocked, accuracy against your labels).
- `GET /api/outcomes/report` any time: caught, missed, wrongly flagged, precision, recall (empty until you send labels).
- `GET /api/report/weekly?days=7`: the same numbers as JSON.

## 6. Data
- One company's data is never visible to another's.
- Kept 90 days by default, then deleted. Delete one person any time: `DELETE /api/subject?email=person@x.com`.
- Not yet certified or independently audited. Tell us your security questions and we will answer them in writing.

## 7. If you have no developer time
Export past signups to a CSV (email, ip, device) and run our free check script on your own machine. No integration needed.
