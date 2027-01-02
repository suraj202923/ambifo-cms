import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Building2, FileUp, Plus, Search, UserRound, X } from 'lucide-react'
import { billingApi, customerApi, documentApi } from '../../api'
import type { BillingCustomer, BillingCustomerCreate, Customer } from '../../api/types'
import {
  Badge,
  Button,
  EmptyState,
  Field,
  PageHead,
  Panel,
  PanelTitle,
  Spinner,
  inputCls,
  selectCls,
} from '../../components/ui'

type FormState = BillingCustomerCreate & { doc_file: File | null }

const GST_TREATMENTS = [
  'Registered Business - Regular',
  'Registered Business - Composition',
  'Unregistered Business',
  'Consumer',
  'Overseas',
  'Special Economic Zone',
  'Deemed Export',
]

const PLACE_OF_SUPPLY = [
  'Andhra Pradesh',
  'Delhi',
  'Gujarat',
  'Karnataka',
  'Kerala',
  'Maharashtra',
  'Tamil Nadu',
  'Telangana',
  'Uttar Pradesh',
  'West Bengal',
  'Other',
]

const TAX_PREFERENCES = ['Taxable', 'Tax Exempt', 'Non-GST Supply']
const PAYMENT_TERMS = ['Due on receipt', 'Net 15', 'Net 30', 'Net 45', 'Net 60']

const EMPTY: FormState = {
  customer_id: 0,
  company_name: '',
  billing_contact_name: '',
  billing_email: '',
  billing_phone: '',
  gst_treatment: '',
  place_of_supply: '',
  pan: '',
  tax_preference: 'Taxable',
  payment_terms: 'Net 30',
  status: 'active',
  currency: 'USD',
  billing_cycle: 'monthly',
  payment_method: 'bank_transfer',
  invoice_delivery: 'email',
  po_required: false,
  tax_rate: 0,
  credit_limit: 0,
  notes: '',
  doc_file: null,
}

function fromOpportunity(c: Customer): FormState {
  return {
    ...EMPTY,
    customer_id: c.id,
    company_name: c.account_name || c.customer_name,
    billing_contact_name: c.customer_name,
    billing_email: c.email || '',
    billing_phone: c.phone || '',
    place_of_supply: c.city || '',
    notes: c.comment || '',
  }
}

function fromBilling(b: BillingCustomer): FormState {
  return {
    ...EMPTY,
    customer_id: b.customer_id,
    company_name: b.company_name || b.customer_name || '',
    billing_contact_name: b.billing_contact_name || b.customer_name || '',
    billing_email: b.billing_email || b.customer_email || '',
    billing_phone: b.billing_phone || '',
    gst_treatment: b.gst_treatment || '',
    place_of_supply: b.place_of_supply || b.state || '',
    pan: b.pan || '',
    tax_preference: b.tax_preference || 'Taxable',
    payment_terms: b.payment_terms || 'Net 30',
    status: b.status || 'active',
    currency: b.currency || 'USD',
    billing_cycle: b.billing_cycle || 'monthly',
    payment_method: b.payment_method || 'bank_transfer',
    invoice_delivery: b.invoice_delivery || 'email',
    po_required: b.po_required || false,
    tax_rate: b.tax_rate ?? 0,
    credit_limit: b.credit_limit ?? 0,
    notes: b.notes || '',
  }
}

