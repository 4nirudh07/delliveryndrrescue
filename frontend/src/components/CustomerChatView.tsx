import { useEffect, useRef, useState } from 'react'
import { CheckCheck, Plus, Send } from 'lucide-react'
import type { ConversationDetail, ShipmentRow } from '../types'
import { formatLabel } from './StatusBadge'

interface Props {
  shipments: ShipmentRow[]
  activeConv: ConversationDetail | null
  sending: boolean
  creatingNdr: boolean
  onStartForAwb: (awb: string) => void
  onCreateSandboxNdr: (reason: string, language: string, name: string) => void
  onSendMessage: (text: string) => void
}

const DEMO_SCENARIOS = [
  { label: 'Unreachable', langLabel: 'Hinglish', reason: 'CUSTOMER_NOT_REACHABLE', lang: 'hi', name: 'Rohan Verma' },
  { label: 'Wrong address', langLabel: 'Tamil', reason: 'ADDRESS_ISSUE', lang: 'ta', name: 'Karthik Rajan' },
  { label: 'Refused', langLabel: 'English', reason: 'CUSTOMER_REFUSED', lang: 'en', name: 'Priya Nair' },
  { label: 'No cash', langLabel: 'Hindi', reason: 'COD_NOT_READY', lang: 'hi', name: 'Amit Tiwari' },
]

const SAMPLE_LINES: { tag: string; text: string }[] = [
  { tag: 'HI-EN', text: 'Kal shaam ko bhej do' },
  { tag: 'HI-EN', text: 'Haan sahi hai' },
  { tag: 'EN', text: 'The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 560038' },
  { tag: 'EN', text: 'Yes, correct' },
  { tag: 'TA', text: 'முகவரி தவறு. Plot 9, Lane 4, Shivaji Colony, SBI ATM அருகில், பின்கோடு 600020' },
  { tag: 'TA', text: 'ஆம், சரி' },
  { tag: 'EN', text: 'I never ordered this. Cancel it.' },
  { tag: 'HI-EN', text: 'Discount do toh le lunga' },
  { tag: 'STOP', text: 'STOP' },
]

