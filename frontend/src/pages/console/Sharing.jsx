import { useState } from 'react'
import { api } from '../../api.js'
import { usePoll } from '../../lib/hooks.js'
import { timeAgo } from '../../lib/format.js'

const ACTION = {
  send_verification: 'Ask the owner to confirm',
  offer_extra_member: 'Offer an extra member',
  keep_restricted: 'Keep restricted',
  clear_restriction: 'Clear the restriction',
  escalate_human: 'Escalate to support',
}
const STATUS = {
  open: 'Needs the agent',
  proposed: 'Waiting for your approval',
  awaiting_owner: 'Waiting for the owner',
  resolved: 'Resolved',
  dismissed: 'Dismissed',
}

function Case({ c, reload }) {
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [action, setAction] = useState(null)
  const [body, setBody] = useState(null)
  const p = c.proposal
  const ev = c.evidence
  const run = async (fn) => {
    setBusy(true); setErr('')
    try { await fn(); setAction(null); setBody(null); await reload() } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }
  const chosen = action || p?.action
  return (
    <section className="panel">
      <div className="ph" style={{ marginBottom: 12 }}>
        <div>
          <h2 className="h-md">{ev.account} <span className={`pill ${c.severity === 'high' ? 'block' : c.severity === 'medium' ? 'flag' : 'allow'}`}><i />{c.severity} risk</span></h2>
          <p className="sub">{STATUS[c.status]} &middot; {timeAgo(c.created_at)} &middot; access is <b>{c.account_state}</b>, payment is never touched</p>
        </div>
      </div>
      <p>{ev.untrusted_devices} devices that never verified, {ev.network_count} networks, {ev.logins} logins in {ev.window_days} days.</p>

      {c.status === 'open' && (
        <button className="btn small" disabled={busy} onClick={() => run(() => api.runAgent(c.id))}>Ask the agent</button>
      )}

      {c.status === 'proposed' && p && (
        <div style={{ marginTop: 14 }}>
          <p className="sub">{c.agent_mode === 'llm' ? 'Model proposal' : 'Built-in rules (no API key)'} &middot; confidence {Math.round(p.confidence * 100)}%</p>
          <p><b>{ACTION[p.action]}.</b> {p.reasoning}</p>
          {(chosen === 'send_verification' || chosen === 'offer_extra_member') && (
            <>
              <input type="text" style={{ width: '100%', marginBottom: 8 }} defaultValue={p.subject} onChange={(e) => setBody((b) => ({ ...(b || { body: p.body }), subject: e.target.value }))} aria-label="Message subject" />
              <textarea rows={5} style={{ width: '100%', font: 'inherit' }} defaultValue={p.body} onChange={(e) => setBody((b) => ({ ...(b || { subject: p.subject }), body: e.target.value }))} aria-label="Message to the owner" />
            </>
          )}
          <div className="otp" style={{ marginTop: 10 }}>
            <select value={chosen} onChange={(e) => setAction(e.target.value)} aria-label="Action">
              {Object.entries(ACTION).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <button className="btn small" disabled={busy} onClick={() => run(() => api.approveCase(c.id, { action: chosen, ...(body || {}) }))}>Approve</button>
            <button className="btn small ghost" disabled={busy} onClick={() => run(() => api.dismissCase(c.id))}>Dismiss</button>
          </div>
        </div>
      )}

      {c.status === 'awaiting_owner' && (
        <div style={{ marginTop: 14 }}>
          <p className="sub">Message sent (simulated) to the owner</p>
          <p><b>{c.sent_message?.subject}</b><br />{c.sent_message?.body}</p>
          <div className="otp">
            <button className="btn small" disabled={busy} onClick={() => run(() => api.ownerReply(c.id, true))}>Owner confirmed</button>
            <button className="btn small ghost" disabled={busy} onClick={() => run(() => api.ownerReply(c.id, false))}>No reply</button>
          </div>
        </div>
      )}

      {(c.status === 'resolved' || c.status === 'dismissed') && <p className="sub">{c.resolution}</p>}
      {err && <p className="sub" role="alert">{err}</p>}
    </section>
  )
}

export default function Sharing() {
  const { data, error, refresh: reload } = usePoll(api.sharingCases, 4000)
  const [busy, setBusy] = useState(false)
  const rows = data || []
  async function simulate() {
    setBusy(true)
    try { await api.simulateSharing(); await reload?.() } finally { setBusy(false) }
  }
  return (
    <>
      <div className="ph">
        <div>
          <h1>Account sharing</h1>
          <p className="sub">When one account is used from many places, access is restricted, never payment. An agent proposes what to do and you approve it.</p>
        </div>
        <button className="btn small" disabled={busy} onClick={simulate}>Simulate sharing</button>
      </div>
      {error && error.status === 404 && <p className="empty">This screen needs the agent backend.</p>}
      {!error && rows.length === 0 && <p className="empty">No cases yet. Press Simulate sharing to create one.</p>}
      {rows.map((c) => <Case key={c.id} c={c} reload={async () => { await reload?.() }} />)}
    </>
  )
}
