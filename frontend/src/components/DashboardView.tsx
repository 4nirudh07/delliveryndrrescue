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
        Loading shift figures…
      </div>
    )
  }

  const maxReason = Math.max(...metrics.by_reason.map((d) => d.value), 1)
  const totalLang = metrics.by_language.reduce((sum, d) => sum + d.value, 0) || 1
  const costHealthy = metrics.cost_per_rescued_inr <= 10
  const recentQueue = conversations.slice(0, 6)

  return (
    <div className="space-y-6">
      {/* Page Header Row */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1c1917]">
            Operations summary
          </h1>
          <p className="mt-0.5 text-[12px] text-[#6b675f]">
            First-attempt COD failures · Gurugram desk &amp; automated chat
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={onReconcile}
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] font-medium text-[#44403c] transition hover:bg-[#faf9f6]"
          >
            <RefreshCcw className="h-3 w-3" />
            Reconcile writes
          </button>
          <button
            onClick={onProcessReminders}
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] font-medium text-[#44403c] transition hover:bg-[#faf9f6]"
          >
            <Bell className="h-3 w-3" />
            Run reminders
          </button>
          <button
            onClick={onOpenChat}
            className="inline-flex items-center gap-1.5 rounded-[4px] bg-[#1c1917] px-3 py-1.5 text-[12px] font-medium text-white transition hover:bg-[#292524]"
          >
            New test chat
            <ArrowRight className="h-3 w-3" />
          </button>
        </div>
      </div>

      {actionNote && (
        <div className="border-l-2 border-[#c2410c] bg-[#fffaf6] px-4 py-2 text-[12px] text-[#7c2d12]">
          {actionNote}
        </div>
      )}

      {/* Single Hairline Metric Ledger (replaces 8 uniform KPI cards) */}
      <section className="border border-[#dedad0] bg-white">
        <div className="grid grid-cols-2 divide-x divide-y divide-[#ece9e1] lg:grid-cols-4 lg:divide-y-0">
          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              NDR events
            </div>
            <div className="num mt-2 flex items-baseline gap-2">
              <span className="text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
                {metrics.total_ndr_events.toLocaleString()}
              </span>
              <span className="font-mono text-[11px] text-[#78716c]">
                / {metrics.eligible_shipments} AWBs
              </span>
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              {metrics.customers_contacted} contacted ({metrics.contact_rate_pct}%)
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Rescued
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
              {metrics.rto_confirmed} RTO confirmed · {metrics.opted_out_count} opted out
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Needs desk
            </div>
            <div className="num mt-2 flex items-baseline gap-2">
              <span
                className={`text-[30px] font-semibold leading-none tracking-[-0.03em] ${
                  metrics.pending_human_intervention > 0 ? 'text-[#c2410c]' : 'text-[#1c1917]'
                }`}
              >
                {metrics.pending_human_intervention.toLocaleString()}
              </span>
              <span className="font-mono text-[11px] text-[#78716c]">open</span>
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              Median resolve {metrics.median_resolution_minutes.toFixed(1)}m
              <span className="text-[#a8a29e]"> (goal &lt;120m)</span>
            </div>
          </div>

          <div className="p-5">
            <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              Unit cost / rescue
            </div>
            <div className="num mt-2 flex items-baseline gap-2">
              <span className="text-[30px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
                ₹{metrics.cost_per_rescued_inr.toFixed(2)}
              </span>
              <span
                className={`font-mono text-[11px] ${
                  costHealthy ? 'text-[#166534]' : 'text-[#c2410c]'
                }`}
              >
                cap ₹10
              </span>
            </div>
            <div className="num mt-2.5 text-[12px] text-[#6b675f]">
              Est. freight saved ₹{metrics.estimated_freight_saved_inr.toLocaleString()}
            </div>
          </div>
        </div>

        {/* Hairline TMS Write-back Footer Strip */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#ece9e1] bg-[#faf9f6] px-5 py-2.5 text-[12px]">
          <div className="flex flex-wrap items-center gap-x-5 gap-y-1">
            <span className="font-mono text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
              TMS write-backs
            </span>
            <span className="num text-[#44403c]">
              <strong className="font-semibold text-[#1c1917]">{metrics.writeback_stats.confirmed}</strong>{' '}
              confirmed
            </span>
            <span className="num text-[#44403c]">
              <strong className="font-semibold text-[#1c1917]">{metrics.writeback_stats.reconciled}</strong>{' '}
              reconciled
            </span>
            <span className="num text-[#44403c]">
              <strong
                className={`font-semibold ${
                  metrics.writeback_stats.uncertain > 0 ? 'text-[#b45309]' : 'text-[#1c1917]'
                }`}
              >
                {metrics.writeback_stats.uncertain}
              </strong>{' '}
              uncertain
            </span>
            <span className="num text-[#44403c]">
              <strong
                className={`font-semibold ${
                  metrics.writeback_stats.failed > 0 ? 'text-[#9f1239]' : 'text-[#1c1917]'
                }`}
              >
                {metrics.writeback_stats.failed}
              </strong>{' '}
              failed
            </span>
          </div>
          <span className="font-mono text-[11px] text-[#78716c]">
            Total msg spend ₹{metrics.total_cost_inr.toFixed(2)}
          </span>
        </div>
      </section>

      {/* Main Two-Column Grid: Active Desk Queue + Failure Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Recent Conversations Queue */}
        <section className="border border-[#dedad0] bg-white lg:col-span-7">
          <div className="flex items-center justify-between border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">Recent conversations</h2>
            <button
              onClick={onOpenShipments}
              className="text-[12px] font-medium text-[#6b675f] underline decoration-[#d6d2c8] underline-offset-4 hover:text-[#1c1917]"
            >
              View all shipments
            </button>
          </div>
          {recentQueue.length === 0 ? (
            <div className="px-5 py-12 text-center text-[13px] text-[#78716c]">
              No conversations yet. Sync NDRs from the TMS or start a test chat.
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

        {/* Right: Clean Typographic Breakdown Bars */}
        <section className="flex flex-col border border-[#dedad0] bg-white lg:col-span-5">
          <div className="border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">Failure reasons</h2>
          </div>
          <div className="space-y-3.5 px-5 py-4">
            {metrics.by_reason.length === 0 ? (
              <p className="py-4 text-[12px] text-[#78716c]">No NDR events ingested yet.</p>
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
                        className="h-full transition-all"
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
              <h3 className="text-[12px] font-semibold text-[#1c1917]">Language split</h3>
              <span className="num font-mono text-[11px] text-[#78716c]">
                {metrics.by_language.reduce((s, x) => s + x.value, 0)} chats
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
                      title={`${l.name}: ${l.value}`}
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