export default function QuotesPage() {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [form, setForm] = useState<FormState>(EMPTY)
  const [error, setError] = useState<string | null>(null)

  const customersQ = useQuery({ queryKey: ['customers', 'sales'], queryFn: () => customerApi.list({ limit: 1000 }) })
  const billingQ = useQuery({ queryKey: ['billing-customers', 'sales'], queryFn: () => billingApi.customers() })

  const billingByCustomer = useMemo(() => {
    const m = new Map<number, BillingCustomer>()
    for (const b of billingQ.data ?? []) m.set(b.customer_id, b)
    return m
  }, [billingQ.data])

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    const rows = customersQ.data ?? []
    if (!q) return rows
    return rows.filter((c) =>
      [c.customer_name, c.account_name, c.email, c.opportunity_id, c.city]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(q)),
    )
  }, [customersQ.data, search])

  const save = useMutation({
    mutationFn: async () => {
      if (!form.customer_id) throw new Error('Select an opportunity/customer')
      const { doc_file, ...payload } = form
      const normalized: BillingCustomerCreate = {
        ...payload,
        company_name: payload.company_name?.trim() || null,
        billing_contact_name: payload.billing_contact_name?.trim() || null,
        billing_email: payload.billing_email?.trim() || null,
        billing_phone: payload.billing_phone?.trim() || null,
        gst_treatment: payload.gst_treatment?.trim() || null,
        place_of_supply: payload.place_of_supply?.trim() || null,
        pan: payload.pan?.trim() || null,
        tax_preference: payload.tax_preference?.trim() || null,
        notes: payload.notes?.trim() || null,
      }
      const existing = billingByCustomer.get(form.customer_id)
      const saved = existing
        ? await billingApi.updateCustomer(existing.id, (({ customer_id: _cid, ...rest }) => rest)(normalized))
        : await billingApi.createCustomer(normalized)
      if (doc_file) {
        await documentApi.upload(form.customer_id, doc_file, 'Sales customer document', 'billing')
      }
      return saved
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-customers'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      qc.invalidateQueries({ queryKey: ['customer-documents'] })
      setOpen(false)
      setForm(EMPTY)
      setError(null)
    },
    onError: (e: Error) => setError(e.message),
  })

  function openFor(c: Customer) {
    setError(null)
    setForm(billingByCustomer.get(c.id) ? fromBilling(billingByCustomer.get(c.id)!) : fromOpportunity(c))
    setOpen(true)
  }

  function set<K extends keyof FormState>(key: K, value: FormState[K]) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  return (
    <div>
      <PageHead
        title="Quotes"
        subtitle="Add sales customers from opportunities with billing/tax details."
        actions={<Button icon={<Plus size={16} />} onClick={() => { setError(null); setForm(EMPTY); setOpen(true) }}>Add customer</Button>}
      />

      <Panel>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <PanelTitle>Opportunity customers</PanelTitle>
          <div className="relative min-w-[240px]">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input className={`${inputCls} pl-9`} placeholder="Search opportunity..." value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
        </div>

        {customersQ.isLoading || billingQ.isLoading ? (
          <Spinner label="Loading customers..." />
        ) : filtered.length === 0 ? (
          <EmptyState message="No opportunities found" />
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50">
                <tr className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  <th className="px-4 py-3">Opportunity</th>
                  <th className="px-4 py-3">Contact</th>
                  <th className="px-4 py-3">GST / Tax</th>
                  <th className="px-4 py-3">Payment terms</th>
                  <th className="px-4 py-3">Billing</th>
                  <th className="px-4 py-3"></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {filtered.map((c) => {
                  const b = billingByCustomer.get(c.id)
                  return (
                    <tr key={c.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-navy-900">{c.customer_name}</div>
                        <div className="text-xs text-slate-500">{c.account_name || c.opportunity_id || '—'}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        <div>{c.email}</div>
                        <div className="text-xs text-slate-500">{c.phone || '—'}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        <div>{b?.gst_treatment || '—'}</div>
                        <div className="text-xs text-slate-500">{b?.place_of_supply ? `Supply: ${b.place_of_supply}` : b?.pan ? `PAN: ${b.pan}` : '—'}</div>
                      </td>
                      <td className="px-4 py-3 text-slate-700">{b?.payment_terms || '—'}</td>
                      <td className="px-4 py-3">
                        {b ? <Badge tone="green">Billing profile</Badge> : <Badge tone="neutral">Not added</Badge>}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button variant="secondary" className="!px-3 !py-1.5 !text-xs" onClick={() => openFor(c)}>{b ? 'Edit' : 'Add'}</Button>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-navy-900/40 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="relative flex h-full w-full max-w-2xl flex-col border-l border-slate-200 bg-white shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h2 className="font-display text-lg font-bold text-navy-900">Add sales customer</h2>
                <p className="text-xs text-slate-400">From opportunity, with GST/tax/payment details and document.</p>
              </div>
              <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" onClick={() => setOpen(false)}><X size={18} /></button>
            </div>

            <form className="flex min-h-0 flex-1 flex-col" onSubmit={(e) => { e.preventDefault(); setError(null); save.mutate() }}>
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4">
                <Field label="Opportunity / Customer *">
                  <select className={selectCls} value={form.customer_id || ''} onChange={(e) => {
                    const id = Number(e.target.value)
                    const c = (customersQ.data ?? []).find((x) => x.id === id)
                    if (c) openFor(c)
                    else set('customer_id', 0)
                  }} required>
                    <option value="">Select opportunity...</option>
                    {(customersQ.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}{c.account_name ? ` — ${c.account_name}` : ''}</option>)}
                  </select>
                </Field>

                <section className="space-y-3 rounded-xl border border-slate-200 p-4">
                  <div className="flex items-center gap-2 font-display text-xs font-bold uppercase tracking-wide text-navy-900"><Building2 size={14} className="text-brand-teal" /> Customer details</div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Company name"><input className={inputCls} value={form.company_name ?? ''} onChange={(e) => set('company_name', e.target.value)} /></Field>
                    <Field label="Contact person"><input className={inputCls} value={form.billing_contact_name ?? ''} onChange={(e) => set('billing_contact_name', e.target.value)} /></Field>
                    <Field label="Email"><input type="email" className={inputCls} value={form.billing_email ?? ''} onChange={(e) => set('billing_email', e.target.value)} /></Field>
                    <Field label="Phone"><input className={inputCls} value={form.billing_phone ?? ''} onChange={(e) => set('billing_phone', e.target.value)} /></Field>
                  </div>
                </section>

                <section className="space-y-3 rounded-xl border border-slate-200 p-4">
                  <div className="flex items-center gap-2 font-display text-xs font-bold uppercase tracking-wide text-navy-900"><UserRound size={14} className="text-brand-teal" /> Tax & payment</div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="GST treatment">
                      <select className={selectCls} value={form.gst_treatment ?? ''} onChange={(e) => set('gst_treatment', e.target.value)}>
                        <option value="">Select GST treatment</option>
                        {GST_TREATMENTS.map((v) => <option key={v} value={v}>{v}</option>)}
                      </select>
                    </Field>
                    <Field label="Place of supply">
                      <select className={selectCls} value={form.place_of_supply ?? ''} onChange={(e) => set('place_of_supply', e.target.value)}>
                        <option value="">Select place of supply</option>
                        {PLACE_OF_SUPPLY.map((v) => <option key={v} value={v}>{v}</option>)}
                      </select>
                    </Field>
                    <Field label="PAN"><input className={inputCls} value={form.pan ?? ''} onChange={(e) => set('pan', e.target.value.toUpperCase())} placeholder="ABCDE1234F" /></Field>
                    <Field label="Tax preference">
                      <select className={selectCls} value={form.tax_preference ?? ''} onChange={(e) => set('tax_preference', e.target.value)}>
                        {TAX_PREFERENCES.map((v) => <option key={v} value={v}>{v}</option>)}
                      </select>
                    </Field>
                    <Field label="Payment terms">
                      <select className={selectCls} value={form.payment_terms ?? ''} onChange={(e) => set('payment_terms', e.target.value)}>
                        {PAYMENT_TERMS.map((v) => <option key={v} value={v}>{v}</option>)}
                      </select>
                    </Field>
                    <Field label="Tax rate (%)"><input type="number" min="0" step="0.01" className={inputCls} value={form.tax_rate ?? 0} onChange={(e) => set('tax_rate', Number(e.target.value) || 0)} /></Field>
                  </div>
                </section>

                <section className="space-y-3 rounded-xl border border-slate-200 p-4">
                  <div className="flex items-center gap-2 font-display text-xs font-bold uppercase tracking-wide text-navy-900"><FileUp size={14} className="text-brand-teal" /> Document upload</div>
                  <Field label="Upload document (optional)">
                    <input type="file" className={inputCls} onChange={(e) => set('doc_file', e.target.files?.[0] ?? null)} />
                  </Field>
                  {form.doc_file && <div className="text-xs text-slate-500">Selected: {form.doc_file.name}</div>}
                </section>

                <Field label="Notes"><textarea className={`${inputCls} min-h-[80px]`} value={form.notes ?? ''} onChange={(e) => set('notes', e.target.value)} /></Field>

                {error && <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">{error}</div>}
              </div>

              <div className="flex items-center gap-2 border-t border-slate-100 px-5 py-4">
                <Button type="submit" disabled={save.isPending}>{save.isPending ? 'Saving...' : billingByCustomer.get(form.customer_id) ? 'Save customer' : 'Add customer'}</Button>
                <Button type="button" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
