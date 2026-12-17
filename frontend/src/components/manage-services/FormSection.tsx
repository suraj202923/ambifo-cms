import type { ReactNode } from 'react'

interface FormSectionProps {
  title: string
  subtitle?: string
  children: ReactNode
}

export default function FormSection({ title, subtitle, children }: FormSectionProps) {
  return (
    <section className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
      <h3 className="font-display text-xs font-bold uppercase tracking-wide text-navy-900">{title}</h3>
      {subtitle && <p className="mt-1 text-xs text-slate-500">{subtitle}</p>}
      <div className="mt-4 grid gap-4 sm:grid-cols-2">{children}</div>
    </section>
  )
}
