import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Building2,
  Check,
  CreditCard,
  Mail,
  MapPin,
  Pencil,
  Phone,
  Plus,
  Receipt,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { billingApi } from '../api'
import type { BillingCustomer, BillingCustomerCreate, BillingCustomerUpdate } from '../api/types'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../components/ui'

function useDebounced<T>(value: T, ms = 300) {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return debounced
}

function money(n: number) {
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 0,
  }).format(n)
}

function fmtDate(s: string | null) {
  if (!s) return '—'
  return new Date(s).toLocaleDateString()
}

const EMPTY_FORM: BillingCustomerCreate = {
  customer_id: 0,
  company_name: '',
  billing_email: '',
  billing_phone: '',
  address_line1: '',
  address_line2: '',
  city: '',
  state: '',
  postal_code: '',
  country: '',
  tax_id: '',
  payment_terms: 'Net 30',
  currency: 'USD',
  po_required: false,
  notes: '',
}

function billingToForm(bc: BillingCustomer): BillingCustomerCreate {
  return {
    customer_id: bc.customer_id,
    company_name: bc.company_name ?? '',
    billing_email: bc.billing_email ?? '',
    billing_phone: bc.billing_phone ?? '',
    address_line1: bc.address_line1 ?? '',
    address_line2: bc.address_line2 ?? '',
    city: bc.city ?? '',
    state: bc.state ?? '',
    postal_code: bc.postal_code ?? '',
    country: bc.country ?? '',
    tax_id: bc.tax_id ?? '',
    payment_terms: bc.payment_terms || 'Net 30',
    currency: bc.currency || 'USD',
    po_required: bc.po_required,
    notes: bc.notes ?? '',
  }
}

type Drawer = { mode: 'view' | 'edit' | 'create'; billing: BillingCustomer | null }

