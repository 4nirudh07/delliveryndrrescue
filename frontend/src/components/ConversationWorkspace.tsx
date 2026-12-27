import { useState } from 'react'
import { Check, Pause, PhoneOutgoing, Play, Send } from 'lucide-react'
import type { ConversationDetail, ConversationSummary } from '../types'
import { StatusBadge, formatLabel } from './StatusBadge'

interface Props {
  conversations: ConversationSummary[]
  selected: ConversationDetail | null
  onSelect: (id: string) => void
  onTakeover: (id: string) => void
  onResume: (id: string) => void
  onHumanMessage: (id: string, text: string) => void
  onResolve: (id: string, outcome: string) => void
  onTriggerVoice: (id: string) => void
}

export function ConversationWorkspace({
  conversations,
  selected,
  onSelect,
  onTakeover,
  onResume,
  onHumanMessage,
  onResolve,
  onTriggerVoice,
}: Props) {
  const [replyText, setReplyText] = useState('')

  const handleSendHuman = (e: React.FormEvent) => {
    e.preventDefault()
    if (!selected || !replyText.trim()) return
    onHumanMessage(selected.id, replyText.trim())
    setReplyText('')
  }

  return (
    <div className="grid h-full grid-cols-1 divide-y divide-[#dedad0] bg-white lg:grid-cols-12 lg:divide-x lg:divide-y-0">
      <aside className="flex min-h-0 flex-col lg:col-span-3">
        <div className="flex h-11 shrink-0 items-center justify-between border-b border-[#e5e2da] bg-[#faf9f6] px-4">
          <span className="text-[12px] font-semibold text-[#44403c]">Inbox</span>
          <span className="num font-mono text-[11px] text-[#78716c]">{conversations.length}</span>
        </div>
        <div className="flex-1 divide-y divide-[#f0ede6] overflow-y-auto">
          {conversations.length === 0 ? (
            <div className="p-6 text-[12px] text-[#78716c]">No conversations yet.</div>
          ) : (
            conversations.map((c) => {
              const active = selected?.id === c.id
              return (
                <button
                  key={c.id}
                  onClick={() => onSelect(c.id)}
                  className={`relative w-full px-4 py-3 text-left transition ${
                    active ? 'bg-[#f7f5f0]' : 'hover:bg-[#faf9f6]'
                  }`}
                >
                  {active && <span className="absolute inset-y-0 left-0 w-[2px] bg-[#c2410c]" />}
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-mono text-[12px] font-medium text-[#1c1917]">
                      {c.awb}
                    </span>
                    <StatusBadge value={c.language} kind="language" />
                  </div>
                  <div className="mt-0.5 truncate text-[12px] text-[#57534e]">
                    {c.customer_name} · {c.brand}
                  </div>
                  <div className="mt-1.5 flex items-center justify-between gap-2">
                    <StatusBadge value={c.outcome || c.state} />
                    {c.human_takeover && (
                      <span className="text-[10px] font-medium text-[#c2410c]">Manual</span>
                    )}
                  </div>
                </button>
              )
            })
          )}
        </div>
      </aside>

      <section className="flex min-h-0 flex-col bg-[#faf9f6] lg:col-span-5">
        {!selected ? (
          <div className="flex flex-1 items-center justify-center p-6 text-[13px] text-[#78716c]">
            Pick a thread from the inbox.
          </div>
        ) : (
          <>
            <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[#e5e2da] bg-white px-4 py-2.5">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[13px] font-semibold text-[#1c1917]">
                    {selected.awb}
                  </span>
                  <StatusBadge value={selected.language} kind="language" />
                  <StatusBadge value={selected.state} />
                </div>
                <div className="text-[11px] text-[#78716c]">{formatLabel(selected.reason_code)}</div>
              </div>
              <div className="flex items-center gap-1.5">
                {!selected.human_takeover ? (
                  <button
                    onClick={() => onTakeover(selected.id)}
                    disabled={selected.opted_out}
                    className="inline-flex items-center gap-1 rounded-[4px] border border-[#f5d0b5] bg-[#fff4ed] px-2.5 py-1 text-[11px] font-semibold text-[#c2410c] hover:bg-[#ffeadc] disabled:opacity-40"
                  >
                    <Pause className="h-3 w-3" />
                    Take over
                  </button>
                ) : (
                  <button
                    onClick={() => onResume(selected.id)}
                    disabled={selected.opted_out}
                    className="inline-flex items-center gap-1 rounded-[4px] border border-[#bbf7d0] bg-[#effaf3] px-2.5 py-1 text-[11px] font-semibold text-[#166534] hover:bg-[#dcfce7] disabled:opacity-40"
                  >
                    <Play className="h-3 w-3" />
                    Hand back
                  </button>
                )}
                <button
                  onClick={() => onTriggerVoice(selected.id)}
                  disabled={selected.opted_out}
                  title="Place follow-up call"
                  className="inline-flex items-center gap-1 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1 text-[11px] font-medium text-[#292524] hover:bg-[#f4f3ef] disabled:opacity-40"
                >
                  <PhoneOutgoing className="h-3 w-3" />
                  Call
                </button>
                <button
                  onClick={() => onResolve(selected.id, selected.outcome || 'HUMAN_ESCALATION')}
                  className="inline-flex items-center gap-1 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1 text-[11px] font-medium text-[#292524] hover:bg-[#f4f3ef]"
                >
                  <Check className="h-3 w-3" />
                  Resolve
                </button>
              </div>
            </div>

            {selected.human_takeover && (
              <div className="shrink-0 border-b border-[#f5d0b5] bg-[#fff4ed] px-4 py-1.5 text-[11px] font-medium text-[#9a3412]">
                Paused — handled by {selected.assigned_operator || 'desk'}.
              </div>
            )}

            <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
              {selected.messages.map((m) => {
                const isCustomer = m.sender === 'customer'
                const isHuman = m.sender === 'human_operator'
                return (
                  <div key={m.id} className={`flex flex-col ${isCustomer ? 'items-start' : 'items-end'}`}>
                    <div className="mb-1 flex items-center gap-1.5 text-[10.5px] text-[#78716c]">
                      <span>{isCustomer ? 'Customer' : isHuman ? 'Agent' : 'Bot'}</span>
                      <span>·</span>
                      <span className="num font-mono">
                        {new Date(m.created_at).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    </div>
                    <div
                      className={`max-w-[85%] rounded-[4px] px-3.5 py-2 text-[12.5px] leading-relaxed ${
                        isCustomer
                          ? 'border border-[#e3e0d8] bg-white text-[#1c1917]'
                          : isHuman
                            ? 'border border-[#f5d0b5] bg-[#fff4ed] text-[#7c2d12]'
                            : 'bg-[#1c1917] text-[#fafaf9]'
                      }`}
                    >
                      <div className="whitespace-pre-line">{m.text}</div>
                    </div>
                  </div>
                )
              })}
            </div>

            <form
              onSubmit={handleSendHuman}
              className="flex shrink-0 items-center gap-2 border-t border-[#e5e2da] bg-white px-4 py-2.5"
            >
              <input
                type="text"
                value={replyText}
                onChange={(e) => setReplyText(e.target.value)}
                disabled={selected.opted_out}
                placeholder={selected.opted_out ? 'Customer unsubscribed' : 'Write a reply…'}
                className="flex-1 rounded-[4px] border border-[#d6d2c8] bg-[#faf9f6] px-3 py-1.5 text-[12px] text-[#1c1917] placeholder-[#a8a29e] disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={selected.opted_out || !replyText.trim()}
                className="inline-flex items-center gap-1 rounded-[4px] bg-[#1c1917] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#292524] disabled:opacity-40"
              >
                <Send className="h-3 w-3" />
                Send
              </button>
            </form>
          </>
        )}
      </section>

      <aside className="min-h-0 overflow-y-auto bg-white lg:col-span-4">
        {!selected ? (
          <div className="p-6 text-[12px] text-[#a8a29e]">No order selected.</div>
        ) : (
          <div className="divide-y divide-[#ece9e1]">
            {selected.shipment && (
              <div className="p-4">
                <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                  Order
                </h3>
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2.5 text-[12px]">
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Customer</dt>
                    <dd className="font-medium text-[#1c1917]">{selected.shipment.customer_name}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Phone</dt>
                    <dd className="font-mono text-[#44403c]">{selected.shipment.customer_phone_masked}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Brand</dt>
                    <dd className="font-medium text-[#1c1917]">{selected.shipment.brand}</dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Amount</dt>
                    <dd className="num font-mono text-[#1c1917]">
                      ₹{selected.shipment.cod_amount} · {selected.shipment.payment_mode}
                    </dd>
                  </div>
                  <div className="col-span-2">
                    <dt className="text-[11px] text-[#78716c]">Address</dt>
                    <dd className="text-[#292524]">
                      {selected.shipment.address_line1 || '—'}
                      {selected.shipment.address_landmark ? `, near ${selected.shipment.address_landmark}` : ''}
                      {selected.shipment.address_city ? `, ${selected.shipment.address_city}` : ''}
                      {selected.shipment.address_pincode ? ` — ${selected.shipment.address_pincode}` : ''}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Outcome</dt>
                    <dd className="mt-0.5">
                      <StatusBadge value={selected.outcome || 'PENDING'} />
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[11px] text-[#78716c]">Cost</dt>
                    <dd className="num font-mono text-[#1c1917]">₹{selected.cost_inr.toFixed(2)}</dd>
                  </div>
                </dl>

                {selected.shipment.next_attempt_date && (
                  <div className="mt-3 border-l-2 border-[#166534] bg-[#effaf3] px-3 py-1.5 font-mono text-[11px] text-[#14532d]">
                    Next attempt: {selected.shipment.next_attempt_date} ({selected.shipment.next_attempt_slot})
                  </div>
                )}
                {selected.shipment.payment_link && (
                  <div className="mt-2 break-all border-l-2 border-[#0f766e] bg-[#f0fdfa] px-3 py-1.5 font-mono text-[11px] text-[#115e59]">
                    {selected.shipment.payment_link}
                  </div>
                )}
              </div>
            )}

            <div className="p-4">
              <h3 className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                Courier Updates ({selected.write_intents.length})
              </h3>
              {selected.write_intents.length === 0 ? (
                <p className="text-[12px] text-[#a8a29e]">None yet.</p>
              ) : (
                <div className="space-y-2">
                  {selected.write_intents.map((w) => (
                    <div
                      key={w.id}
                      title={`Ref: ${w.idempotency_key}`}
                      className="flex items-center justify-between border border-[#ece9e1] bg-[#faf9f6] px-3 py-2 text-[12px]"
                    >
                      <div>
                        <div className="font-medium text-[#1c1917]">{formatLabel(w.action_type)}</div>
                        <div className="num font-mono text-[10px] text-[#78716c]">
                          {w.attempts} {w.attempts === 1 ? 'attempt' : 'attempts'}
                          {w.reconciled ? ' · verified' : ''}
                        </div>
                      </div>
                      <StatusBadge value={w.status} kind="writeback" />
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="p-4">
              <h3 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                Activity
              </h3>
              <ol className="relative ml-1.5 space-y-3 border-l border-[#e5e2da] pl-4">
                {selected.timeline.map((t) => (
                  <li key={t.id} className="relative">
                    <span
                      className={`absolute -left-[20px] top-1.5 h-2 w-2 rounded-full ring-2 ring-white ${
                        t.action_status === 'RESCUED' || t.action_status === 'CONFIRMED'
                          ? 'bg-[#166534]'
                          : t.action_status === 'ESCALATED' || t.action_status === 'WARNING'
                            ? 'bg-[#b45309]'
                            : t.action_status === 'RTO' || t.action_status === 'FAILED'
                              ? 'bg-[#9f1239]'
                              : 'bg-[#78716c]'
                      }`}
                    />
                    <div className="text-[12px] text-[#292524]">{t.action_performed}</div>
                    <div className="num font-mono text-[10px] text-[#a8a29e]">
                      {new Date(t.created_at).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}
