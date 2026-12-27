export interface OverviewMetrics {
  total_ndr_events: number
  eligible_shipments: number
  conversations_initiated: number
  customers_contacted: number
  successfully_resolved: number
  rescued_shipments: number
  rto_confirmed: number
  pending_human_intervention: number
  opted_out_count: number
  contact_rate_pct: number
  rescue_rate_pct: number
  avg_resolution_minutes: number
  median_resolution_minutes: number
  total_cost_inr: number
  cost_per_rescued_inr: number
  estimated_freight_saved_inr: number
  writeback_stats: {
    total: number
    confirmed: number
    uncertain: number
    pending: number
    failed: number
    reconciled: number
  }
  by_reason: { name: string; value: number }[]
  by_language: { name: string; value: number }[]
  by_outcome: { name: string; value: number }[]
}

export interface ShipmentRow {
  awb: string
  customer_name: string
  customer_phone_masked: string
  brand: string
  city: string | null
  pincode: string | null
  cod_amount: number
  payment_mode: string
  shipment_status: string
  ndr_reason: string
  courier_remark: string | null
  language: string
  conversation_id: string | null
  conversation_status: string
  resolution_status: string
  human_takeover: boolean
  is_rescued: boolean
  opted_out: boolean
  tms_writeback_status: string
  last_activity_at: string
}

export interface ConversationSummary {
  id: string
  awb: string
  brand: string
  customer_name: string
  reason_code: string
  state: string
  language: string
  outcome: string | null
  human_takeover: boolean
  opted_out: boolean
  turn_count: number
  tms_writeback_status: string
  source: string
  last_activity_at: string
}

export interface ChatMessage {
  id: number
  sender: 'agent' | 'customer' | 'human_operator' | 'system'
  text: string
  language: string | null
  intent: string | null
  created_at: string
}

export interface WriteIntentItem {
  id: number
  idempotency_key: string
  action_type: string
  status: string
  attempts: number
  reconciled: boolean
  last_error?: string | null
  payload: Record<string, unknown>
  created_at: string
}

export interface TimelineItem {
  id: number
  event_type: string
  action_performed: string
  action_status: string
  created_at: string
}

export interface ConversationDetail {
  id: string
  awb: string
  ndr_id: string | null
  reason_code: string
  courier_remark: string | null
  strategy: string
  state: string
  language: string
  outcome: string | null
  pending_action: { action_type: string; payload: Record<string, unknown> } | null
  collected_data: Record<string, unknown>
  human_takeover: boolean
  assigned_operator: string | null
  opted_out: boolean
  turn_count: number
  reminder_count: number
  cost_inr: number
  tms_writeback_status: string
  source: string
  initiated_at: string
  resolved_at: string | null
  last_activity_at: string
  latest_replies?: string[]
  shipment: {
    awb: string
    brand: string
    status: string
    payment_mode: string
    cod_amount: number
    customer_name: string
    customer_phone_masked: string
    address_line1: string | null
    address_landmark: string | null
    address_city: string | null
    address_pincode: string | null
    next_attempt_date: string | null
    next_attempt_slot: string | null
    payment_link: string | null
    is_rescued: boolean
    opted_out: boolean
  } | null
  messages: ChatMessage[]
  write_intents: WriteIntentItem[]
  timeline: TimelineItem[]
}

export interface EvalResults {
  available: boolean
  message?: string
  generated_at?: string
  total_conversations?: number
  outcome_accuracy_pct?: number
  outcome_passed?: number
  language_accuracy_pct?: number
  language_passed?: number
  false_writebacks?: number
  duplicate_operations?: number
  forbidden_promises?: number
  escalation_accuracy_pct?: number
  pincode_reject_passed?: number
  pincode_reject_total?: number
  rescued_shipments?: number
  total_cost_inr?: number
  cost_per_rescued_inr?: number
  by_action?: Record<string, { total: number; passed: number }>
  by_language?: Record<string, { total: number; outcome_passed: number; lang_passed: number }>
}

export interface BrandConfigItem {
  brand: string
  tone: 'friendly' | 'formal' | 'concise'
  allowed_actions: string[]
  allowed_languages: string[]
  prepaid_enabled: boolean
  reminder_delay_minutes: number
  voice_fallback_enabled: boolean
  updated_at: string
}

export interface VoiceCallItem {
  id: string
  conversation_id: string | null
  awb: string
  phone_masked: string
  language: string
  provider: string
  status: string
  script_text: string
  external_call_sid: string | null
  error_message: string | null
  created_at: string
}
