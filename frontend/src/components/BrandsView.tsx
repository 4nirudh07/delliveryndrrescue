import { useState } from 'react'
import type { BrandConfigItem, VoiceCallItem } from '../types'

interface Props {
  brands: BrandConfigItem[]
  voiceCalls: VoiceCallItem[]
  onUpdateBrand: (
    brand: string,
    payload: Partial<Omit<BrandConfigItem, 'brand' | 'updated_at'>>,
  ) => Promise<void>
}

const ALL_ACTIONS = ['reattempt', 'address', 'prepaid', 'rto']
const ALL_LANGS = ['en', 'hi', 'hinglish', 'ta']

export function BrandsView({ brands, voiceCalls, onUpdateBrand }: Props) {
  const [saving, setSaving] = useState<string | null>(null)

  const toggleAction = async (row: BrandConfigItem, action: string) => {
    const exists = row.allowed_actions.includes(action)
    const next = exists
      ? row.allowed_actions.filter((a) => a !== action)
      : [...row.allowed_actions, action]
    if (!next.length) return
    setSaving(row.brand)
    try {
      await onUpdateBrand(row.brand, {
        allowed_actions: next,
        ...(action === 'prepaid' ? { prepaid_enabled: !exists } : {}),
      })
    } finally {
      setSaving(null)
    }
  }

  const toggleLang = async (row: BrandConfigItem, lang: string) => {
    const exists = row.allowed_languages.includes(lang)
    const next = exists
      ? row.allowed_languages.filter((l) => l !== lang)
      : [...row.allowed_languages, lang]
    if (!next.length) return
    setSaving(row.brand)
    try {
      await onUpdateBrand(row.brand, { allowed_languages: next })
    } finally {
      setSaving(null)
    }
  }

  const changeTone = async (row: BrandConfigItem, tone: 'friendly' | 'formal' | 'concise') => {
    setSaving(row.brand)
    try {
      await onUpdateBrand(row.brand, { tone })
    } finally {
      setSaving(null)
    }
  }

  const toggleVoice = async (row: BrandConfigItem) => {
    setSaving(row.brand)
    try {
      await onUpdateBrand(row.brand, { voice_fallback_enabled: !row.voice_fallback_enabled })
    } finally {
      setSaving(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-[20px] font-semibold tracking-[-0.02em] text-[#1c1917]">
          Brand policies
        </h1>
        <p className="mt-0.5 text-[12px] text-[#6b675f]">
          Per-brand tone, permitted TMS actions, languages, and voice fallback settings
        </p>
      </div>

      <section className="overflow-x-auto border border-[#dedad0] bg-white">
        <table className="min-w-full border-collapse text-left text-[12px]">
          <thead>
            <tr className="border-b border-[#dedad0] bg-[#faf9f6] text-[10px] font-semibold uppercase tracking-[0.06em] text-[#78716c]">
              <th className="px-4 py-2.5">Brand</th>
              <th className="px-4 py-2.5">Tone</th>
              <th className="px-4 py-2.5">Allowed actions</th>
              <th className="px-4 py-2.5">Languages</th>
              <th className="px-4 py-2.5">Voice fallback</th>
              <th className="px-4 py-2.5 text-right">Reminder</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#f0ede6]">
            {brands.map((b) => (
              <tr key={b.brand} className={saving === b.brand ? 'opacity-60' : ''}>
                <td className="px-4 py-3 font-medium text-[#1c1917]">{b.brand}</td>
                <td className="px-4 py-3">
                  <select
                    value={b.tone}
                    onChange={(e) =>
                      changeTone(b, e.target.value as 'friendly' | 'formal' | 'concise')
                    }
                    className="rounded-[4px] border border-[#d6d2c8] bg-white px-2 py-1 text-[11.5px] text-[#292524]"
                  >
                    <option value="friendly">friendly</option>
                    <option value="formal">formal</option>
                    <option value="concise">concise</option>
                  </select>
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {ALL_ACTIONS.map((a) => {
                      const on = b.allowed_actions.includes(a)
                      return (
                        <button
                          key={a}
                          onClick={() => toggleAction(b, a)}
                          className={`rounded-[3px] border px-2 py-0.5 font-mono text-[10.5px] transition ${
                            on
                              ? 'border-[#1c1917] bg-[#1c1917] text-white'
                              : 'border-[#dedad0] bg-[#faf9f6] text-[#78716c] hover:border-[#a8a29e]'
                          }`}
                        >
                          {a}
                        </button>
                      )
                    })}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-wrap gap-1">
                    {ALL_LANGS.map((l) => {
                      const on = b.allowed_languages.includes(l)
                      return (
                        <button
                          key={l}
                          onClick={() => toggleLang(b, l)}
                          className={`rounded-[3px] border px-1.5 py-0.5 font-mono text-[10px] uppercase transition ${
                            on
                              ? 'border-[#c2410c] bg-[#fff4ed] text-[#9a3412]'
                              : 'border-[#dedad0] bg-[#faf9f6] text-[#a8a29e]'
                          }`}
                        >
                          {l === 'hinglish' ? 'hi-en' : l}
                        </button>
                      )
                    })}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <button
                    onClick={() => toggleVoice(b)}
                    className={`rounded-[3px] border px-2 py-0.5 font-mono text-[10.5px] ${
                      b.voice_fallback_enabled
                        ? 'border-[#bbf7d0] bg-[#effaf3] text-[#166534]'
                        : 'border-[#dedad0] bg-[#faf9f6] text-[#78716c]'
                    }`}
                  >
                    {b.voice_fallback_enabled ? 'on' : 'off'}
                  </button>
                </td>
                <td className="num px-4 py-3 text-right font-mono text-[11px] text-[#6b675f]">
                  {b.reminder_delay_minutes}m
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {/* Outbound Voice Call Log */}
      <section className="border border-[#dedad0] bg-white">
        <div className="flex items-center justify-between border-b border-[#ece9e1] px-4 py-3">
          <h2 className="text-[13px] font-semibold text-[#1c1917]">
            Outbound voice fallback log
          </h2>
          <span className="font-mono text-[11px] text-[#78716c]">
            {voiceCalls.length} calls
          </span>
        </div>
        {voiceCalls.length === 0 ? (
          <div className="px-4 py-8 text-center text-[12px] text-[#78716c]">
            No voice calls triggered yet. Trigger one from Desk or wait for silent-reminder escalation.
          </div>
        ) : (
          <div className="divide-y divide-[#f0ede6]">
            {voiceCalls.map((vc) => (
              <div key={vc.id} className="grid grid-cols-12 items-start gap-3 px-4 py-3 text-[12px]">
                <div className="col-span-3">
                  <div className="font-mono font-medium text-[#1c1917]">{vc.awb}</div>
                  <div className="font-mono text-[10px] text-[#78716c]">
                    {vc.phone_masked} · {vc.provider}
                  </div>
                </div>
                <div className="col-span-2">
                  <span className="rounded-[3px] border border-[#dedad0] bg-[#faf9f6] px-1.5 py-0.5 font-mono text-[10px] text-[#44403c]">
                    {vc.status}
                  </span>
                </div>
                <div className="col-span-5 text-[11.5px] text-[#57534e]">{vc.script_text}</div>
                <div className="num col-span-2 text-right font-mono text-[10.5px] text-[#a8a29e]">
                  {new Date(vc.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
