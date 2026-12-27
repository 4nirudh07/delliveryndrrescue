import type { ReactNode } from 'react'
import { RefreshCw } from 'lucide-react'

export type NavTab = 'overview' | 'shipments' | 'workspace' | 'chat' | 'brands' | 'eval'

interface LayoutProps {
  activeTab: NavTab
  onTabChange: (tab: NavTab) => void
  onSync: () => void
  syncing: boolean
  pendingEscalations: number
  apiOnline: boolean
  children: ReactNode
}

const NAV_ITEMS: { id: NavTab; label: string }[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'shipments', label: 'Shipments' },
  { id: 'workspace', label: 'Desk' },
  { id: 'chat', label: 'Customer Chat' },
  { id: 'brands', label: 'Brands' },
  { id: 'eval', label: 'Benchmarks' },
]

export function Layout({
  activeTab,
  onTabChange,
  onSync,
  syncing,
  pendingEscalations,
  apiOnline,
  children,
}: LayoutProps) {
  const isFullBleed = activeTab === 'workspace' || activeTab === 'chat'

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-[#f4f3ef] text-[#1c1917]">
      {/* Compact single-row top utility bar */}
      <header className="flex h-13 shrink-0 items-center justify-between border-b border-[#dedad0] bg-white px-5" style={{ height: 52 }}>
        <div className="flex h-full items-center gap-7">
          {/* Custom understated wordmark */}
          <button
            onClick={() => onTabChange('overview')}
            className="flex items-center gap-2 focus:outline-none"
          >
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">
              <rect x="1" y="1" width="16" height="16" rx="2.5" fill="#1c1917" />
              <path d="M4.5 5.5h4.2c2.1 0 3.6 1.4 3.6 3.5s-1.5 3.5-3.6 3.5H4.5V5.5Z" stroke="#fafaf9" strokeWidth="1.5" />
              <rect x="12.5" y="10.8" width="2" height="2" fill="#ea580c" />
            </svg>
            <span className="text-[14px] font-semibold tracking-[-0.02em] text-[#1c1917]">
              dellivery
            </span>
            <span className="hidden border-l border-[#e5e2da] pl-2 font-mono text-[10px] font-medium uppercase tracking-[0.06em] text-[#78716c] sm:inline">
              NDR Desk
            </span>
          </button>

          {/* Navigation tabs with bottom hairline indicator */}
          <nav className="flex h-full items-stretch gap-1">
            {NAV_ITEMS.map(({ id, label }) => {
              const active = activeTab === id
              return (
                <button
                  key={id}
                  onClick={() => onTabChange(id)}
                  className={`relative flex items-center gap-1.5 px-3 text-[13px] transition-colors ${
                    active
                      ? 'font-semibold text-[#1c1917]'
                      : 'font-medium text-[#6b675f] hover:text-[#1c1917]'
                  }`}
                >
                  {label}
                  {id === 'workspace' && pendingEscalations > 0 && (
                    <span className="num rounded-[3px] bg-[#fff4ed] px-1.5 py-0 font-mono text-[10px] font-semibold leading-4 text-[#c2410c] ring-1 ring-inset ring-[#f5d0b5]">
                      {pendingEscalations}
                    </span>
                  )}
                  {active && (
                    <span className="absolute inset-x-2 bottom-0 h-[2px] bg-[#c2410c]" />
                  )}
                </button>
              )
            })}
          </nav>
        </div>

        {/* Right utility status */}
        <div className="flex items-center gap-4">
          <div className="hidden items-center gap-2 text-[11px] text-[#6b675f] md:flex">
            <span
              className={`h-1.5 w-1.5 rounded-full ${apiOnline ? 'bg-[#16a34a]' : 'bg-[#e11d48]'}`}
            />
            <span className="font-mono">{apiOnline ? 'TMS live' : 'Offline'}</span>
            <span className="text-[#d6d3cb]">/</span>
            <span className="font-mono">30 rpm</span>
          </div>

          <button
            onClick={onSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 rounded-[4px] border border-[#d6d2c8] bg-white px-2.5 py-1 text-[12px] font-medium text-[#1c1917] transition hover:bg-[#f7f6f2] active:bg-[#efede6] disabled:opacity-50"
          >
            <RefreshCw className={`h-3 w-3 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing…' : 'Sync NDRs'}
          </button>
        </div>
      </header>

      {/* Main canvas */}
      <main
        className={`flex-1 ${
          isFullBleed ? 'overflow-hidden p-0' : 'overflow-y-auto px-6 py-6'
        }`}
      >
        {isFullBleed ? (
          children
        ) : (
          <div className="mx-auto max-w-[1360px]">{children}</div>
        )}
      </main>
    </div>
  )
}
