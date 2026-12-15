// In dev, Vite proxies /api to http://localhost:8000 (see vite.config.js).
// In the Docker build there is no dev proxy, so VITE_API_BASE_URL points straight at the backend.
const BASE = import.meta.env.VITE_API_BASE_URL || '/api'

// Production console: the backend wants an admin token. We ask once per browser tab and keep it in sessionStorage.
const adminToken = () => { try { return sessionStorage.getItem('tg_admin_token') || '' } catch { return '' } }

async function request(path, options = {}, retried = false) {
  const headers = { 'Content-Type': 'application/json' }
  if (adminToken()) headers['X-Admin-Token'] = adminToken()
  const res = await fetch(`${BASE}${path}`, { headers, ...options })
  if ((res.status === 401 || res.status === 403) && !retried) {
    const t = window.prompt('Admin token')
    if (t) { try { sessionStorage.setItem('tg_admin_token', t.trim()) } catch {} ; return request(path, options, true) }
  }
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const err = new Error(body.detail || `Request failed (${res.status})`)
    err.status = res.status
    throw err
  }
  return res.json()
}

export const api = {
  stats: () => request('/dashboard/stats'),
  signups: (limit = 200) => request(`/dashboard/signups?limit=${limit}`),
  accounts: () => request('/dashboard/accounts'),
  mlStatus: () => request('/ml/status'),
  simulateAttack: () => request('/demo/simulate-attack', { method: 'POST' }),
  loginCheck: (payload) => request('/login-check', { method: 'POST', body: JSON.stringify(payload) }),
  paypalStatus: () => request('/paypal/status'),
  startTrial: (payload) => request('/paypal/start-trial', { method: 'POST', body: JSON.stringify(payload) }),
  verifyChallenge: (payload) => request('/paypal/verify-challenge', { method: 'POST', body: JSON.stringify(payload) }),
  confirmTrial: (payload) => request('/paypal/confirm', { method: 'POST', body: JSON.stringify(payload) }),
  trials: () => request('/paypal/trials'),
  sharingCases: () => request('/sharing/cases'),
  simulateSharing: () => request('/demo/simulate-sharing', { method: 'POST' }),
  runAgent: (id) => request(`/sharing/cases/${id}/run-agent`, { method: 'POST' }),
  approveCase: (id, payload = {}) => request(`/sharing/cases/${id}/approve`, { method: 'POST', body: JSON.stringify(payload) }),
  dismissCase: (id) => request(`/sharing/cases/${id}/dismiss`, { method: 'POST' }),
  ownerReply: (id, verified) => request(`/sharing/cases/${id}/owner-reply`, { method: 'POST', body: JSON.stringify({ verified }) }),
  verifyOtp: (payload) => request('/otp/verify', { method: 'POST', body: JSON.stringify(payload) }),
}

export const docsUrl = () => import.meta.env.VITE_API_DOCS_URL || `${window.location.protocol}//${window.location.hostname}:8000/docs`