export function CustomerChatView({
  shipments,
  activeConv,
  sending,
  creatingNdr,
  onStartForAwb,
  onCreateSandboxNdr,
  onSendMessage,
}: Props) {
  const [input, setInput] = useState('')
  const [awbPick, setAwbPick] = useState('')
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [activeConv?.messages.length, sending])

  const submit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || !activeConv || sending) return
    onSendMessage(input.trim())
    setInput('')
  }

  return (
    <div className="grid h-full grid-cols-1 divide-y divide-[#dedad0] bg-white lg:grid-cols-12 lg:divide-x lg:divide-y-0">
      <aside className="flex min-h-0 flex-col divide-y divide-[#ece9e1] overflow-y-auto lg:col-span-4">
        <div className="p-5">
          <h2 className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
            Quick scenarios
          </h2>
          <div className="mt-3 divide-y divide-[#ece9e1] border border-[#dedad0]">
            {DEMO_SCENARIOS.map((sc) => (
              <button
                key={sc.label}
                disabled={creatingNdr}
                onClick={() => onCreateSandboxNdr(sc.reason, sc.lang, sc.name)}
                className="flex w-full items-center justify-between px-3.5 py-2.5 text-left transition hover:bg-[#faf9f6] disabled:opacity-50"
              >
                <div>
                  <div className="text-[12.5px] font-medium text-[#1c1917]">{sc.label}</div>
                  <div className="text-[11px] text-[#78716c]">
                    {sc.name} · {sc.langLabel}
                  </div>
                </div>
                <Plus className="h-3.5 w-3.5 text-[#78716c]" />
              </button>
            ))}
          </div>
        </div>

        <div className="p-5">
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
            Existing order
          </h2>
          <div className="flex gap-2">
            <select
              value={awbPick}
              onChange={(e) => setAwbPick(e.target.value)}
              className="min-w-0 flex-1 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] text-[#1c1917]"
            >
              <option value="">Select AWB…</option>
              {shipments.slice(0, 60).map((s) => (
                <option key={s.awb} value={s.awb}>
                  {s.awb} · {s.brand} ({formatLabel(s.ndr_reason)})
                </option>
              ))}
            </select>
            <button
              disabled={!awbPick}
              onClick={() => onStartForAwb(awbPick)}
              className="rounded-[4px] bg-[#1c1917] px-3 py-1.5 text-[12px] font-medium text-white hover:bg-[#292524] disabled:opacity-40"
            >
              Open
            </button>
          </div>
        </div>

        <div className="p-5">
          <h2 className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
            Sample messages
          </h2>
          <div className="space-y-1.5">
            {SAMPLE_LINES.map((s) => (
              <button
                key={s.text}
                disabled={!activeConv || sending || activeConv.opted_out}
                onClick={() => onSendMessage(s.text)}
                className="flex w-full items-start gap-2 rounded-[4px] border border-[#ece9e1] bg-[#faf9f6] px-2.5 py-1.5 text-left text-[11.5px] text-[#292524] transition hover:border-[#d6d2c8] hover:bg-[#f2f0e9] disabled:opacity-40"
              >
                <span className="mt-0.5 shrink-0 font-mono text-[9px] font-semibold uppercase text-[#78716c]">
                  {s.tag}
                </span>
                <span className="line-clamp-1">{s.text}</span>
              </button>
            ))}
          </div>
        </div>
      </aside>

      <section className="flex min-h-0 flex-col bg-[#f4f3ef] lg:col-span-8">
        <div className="mx-auto flex h-full w-full max-w-[760px] flex-col border-x border-[#dedad0] bg-white">
          <div className="flex shrink-0 items-center justify-between bg-[#0f5132] px-4 py-3 text-white">
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-full bg-white/15 font-mono text-[11px] font-semibold">
                DL
              </div>
              <div>
                <div className="text-[13.5px] font-semibold leading-tight">Dellivery Support</div>
                <div className="font-mono text-[10.5px] text-emerald-100/90">
                  {activeConv
                    ? `${activeConv.awb} · ${activeConv.shipment?.brand || ''}`
                    : 'No active chat'}
                </div>
              </div>
            </div>
            {activeConv && (
              <span className="rounded-[3px] bg-black/20 px-2 py-0.5 text-[11px] font-medium">
                {formatLabel(activeConv.outcome || activeConv.state)}
              </span>
            )}
          </div>

          <div className="wa-canvas flex-1 space-y-2 overflow-y-auto px-5 py-4">
            {!activeConv ? (
              <div className="flex h-full items-center justify-center">
                <div className="rounded-[6px] border border-[#d6d2c8] bg-white/95 px-4 py-2.5 text-[12px] text-[#57534e]">
                  Select a scenario or order to start chatting.
                </div>
              </div>
            ) : (
              <>
                {activeConv.messages.map((m) => {
                  const isCustomer = m.sender === 'customer'
                  return (
                    <div key={m.id} className={`flex ${isCustomer ? 'justify-end' : 'justify-start'}`}>
                      <div
                        className={`max-w-[78%] rounded-[6px] px-3 py-2 text-[13px] leading-[1.45] shadow-[0_1px_0.5px_rgba(28,25,23,0.12)] ${
                          isCustomer
                            ? 'bg-[#d8f3dc] text-[#14291b]'
                            : m.sender === 'human_operator'
                              ? 'border border-[#f5d0b5] bg-[#fff4ed] text-[#431407]'
                              : 'bg-white text-[#1c1917]'
                        }`}
                      >
                        {m.sender === 'human_operator' && (
                          <div className="mb-0.5 text-[10px] font-semibold text-[#c2410c]">Support</div>
                        )}
                        <div className="whitespace-pre-line">{m.text}</div>
                        <div className="num mt-1 flex items-center justify-end gap-1 font-mono text-[9.5px] text-[#6b675f]">
                          <span>
                            {new Date(m.created_at).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                          {isCustomer && <CheckCheck className="h-3 w-3 text-[#0284c7]" />}
                        </div>
                      </div>
                    </div>
                  )
                })}

                {sending && (
                  <div className="flex justify-start">
                    <div className="rounded-[6px] bg-white px-3.5 py-2 text-[12px] text-[#78716c] shadow-[0_1px_0.5px_rgba(28,25,23,0.12)]">
                      typing…
                    </div>
                  </div>
                )}

                {activeConv.tms_writeback_status === 'CONFIRMED' && (
                  <div className="mx-auto my-2 max-w-sm rounded-[4px] border border-[#bbf7d0] bg-[#effaf3]/95 px-3 py-1.5 text-center text-[11px] font-medium text-[#14532d]">
                    Order updated · {formatLabel(activeConv.outcome)}
                  </div>
                )}
                {activeConv.opted_out && (
                  <div className="mx-auto my-2 max-w-sm rounded-[4px] border border-[#d6d2c8] bg-white/95 px-3 py-1.5 text-center text-[11px] font-medium text-[#44403c]">
                    Customer unsubscribed
                  </div>
                )}
                <div ref={endRef} />
              </>
            )}
          </div>

          <form
            onSubmit={submit}
            className="flex shrink-0 items-center gap-2 border-t border-[#dedad0] bg-[#f4f3ef] px-4 py-2.5"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={!activeConv || activeConv.opted_out}
              placeholder={activeConv?.opted_out ? 'Customer unsubscribed' : 'Type a message…'}
              className="flex-1 rounded-[4px] border border-[#d6d2c8] bg-white px-3 py-2 text-[12.5px] text-[#1c1917] placeholder-[#a8a29e] disabled:opacity-50"
            />
            <button
              type="submit"
              disabled={!activeConv || activeConv.opted_out || sending || !input.trim()}
              className="inline-flex h-9 items-center gap-1.5 rounded-[4px] bg-[#0f5132] px-3.5 text-[12px] font-medium text-white hover:bg-[#0b3d25] disabled:opacity-40"
            >
              <Send className="h-3.5 w-3.5" />
              Send
            </button>
          </form>
        </div>
      </section>
    </div>
  )
}
