import { ArrowRight, Bell, RefreshCcw } from 'lucide-react'
import type { ConversationSummary, OverviewMetrics } from '../types'
import { StatusBadge, formatLabel } from './StatusBadge'

interface Props {
  metrics: OverviewMetrics | null
  conversations: ConversationSummary[]
  onReconcile: () => void
  onProcessReminders: () => void
  onOpenShipments: () => void
  onOpenChat: () => void
  onOpenConversation: (id: string) => void
  actionNote: string | null
}

const REASON_BAR_COLORS = ['#1c1917', '#57534e', '#78716c', '#a8a29e', '#c2410c']

export function DashboardView({
  metrics,
  conversations,
  onReconcile,
  onProcessReminders,
  onOpenShipments,
  onOpenChat,
  onOpenConversation,
  actionNote,
}: Props) {
  if (!metrics) {
    return (
      <div className="border border-[#dedad0] bg-white px-6 py-14 text-center text-[13px] text-[#78716c]">
        Loading…
      </div>
    )
  }

  const maxReason = Math.max(...metrics.by_reason.map((d) => d.value), 1)
  const totalLang = metrics.by_language.reduce((sum, d) => sum + d.value, 0) || 1
  const recentQueue = conversations.slice(0, 7)
  const todayLabel = new Date().toLocaleDateString('en-IN', {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
  })

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1c1917]">Overview</h1>
          <p className="mt-0.5 text-[12px] text-[#6b675f]">{todayLabel} · Gurugram</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={onReconcile}
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] font-medium text-[#44403c] transition hover:bg-[#faf9f6]"
          >
            <RefreshCcw className="h-3 w-3" />
            Retry pending
          </button>
          <button
            onClick={onProcessReminders}
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] font-medium text-[#44403c] transition hover:bg-[#faf9f6]"
          >
            <Bell className="h-3 w-3" />
            Send reminders
          </button>
          <button
            onClick={onOpenChat}
            className="inline-flex items-center gap-1.5 rounded-[4px] bg-[#1c1917] px-3 py-1.5 text-[12px] font-medium text-white transition hover:bg-[#292524]"
          >
            New chat
            <ArrowRight className="h-3 w-3" />
          </button>
        </div>
      </div>

      {actionNote && (
        <div className="border-l-2 border-[#c2410c] bg-[#fffaf6] px-4 py-2 text-[12px] text-[#7c2d12]">
          {actionNote}
        </div>
      )}

      <section className="border border-[#dedad0] bg-white">
        <div className="grid grid-cols-2 divide-x divide-y divide-[#ece9e1] lg:grid-cols-4 lg:divide-y-0">
          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Failed deliveries
            </div>
            <div className="num mt-2 text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
              {metrics.total_ndr_events.toLocaleString()}
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              {metrics.customers_contacted} reached ({metrics.contact_rate_pct}%)
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Saved
            </div>
            <div className="num mt-2 flex items-baseline gap-2">
              <span className="text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#166534]">
                {metrics.rescued_shipments.toLocaleString()}
              </span>
              <span className="font-mono text-[11px] text-[#166534]">
                {metrics.rescue_rate_pct}%
              </span>
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              {metrics.rto_confirmed} RTO · {metrics.opted_out_count} unsubscribed
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Escalations
            </div>
            <div className="num mt-2 text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
              {metrics.pending_human_intervention.toLocaleString()}
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              Median time {metrics.median_resolution_minutes.toFixed(1)} min
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Avg. cost
            </div>
            <div className="num mt-2 text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
              ₹{metrics.cost_per_rescued_inr.toFixed(2)}
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              ₹{metrics.estimated_freight_saved_inr.toLocaleString()} freight saved
            </div>
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="border border-[#dedad0] bg-white lg:col-span-7">
          <div className="flex items-center justify-between border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">Recent threads</h2>
            <button
              onClick={onOpenShipments}
              className="text-[12px] font-medium text-[#6b675f] underline decoration-[#d6d2c8] underline-offset-4 hover:text-[#1c1917]"
            >
              All shipments
            </button>
          </div>
          {recentQueue.length === 0 ? (
            <div className="px-5 py-12 text-center text-[13px] text-[#78716c]">
              No threads yet. Click Sync to pull failed deliveries.
            </div>
          ) : (
            <div className="divide-y divide-[#f0ede6]">
              {recentQueue.map((c) => (
                <button
                  key={c.id}
                  onClick={() => onOpenConversation(c.id)}
                  className="grid w-full grid-cols-12 items-center gap-2 px-5 py-3 text-left transition hover:bg-[#faf9f6]"
                >
                  <div className="col-span-4 min-w-0">
                    <div className="truncate font-mono text-[12px] font-medium text-[#1c1917]">
                      {c.awb}
                    </div>
                    <div className="truncate text-[11px] text-[#78716c]">
                      {c.customer_name} · {c.brand}
                    </div>
                  </div>
                  <div className="col-span-3 truncate text-[12px] text-[#57534e]">
                    {formatLabel(c.reason_code)}
                  </div>
                  <div className="col-span-1">
                    <StatusBadge value={c.language} kind="language" />
                  </div>
                  <div className="col-span-3 flex justify-end">
                    <StatusBadge value={c.outcome || c.state} />
                  </div>
                  <div className="col-span-1 flex justify-end text-[#a8a29e]">
                    <ArrowRight className="h-3.5 w-3.5" />
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>

        <section className="flex flex-col border border-[#dedad0] bg-white lg:col-span-5">
          <div className="border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">Reasons</h2>
          </div>
          <div className="space-y-3.5 px-5 py-4">
            {metrics.by_reason.length === 0 ? (
              <p className="py-4 text-[12px] text-[#78716c]">No data yet.</p>
            ) : (
              metrics.by_reason.map((item, idx) => {
                const pct = (item.value / maxReason) * 100
                return (
                  <div key={item.name}>
                    <div className="mb-1 flex items-center justify-between text-[12px]">
                      <span className="font-medium text-[#292524]">{formatLabel(item.name)}</span>
                      <span className="num font-mono text-[11px] text-[#6b675f]">{item.value}</span>
                    </div>
                    <div className="h-1.5 w-full bg-[#f0ede6]">
                      <div
                        className="h-full"
                        style={{
                          width: `${pct}%`,
                          backgroundColor: REASON_BAR_COLORS[idx % REASON_BAR_COLORS.length],
                        }}
                      />
                    </div>
                  </div>
                )
              })
            )}
          </div>

          <div className="mt-auto border-t border-[#ece9e1] px-5 py-4">
            <div className="mb-2.5 flex items-center justify-between">
              <h3 className="text-[12px] font-semibold text-[#1c1917]">Languages</h3>
              <span className="num font-mono text-[11px] text-[#78716c]">
                {metrics.writeback_stats.confirmed} synced
                {metrics.writeback_stats.uncertain > 0
                  ? ` · ${metrics.writeback_stats.uncertain} pending`
                  : ''}
              </span>
            </div>
            {metrics.by_language.length === 0 ? (
              <p className="text-[12px] text-[#78716c]">—</p>
            ) : (
              <>
                <div className="flex h-2 w-full overflow-hidden bg-[#f0ede6]">
                  {metrics.by_language.map((l, i) => (
                    <div
                      key={l.name}
                      style={{
                        width: `${(l.value / totalLang) * 100}%`,
                        backgroundColor: ['#1c1917', '#c2410c', '#0f766e', '#78716c'][i % 4],
                      }}
                    />
                  ))}
                </div>
                <div className="mt-2.5 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-[#57534e]">
                  {metrics.by_language.map((l, i) => (
                    <span key={l.name} className="inline-flex items-center gap-1.5">
                      <span
                        className="h-2 w-2"
                        style={{
                          backgroundColor: ['#1c1917', '#c2410c', '#0f766e', '#78716c'][i % 4],
                        }}
                      />
                      <span className="uppercase">{l.name}</span>
                      <span className="num font-mono text-[#78716c]">{l.value}</span>
                    </span>
                  ))}
                </div>
              </>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
