import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Boxes, Check, CreditCard, Pencil, Plus, Receipt, Trash2, X } from 'lucide-react'
import { billingApi } from '../api'
import type {
  BillingCustomer,
  Invoice,
  ManagedCustomer,
  Service,
  Subscription,
} from '../api/types'
import {
  Badge,
  Button,
  EmptyState,
  Field,
  PageHead,
  Panel,
  Spinner,
  inputCls,
  selectCls,
} from '../components/ui'

type Tab = 'services' | 'subscriptions' | 'invoices' | 'customers'

const INTERVALS = ['monthly', 'quarterly', 'yearly', 'one_time']
const SUB_STATUSES = ['active', 'paused', 'cancelled']
const INVOICE_STATUSES = ['draft', 'sent', 'paid', 'overdue', 'void']

function money(n: number | null | undefined) {
  return new Intl.NumberFormat(undefined, {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 2,
  }).format(Number(n ?? 0))
}

function fmtDate(s: string | null | undefined) {
  if (!s) return '—'
  return new Date(s).toLocaleDateString()
}

function statusTone(s: string): 'green' | 'coral' | 'cyan' | 'teal' | 'neutral' {
  if (s === 'active' || s === 'paid' || s === 'sent') return 'green'
  if (s === 'overdue' || s === 'cancelled') return 'coral'
  if (s === 'paused') return 'cyan'
  if (s === 'draft') return 'teal'
  return 'neutral'
}

function pretty(s: string) {
  return s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export default function ServicesPage() {
  const [tab, setTab] = useState<Tab>('services')

  const servicesQuery = useQuery({
    queryKey: ['billing-services'],
    queryFn: () => billingApi.services(),
  })
  const billingQuery = useQuery({
    queryKey: ['billing-customers'],
    queryFn: () => billingApi.customers(),
  })
  const subscriptionsQuery = useQuery({
    queryKey: ['billing-subscriptions'],
    queryFn: () => billingApi.subscriptions(),
  })
  const invoicesQuery = useQuery({
    queryKey: ['billing-invoices'],
    queryFn: () => billingApi.invoices(),
  })
  const managedQuery = useQuery({
    queryKey: ['billing-managed-customers'],
    queryFn: billingApi.managedCustomers,
  })
  const statsQuery = useQuery({ queryKey: ['billing-stats'], queryFn: billingApi.stats })

  const services = servicesQuery.data ?? []
  const billingCustomers = billingQuery.data ?? []
  const subscriptions = subscriptionsQuery.data ?? []
  const invoices = invoicesQuery.data ?? []
  const managedCustomers = managedQuery.data ?? []
  const stats = statsQuery.data

  const tabs: { key: Tab; label: string; count: number }[] = [
    { key: 'services', label: 'Services', count: services.length },
    { key: 'subscriptions', label: 'Subscriptions', count: subscriptions.length },
    { key: 'invoices', label: 'Invoices', count: invoices.length },
    { key: 'customers', label: 'Customers', count: managedCustomers.length },
  ]

  const kpis = [
    { label: 'Services', value: String(stats?.services ?? services.length), icon: Boxes },
    { label: 'Active subscriptions', value: String(stats?.active_subscriptions ?? 0), icon: Receipt },
    { label: 'Invoices', value: String(stats?.invoices ?? invoices.length), icon: CreditCard },
    { label: 'Outstanding', value: money(stats?.outstanding_total ?? 0), icon: Check },
  ]

  return (
    <div>
      <PageHead
        title="Billing Services (Legacy)"
        subtitle="Billing catalog, customer subscriptions and invoices."
      />

      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-brand-teal/20 bg-brand-teal/5 px-4 py-3">
        <span className="text-sm text-slate-600">
          This page is for legacy billing operations. The MSP module is now under Manage Services.
        </span>
        <Link
          to="/manage-services/configuration/categories"
          className="inline-flex items-center gap-1 rounded-lg bg-brand-teal px-3 py-1.5 font-display text-xs font-bold text-white hover:bg-brand-teal-dark"
        >
          Open Manage Services →
        </Link>
      </div>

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

      <div className="mb-4 flex flex-wrap gap-2">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`inline-flex items-center gap-2 rounded-full border px-4 py-1.5 font-display text-sm font-semibold transition-colors ${
              tab === t.key
                ? 'border-brand-teal bg-brand-teal/10 text-brand-teal-dark'
                : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
            }`}
          >
            {t.label}
            <span className="rounded-full bg-slate-100 px-1.5 text-xs text-slate-500">{t.count}</span>
          </button>
        ))}
      </div>

      {tab === 'services' && (
        <ServicesTab services={services} loading={servicesQuery.isLoading} />
      )}
      {tab === 'subscriptions' && (
        <SubscriptionsTab
          subscriptions={subscriptions}
          billingCustomers={billingCustomers}
          services={services}
          loading={subscriptionsQuery.isLoading}
        />
      )}
      {tab === 'invoices' && (
        <InvoicesTab
          invoices={invoices}
          billingCustomers={billingCustomers}
          subscriptions={subscriptions}
          loading={invoicesQuery.isLoading}
        />
      )}
      {tab === 'customers' && (
        <CustomersTab customers={managedCustomers} loading={managedQuery.isLoading} />
      )}
    </div>
  )
}

