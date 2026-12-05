import { Braces, Check } from 'lucide-react'

export const EMAIL_MACRO_GROUPS = [
  {
    label: 'Customer',
    macros: [
      'customer_name',
      'account_name',
      'designation',
      'email',
      'alternate_emails',
      'phone',
      'cloud',
      'main_page_address',
      'billing',
      'city',
      'aws_id',
      'aws_calculator_link',
      'opportunity_id',
      'segment',
      'deal_status',
      'comment',
      'next_action_planned',
    ],
  },
  {
    label: 'Lead',
    macros: ['lead_name', 'company', 'source', 'lead_status'],
  },
  {
    label: 'System',
    macros: ['today', 'meeting_availability_form_link', 'meeting_availability_expires_at'],
  },
  {
    label: 'Diagrams',
    macros: ['selected_diagrams_html'],
  },
]

export const EMAIL_MACROS = EMAIL_MACRO_GROUPS.flatMap((group) => group.macros)

export function EmailMacroPalette({
  onInsert,
  used = [],
}: {
  onInsert: (macro: string) => void
  used?: string[]
}) {
  const usedSet = new Set(used)

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
      <div className="mb-2 flex items-center gap-1.5 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
        <Braces size={12} className="text-brand-teal" />
        {EMAIL_MACROS.length} macros available
      </div>
      <div className="space-y-2.5">
        {EMAIL_MACRO_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="mb-1 text-[10px] font-bold tracking-widest text-slate-400 uppercase">{group.label}</div>
            <div className="flex flex-wrap gap-1.5">
              {group.macros.map((m) => {
                const isUsed = usedSet.has(m)
                return (
                  <button
                    key={m}
                    type="button"
                    className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1 font-mono text-[11px] transition-colors ${
                      isUsed
                        ? 'border-brand-teal/40 bg-brand-teal/10 text-brand-teal-dark'
                        : 'border-slate-200 bg-white text-slate-600 hover:border-brand-teal hover:bg-brand-teal/10 hover:text-brand-teal-dark'
                    }`}
                    title={`Insert {{${m}}}`}
                    onClick={() => onInsert(`{{${m}}}`)}
                  >
                    {isUsed && <Check size={10} />}
                    {`{{${m}}}`}
                  </button>
                )
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
