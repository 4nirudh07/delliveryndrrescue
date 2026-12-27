import type {
  BrandConfigItem,
  ConversationDetail,
  ConversationSummary,
  EvalResults,
  OverviewMetrics,
  ShipmentRow,
  VoiceCallItem,
} from './types'

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '')

async function req<T>(url: string, init?: RequestInit): Promise<T> {
  const fullUrl = `${API_BASE}${url}`
  const res = await fetch(fullUrl, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  })
  if (!res.ok) {
    let msg = `Request failed (${res.status})`
    try {
      const body = await res.json()
      if (body?.detail) msg = String(body.detail)
    } catch {
      // ignore parse failure
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => req<{ status: string; eval_endpoints_enabled: boolean; llm_provider: string }>('/api/health'),
  getOverview: () => req<OverviewMetrics>('/api/dashboard/overview'),
  getShipments: (params: { status?: string; language?: string; reason?: string; search?: string; limit?: number }) => {
    const sp = new URLSearchParams()
    if (params.status && params.status !== 'ALL') sp.set('status', params.status)
    if (params.language && params.language !== 'ALL') sp.set('language', params.language)
    if (params.reason && params.reason !== 'ALL') sp.set('reason', params.reason)
    if (params.search?.trim()) sp.set('search', params.search.trim())
    sp.set('limit', String(params.limit ?? 150))
    return req<{ total: number; items: ShipmentRow[] }>(`/api/shipments?${sp.toString()}`)
  },
  getConversations: () => req<{ items: ConversationSummary[] }>('/api/conversations'),
  getConversation: (id: string) => req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}`),
  startConversation: (awb: string, source = 'chat') =>
    req<ConversationDetail>('/api/conversations/start', {
      method: 'POST',
      body: JSON.stringify({ awb, source }),
    }),
  sendCustomerMessage: (id: string, text: string) =>
    req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}/messages`, {
      method: 'POST',
      body: JSON.stringify({ text }),
    }),
  takeover: (id: string, operatorName = 'Fatima (NDR Lead)') =>
    req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}/takeover`, {
      method: 'POST',
      body: JSON.stringify({ operator_name: operatorName }),
    }),
  sendHumanMessage: (id: string, text: string, operatorName = 'Fatima (NDR Lead)') =>
    req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}/human-message`, {
      method: 'POST',
      body: JSON.stringify({ text, operator_name: operatorName }),
    }),
  resumeAutomation: (id: string) =>
    req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}/resume`, {
      method: 'POST',
    }),
  resolveConversation: (id: string, outcome: string, note = '', operatorName = 'Fatima (NDR Lead)') =>
    req<ConversationDetail>(`/api/conversations/${encodeURIComponent(id)}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ outcome, note, operator_name: operatorName }),
    }),
  syncNdrs: (maxPages = 1) =>
    req<{ fetched: number; new_events: number; deduplicated: number }>('/api/tms/sync', {
      method: 'POST',
      body: JSON.stringify({ max_pages: maxPages, status: 'open' }),
    }),
  createSandboxNdr: (payload: { reason_code: string; language: string; customer_name: string }) =>
    req<{ awb: string; ndr_id: string; reason_code: string }>('/api/tms/sandbox/ndr', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  reconcileWrites: () =>
    req<{ checked: number; confirmed: number; still_uncertain: number; failed: number }>(
      '/api/tms/write-intents/reconcile',
      { method: 'POST' },
    ),
  processReminders: () =>
    req<{ sent: number; skipped: number; escalated: number }>('/api/tms/reminders/process', {
      method: 'POST',
    }),
  getEvalResults: () => req<EvalResults>('/api/eval-harness/results'),
  getBrands: () => req<{ items: BrandConfigItem[] }>('/api/brands'),
  updateBrand: (brand: string, payload: Partial<Omit<BrandConfigItem, 'brand' | 'updated_at'>>) =>
    req<BrandConfigItem>(`/api/brands/${encodeURIComponent(brand)}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getVoiceCalls: () => req<{ items: VoiceCallItem[] }>('/api/voice/calls'),
  triggerVoiceCall: (conversationId: string) =>
    req<VoiceCallItem>(`/api/voice/trigger/${encodeURIComponent(conversationId)}`, {
      method: 'POST',
      body: JSON.stringify({}),
    }),
}