// ------------------------------------------------------------------ Customers tab
function CustomersTab({
  customers,
  loading,
}: {
  customers: ManagedCustomer[]
  loading: boolean
}) {
  return (
    <Panel className="p-0">
      <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
        <span className="font-display text-sm font-bold text-navy-900">Managed customers</span>
        <span className="text-xs font-semibold text-slate-400">Enabled from opportunity details</span>
      </div>
      {loading ? (
        <Spinner label="Loading customers…" />
      ) : customers.length === 0 ? (
        <EmptyState message="No customers are enabled for Manage Services yet. Enable it from an opportunity's details." />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Distributor</th>
                <th className="px-5 py-3">Account manager</th>
                <th className="px-5 py-3">Billing</th>
                <th className="px-5 py-3">City</th>
              </tr>
            </thead>
            <tbody>
              {customers.map((c) => (
                <tr key={c.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                  <td className="px-5 py-3.5">
                    <Link to={`/customers/${c.id}`} className="font-display text-sm font-semibold text-navy-900 hover:text-brand-teal-dark hover:underline">
                      {c.customer_name}
                    </Link>
                    {c.account_name && <div className="mt-0.5 text-xs text-slate-400">{c.account_name}</div>}
                  </td>
                  <td className="px-5 py-3.5 text-slate-600">{c.distributor || '—'}</td>
                  <td className="px-5 py-3.5">
                    <div className="text-slate-700">{c.account_manager_name || '—'}</div>
                    {c.account_manager_email && (
                      <a className="text-xs text-brand-teal-dark hover:underline" href={`mailto:${c.account_manager_email}`}>
                        {c.account_manager_email}
                      </a>
                    )}
                  </td>
                  <td className="px-5 py-3.5">
                    {c.billing_customer_id ? (
                      <Link to="/billing" className="inline-flex items-center gap-1">
                        <Badge tone="green">Billing profile</Badge>
                      </Link>
                    ) : (
                      <span className="text-slate-400">—</span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-slate-500">{c.city || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}

// ------------------------------------------------------------------ Services tab
type ServiceForm = {
  name: string
  description: string
  category: string
  unit_price: number
  billing_interval: string
  is_active: boolean
}

const EMPTY_SERVICE: ServiceForm = {
  name: '',
  description: '',
  category: '',
  unit_price: 0,
  billing_interval: 'monthly',
  is_active: true,
}

function ServicesTab({ services, loading }: { services: Service[]; loading: boolean }) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Service | null>(null)
  const [form, setForm] = useState<ServiceForm>(EMPTY_SERVICE)
  const [confirm, setConfirm] = useState<Service | null>(null)

  const save = useMutation({
    mutationFn: () =>
      editing
        ? billingApi.updateService(editing.id, form)
        : billingApi.createService(form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-services'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setOpen(false)
    },
  })
  const remove = useMutation({
    mutationFn: (id: number) => billingApi.deleteService(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-services'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setConfirm(null)
    },
  })

  function startCreate() {
    setEditing(null)
    setForm(EMPTY_SERVICE)
    setOpen(true)
  }
  function startEdit(s: Service) {
    setEditing(s)
    setForm({
      name: s.name,
      description: s.description ?? '',
      category: s.category ?? '',
      unit_price: s.unit_price,
      billing_interval: s.billing_interval,
      is_active: s.is_active,
    })
    setOpen(true)
  }

  const set = <K extends keyof ServiceForm>(k: K, v: ServiceForm[K]) =>
    setForm((f) => ({ ...f, [k]: v }))

  return (
    <>
      <Panel className="p-0">
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
          <span className="font-display text-sm font-bold text-navy-900">Service catalog</span>
          <Button icon={<Plus size={15} />} onClick={startCreate}>Add service</Button>
        </div>
        {loading ? (
          <Spinner label="Loading services…" />
        ) : services.length === 0 ? (
          <EmptyState message="No services yet. Add your first service." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">
                  <th className="px-5 py-3">Service</th>
                  <th className="px-5 py-3">Category</th>
                  <th className="px-5 py-3">Price</th>
                  <th className="px-5 py-3">Interval</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {services.map((s) => (
                  <tr key={s.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                    <td className="px-5 py-3.5">
                      <div className="font-display text-sm font-semibold text-navy-900">{s.name}</div>
                      {s.description && <div className="mt-0.5 max-w-md truncate text-xs text-slate-400">{s.description}</div>}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">{s.category || '—'}</td>
                    <td className="px-5 py-3.5 font-semibold text-navy-900">{money(s.unit_price)}</td>
                    <td className="px-5 py-3.5"><Badge tone="navy">{pretty(s.billing_interval)}</Badge></td>
                    <td className="px-5 py-3.5">
                      <Badge tone={s.is_active ? 'green' : 'neutral'}>{s.is_active ? 'Active' : 'Inactive'}</Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="flex justify-end gap-1">
                        <IconBtn onClick={() => startEdit(s)} title="Edit"><Pencil size={15} /></IconBtn>
                        <IconBtn onClick={() => setConfirm(s)} title="Delete" danger><Trash2 size={15} /></IconBtn>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {open && (
        <SideDrawer
          title={editing ? 'Edit service' : 'Add service'}
          subtitle="Catalog item used by subscriptions and invoices."
          onClose={() => setOpen(false)}
          footer={
            <>
              <Button onClick={() => save.mutate()} disabled={save.isPending || !form.name.trim()}>
                {save.isPending ? 'Saving…' : editing ? 'Save changes' : 'Add service'}
              </Button>
              <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
            </>
          }
        >
          <Field label="Name *">
            <input className={inputCls} value={form.name} onChange={(e) => set('name', e.target.value)} placeholder="Cloud management" />
          </Field>
          <Field label="Description">
            <textarea className={`${inputCls} min-h-[70px]`} value={form.description} onChange={(e) => set('description', e.target.value)} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Category">
              <input className={inputCls} value={form.category} onChange={(e) => set('category', e.target.value)} placeholder="Managed services" />
            </Field>
            <Field label="Billing interval">
              <select className={selectCls} value={form.billing_interval} onChange={(e) => set('billing_interval', e.target.value)}>
                {INTERVALS.map((i) => <option key={i} value={i}>{pretty(i)}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Unit price (USD)">
            <input type="number" min="0" step="0.01" className={inputCls} value={form.unit_price} onChange={(e) => set('unit_price', Number(e.target.value))} />
          </Field>
          <label className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2.5">
            <input type="checkbox" checked={form.is_active} onChange={(e) => set('is_active', e.target.checked)} />
            <span className="text-sm font-semibold text-slate-700">Active (available for subscriptions)</span>
          </label>
          {save.error && <ErrorBox error={save.error} />}
        </SideDrawer>
      )}

      {confirm && (
        <ConfirmDialog
          title="Delete service?"
          message={`"${confirm.name}" will be removed from the catalog. Services used by subscriptions cannot be deleted.`}
          busy={remove.isPending}
          onCancel={() => setConfirm(null)}
          onConfirm={() => remove.mutate(confirm.id)}
        />
      )}
    </>
  )
}

// ------------------------------------------------------------------ Subscriptions tab
type SubForm = {
  billing_customer_id: number
  service_id: number
  quantity: number
  unit_price: number
  status: string
  start_date: string
  end_date: string
  notes: string
}

const EMPTY_SUB: SubForm = {
  billing_customer_id: 0,
  service_id: 0,
  quantity: 1,
  unit_price: 0,
  status: 'active',
  start_date: '',
  end_date: '',
  notes: '',
}

function SubscriptionsTab({
  subscriptions,
  billingCustomers,
  services,
  loading,
}: {
  subscriptions: Subscription[]
  billingCustomers: BillingCustomer[]
  services: Service[]
  loading: boolean
}) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Subscription | null>(null)
  const [form, setForm] = useState<SubForm>(EMPTY_SUB)
  const [confirm, setConfirm] = useState<Subscription | null>(null)

  const save = useMutation({
    mutationFn: () => {
      const payload = {
        billing_customer_id: form.billing_customer_id,
        service_id: form.service_id,
        quantity: form.quantity,
        unit_price: form.unit_price,
        status: form.status,
        start_date: form.start_date || null,
        end_date: form.end_date || null,
        notes: form.notes || null,
      }
      return editing
        ? billingApi.updateSubscription(editing.id, payload)
        : billingApi.createSubscription(payload)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-subscriptions'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setOpen(false)
    },
  })
  const remove = useMutation({
    mutationFn: (id: number) => billingApi.deleteSubscription(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-subscriptions'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setConfirm(null)
    },
  })

  function startCreate() {
    setEditing(null)
    setForm(EMPTY_SUB)
    setOpen(true)
  }
  function startEdit(s: Subscription) {
    setEditing(s)
    setForm({
      billing_customer_id: s.billing_customer_id,
      service_id: s.service_id,
      quantity: s.quantity,
      unit_price: s.unit_price ?? 0,
      status: s.status,
      start_date: s.start_date ?? '',
      end_date: s.end_date ?? '',
      notes: s.notes ?? '',
    })
    setOpen(true)
  }

  const set = <K extends keyof SubForm>(k: K, v: SubForm[K]) =>
    setForm((f) => ({ ...f, [k]: v }))

  const canSave = form.billing_customer_id > 0 && form.service_id > 0

  return (
    <>
      <Panel className="p-0">
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
          <span className="font-display text-sm font-bold text-navy-900">Customer subscriptions</span>
          <Button icon={<Plus size={15} />} onClick={startCreate}>Add subscription</Button>
        </div>
        {loading ? (
          <Spinner label="Loading subscriptions…" />
        ) : subscriptions.length === 0 ? (
          <EmptyState message="No subscriptions yet. Add one for a billing customer." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-5 py-3">Service</th>
                  <th className="px-5 py-3">Qty</th>
                  <th className="px-5 py-3">Unit price</th>
                  <th className="px-5 py-3">Period</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {subscriptions.map((s) => (
                  <tr key={s.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-display text-sm font-semibold text-navy-900">{s.billing_customer_name || `Billing #${s.billing_customer_id}`}</td>
                    <td className="px-5 py-3.5 text-slate-600">{s.service_name || `Service #${s.service_id}`}</td>
                    <td className="px-5 py-3.5 text-slate-600">{s.quantity}</td>
                    <td className="px-5 py-3.5 font-semibold text-navy-900">{money(s.unit_price)}</td>
                    <td className="px-5 py-3.5 text-slate-500">{fmtDate(s.start_date)} → {fmtDate(s.end_date)}</td>
                    <td className="px-5 py-3.5"><Badge tone={statusTone(s.status)}>{pretty(s.status)}</Badge></td>
                    <td className="px-5 py-3.5">
                      <div className="flex justify-end gap-1">
                        <IconBtn onClick={() => startEdit(s)} title="Edit"><Pencil size={15} /></IconBtn>
                        <IconBtn onClick={() => setConfirm(s)} title="Delete" danger><Trash2 size={15} /></IconBtn>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {open && (
        <SideDrawer
          title={editing ? 'Edit subscription' : 'Add subscription'}
          subtitle="Attach a catalog service to a billing customer."
          onClose={() => setOpen(false)}
          footer={
            <>
              <Button onClick={() => save.mutate()} disabled={save.isPending || !canSave}>
                {save.isPending ? 'Saving…' : editing ? 'Save changes' : 'Add subscription'}
              </Button>
              <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
            </>
          }
        >
          <Field label="Billing customer *">
            <select
              className={selectCls}
              value={form.billing_customer_id || ''}
              onChange={(e) => set('billing_customer_id', Number(e.target.value))}
            >
              <option value="">Select billing customer…</option>
              {billingCustomers.map((c) => (
                <option key={c.id} value={c.id}>{c.company_name || c.customer_name}</option>
              ))}
            </select>
          </Field>
          <Field label="Service *">
            <select
              className={selectCls}
              value={form.service_id || ''}
              onChange={(e) => {
                const id = Number(e.target.value)
                const svc = services.find((s) => s.id === id)
                setForm((f) => ({ ...f, service_id: id, unit_price: svc ? svc.unit_price : f.unit_price }))
              }}
            >
              <option value="">Select service…</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>{s.name} — {money(s.unit_price)}</option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Quantity">
              <input type="number" min="1" className={inputCls} value={form.quantity} onChange={(e) => set('quantity', Number(e.target.value))} />
            </Field>
            <Field label="Unit price (USD)">
              <input type="number" min="0" step="0.01" className={inputCls} value={form.unit_price} onChange={(e) => set('unit_price', Number(e.target.value))} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Start date">
              <input type="date" className={inputCls} value={form.start_date} onChange={(e) => set('start_date', e.target.value)} />
            </Field>
            <Field label="End date">
              <input type="date" className={inputCls} value={form.end_date} onChange={(e) => set('end_date', e.target.value)} />
            </Field>
          </div>
          <Field label="Status">
            <select className={selectCls} value={form.status} onChange={(e) => set('status', e.target.value)}>
              {SUB_STATUSES.map((s) => <option key={s} value={s}>{pretty(s)}</option>)}
            </select>
          </Field>
          <Field label="Notes">
            <textarea className={`${inputCls} min-h-[70px]`} value={form.notes} onChange={(e) => set('notes', e.target.value)} />
          </Field>
          {save.error && <ErrorBox error={save.error} />}
        </SideDrawer>
      )}

      {confirm && (
        <ConfirmDialog
          title="Delete subscription?"
          message={`The subscription for "${confirm.billing_customer_name || 'this customer'}" will be removed.`}
          busy={remove.isPending}
          onCancel={() => setConfirm(null)}
          onConfirm={() => remove.mutate(confirm.id)}
        />
      )}
    </>
  )
}

// ------------------------------------------------------------------ Invoices tab
type InvoiceForm = {
  number: string
  billing_customer_id: number
  subscription_id: number | null
  issue_date: string
  due_date: string
  subtotal: number
  tax: number
  status: string
  notes: string
}

function today() {
  return new Date().toISOString().slice(0, 10)
}

function emptyInvoice(): InvoiceForm {
  return {
    number: '',
    billing_customer_id: 0,
    subscription_id: null,
    issue_date: today(),
    due_date: '',
    subtotal: 0,
    tax: 0,
    status: 'draft',
    notes: '',
  }
}

function InvoicesTab({
  invoices,
  billingCustomers,
  subscriptions,
  loading,
}: {
  invoices: Invoice[]
  billingCustomers: BillingCustomer[]
  subscriptions: Subscription[]
  loading: boolean
}) {
  const qc = useQueryClient()
  const [open, setOpen] = useState(false)
  const [editing, setEditing] = useState<Invoice | null>(null)
  const [form, setForm] = useState<InvoiceForm>(emptyInvoice())
  const [confirm, setConfirm] = useState<Invoice | null>(null)

  const save = useMutation({
    mutationFn: () => {
      const payload = {
        number: form.number.trim() || null,
        billing_customer_id: form.billing_customer_id,
        subscription_id: form.subscription_id,
        issue_date: form.issue_date || null,
        due_date: form.due_date || null,
        subtotal: form.subtotal,
        tax: form.tax,
        status: form.status,
        notes: form.notes || null,
      }
      return editing
        ? billingApi.updateInvoice(editing.id, payload)
        : billingApi.createInvoice(payload)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-invoices'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setOpen(false)
    },
  })
  const remove = useMutation({
    mutationFn: (id: number) => billingApi.deleteInvoice(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['billing-invoices'] })
      qc.invalidateQueries({ queryKey: ['billing-stats'] })
      setConfirm(null)
    },
  })

  function startCreate() {
    setEditing(null)
    setForm(emptyInvoice())
    setOpen(true)
  }
  function startEdit(inv: Invoice) {
    setEditing(inv)
    setForm({
      number: inv.number,
      billing_customer_id: inv.billing_customer_id,
      subscription_id: inv.subscription_id,
      issue_date: inv.issue_date ?? '',
      due_date: inv.due_date ?? '',
      subtotal: inv.subtotal,
      tax: inv.tax,
      status: inv.status,
      notes: inv.notes ?? '',
    })
    setOpen(true)
  }

  const set = <K extends keyof InvoiceForm>(k: K, v: InvoiceForm[K]) =>
    setForm((f) => ({ ...f, [k]: v }))

  const total = Number(form.subtotal || 0) + Number(form.tax || 0)
  const customerSubs = subscriptions.filter((s) => s.billing_customer_id === form.billing_customer_id)
  const canSave = form.billing_customer_id > 0

  return (
    <>
      <Panel className="p-0">
        <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-3.5">
          <span className="font-display text-sm font-bold text-navy-900">Invoices</span>
          <Button icon={<Plus size={15} />} onClick={startCreate}>New invoice</Button>
        </div>
        {loading ? (
          <Spinner label="Loading invoices…" />
        ) : invoices.length === 0 ? (
          <EmptyState message="No invoices yet. Create one for a billing customer." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">
                  <th className="px-5 py-3">Invoice</th>
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-5 py-3">Subscription</th>
                  <th className="px-5 py-3">Issue</th>
                  <th className="px-5 py-3">Due</th>
                  <th className="px-5 py-3">Total</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr key={inv.id} className="border-b border-slate-50 last:border-0 hover:bg-slate-50/70">
                    <td className="px-5 py-3.5 font-display text-sm font-semibold text-navy-900">{inv.number}</td>
                    <td className="px-5 py-3.5 text-slate-600">{inv.billing_customer_name || `Billing #${inv.billing_customer_id}`}</td>
                    <td className="px-5 py-3.5 text-slate-500">{inv.subscription_label || '—'}</td>
                    <td className="px-5 py-3.5 text-slate-500">{fmtDate(inv.issue_date)}</td>
                    <td className="px-5 py-3.5 text-slate-500">{fmtDate(inv.due_date)}</td>
                    <td className="px-5 py-3.5 font-semibold text-navy-900">{money(inv.total)}</td>
                    <td className="px-5 py-3.5"><Badge tone={statusTone(inv.status)}>{pretty(inv.status)}</Badge></td>
                    <td className="px-5 py-3.5">
                      <div className="flex justify-end gap-1">
                        <IconBtn onClick={() => startEdit(inv)} title="Edit"><Pencil size={15} /></IconBtn>
                        <IconBtn onClick={() => setConfirm(inv)} title="Delete" danger><Trash2 size={15} /></IconBtn>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      {open && (
        <SideDrawer
          title={editing ? `Edit ${editing.number}` : 'New invoice'}
          subtitle="Invoice a billing customer for services."
          onClose={() => setOpen(false)}
          footer={
            <>
              <Button onClick={() => save.mutate()} disabled={save.isPending || !canSave}>
                {save.isPending ? 'Saving…' : editing ? 'Save changes' : 'Create invoice'}
              </Button>
              <Button variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
            </>
          }
        >
          <Field label="Invoice number">
            <input className={inputCls} value={form.number} onChange={(e) => set('number', e.target.value)} placeholder="Auto-generated if left blank" />
          </Field>
          <Field label="Billing customer *">
            <select
              className={selectCls}
              value={form.billing_customer_id || ''}
              onChange={(e) => set('billing_customer_id', Number(e.target.value))}
            >
              <option value="">Select billing customer…</option>
              {billingCustomers.map((c) => (
                <option key={c.id} value={c.id}>{c.company_name || c.customer_name}</option>
              ))}
            </select>
          </Field>
          <Field label="Subscription">
            <select
              className={selectCls}
              value={form.subscription_id ?? ''}
              onChange={(e) => {
                const id = Number(e.target.value)
                const sub = subscriptions.find((s) => s.id === id)
                setForm((f) => ({
                  ...f,
                  subscription_id: id || null,
                  subtotal: sub && sub.unit_price != null ? sub.unit_price * sub.quantity : f.subtotal,
                }))
              }}
              disabled={!form.billing_customer_id}
            >
              <option value="">None</option>
              {customerSubs.map((s) => (
                <option key={s.id} value={s.id}>{s.service_name}</option>
              ))}
            </select>
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Issue date">
              <input type="date" className={inputCls} value={form.issue_date} onChange={(e) => set('issue_date', e.target.value)} />
            </Field>
            <Field label="Due date">
              <input type="date" className={inputCls} value={form.due_date} onChange={(e) => set('due_date', e.target.value)} />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Subtotal (USD)">
              <input type="number" min="0" step="0.01" className={inputCls} value={form.subtotal} onChange={(e) => set('subtotal', Number(e.target.value))} />
            </Field>
            <Field label="Tax (USD)">
              <input type="number" min="0" step="0.01" className={inputCls} value={form.tax} onChange={(e) => set('tax', Number(e.target.value))} />
            </Field>
          </div>
          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
            <span className="font-display text-xs font-bold uppercase tracking-wide text-slate-500">Total</span>
            <span className="font-display text-lg font-bold text-navy-900">{money(total)}</span>
          </div>
          <Field label="Status">
            <select className={selectCls} value={form.status} onChange={(e) => set('status', e.target.value)}>
              {INVOICE_STATUSES.map((s) => <option key={s} value={s}>{pretty(s)}</option>)}
            </select>
          </Field>
          <Field label="Notes">
            <textarea className={`${inputCls} min-h-[70px]`} value={form.notes} onChange={(e) => set('notes', e.target.value)} />
          </Field>
          {save.error && <ErrorBox error={save.error} />}
        </SideDrawer>
      )}

      {confirm && (
        <ConfirmDialog
          title="Delete invoice?"
          message={`Invoice ${confirm.number} will be permanently removed.`}
          busy={remove.isPending}
          onCancel={() => setConfirm(null)}
          onConfirm={() => remove.mutate(confirm.id)}
        />
      )}
    </>
  )
}

// ------------------------------------------------------------------ Shared bits
function SideDrawer({
  title,
  subtitle,
  onClose,
  footer,
  children,
}: {
  title: string
  subtitle?: string
  onClose: () => void
  footer: React.ReactNode
  children: React.ReactNode
}) {
  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-navy-900/40 backdrop-blur-sm" onClick={onClose} />
      <div className="relative flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <div>
            <h2 className="font-display text-lg font-bold text-navy-900">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-slate-400">{subtitle}</p>}
          </div>
          <button className="rounded-lg p-2 text-slate-400 hover:bg-slate-100" onClick={onClose}>
            <X size={18} />
          </button>
        </div>
        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-5 py-4">{children}</div>
        <div className="flex items-center gap-2 border-t border-slate-100 px-5 py-4">{footer}</div>
      </div>
    </div>
  )
}

function ConfirmDialog({
  title,
  message,
  busy,
  onCancel,
  onConfirm,
}: {
  title: string
  message: string
  busy: boolean
  onCancel: () => void
  onConfirm: () => void
}) {
  return (
    <div className="fixed inset-0 z-[60] flex items-center justify-center p-4">
      <div className="absolute inset-0 bg-navy-900/50 backdrop-blur-sm" onClick={onCancel} />
      <div className="relative w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl">
        <h3 className="font-display text-base font-bold text-navy-900">{title}</h3>
        <p className="mt-1 text-sm text-slate-500">{message}</p>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={onCancel}>Cancel</Button>
          <Button className="!bg-red-600 !from-red-600 !to-red-600" disabled={busy} onClick={onConfirm}>
            {busy ? 'Deleting…' : 'Delete'}
          </Button>
        </div>
      </div>
    </div>
  )
}

function IconBtn({
  children,
  onClick,
  title,
  danger,
}: {
  children: React.ReactNode
  onClick: () => void
  title: string
  danger?: boolean
}) {
  return (
    <button
      title={title}
      onClick={onClick}
      className={`rounded-lg p-2 transition-colors ${
        danger ? 'text-red-500 hover:bg-red-50' : 'text-slate-400 hover:bg-slate-100 hover:text-navy-900'
      }`}
    >
      {children}
    </button>
  )
}

function ErrorBox({ error }: { error: unknown }) {
  return (
    <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-600">
      {(error as Error).message}
    </div>
  )
}
