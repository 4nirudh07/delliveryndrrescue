import { Search } from 'lucide-react'
import type { ShipmentRow } from '../types'
import { StatusBadge, formatLabel } from './StatusBadge'

interface Props {
  shipments: ShipmentRow[]
  total: number
  statusFilter: string
  languageFilter: string
  reasonFilter: string
  search: string
  onStatusFilter: (v: string) => void
  onLanguageFilter: (v: string) => void
  onReasonFilter: (v: string) => void
  onSearch: (v: string) => void
  onOpenShipment: (row: ShipmentRow) => void
  onStartChat: (awb: string) => void
  loading: boolean
}

const STATUS_TABS = ['ALL', 'PENDING', 'CONTACTED', 'RESOLVED', 'ESCALATED', 'RTO', 'OPTED_OUT']

export function ShipmentsTable({
  shipments,
  total,
  statusFilter,
  languageFilter,
  reasonFilter,
  search,
  onStatusFilter,
  onLanguageFilter,
  onReasonFilter,
  onSearch,
  onOpenShipment,
  onStartChat,
  loading,
}: Props) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1c1917]">
            Shipments
          </h1>
          <p className="mt-0.5 text-[12px] text-[#6b675f]">
            <span className="num font-mono">{total}</span> records matching current filters
          </p>
        </div>
      </div>

      {/* Unified Filter Strip + Table Frame */}
      <div className="border border-[#dedad0] bg-white">
        {/* Status underline tabs */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#ece9e1] px-4">
          <div className="flex flex-wrap items-stretch gap-1">
            {STATUS_TABS.map((tab) => {
              const active = statusFilter === tab
              return (
                <button
                  key={tab}
                  onClick={() => onStatusFilter(tab)}
                  className={`relative px-2.5 py-2.5 text-[12px] transition ${
                    active
                      ? 'font-semibold text-[#1c1917]'
                      : 'font-medium text-[#6b675f] hover:text-[#1c1917]'
                  }`}
                >
                  {tab === 'ALL' ? 'All' : formatLabel(tab)}
                  {active && <span className="absolute inset-x-1.5 bottom-0 h-[2px] bg-[#1c1917]" />}
                </button>
              )
            })}
          </div>
        </div>

        {/* Search & secondary dropdown filters */}
        <div className="flex flex-wrap items-center gap-2 border-b border-[#ece9e1] bg-[#faf9f6] px-4 py-2.5">
          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#a8a29e]" />
            <input
              type="text"
              value={search}
              onChange={(e) => onSearch(e.target.value)}
              placeholder="Filter by AWB, customer, brand, or city…"
              className="w-full rounded-[4px] border border-[#d6d2c8] bg-white py-1.5 pl-8 pr-3 text-[12px] text-[#1c1917] placeholder-[#a8a29e]"
            />
          </div>
          <select
            value={languageFilter}
            onChange={(e) => onLanguageFilter(e.target.value)}
            className="rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] text-[#44403c]"
          >
            <option value="ALL">Language: All</option>
            <option value="en">English (EN)</option>
            <option value="hi">Hindi (HI)</option>
            <option value="hinglish">Hinglish (HI-EN)</option>
            <option value="ta">Tamil (TA)</option>
          </select>
          <select
            value={reasonFilter}
            onChange={(e) => onReasonFilter(e.target.value)}
            className="rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1.5 text-[12px] text-[#44403c]"
          >
            <option value="ALL">Reason: All</option>
            <option value="CUSTOMER_NOT_REACHABLE">Unreachable</option>
            <option value="ADDRESS_ISSUE">Bad address</option>
            <option value="FUTURE_DELIVERY_REQUESTED">Future date</option>
            <option value="CUSTOMER_REFUSED">Refused</option>
            <option value="COD_NOT_READY">No cash</option>
          </select>
        </div>

        {/* Dense Operational Ledger Table */}
        <div className="overflow-x-auto">
          <table className="min-w-full border-collapse text-left text-[12px]">
            <thead>
              <tr className="border-b border-[#dedad0] bg-[#faf9f6] text-[10px] font-semibold uppercase tracking-[0.06em] text-[#78716c]">
                <th className="px-4 py-2.5">AWB / COD</th>
                <th className="px-4 py-2.5">Customer</th>
                <th className="px-4 py-2.5">Brand</th>
                <th className="px-4 py-2.5">Reason</th>
                <th className="px-4 py-2.5">Lang</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">Outcome</th>
                <th className="px-4 py-2.5">Updated</th>
                <th className="px-4 py-2.5 text-right" />
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0ede6]">
              {loading ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-[#78716c]">
                    Loading shipments…
                  </td>
                </tr>
              ) : shipments.length === 0 ? (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-[#78716c]">
                    No shipments match these filters.
                  </td>
                </tr>
              ) : (
                shipments.map((row) => (
                  <tr
                    key={row.awb}
                    onClick={() => (row.conversation_id ? onOpenShipment(row) : undefined)}
                    className={`transition hover:bg-[#faf9f6] ${
                      row.conversation_id ? 'cursor-pointer' : ''
                    }`}
                  >
                    <td className="px-4 py-2.5">
                      <div className="font-mono text-[12px] font-medium text-[#1c1917]">
                        {row.awb}
                      </div>
                      <div className="num font-mono text-[10px] text-[#78716c]">
                        ₹{row.cod_amount} · {row.city || '—'}
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="font-medium text-[#292524]">{row.customer_name}</div>
                      <div className="font-mono text-[10px] text-[#a8a29e]">
                        {row.customer_phone_masked}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 text-[#57534e]">{row.brand}</td>
                    <td className="px-4 py-2.5">
                      <div className="text-[#292524]">{formatLabel(row.ndr_reason)}</div>
                      {row.courier_remark && (
                        <div
                          className="max-w-[180px] truncate text-[11px] text-[#a8a29e]"
                          title={row.courier_remark}
                        >
                          {row.courier_remark}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge value={row.language} kind="language" />
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-col items-start gap-0.5">
                        <StatusBadge value={row.conversation_status} />
                        {row.human_takeover && (
                          <span className="font-mono text-[10px] font-medium text-[#c2410c]">
                            desk override
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge value={row.resolution_status} />
                    </td>
                    <td className="num whitespace-nowrap px-4 py-2.5 font-mono text-[11px] text-[#78716c]">
                      {new Date(row.last_activity_at).toLocaleString([], {
                        month: 'short',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </td>
                    <td
                      className="px-4 py-2.5 text-right"
                      onClick={(e) => e.stopPropagation()}
                    >
                      {row.conversation_id ? (
                        <button
                          onClick={() => onOpenShipment(row)}
                          className="rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1 text-[11px] font-medium text-[#292524] hover:bg-[#f4f3ef]"
                        >
                          Open
                        </button>
                      ) : (
                        <button
                          onClick={() => onStartChat(row.awb)}
                          className="rounded-[4px] bg-[#1c1917] px-2.5 py-1 text-[11px] font-medium text-white hover:bg-[#292524]"
                        >
                          Message
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