export default function BillingPage() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const debounced = useDebounced(search)
  const [drawer, setDrawer] = useState<Drawer | null>(null)
  const [form, setForm] = useState<BillingCustomerCreate>(EMPTY_FORM)
  const [confirmDelete, setConfirmDelete] = useState<BillingCustomer | null>(null)

  const listQuery = useQuery({
    queryKey: ['billing-customers', debounced],
    queryFn: () => billingApi.customers(debounced),
  })
  const statsQuery = useQuery({ queryKey: ['billing-stats'], queryFn: billingApi.stats })
  const availableQuery = useQuery({
    queryKey: ['billing-available-customers'],
    queryFn: billingApi.availableCustomers,
    enabled: drawer?.mode === 'create',
  })

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ['billing-customers'] })
    qc.invalidateQueries({ queryKey: ['billing-stats'] })
    qc.invalidateQueries({ queryKey: ['billing-available-customers'] })
    qc.invalidateQueries({ queryKey: ['billing-subscriptions'] })
    qc.invalidateQueries({ queryKey: ['billing-invoices'] })
  }

  const createMutation = useMutation({
    mutationFn: (payload: BillingCustomerCreate) => billingApi.createCustomer(payload),
    onSuccess: () => {
      invalidate()
      setDrawer(null)
    },
  })
  const updateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: BillingCustomerUpdate }) =>
      billingApi.updateCustomer(id, payload),
    onSuccess: () => {
      invalidate()
      setDrawer(null)
    },
  })
  const deleteMutation = useMutation({
    mutationFn: (id: number) => billingApi.deleteCustomer(id),
    onSuccess: () => {
      invalidate()
      setConfirmDelete(null)
      setDrawer(null)
    },
  })

  function openCreate() {
    setForm(EMPTY_FORM)
    setDrawer({ mode: 'create', billing: null })
  }
  function openView(bc: BillingCustomer) {
    setDrawer({ mode: 'view', billing: bc })
  }
  function openEdit(bc: BillingCustomer) {
    setForm(billingToForm(bc))
    setDrawer({ mode: 'edit', billing: bc })
  }

  function submit(e: React.FormEvent) {
    e.preventDefault()
    const normalized: BillingCustomerCreate = {
      ...form,
      billing_email: form.billing_email?.trim() ? form.billing_email.trim() : null,
    }
    if (drawer?.mode === 'create') {
      if (!normalized.customer_id) return
      createMutation.mutate(normalized)
    } else if (drawer?.mode === 'edit' && drawer.billing) {
      const { customer_id: _customerId, ...rest } = normalized
      void _customerId
      updateMutation.mutate({ id: drawer.billing.id, payload: rest })
    }
  }

  const set = <K extends keyof BillingCustomerCreate>(key: K, value: BillingCustomerCreate[K]) =>
    setForm((f) => ({ ...f, [key]: value }))

  const stats = statsQuery.data
  const items = listQuery.data ?? []
  const saving = createMutation.isPending || updateMutation.isPending
  const error = createMutation.error || updateMutation.error

  const kpis = useMemo(
    () => [
      { label: 'Billing profiles', value: stats?.billing_customers ?? 0, icon: Building2 },
      { label: 'Active subscriptions', value: stats?.active_subscriptions ?? 0, icon: Receipt },
      { label: 'Outstanding', value: money(stats?.outstanding_total ?? 0), icon: CreditCard },
      { label: 'Paid', value: money(stats?.paid_total ?? 0), icon: Check },
    ],
    [stats],
  )

  return (
    <div>
      <PageHead
        title="Billing Customers"
        subtitle="Billing profiles linked to your opportunities and customers."
        actions={
          <Button icon={<Plus size={16} />} onClick={openCreate}>
            New billing profile
          </Button>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {kpis.map((k) => (
          <div key={k.label} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">
                {k.label}
              </span>
              <k.icon size={16} className="text-brand-teal" />
            </div>
            <div className="mt-1.5 font-display text-2xl font-bold text-navy-900">{k.value}</div>
          </div>
        ))}
      </div>

      <Panel className="p-0">
        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-5 py-3.5">
          <div className="relative min-w-[220px] flex-1">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              className={`${inputCls} pl-9`}
              placeholder="Search by company, customer or email…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <span className="text-xs font-semibold text-slate-400">{items.length} profiles</span>
        </div>

        {listQuery.isLoading ? (
          <Spinner label="Loading billing profiles…" />
        ) : listQuery.isError ? (
          <div className="px-5 py-10 text-center text-sm text-red-600">Could not load billing profiles.</div>
        ) : items.length === 0 ? (
          <EmptyState message="No billing profiles yet. Create one from a customer." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">
                  <th className="px-5 py-3">Company / Customer</th>
                  <th className="px-5 py-3">Billing email</th>
                  <th className="px-5 py-3">Terms</th>
                  <th className="px-5 py-3">Currency</th>
                  <th className="px-5 py-3">PO</th>
                  <th className="px-5 py-3">Created</th>
                </tr>
              </thead>
              <tbody>
                {items.map((bc) => (
                  <tr
                    key={bc.id}
                    onClick={() => openView(bc)}
                    className="cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-slate-50/70"
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-display text-sm font-semibold text-navy-900">
                        {bc.company_name || bc.customer_name || `Billing #${bc.id}`}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-400">{bc.customer_name}</div>
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">{bc.billing_email || bc.customer_email || '—'}</td>
                    <td className="px-5 py-3.5 text-slate-600">{bc.payment_terms}</td>
                    <td className="px-5 py-3.5">
                      <Badge tone="navy">{bc.currency}</Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      {bc.po_required ? <Badge tone="teal">Required</Badge> : <span className="text-slate-400">—</span>}
                    </td>
                    <td className="px-5 py-3.5 text-slate-500">{fmtDate(bc.created_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {drawer && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-navy-900/40 backdrop-blur-sm" onClick={() => setDrawer(null)} />
          <div className="relative flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div>
                <h2 className="font-display text-lg font-bold text-navy-900">
                  {drawer.mode === 'create' ? 'New billing profile' : drawer.billing?.company_name || drawer.billing?.customer_name}
                </h2>
                <p className="mt-0.5 text-xs text-slate-400">
                  {drawer.mode === 'create' ? 'Link a billing profile to a customer.' : 'Billing details'}
                </p>
              </div>
              <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" onClick={() => setDrawer(null)}>
                <X size={18} />
              </button>
            </div>

            {drawer.mode === 'view' && drawer.billing ? (
              <BillingView
                bc={drawer.billing}
                onEdit={() => openEdit(drawer.billing!)}
                onDelete={() => setConfirmDelete(drawer.billing)}
              />
            ) : (
              <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
                <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-5 py-4">
                  {drawer.mode === 'create' ? (
                    <Field label="Customer *">
                      <select
                        className={selectCls}
                        value={form.customer_id || ''}
                        onChange={(e) => set('customer_id', Number(e.target.value))}
                        required
                      >
                        <option value="">Select a customer…</option>
                        {(availableQuery.data ?? []).map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.customer_name} — {c.email}
                          </option>
                        ))}
                      </select>
                    </Field>
                  ) : (
                    <Field label="Customer">
                      <input className={`${inputCls} bg-slate-50`} value={drawer.billing?.customer_name ?? ''} disabled />
                    </Field>
                  )}

                  <Field label="Company / legal name">
                    <input className={inputCls} value={form.company_name ?? ''} onChange={(e) => set('company_name', e.target.value)} placeholder="Acme Cloud Pvt Ltd" />
                  </Field>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Billing email">
                      <input type="email" className={inputCls} value={form.billing_email ?? ''} onChange={(e) => set('billing_email', e.target.value)} />
                    </Field>
                    <Field label="Billing phone">
                      <input className={inputCls} value={form.billing_phone ?? ''} onChange={(e) => set('billing_phone', e.target.value)} />
                    </Field>
                  </div>
                  <Field label="Address line 1">
                    <input className={inputCls} value={form.address_line1 ?? ''} onChange={(e) => set('address_line1', e.target.value)} />
                  </Field>
                  <Field label="Address line 2">
                    <input className={inputCls} value={form.address_line2 ?? ''} onChange={(e) => set('address_line2', e.target.value)} />
                  </Field>
                  <div className="grid grid-cols-3 gap-3">
                    <Field label="City">
                      <input className={inputCls} value={form.city ?? ''} onChange={(e) => set('city', e.target.value)} />
                    </Field>
                    <Field label="State">
                      <input className={inputCls} value={form.state ?? ''} onChange={(e) => set('state', e.target.value)} />
                    </Field>
                    <Field label="Postal code">
                      <input className={inputCls} value={form.postal_code ?? ''} onChange={(e) => set('postal_code', e.target.value)} />
                    </Field>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Country">
                      <input className={inputCls} value={form.country ?? ''} onChange={(e) => set('country', e.target.value)} />
                    </Field>
                    <Field label="Tax / GST ID">
                      <input className={inputCls} value={form.tax_id ?? ''} onChange={(e) => set('tax_id', e.target.value)} />
                    </Field>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <Field label="Payment terms">
                      <select className={selectCls} value={form.payment_terms} onChange={(e) => set('payment_terms', e.target.value)}>
                        {['Due on receipt', 'Net 15', 'Net 30', 'Net 45', 'Net 60', 'Net 90'].map((t) => (
                          <option key={t} value={t}>{t}</option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Currency">
                      <select className={selectCls} value={form.currency} onChange={(e) => set('currency', e.target.value)}>
                        {['USD', 'EUR', 'GBP', 'INR', 'AED', 'SGD', 'AUD', 'CAD'].map((c) => (
                          <option key={c} value={c}>{c}</option>
                        ))}
                      </select>
                    </Field>
                  </div>
                  <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5">
                    <input type="checkbox" checked={form.po_required} onChange={(e) => set('po_required', e.target.checked)} />
                    <span className="text-sm font-semibold text-slate-700">Purchase order required</span>
                  </label>
                  <Field label="Notes">
                    <textarea className={`${inputCls} min-h-[80px]`} value={form.notes ?? ''} onChange={(e) => set('notes', e.target.value)} />
                  </Field>
                  {error && (
                    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
                      {(error as Error).message}
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-2 border-t border-slate-100 px-5 py-4">
                  <Button type="submit" disabled={saving}>
                    {saving ? 'Saving…' : drawer.mode === 'create' ? 'Create profile' : 'Save changes'}
                  </Button>
                  <Button type="button" variant="ghost" onClick={() => setDrawer(null)}>
                    Cancel
                  </Button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {confirmDelete && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-navy-900/50 backdrop-blur-sm" onClick={() => setConfirmDelete(null)} />
          <div className="relative w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl">
            <h3 className="font-display text-base font-bold text-navy-900">Delete billing profile?</h3>
            <p className="mt-1 text-sm text-slate-500">
              This removes the profile, its subscriptions and invoices. This cannot be undone.
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setConfirmDelete(null)}>Cancel</Button>
              <Button
                className="!bg-red-600 !from-red-600 !to-red-600"
                disabled={deleteMutation.isPending}
                onClick={() => deleteMutation.mutate(confirmDelete.id)}
              >
                {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function BillingView({
  bc,
  onEdit,
  onDelete,
}: {
  bc: BillingCustomer
  onEdit: () => void
  onDelete: () => void
}) {
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="flex flex-wrap gap-2">
          <Badge tone="teal">{bc.payment_terms}</Badge>
          <Badge tone="navy">{bc.currency}</Badge>
          {bc.po_required && <Badge tone="coral">PO required</Badge>}
        </div>
        <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3">
          <div className="font-display text-sm font-bold text-navy-900">{bc.company_name || bc.customer_name}</div>
          <div className="mt-0.5 text-xs text-slate-500">Linked customer: {bc.customer_name}</div>
        </div>
        <div className="grid grid-cols-1 gap-2 text-sm">
          <Info icon={Mail} label="Billing email" value={bc.billing_email || bc.customer_email} />
          <Info icon={Phone} label="Phone" value={bc.billing_phone} />
          <Info icon={MapPin} label="Address" value={[bc.address_line1, bc.address_line2, bc.city, bc.state, bc.postal_code, bc.country].filter(Boolean).join(', ') || null} />
          <Info icon={Receipt} label="Tax / GST ID" value={bc.tax_id} />
        </div>
        {bc.notes && (
          <div>
            <div className="mb-1 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">Notes</div>
            <p className="whitespace-pre-wrap text-sm text-slate-600">{bc.notes}</p>
          </div>
        )}
      </div>
      <div className="flex items-center gap-2 border-t border-slate-100 px-5 py-4">
        <Button icon={<Pencil size={15} />} onClick={onEdit}>Edit</Button>
        <Button variant="ghost" icon={<Trash2 size={15} />} className="!text-red-600" onClick={onDelete}>Delete</Button>
      </div>
    </div>
  )
}

function Info({
  icon: Icon,
  label,
  value,
}: {
  icon: React.ComponentType<{ size?: number; className?: string }>
  label: string
  value: string | null
}) {
  return (
    <div className="flex items-start gap-2 rounded-lg border border-slate-100 px-3 py-2">
      <Icon size={15} className="mt-0.5 shrink-0 text-brand-teal" />
      <div className="min-w-0">
        <div className="font-display text-[10px] font-bold uppercase tracking-wide text-slate-400">{label}</div>
        <div className="truncate text-sm text-slate-700">{value || '—'}</div>
      </div>
    </div>
  )
}
