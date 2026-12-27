interface Props {
  value: string | null | undefined
  kind?: 'status' | 'language' | 'reason' | 'writeback'
}

const DOT_COLOR: Record<string, string> = {
  RESOLVED: 'bg-[#166534]',
  RESCUED: 'bg-[#166534]',
  REATTEMPT_SCHEDULED: 'bg-[#166534]',
  ADDRESS_UPDATED: 'bg-[#166534]',
  PREPAID_REQUESTED: 'bg-[#0f766e]',
  CONFIRMED: 'bg-[#166534]',
  RTO_CONFIRMED: 'bg-[#9f1239]',
  REFUSED: 'bg-[#9f1239]',
  FAILED: 'bg-[#9f1239]',
  ESCALATED: 'bg-[#b45309]',
  HUMAN_ESCALATION: 'bg-[#b45309]',
  UNCERTAIN: 'bg-[#b45309]',
  AWAITING_CONFIRMATION: 'bg-[#1d4ed8]',
  COLLECTING_INFORMATION: 'bg-[#1d4ed8]',
  VALIDATING_INFORMATION: 'bg-[#1d4ed8]',
  WRITEBACK_PENDING: 'bg-[#1d4ed8]',
  AWAITING_CUSTOMER: 'bg-[#57534e]',
  CONTACTED: 'bg-[#57534e]',
  PENDING: 'bg-[#a8a29e]',
  NOT_STARTED: 'bg-[#a8a29e]',
  NONE: 'bg-[#a8a29e]',
  OPTED_OUT: 'bg-[#44403c]',
  CUSTOMER_OPTED_OUT: 'bg-[#44403c]',
  CLOSED: 'bg-[#44403c]',
}

const TEXT_COLOR: Record<string, string> = {
  RESOLVED: 'text-[#14532d]',
  RESCUED: 'text-[#14532d]',
  REATTEMPT_SCHEDULED: 'text-[#14532d]',
  ADDRESS_UPDATED: 'text-[#14532d]',
  PREPAID_REQUESTED: 'text-[#115e59]',
  CONFIRMED: 'text-[#14532d]',
  RTO_CONFIRMED: 'text-[#881337]',
  REFUSED: 'text-[#881337]',
  FAILED: 'text-[#881337]',
  ESCALATED: 'text-[#92400e]',
  HUMAN_ESCALATION: 'text-[#92400e]',
  UNCERTAIN: 'text-[#92400e]',
}

const SHORT_LABEL: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: 'Unreachable',
  ADDRESS_ISSUE: 'Wrong address',
  FUTURE_DELIVERY_REQUESTED: 'Later date',
  CUSTOMER_REFUSED: 'Refused',
  COD_NOT_READY: 'No cash',
  REATTEMPT_SCHEDULED: 'Re-attempt',
  ADDRESS_UPDATED: 'Address fixed',
  PREPAID_REQUESTED: 'Pay online',
  RTO_CONFIRMED: 'RTO',
  HUMAN_ESCALATION: 'Escalated',
  CUSTOMER_UNREACHABLE: 'No reply',
  CUSTOMER_OPTED_OUT: 'Unsubscribed',
  AWAITING_CONFIRMATION: 'Confirming',
  COLLECTING_INFORMATION: 'In progress',
  VALIDATING_INFORMATION: 'Checking',
  AWAITING_CUSTOMER: 'Waiting',
  WRITEBACK_PENDING: 'Updating',
  NOT_STARTED: 'New',
  OPTED_OUT: 'Unsubscribed',
  RESOLVED: 'Saved',
  CONFIRMED: 'Synced',
  UNCERTAIN: 'Pending',
  PENDING: 'New',
  CONTACTED: 'In progress',
}

const LANG_MAP: Record<string, { code: string; title: string }> = {
  en: { code: 'EN', title: 'English' },
  hi: { code: 'HI', title: 'Hindi' },
  hinglish: { code: 'HI-EN', title: 'Hinglish' },
  ta: { code: 'TA', title: 'Tamil' },
}

export function formatLabel(raw: string | null | undefined): string {
  if (!raw) return '—'
  if (SHORT_LABEL[raw.toUpperCase()]) return SHORT_LABEL[raw.toUpperCase()]
  return raw.replace(/_/g, ' ').toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase())
}

export function StatusBadge({ value, kind = 'status' }: Props) {
  if (!value) return <span className="text-xs text-[#a8a29e]">—</span>

  if (kind === 'language') {
    const info = LANG_MAP[value.toLowerCase()] || { code: value.toUpperCase(), title: value }
    return (
      <span
        title={info.title}
        className="inline-flex items-center rounded-[3px] border border-[#dedad0] bg-[#f7f6f2] px-1.5 py-0.5 font-mono text-[10px] font-medium tracking-wide text-[#44403c]"
      >
        {info.code}
      </span>
    )
  }

  const key = value.toUpperCase()
  const dot = DOT_COLOR[key] || 'bg-[#78716c]'
  const txt = TEXT_COLOR[key] || 'text-[#44403c]'

  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-[12px] font-medium ${txt}`}>
      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${dot}`} />
      {formatLabel(value)}
    </span>
  )
}
