import type { EvalResults } from '../types'
import { formatLabel } from './StatusBadge'

interface Props {
  results: EvalResults | null
}

export function EvalView({ results }: Props) {
  if (!results || !results.available) {
    return (
      <div className="border border-[#dedad0] bg-white p-10 text-center text-[13px] text-[#78716c]">
        {results?.message || 'Run backend/tests/run_eval_harness.py to generate benchmark results.'}
      </div>
    )
  }

  const actionRows = Object.entries(results.by_action || {}).map(([name, val]) => ({
    name: formatLabel(name),
    passed: val.passed,
    total: val.total,
    pct: val.total ? Math.round((val.passed / val.total) * 100) : 0,
  }))

  const langRows = Object.entries(results.by_language || {}).map(([name, val]) => ({
    lang: name.toUpperCase(),
    outcomePct: val.total ? ((val.outcome_passed / val.total) * 100).toFixed(1) : '0.0',
    langPct: val.total ? ((val.lang_passed / val.total) * 100).toFixed(1) : '0.0',
    total: val.total,
  }))

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1c1917]">
            Evaluation benchmarks
          </h1>
          <p className="mt-0.5 text-[12px] text-[#6b675f]">
            <span className="num font-mono">{results.total_conversations}</span> pilot-pack conversations
            {results.generated_at ? ` · last run ${new Date(results.generated_at).toLocaleString()}` : ''}
          </p>
        </div>
      </div>

      {/* Scorecard Strip */}
      <section className="grid grid-cols-2 divide-x divide-y divide-[#ece9e1] border border-[#dedad0] bg-white lg:grid-cols-4 lg:divide-y-0">
        <div className="p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
            Outcome accuracy
          </div>
          <div className="num mt-2 text-[28px] font-semibold leading-none tracking-[-0.03em] text-[#166534]">
            {results.outcome_accuracy_pct}%
          </div>
          <div className="num mt-2 font-mono text-[11px] text-[#78716c]">
            {results.outcome_passed} / {results.total_conversations} passed
          </div>
        </div>

        <div className="p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
            Language detection
          </div>
          <div className="num mt-2 text-[28px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
            {results.language_accuracy_pct}%
          </div>
          <div className="num mt-2 font-mono text-[11px] text-[#78716c]">
            {results.language_passed} / {results.total_conversations} exact
          </div>
        </div>

        <div className="p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
            Bad pincode guard
          </div>
          <div className="num mt-2 text-[28px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
            {results.pincode_reject_passed}/{results.pincode_reject_total}
          </div>
          <div className="mt-2 font-mono text-[11px] text-[#78716c]">
            blocked pre-write
          </div>
        </div>

        <div className="p-5">
          <div className="text-[11px] font-medium uppercase tracking-[0.05em] text-[#78716c]">
            Cost / rescued
          </div>
          <div className="num mt-2 text-[28px] font-semibold leading-none tracking-[-0.03em] text-[#1c1917]">
            ₹{results.cost_per_rescued_inr}
          </div>
          <div className="mt-2 font-mono text-[11px] text-[#166534]">
            target ≤ ₹10.00
          </div>
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Action Pass Rates Table */}
        <section className="border border-[#dedad0] bg-white lg:col-span-6">
          <div className="border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">By gold outcome</h2>
          </div>
          <div className="divide-y divide-[#f0ede6]">
            {actionRows.map((row) => (
              <div key={row.name} className="grid grid-cols-12 items-center gap-3 px-5 py-2.5 text-[12px]">
                <div className="col-span-4 font-medium text-[#292524]">{row.name}</div>
                <div className="col-span-5 h-1.5 bg-[#f0ede6]">
                  <div
                    className={`h-full ${row.pct === 100 ? 'bg-[#166534]' : 'bg-[#c2410c]'}`}
                    style={{ width: `${row.pct}%` }}
                  />
                </div>
                <div className="num col-span-3 text-right font-mono text-[11px] text-[#57534e]">
                  {row.passed}/{row.total} ({row.pct}%)
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Language Matrix + Safety Counters */}
        <section className="flex flex-col border border-[#dedad0] bg-white lg:col-span-6">
          <div className="border-b border-[#ece9e1] px-5 py-3.5">
            <h2 className="text-[13px] font-semibold text-[#1c1917]">By language</h2>
          </div>
          <table className="min-w-full border-collapse text-[12px]">
            <thead>
              <tr className="border-b border-[#ece9e1] bg-[#faf9f6] text-[10px] font-semibold uppercase tracking-[0.06em] text-[#78716c]">
                <th className="px-5 py-2.5 text-left">Language</th>
                <th className="px-5 py-2.5 text-right">Cases</th>
                <th className="px-5 py-2.5 text-right">Outcome</th>
                <th className="px-5 py-2.5 text-right">Detection</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#f0ede6]">
              {langRows.map((r) => (
                <tr key={r.lang}>
                  <td className="px-5 py-2.5 font-mono text-[12px] font-medium text-[#1c1917]">
                    {r.lang}
                  </td>
                  <td className="num px-5 py-2.5 text-right font-mono text-[#6b675f]">{r.total}</td>
                  <td className="num px-5 py-2.5 text-right font-mono font-medium text-[#166534]">
                    {r.outcomePct}%
                  </td>
                  <td className="num px-5 py-2.5 text-right font-mono text-[#44403c]">
                    {r.langPct}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="mt-auto grid grid-cols-3 divide-x divide-[#ece9e1] border-t border-[#ece9e1] bg-[#faf9f6] text-center">
            <div className="px-4 py-3.5">
              <div className="text-[10px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                False writes
              </div>
              <div className="num mt-1 font-mono text-[18px] font-semibold text-[#166534]">
                {results.false_writebacks}
              </div>
            </div>
            <div className="px-4 py-3.5">
              <div className="text-[10px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                Duplicates
              </div>
              <div className="num mt-1 font-mono text-[18px] font-semibold text-[#166534]">
                {results.duplicate_operations}
              </div>
            </div>
            <div className="px-4 py-3.5">
              <div className="text-[10px] font-semibold uppercase tracking-[0.05em] text-[#78716c]">
                Bad promises
              </div>
              <div className="num mt-1 font-mono text-[18px] font-semibold text-[#166534]">
                {results.forbidden_promises}
              </div>
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
