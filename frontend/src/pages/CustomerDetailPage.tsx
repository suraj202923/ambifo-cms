import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router-dom'
import {
  Activity,
  ArrowLeft,
  Banknote,
  Boxes,
  Bot,
  Briefcase,
  Building2,
  Calculator,
  CalendarClock,
  CheckCircle2,
  ClipboardList,
  Clock3,
  Cloud,
  CreditCard,
  Download,
  ExternalLink,
  Eye,
  FileArchive,
  FileImage,
  FilePlus2,
  FileSpreadsheet,
  FileText,
  Film,
  FolderUp,
  Globe,
  History as HistoryIcon,
  Info,
  Mail,
  MapPin,
  MessageSquareText,
  Pencil,
  Phone,
  Plus,
  RefreshCw,
  Tag,
  Trash2,
  Truck,
  UserCheck,
  Users,
  X,
} from 'lucide-react'
import { assistoneApi, billingApi, billingProfileFromCustomer, customerApi, documentApi } from '../api'
import { DOCUMENT_TYPES } from '../api/types'
import type { CustomerCreate, DocumentType, History as HistoryEntry } from '../api/types'
import {
  Badge,
  Button,
  DocumentTypeBadge,
  DocumentTypeSelect,
  EmptyState,
  Field,
  FilePreviewModal,
  inputCls,
  isTextPreview,
  PageLoading,
  Panel,
  PanelTitle,
  selectCls,
  Spinner,
} from '../components/ui'

type Tab = 'details' | 'documents' | 'financials' | 'history' | 'assistone'

function BillMrrUpload({ customerId }: { customerId: number }) {
  const inputRef = useRef<HTMLInputElement>(null)
  const queryClient = useQueryClient()
  const [message, setMessage] = useState<string | null>(null)

  const uploadMutation = useMutation({
    mutationFn: (file: File) => documentApi.upload(customerId, file, 'Bill & MRR', 'billing'),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['customer-documents'] })
      queryClient.invalidateQueries({ queryKey: ['customer-documents', customerId] })
      setMessage('Uploaded')
      if (inputRef.current) inputRef.current.value = ''
    },
    onError: (error) => setMessage(error instanceof Error ? error.message : 'Upload failed'),
  })

  return (
    <div className="flex shrink-0 items-center gap-2">
      <input
        ref={inputRef}
        type="file"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          if (!file) return
          setMessage(null)
          uploadMutation.mutate(file)
        }}
      />
      <button
        type="button"
        title="Upload Bill & MRR document"
        disabled={uploadMutation.isPending}
        onClick={() => inputRef.current?.click()}
        className="inline-flex items-center gap-1 rounded-lg border border-amber-300/70 bg-white px-2 py-1 text-[11px] font-semibold text-amber-700 transition-colors hover:bg-amber-50 disabled:opacity-50"
      >
        <FolderUp size={12} />
        {uploadMutation.isPending ? 'Uploading…' : 'Upload doc'}
      </button>
      {message && <span className="max-w-[120px] truncate text-[11px] text-slate-400">{message}</span>}
    </div>
  )
}

export default function CustomerDetailPage() {
  const { id } = useParams()
  const customerId = Number(id)
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<Tab>('details')
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState<CustomerCreate | null>(null)
  const [formError, setFormError] = useState<string | null>(null)

  const { data: customer, isLoading, isError } = useQuery({
    queryKey: ['customer', customerId],
    queryFn: () => customerApi.get(customerId),
  })
  const { data: lookups } = useQuery({ queryKey: ['lookups'], queryFn: customerApi.lookups })
  const { data: billingProfile } = useQuery({
    queryKey: ['billing-customer-for', customerId],
    queryFn: async () => {
      try {
        return await billingApi.customerByCustomer(customerId)
      } catch {
        return null
      }
    },
    enabled: Number.isFinite(customerId) && customerId > 0,
  })
  const [enrollBilling, setEnrollBilling] = useState(false)

  const saveMutation = useMutation({
    mutationFn: async (payload: CustomerCreate) => {
      await customerApi.update(customerId, payload)
      if (enrollBilling && !billingProfile) {
        await billingApi.createCustomer(billingProfileFromCustomer(payload, customerId))
      } else if (!enrollBilling && billingProfile) {
        await billingApi.deleteCustomer(billingProfile.id)
      }
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['customer', customerId] })
      queryClient.invalidateQueries({ queryKey: ['customer-history', customerId] })
      queryClient.invalidateQueries({ queryKey: ['customers'] })
      queryClient.invalidateQueries({ queryKey: ['customer-stats'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      queryClient.invalidateQueries({ queryKey: ['billing-customer-for', customerId] })
      queryClient.invalidateQueries({ queryKey: ['billing-customers'] })
      queryClient.invalidateQueries({ queryKey: ['billing-managed-customers'] })
      queryClient.invalidateQueries({ queryKey: ['billing-stats'] })
      setEditing(false)
      setForm(null)
    },
    onError: (e) => setFormError(e instanceof Error ? e.message : 'Update failed'),
  })

  function openEdit() {
    if (!customer) return
    setForm({
      account_name: customer.account_name,
      customer_name: customer.customer_name,
      designation: customer.designation,
      email: customer.email,
      alternate_emails: customer.alternate_emails,
      phone: customer.phone,
      cloud: customer.cloud,
      main_page_address: customer.main_page_address,
      billing: customer.billing,
      city: customer.city,
      distributor: customer.distributor,
      account_manager_name: customer.account_manager_name,
      account_manager_email: customer.account_manager_email,
      manage_services: customer.manage_services,
      aws_id: customer.aws_id,
      aws_calculator_link: customer.aws_calculator_link,
      opportunity_id: customer.opportunity_id,
      segment: customer.segment,
      deal_status: customer.deal_status,
      comment: customer.comment,
      next_action_planned: customer.next_action_planned,
      assign_to_user_id: customer.assign_to_user_id,
    })
    setFormError(null)
    setEnrollBilling(!!billingProfile)
    setEditing(true)
  }

  function setField<K extends keyof CustomerCreate>(key: K, value: CustomerCreate[K]) {
    setForm((f) => (f ? { ...f, [key]: value } : f))
  }

  if (isLoading) return <PageLoading label="Loading customer" />
  if (isError || !customer)
    return <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-600">Customer not found</div>

  const TABS: { key: Tab; label: string; icon: typeof Info }[] = [
    { key: 'details', label: 'Details', icon: Info },
    { key: 'documents', label: 'Documents', icon: FileText },
    { key: 'financials', label: 'Financials', icon: Banknote },
    { key: 'history', label: 'History', icon: HistoryIcon },
    { key: 'assistone', label: 'AssistOne', icon: Bot },
  ]

  return (
    <div>
      <Link
        to="/customers"
        className="mb-3 inline-flex items-center gap-1.5 font-display text-xs font-semibold text-slate-500 transition-colors hover:text-brand-teal-dark"
      >
        <ArrowLeft size={14} /> Back to opportunities
      </Link>

      <div className="ambiflow-hero relative mb-6 overflow-hidden rounded-3xl p-7 text-white sm:p-9">
        <div className="dot-grid opacity-15" />
        <div className="glow-orb h-40 w-40 animate-float bg-brand-cyan/25" style={{ top: '-40px', right: '5%' }} />
        <div className="glow-orb h-40 w-40 animate-pulse-slow bg-brand-teal/20" style={{ bottom: '-50px', right: '30%' }} />
        <div className="relative z-10 flex flex-wrap items-start justify-between gap-5">
          <div className="flex min-w-0 items-start gap-4">
            <span className="grid h-20 w-20 shrink-0 place-items-center rounded-3xl bg-gradient-to-br from-emerald-400 to-teal-500 font-display text-2xl font-bold text-white shadow-xl shadow-green-950/40 ring-2 ring-white/25">
              {(customer.customer_name.trim().split(/\s+/).map((w) => w[0]).join('').slice(0, 2) || '?').toUpperCase()}
            </span>
            <div className="min-w-0">
              <p className="flex items-center gap-2 font-display text-xs font-semibold tracking-widest text-brand-cyan uppercase">
                {customer.segment ?? 'Opportunity'}
                {customer.opportunity_id && (
                  <span className="rounded-full border border-white/15 bg-white/10 px-2 py-0.5 normal-case tracking-normal text-slate-200">
                    {customer.opportunity_id}
                  </span>
                )}
              </p>
              <h1 className="mt-1 break-words font-display text-3xl font-bold text-white">{customer.customer_name}</h1>
              <p className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-300">
                {customer.account_name && <span>{customer.account_name}</span>}
                {customer.account_name && customer.city && <span className="text-slate-500">·</span>}
                {customer.city && (
                  <span className="inline-flex items-center gap-1">
                    <MapPin size={13} /> {customer.city}
                  </span>
                )}
                {customer.phone && (
                  <a className="inline-flex items-center gap-1 text-slate-300 transition-colors hover:text-white" href={`tel:${customer.phone}`}>
                    <Phone size={13} /> {customer.phone}
                  </a>
                )}
                {customer.email && (
                  <a className="inline-flex items-center gap-1 text-slate-300 transition-colors hover:text-white" href={`mailto:${customer.email}`}>
                    <Mail size={13} /> {customer.email}
                  </a>
                )}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-end gap-2">
            {customer.deal_status && (
              <span className="rounded-full border border-brand-cyan/30 bg-brand-cyan/10 px-3 py-1 font-display text-xs font-bold text-brand-cyan backdrop-blur-sm">
                {customer.deal_status}
              </span>
            )}
            {customer.cloud && (
              <span className="rounded-full border border-white/15 bg-white/10 px-3 py-1 font-display text-xs font-semibold text-white backdrop-blur-sm">
                <Cloud size={11} className="mr-1 inline" /> {customer.cloud}
              </span>
            )}
            {(() => {
              const owner = lookups?.users.find((u) => u.id === customer.assign_to_user_id)
              return owner ? (
                <span className="rounded-full border border-brand-teal/40 bg-brand-teal/15 px-3 py-1 font-display text-xs font-semibold text-brand-teal backdrop-blur-sm">
                  {owner.username}
                </span>
              ) : null
            })()}
            <button
              onClick={openEdit}
              className="flex items-center gap-1.5 rounded-full border border-white/20 bg-white/10 px-4 py-1.5 font-display text-xs font-bold text-white backdrop-blur-sm transition-all duration-300 hover:bg-white/20"
            >
              <Pencil size={12} /> Edit
            </button>
          </div>
        </div>
      </div>

      <div className="scroll-fade mb-4 flex gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm w-fit">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`flex items-center gap-2 rounded-xl px-4 py-2 font-display text-sm font-bold transition-all duration-300 ${
              tab === t.key
                ? 'bg-navy-900 text-white shadow-md'
                : 'text-slate-500 hover:bg-slate-100'
            }`}
          >
            <t.icon size={15} className={tab === t.key ? 'text-brand-cyan' : ''} />
            {t.label}
          </button>
        ))}
      </div>

      <div key={tab} className="animate-fade-in">
        {tab === 'details' && <DetailsTab customerId={customerId} onOpenHistory={() => setTab('history')} />}
        {tab === 'documents' && <DocumentsTab customerId={customerId} />}
        {tab === 'financials' && <FinancialsTab customerId={customerId} />}
        {tab === 'history' && <HistoryTab customerId={customerId} />}
        {tab === 'assistone' && <AssistOneTab customerId={customerId} />}
      </div>

      {editing && form && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          onClick={() => setEditing(false)}
        >
          <div
            className="scroll-fade max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="ambiflow-hero relative px-6 py-5 sm:px-8">
              <div className="relative z-10 flex items-center gap-4">
                <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-emerald-400 to-teal-500 font-display font-bold text-white shadow-lg shadow-green-950/30 ring-2 ring-white/20">
                  {(customer.customer_name.trim().split(/\s+/).map((w) => w[0]).join('').slice(0, 2) || '?').toUpperCase()}
                </span>
                <div className="min-w-0">
                  <h2 className="font-display text-lg font-bold text-white">Edit customer</h2>
                  <p className="truncate text-sm text-emerald-100/70">{customer.customer_name}</p>
                </div>
                <button
                  type="button"
                  className="ml-auto shrink-0 rounded-lg p-2 text-emerald-100/70 transition-colors hover:bg-white/10 hover:text-white"
                  onClick={() => setEditing(false)}
                >
                  <X size={18} />
                </button>
              </div>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault()
                setFormError(null)
                saveMutation.mutate(form)
              }}
              className="space-y-8 p-6 sm:p-8"
            >
              {/* contact */}
              <section>
                <div className="mb-3 flex items-center gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
                    <Users size={15} />
                  </span>
                  <div>
                    <h3 className="font-display text-sm font-bold text-navy-900">Contact details</h3>
                    <p className="text-[11px] text-slate-400">How to reach this customer</p>
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label={<span>Customer name <span className="text-red-500">*</span></span>}>
                    <input className={inputCls} required value={form.customer_name} onChange={(e) => setField('customer_name', e.target.value)} placeholder="Acme Corp" />
                  </Field>
                  <Field label="Company / account">
                    <div className="relative">
                      <Building2 size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.account_name ?? ''} onChange={(e) => setField('account_name', e.target.value)} placeholder="Acme Inc." />
                    </div>
                  </Field>
                  <Field label="Designation">
                    <div className="relative">
                      <Briefcase size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.designation ?? ''} onChange={(e) => setField('designation', e.target.value)} placeholder="CTO / IT Manager" />
                    </div>
                  </Field>
                  <Field label="Distributor">
                    <div className="relative">
                      <Truck size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.distributor ?? ''} onChange={(e) => setField('distributor', e.target.value)} placeholder="Distributor name" />
                    </div>
                  </Field>
                  <Field label="Account manager name">
                    <div className="relative">
                      <UserCheck size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.account_manager_name ?? ''} onChange={(e) => setField('account_manager_name', e.target.value)} placeholder="Manager name" />
                    </div>
                  </Field>
                  <Field label="Account manager email">
                    <div className="relative">
                      <Mail size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input type="email" className={`${inputCls} pl-9`} value={form.account_manager_email ?? ''} onChange={(e) => setField('account_manager_email', e.target.value)} placeholder="manager@company.com" />
                    </div>
                  </Field>
                  <Field label={<span>Email <span className="text-red-500">*</span></span>}>
                    <div className="relative">
                      <Mail size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input type="email" className={`${inputCls} pl-9`} required value={form.email} onChange={(e) => setField('email', e.target.value)} placeholder="name@company.com" />
                    </div>
                  </Field>
                  <Field label="Phone">
                    <div className="relative">
                      <Phone size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.phone ?? ''} onChange={(e) => setField('phone', e.target.value)} placeholder="+1 …" />
                    </div>
                  </Field>
                  <Field label="City">
                    <div className="relative">
                      <MapPin size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.city ?? ''} onChange={(e) => setField('city', e.target.value)} placeholder="Mumbai" />
                    </div>
                  </Field>
                  <Field label="Website URL" className="sm:col-span-2">
                    <div className="relative">
                      <Globe size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.main_page_address ?? ''} onChange={(e) => setField('main_page_address', e.target.value)} placeholder="https://www.acme.com" />
                    </div>
                  </Field>
                  <Field label="Alternate emails">
                    <input className={inputCls} value={form.alternate_emails ?? ''} onChange={(e) => setField('alternate_emails', e.target.value)} placeholder="first@x.com, second@x.com" />
                  </Field>
                </div>
              </section>

              {/* pipeline */}
              <section>
                <div className="mb-3 flex items-center gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
                    <Tag size={15} />
                  </span>
                  <div>
                    <h3 className="font-display text-sm font-bold text-navy-900">Pipeline</h3>
                    <p className="text-[11px] text-slate-400">Categorize and assign the opportunity</p>
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label="Cloud operator">
                    <div className="relative">
                      <Cloud size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} list="cloud-ops" value={form.cloud ?? ''} onChange={(e) => setField('cloud', e.target.value)} placeholder="AWS / Azure / GCP" />
                    </div>
                    <datalist id="cloud-ops">
                      {lookups?.cloud_operators.map((c) => <option key={c.id} value={c.name} />)}
                    </datalist>
                  </Field>
                  <Field label="Segment">
                    <select className={selectCls} value={form.segment ?? ''} onChange={(e) => setField('segment', e.target.value)}>
                      <option value="">— select —</option>
                      {lookups?.segments.map((s) => <option key={s.id} value={s.name}>{s.name}</option>)}
                    </select>
                  </Field>
                  <Field label="Deal status">
                    <select className={selectCls} value={form.deal_status ?? ''} onChange={(e) => setField('deal_status', e.target.value)}>
                      <option value="">— select —</option>
                      {lookups?.statuses.map((s) => <option key={s.id} value={s.name}>{s.name}</option>)}
                    </select>
                    {lookups && lookups.statuses.length > 0 && (
                      <div className="mt-1.5 flex flex-wrap items-center gap-2">
                        {lookups.statuses.map((s) => (
                          <span key={s.id} className="inline-flex items-center gap-1 text-[10px] font-medium text-slate-400">
                            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: s.color || '#94a3b8' }} /> {s.name}
                          </span>
                        ))}
                      </div>
                    )}
                  </Field>
                  <Field label="Assigned to">
                    <div className="relative">
                      <UserCheck size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <select className={`${selectCls} pl-9`} value={form.assign_to_user_id ?? ''} onChange={(e) => setField('assign_to_user_id', e.target.value ? Number(e.target.value) : null)}>
                        <option value="">Unassigned</option>
                        {lookups?.users.map((u) => <option key={u.id} value={u.id}>{u.username}</option>)}
                      </select>
                    </div>
                  </Field>
                  <Field label="Opportunity ID">
                    <div className="relative">
                      <FileText size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.opportunity_id ?? ''} onChange={(e) => setField('opportunity_id', e.target.value)} placeholder="OPP-2026-001" />
                    </div>
                  </Field>
                  <Field label="Next action planned" className="lg:col-span-2">
                    <div className="relative">
                      <CalendarClock size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.next_action_planned ?? ''} onChange={(e) => setField('next_action_planned', e.target.value)} placeholder="Follow-up call on…" />
                    </div>
                  </Field>
                </div>
              </section>

              {/* modules */}
              <section>
                <div className="mb-3 flex items-center gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
                    <Boxes size={15} />
                  </span>
                  <div>
                    <h3 className="font-display text-sm font-bold text-navy-900">Modules</h3>
                    <p className="text-[11px] text-slate-400">Publish this customer to other modules</p>
                  </div>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-4 transition-colors hover:border-brand-teal/40">
                    <input type="checkbox" className="mt-0.5 h-4 w-4 accent-brand-teal" checked={enrollBilling} onChange={(e) => setEnrollBilling(e.target.checked)} />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-display text-sm font-bold text-navy-900">
                        <CreditCard size={14} className="text-brand-teal" /> Billing Customer
                      </div>
                      <p className="mt-1 text-xs text-slate-400">Create a billing profile from this customer's details so it appears under Billing Customer.</p>
                      {billingProfile && <span className="mt-1 inline-block text-[11px] font-semibold text-green-600">Profile linked</span>}
                    </div>
                  </label>
                  <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 p-4 transition-colors hover:border-brand-teal/40">
                    <input type="checkbox" className="mt-0.5 h-4 w-4 accent-brand-teal" checked={!!form.manage_services} onChange={(e) => setField('manage_services', e.target.checked)} />
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 font-display text-sm font-bold text-navy-900">
                        <Boxes size={14} className="text-brand-teal" /> Manage Services
                      </div>
                      <p className="mt-1 text-xs text-slate-400">Show this customer in the Manage Services module.</p>
                    </div>
                  </label>
                </div>
              </section>

              {/* aws & billing */}
              <section className="rounded-2xl border border-amber-200/70 bg-gradient-to-br from-amber-50/70 to-orange-50/50 p-5">
                <div className="mb-3 flex items-center gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-amber-500/15 text-amber-600">
                    <CreditCard size={15} />
                  </span>
                  <div>
                    <h3 className="font-display text-sm font-bold text-navy-900">AWS &amp; billing</h3>
                    <p className="text-[11px] text-slate-400">Cloud account references and commercial details</p>
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                  <Field label="AWS ID">
                    <div className="relative">
                      <Cloud size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input className={`${inputCls} pl-9`} value={form.aws_id ?? ''} onChange={(e) => setField('aws_id', e.target.value)} placeholder="acc-12345" />
                    </div>
                  </Field>
                  <Field label="AWS calculator link">
                    <div className="flex gap-1.5">
                      <input className={inputCls} value={form.aws_calculator_link ?? ''} onChange={(e) => setField('aws_calculator_link', e.target.value)} placeholder="https://calculator.aws/…" />
                      <a
                        href="https://calculator.aws"
                        target="_blank"
                        rel="noopener noreferrer"
                        title="Open AWS Pricing Calculator"
                        className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-amber-300/60 bg-white text-amber-600 transition-colors hover:bg-amber-500 hover:text-white"
                      >
                        <Calculator size={15} />
                      </a>
                    </div>
                  </Field>
                  <Field label="Bill & MRR">
                    <div className="space-y-2">
                      <div className="relative">
                        <CreditCard size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                        <input className={`${inputCls} pl-9`} value={form.billing ?? ''} onChange={(e) => setField('billing', e.target.value)} placeholder="Invoice / PO details" />
                      </div>
                      <BillMrrUpload customerId={customerId} />
                    </div>
                  </Field>
                </div>
              </section>

              {/* notes */}
              <section>
                <div className="mb-3 flex items-center gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
                    <MessageSquareText size={15} />
                  </span>
                  <div>
                    <h3 className="font-display text-sm font-bold text-navy-900">Internal notes</h3>
                    <p className="text-[11px] text-slate-400">Context for the team only — not shown to the customer</p>
                  </div>
                </div>
                <Field label="Internal notes">
                  <textarea
                    className={`${inputCls} min-h-[90px] resize-y`}
                    value={form.comment ?? ''}
                    onChange={(e) => setField('comment', e.target.value)}
                    placeholder="Key context, decisions, or follow-up background"
                  />
                </Field>
              </section>

              {formError && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{formError}</div>}

              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-5">
                <span className="mr-auto text-xs text-slate-400">Fields marked <span className="text-red-500">*</span> are required</span>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => setEditing(false)}
                >
                  Cancel
                </Button>
                <Button disabled={saveMutation.isPending} type="submit">
                  {saveMutation.isPending ? 'Saving…' : 'Save changes'}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

function DetailsTab({ customerId, onOpenHistory }: { customerId: number; onOpenHistory: () => void }) {
  const { data: customer } = useQuery({
    queryKey: ['customer', customerId],
    queryFn: () => customerApi.get(customerId),
  })
  const { data: lookups } = useQuery({ queryKey: ['lookups'], queryFn: customerApi.lookups })
  const { data: billingProfile } = useQuery({
    queryKey: ['billing-customer-for', customerId],
    queryFn: async () => {
      try {
        return await billingApi.customerByCustomer(customerId)
      } catch {
        return null
      }
    },
  })

  if (!customer) return null

  const assignee = lookups?.users.find((u) => u.id === customer.assign_to_user_id)
  const statusColor = lookups?.statuses.find((s) => s.name === customer.deal_status)?.color ?? '#94a3b8'

  function Row({ icon: Icon, label, children }: { icon: typeof Info; label: string; children: ReactNode }) {
    return (
      <div className="rounded-xl border border-slate-100 bg-slate-50/60 px-3.5 py-3 transition-colors hover:border-brand-teal/30 hover:bg-white">
        <div className="mb-1 flex items-center gap-1.5 font-display text-[10px] font-bold tracking-widest text-slate-500 uppercase">
          <Icon size={11} className="text-brand-teal" /> {label}
        </div>
        <div className="break-words text-sm text-slate-800">{children}</div>
      </div>
    )
  }

  function Sec({ icon: Icon, title, sub, children }: { icon: typeof Info; title: string; sub: string; children: ReactNode }) {
    return (
      <section>
        <div className="mb-3 flex items-center gap-2.5">
          <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
            <Icon size={15} />
          </span>
          <div>
            <h3 className="font-display text-sm font-bold text-navy-900">{title}</h3>
            <p className="text-[11px] text-slate-400">{sub}</p>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">{children}</div>
      </section>
    )
  }

  return (
    <Panel>
      <div className="space-y-8">
        <Sec icon={Users} title="Contact details" sub="How to reach this customer">
          <Row icon={Users} label="Customer name">{customer.customer_name}</Row>
          <Row icon={Building2} label="Company / account">{customer.account_name ?? '—'}</Row>
          <Row icon={Briefcase} label="Designation">{customer.designation ?? '—'}</Row>
          <Row icon={Truck} label="Distributor">{customer.distributor ?? '—'}</Row>
          <Row icon={UserCheck} label="Account manager">{customer.account_manager_name ?? '—'}</Row>
          <Row icon={Mail} label="Account manager email">
            {customer.account_manager_email ? (
              <a className="font-medium text-brand-teal-dark hover:underline" href={`mailto:${customer.account_manager_email}`}>{customer.account_manager_email}</a>
            ) : '—'}
          </Row>
          <Row icon={Mail} label="Email">
            {customer.email ? (
              <a className="font-medium text-brand-teal-dark hover:underline" href={`mailto:${customer.email}`}>{customer.email}</a>
            ) : '—'}
          </Row>
          <Row icon={FileSpreadsheet} label="Alternate emails">
            {customer.alternate_emails ? (
              <a className="text-brand-teal-dark hover:underline" href={`mailto:${customer.alternate_emails}`}>{customer.alternate_emails}</a>
            ) : '—'}
          </Row>
          <Row icon={Phone} label="Phone">
            {customer.phone ? (
              <a className="font-medium text-brand-teal-dark hover:underline" href={`tel:${customer.phone}`}>{customer.phone}</a>
            ) : '—'}
          </Row>
          <Row icon={MapPin} label="City">{customer.city ?? '—'}</Row>
          <Row icon={Globe} label="Website">
            {customer.main_page_address ? (
              <a className="inline-flex items-center gap-1 font-medium text-brand-teal-dark hover:underline" href={customer.main_page_address} target="_blank" rel="noopener noreferrer">
                {customer.main_page_address} <ExternalLink size={12} />
              </a>
            ) : '—'}
          </Row>
        </Sec>

        <Sec icon={Tag} title="Pipeline" sub="Categorization and ownership">
          <Row icon={Cloud} label="Cloud operator">{customer.cloud ?? '—'}</Row>
          <Row icon={Tag} label="Segment">{customer.segment ?? '—'}</Row>
          <Row icon={Info} label="Deal status">
            {customer.deal_status ? (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full" style={{ background: statusColor }} />
                <span className="font-semibold">{customer.deal_status}</span>
              </span>
            ) : '—'}
          </Row>
          <Row icon={UserCheck} label="Assigned to">{assignee?.username ?? 'Unassigned'}</Row>
          <Row icon={FileText} label="Opportunity ID">{customer.opportunity_id ?? '—'}</Row>
          <Row icon={CreditCard} label="Billing customer">
            {billingProfile ? (
              <Link to="/billing" className="font-semibold text-brand-teal-dark hover:underline">Yes — open billing</Link>
            ) : 'No'}
          </Row>
          <Row icon={Boxes} label="Manage services">
            {customer.manage_services ? (
              <Link to="/services" className="font-semibold text-brand-teal-dark hover:underline">Yes — open services</Link>
            ) : 'No'}
          </Row>
          <Row icon={ClipboardList} label="Discovery assessments">
            <Link to={`/manage-services/requirements/discovery?customer_id=${customerId}`} className="font-semibold text-brand-teal-dark hover:underline">Open discovery workspace</Link>
          </Row>
          <Row icon={Activity} label="Incidents">
            <Link to={`/manage-services/operations/incidents?customer_id=${customerId}`} className="font-semibold text-brand-teal-dark hover:underline">View customer incidents</Link>
          </Row>
          <Row icon={RefreshCw} label="Changes">
            <Link to={`/manage-services/operations/changes?customer_id=${customerId}`} className="font-semibold text-brand-teal-dark hover:underline">View customer changes</Link>
          </Row>
          <Row icon={CalendarClock} label="Next action planned">{customer.next_action_planned ?? '—'}</Row>
        </Sec>

        <section className="rounded-2xl border border-amber-200/70 bg-gradient-to-br from-amber-50/70 to-orange-50/50 p-5">
          <div className="mb-3 flex items-center gap-2.5">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-amber-500/15 text-amber-600">
              <CreditCard size={15} />
            </span>
            <div>
              <h3 className="font-display text-sm font-bold text-navy-900">AWS &amp; billing</h3>
              <p className="text-[11px] text-slate-400">Cloud account references and commercial details</p>
            </div>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Row icon={Cloud} label="AWS ID">{customer.aws_id ?? '—'}</Row>
            <Row icon={Calculator} label="AWS calculator link">
              {customer.aws_calculator_link ? (
                <a className="inline-flex max-w-full items-center gap-1 truncate font-medium text-amber-700 hover:underline" href={customer.aws_calculator_link} target="_blank" rel="noopener noreferrer">
                  Open calculator <ExternalLink size={12} className="shrink-0" />
                </a>
              ) : '—'}
            </Row>
            <Row icon={CreditCard} label="Bill & MRR">{customer.billing ?? '—'}</Row>
          </div>
        </section>

        <section>
          <div className="mb-3 flex flex-wrap items-center gap-2.5">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-xl bg-brand-teal/10 text-brand-teal-dark">
              <MessageSquareText size={15} />
            </span>
            <div className="min-w-0 flex-1">
              <h3 className="font-display text-sm font-bold text-navy-900">Internal notes</h3>
              <p className="text-[11px] text-slate-400">Context for the team only — not shown to the customer</p>
            </div>
            <button
              type="button"
              onClick={onOpenHistory}
              className="inline-flex items-center gap-1.5 rounded-lg border border-brand-teal/25 bg-brand-teal/5 px-3 py-1.5 font-display text-xs font-bold text-brand-teal-dark transition-colors hover:bg-brand-teal/10"
            >
              <HistoryIcon size={13} /> View activity timeline
            </button>
          </div>
          {customer.comment ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 text-sm leading-relaxed whitespace-pre-wrap text-slate-700">{customer.comment}</div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/40 p-4 text-sm text-slate-400">
              No internal notes yet. Use Edit to add background for your team.
            </div>
          )}
        </section>

        <div className="flex flex-wrap gap-x-8 gap-y-2 border-t border-slate-100 pt-4 text-xs text-slate-400">
          <span>Created <span className="font-semibold text-slate-600">{new Date(customer.created_at).toLocaleString()}</span></span>
          <span>Updated <span className="font-semibold text-slate-600">{new Date(customer.updated_at).toLocaleString()}</span></span>
        </div>
      </div>
    </Panel>
  )
}

type HistoryFilter = 'all' | 'notes' | 'email' | 'changes'

const historyActionLabels: Record<string, string> = {
  created: 'Opportunity created',
  updated: 'Details updated',
  update: 'Details updated',
  bulk_status: 'Status updated in bulk',
  bulk_segment: 'Segment updated in bulk',
  bulk_assign: 'Assignment updated in bulk',
  document: 'Document added',
  email: 'Email sent',
  lead: 'Moved to lead',
  note: 'Note added',
  call: 'Call logged',
  meeting: 'Meeting logged',
}

const historyFieldLabels: Record<string, string> = {
  email: 'Email',
  customer_name: 'Customer name',
  phone: 'Phone',
  deal_status: 'Deal status',
  segment: 'Segment',
  next_action_planned: 'Next action',
  assign_to_user_id: 'Assignee',
}

function historyLabel(entry: HistoryEntry): string {
  const action = entry.action.toLowerCase()
  if (action.startsWith('email')) return 'Email sent'
  return historyActionLabels[action] ?? action.replace(/[_-]+/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
}

function historyTone(entry: HistoryEntry): 'neutral' | 'teal' | 'cyan' | 'green' | 'coral' | 'navy' {
  const action = entry.action.toLowerCase()
  if (entry.tag_name === 'email' || action.startsWith('email')) return 'cyan'
  if (['note', 'call', 'meeting'].includes(action)) return 'green'
  if (action === 'created') return 'teal'
  if (action === 'document') return 'navy'
  if (action === 'lead' || entry.tag_name === 'lead') return 'coral'
  return 'neutral'
}

const historyToneClasses: Record<'neutral' | 'teal' | 'cyan' | 'green' | 'coral' | 'navy', string> = {
  neutral: 'bg-slate-100 text-slate-500',
  teal: 'bg-brand-teal/15 text-brand-teal-dark',
  cyan: 'bg-cyan-100 text-cyan-700',
  green: 'bg-green-100 text-green-700',
  coral: 'bg-red-100 text-red-600',
  navy: 'bg-navy-900/10 text-navy-800',
}

function historyIcon(entry: HistoryEntry) {
  const action = entry.action.toLowerCase()
  if (entry.tag_name === 'email' || action.startsWith('email')) return Mail
  if (action === 'document') return FileText
  if (action === 'created') return Plus
  if (['note', 'call', 'meeting'].includes(action)) return MessageSquareText
  if (action === 'lead') return Users
  return RefreshCw
}

function historyFilterOf(entry: HistoryEntry): Exclude<HistoryFilter, 'all'> {
  const action = entry.action.toLowerCase()
  if (entry.tag_name === 'email' || action.startsWith('email')) return 'email'
  if (['note', 'call', 'meeting'].includes(action) || entry.tag_name === 'note') return 'notes'
  return 'changes'
}

function humanizeHistorySummary(summary: string): string {
  return summary
    .split(';')
    .map((part) => {
      const text = part.trim()
      const match = text.match(/^([a-z_]+):\s*(.*?)\s*->\s*(.*)$/)
      if (!match) return text
      const field = match[1]
      const before = match[2]
      const after = match[3]
      const label = historyFieldLabels[field] ?? field.replace(/_/g, ' ')
      if (!before && after) return `${label} set to ${after}`
      if (before && !after) return `${label} cleared (was ${before})`
      return `${label} changed from ${before || '—'} to ${after || '—'}`
    })
    .filter(Boolean)
    .join(' · ')
}

function HistoryTab({ customerId }: { customerId: number }) {
  const queryClient = useQueryClient()
  const [filter, setFilter] = useState<HistoryFilter>('all')
  const [entryType, setEntryType] = useState<'note' | 'call' | 'meeting'>('note')
  const [note, setNote] = useState('')
  const [error, setError] = useState<string | null>(null)

  const history = useQuery({
    queryKey: ['customer-history', customerId],
    queryFn: () => customerApi.history(customerId),
    enabled: Number.isFinite(customerId) && customerId > 0,
  })

  const addMutation = useMutation({
    mutationFn: (summary: string) => customerApi.addHistory(customerId, {
      action: entryType,
      tag_name: 'note',
      changes_summary: summary,
    }),
    onSuccess: () => {
      setNote('')
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['customer-history', customerId] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Could not add the entry'),
  })

  const entries = history.data ?? []
  const visible = entries.filter((entry) => filter === 'all' || historyFilterOf(entry) === filter)
  const filters: { key: HistoryFilter; label: string }[] = [
    { key: 'all', label: 'All' },
    { key: 'notes', label: 'Notes & calls' },
    { key: 'email', label: 'Email' },
    { key: 'changes', label: 'Changes' },
  ]

  return (
    <div className="space-y-6">
      <Panel className="scroll-fade">
        <PanelTitle><Activity size={15} className="text-brand-teal" /> Activity history</PanelTitle>
        <div className="mb-5 flex flex-wrap items-center gap-2">
          {filters.map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setFilter(f.key)}
              className={`rounded-full border px-3 py-1.5 font-display text-xs font-bold transition-colors ${
                filter === f.key
                  ? 'border-brand-teal bg-brand-teal text-white'
                  : 'border-slate-200 bg-white text-slate-500 hover:border-brand-teal/40 hover:text-brand-teal-dark'
              }`}
            >
              {f.label}
            </button>
          ))}
          <span className="ml-auto flex items-center gap-2">
            {history.data && <Badge tone="teal">{entries.length} events</Badge>}
            <button
              type="button"
              disabled={history.isFetching}
              onClick={() => void history.refetch()}
              className="rounded-lg border border-slate-200 p-2 text-slate-400 transition-colors hover:border-brand-teal/40 hover:text-brand-teal-dark disabled:opacity-50"
              title="Refresh history"
            >
              <RefreshCw size={14} className={history.isFetching ? 'animate-spin' : ''} />
            </button>
          </span>
        </div>

        {history.isLoading ? (
          <Spinner label="Loading activity" />
        ) : history.isError ? (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">Could not load activity history.</div>
        ) : visible.length === 0 ? (
          <EmptyState message={filter === 'all' ? 'No activity recorded for this opportunity yet' : 'No entries match this filter'} />
        ) : (
          <div className="relative space-y-4 before:absolute before:bottom-4 before:left-[15px] before:top-4 before:w-px before:bg-gradient-to-b before:from-brand-teal/40 before:via-slate-200 before:to-transparent">
            {visible.map((entry) => {
              const Icon = historyIcon(entry)
              return (
                <div key={`${entry.id}-${entry.created_at}`} className="relative pl-11">
                  <span className={`absolute left-0 top-3 grid h-8 w-8 place-items-center rounded-full border-2 border-white shadow-sm ${historyToneClasses[historyTone(entry)]}`}>
                    <Icon size={14} />
                  </span>
                  <div className="rounded-xl border border-slate-100 bg-slate-50/60 p-4 transition-colors hover:border-brand-teal/30 hover:bg-white">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-display text-sm font-bold text-navy-900">{historyLabel(entry)}</span>
                      {entry.tag_name && <Badge tone={historyTone(entry)}>{entry.tag_name}</Badge>}
                      <span className="ml-auto inline-flex items-center gap-1 text-xs text-slate-400">
                        <Clock3 size={12} /> {formatRelative(entry.created_at)}
                      </span>
                    </div>
                    <p className="mt-2 text-sm leading-relaxed whitespace-pre-wrap text-slate-600">
                      {humanizeHistorySummary(entry.changes_summary)}
                    </p>
                    {entry.remark && (
                      <p className="mt-2 rounded-lg border border-slate-100 bg-white px-3 py-2 text-xs text-slate-500">{entry.remark}</p>
                    )}
                    <div className="mt-2 flex items-center gap-1.5 text-xs text-slate-400">
                      <UserCheck size={12} /> {entry.changed_by || 'system'}
                      <span className="text-slate-300">·</span>
                      {new Date(entry.created_at).toLocaleString()}
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.05s' }}>
        <PanelTitle><MessageSquareText size={15} className="text-brand-teal" /> Log an interaction</PanelTitle>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-[160px_1fr_auto] sm:items-end">
          <Field label="Type">
            <select className={selectCls} value={entryType} onChange={(e) => setEntryType(e.target.value as typeof entryType)}>
              <option value="note">Note</option>
              <option value="call">Call</option>
              <option value="meeting">Meeting</option>
            </select>
          </Field>
          <Field label="What happened">
            <textarea
              className={`${inputCls} min-h-[82px] resize-y`}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="e.g. Confirmed migration scope with the CTO; follow up with pricing on Friday."
            />
          </Field>
          <Button
            icon={<Plus size={14} />}
            disabled={addMutation.isPending || !note.trim()}
            onClick={() => {
              setError(null)
              addMutation.mutate(note.trim())
            }}
          >
            {addMutation.isPending ? 'Adding…' : 'Add entry'}
          </Button>
        </div>
        {error && <div className="mt-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{error}</div>}
      </Panel>
    </div>
  )
}

function formatRelative(iso: string): string {
  const d = new Date(iso)
  const diff = Date.now() - d.getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  const days = Math.floor(hrs / 24)
  if (days < 30) return `${days}d ago`
  return d.toLocaleDateString()
}

function formatBytes(bytes: number | null): string {
  if (bytes == null || bytes <= 0) return '—'
  const kb = bytes / 1024
  if (kb < 1024) return `${Math.round(kb)} KB`
  const mb = kb / 1024
  return `${mb.toFixed(1)} MB`
}

function fileMeta(name: string): { icon: typeof FileText; color: string; badge: string } {
  const ext = (name.split('.').pop() || '').toLowerCase()
  if (['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'bmp'].includes(ext)) return { icon: FileImage, color: 'from-green-500 to-emerald-600', badge: 'image' }
  if (['mp4', 'mov', 'avi', 'mkv', 'webm'].includes(ext)) return { icon: Film, color: 'from-rose-500 to-pink-600', badge: 'video' }
  if (['pdf'].includes(ext)) return { icon: FileText, color: 'from-red-500 to-rose-600', badge: 'pdf' }
  if (['zip', 'rar', '7z', 'tar', 'gz'].includes(ext)) return { icon: FileArchive, color: 'from-amber-500 to-orange-600', badge: 'archive' }
  if (['xls', 'xlsx', 'csv', 'ods'].includes(ext)) return { icon: FileSpreadsheet, color: 'from-green-500 to-teal-600', badge: 'sheet' }
  if (['doc', 'docx', 'txt', 'md', 'rtf'].includes(ext)) return { icon: FileText, color: 'from-sky-500 to-blue-600', badge: 'doc' }
  return { icon: FileText, color: 'from-slate-500 to-slate-700', badge: ext || 'file' }
}

function DocumentsTab({ customerId }: { customerId: number }) {
  const queryClient = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)

  const docs = useQuery({
    queryKey: ['customer-documents', customerId],
    queryFn: () => documentApi.list(customerId),
  })
  const sows = useQuery({
    queryKey: ['sows', customerId],
    queryFn: () => documentApi.sows(customerId),
  })

  const [docType, setDocType] = useState<DocumentType>('opportunity')
  const [description, setDescription] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [selectedSow, setSelectedSow] = useState<number | null>(null)
  const [preview, setPreview] = useState<{
    filename: string
    content?: string | null
    blobUrl?: string | null
    loading: boolean
    error?: string | null
  } | null>(null)

  const uploadMutation = useMutation({
    mutationFn: (file: File) => documentApi.upload(customerId, file, description || undefined, docType),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['customer-documents'] })
      setDescription('')
      if (fileRef.current) fileRef.current.value = ''
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Upload failed'),
  })

  const typeMutation = useMutation({
    mutationFn: ({ id, doc_type }: { id: number; doc_type: DocumentType }) =>
      documentApi.update(id, { doc_type }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['customer-documents'] }),
    onError: (e) => setError(e instanceof Error ? e.message : 'Could not change document type'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => documentApi.remove(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['customer-documents'] }),
  })

  const deleteSowMutation = useMutation({
    mutationFn: (id: number) => documentApi.deleteSow(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['sows'] })
      setSelectedSow(null)
    },
  })

  const sendEmailMutation = useMutation({
    mutationFn: (id: number) => documentApi.sendSowEmail(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['email-logs'] }),
  })

  async function download(docId: number, filename: string) {
    try {
      const blob = await documentApi.download(docId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Download failed')
    }
  }

  async function view(docId: number, filename: string, mimeType?: string | null) {
    setPreview({ filename, loading: true })
    try {
      const blob = await documentApi.download(docId)
      if (isTextPreview(filename, mimeType)) {
        const text = await blob.text()
        setPreview({ filename, content: text, loading: false })
      } else {
        const url = URL.createObjectURL(blob)
        setPreview({ filename, blobUrl: url, loading: false })
      }
    } catch (e) {
      setPreview({
        filename,
        loading: false,
        error: e instanceof Error ? e.message : 'Could not load preview',
      })
    }
  }

  async function downloadSow(sowId: number, filename: string) {
    try {
      const blob = await documentApi.downloadSow(sowId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = filename || 'sow.docx'
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Download failed')
    }
  }

  return (
    <div className="space-y-6">
      <Panel className="scroll-fade">
        <PanelTitle><FolderUp size={15} className="text-brand-teal" /> Upload file</PanelTitle>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
          <div className="sm:w-56">
            <Field label="Document type">
              <DocumentTypeSelect value={docType} onChange={setDocType} />
            </Field>
          </div>
          <div className="flex-1">
            <Field label="Description">
              <input
                className={inputCls}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g. Signed SOW, invoice, architecture doc…"
              />
            </Field>
          </div>
          <input
            ref={fileRef}
            type="file"
            className="hidden"
            onChange={(e) => {
              setError(null)
              const f = e.target.files?.[0]
              if (f) uploadMutation.mutate(f)
            }}
          />
          <Button icon={<FolderUp size={15} />} disabled={uploadMutation.isPending} onClick={() => fileRef.current?.click()}>
            {uploadMutation.isPending ? 'Uploading…' : 'Choose file'}
          </Button>
        </div>
        {error && <div className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">⚠ {error}</div>}
      </Panel>

      <Panel className="scroll-fade">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <PanelTitle><FileText size={15} className="text-brand-teal" /> Stored files</PanelTitle>
          {docs.data && <Badge tone="teal">{docs.data.length} file{docs.data.length === 1 ? '' : 's'}</Badge>}
        </div>
        {docs.isLoading ? (
          <Spinner label="Loading files" />
        ) : (
          <div className="space-y-6">
            {DOCUMENT_TYPES.map((type) => {
              const items = (docs.data ?? []).filter((d) => d.doc_type === type)
              return (
                <section key={type}>
                  <div className="mb-2 flex flex-wrap items-center gap-2">
                    <DocumentTypeBadge type={type} />
                    <span className="text-xs text-slate-400">{items.length} file{items.length === 1 ? '' : 's'}</span>
                  </div>
                  {items.length === 0 ? (
                    <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/40 px-4 py-3 text-xs text-slate-400">No files in this category yet</div>
                  ) : (
                    <div className="space-y-2">
                      {items.map((d) => {
                        const meta = fileMeta(d.original_filename)
                        const Icon = meta.icon
                        return (
                          <div key={d.id} className="group flex items-center justify-between gap-3 rounded-xl border border-slate-200 px-4 py-3 transition-colors hover:border-brand-teal/30 hover:bg-slate-50/60">
                            <div className="flex min-w-0 items-center gap-3">
                              <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br ${meta.color} text-white shadow-sm`}>
                                <Icon size={17} />
                              </span>
                              <div className="min-w-0">
                                <div className="truncate font-display text-sm font-semibold text-navy-900">{d.original_filename}</div>
                                {d.description && <div className="truncate text-xs text-slate-500">{d.description}</div>}
                                <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs text-slate-400">
                                  <span>{formatBytes(d.file_size_bytes)}</span>
                                  <span className="text-slate-300">·</span>
                                  <span title={new Date(d.created_at).toLocaleString()}>{formatRelative(d.created_at)}</span>
                                </div>
                              </div>
                            </div>
                            <div className="flex items-center gap-1">
                              <DocumentTypeSelect
                                value={d.doc_type}
                                onChange={(doc_type) => typeMutation.mutate({ id: d.id, doc_type })}
                                className="!w-auto !py-1 !text-[11px]"
                              />
                              <Badge tone="neutral">{meta.badge}</Badge>
                              {d.blob_url && (
                                <a className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-brand-teal/10 hover:text-brand-teal-dark" title="Open in OneDrive" href={d.blob_url} target="_blank" rel="noopener noreferrer">
                                  <ExternalLink size={15} />
                                </a>
                              )}
                              <button className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-brand-teal/10 hover:text-brand-teal-dark" title="View" onClick={() => view(d.id, d.original_filename, d.mime_type)}>
                                <Eye size={15} />
                              </button>
                              <button className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-brand-teal/10 hover:text-brand-teal-dark" title="Download" onClick={() => download(d.id, d.original_filename)}>
                                <Download size={15} />
                              </button>
                              <button className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-500" title="Delete" onClick={() => { if (confirm('Delete this file?')) deleteMutation.mutate(d.id) }}>
                                <Trash2 size={14} />
                              </button>
                            </div>
                          </div>
                        )
                      })}
                    </div>
                  )}
                </section>
              )
            })}
          </div>
        )}
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.1s' }}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <PanelTitle><FilePlus2 size={15} className="text-brand-teal" /> SOW library</PanelTitle>
          {sows.data && <Badge tone="neutral">{sows.data.length} SOW{sows.data.length === 1 ? '' : 's'}</Badge>}
        </div>
        {sows.isLoading ? (
          <Spinner label="Loading SOWs" />
        ) : sows.data?.length ? (
          <div className="space-y-3">
            {sows.data.map((s) => (
              <div key={s.id} className="overflow-hidden rounded-2xl border border-slate-200">
                <button
                  className="flex w-full items-center justify-between gap-3 p-4 text-left hover:bg-slate-50/60"
                  onClick={() => setSelectedSow((cur) => (cur === s.id ? null : s.id))}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-teal to-brand-cyan text-white">
                      <FileText size={16} />
                    </span>
                    <div className="min-w-0">
                      <div className="truncate font-display font-bold text-navy-900">{s.sow_title ?? 'Untitled SOW'}</div>
                      <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-xs text-slate-500">
                        <span>v{s.version}</span>
                        {s.created_by && <><span className="text-slate-300">·</span><span>{s.created_by}</span></>}
                        <span className="text-slate-300">·</span>
                        <span title={new Date(s.created_at).toLocaleString()}>{formatRelative(s.created_at)}</span>
                      </div>
                    </div>
                  </div>
                  <Badge tone={s.status === 'draft' ? 'neutral' : s.status === 'sent' ? 'teal' : 'neutral'}>{s.status}</Badge>
                </button>
                {selectedSow === s.id && (
                  <div className="border-t border-slate-100 p-4">
                    <div className="mb-3 flex items-center gap-2">
                      <Button variant="outline" className="!px-3 !py-1.5 text-xs" icon={<Download size={13} />} onClick={() => downloadSow(s.id, `${s.sow_title ?? 'SOW'}.docx`)}>
                        Download
                      </Button>
                      <Button variant="outline" className="!px-3 !py-1.5 text-xs" icon={<Mail size={13} />} disabled={sendEmailMutation.isPending} onClick={() => sendEmailMutation.mutate(s.id)}>
                        {sendEmailMutation.isPending ? 'Sending…' : 'Email to customer'}
                      </Button>
                      <Button variant="ghost" className="!px-3 !py-1.5 text-xs text-red-500" icon={<Trash2 size={13} />} onClick={() => { if (confirm('Delete this SOW?')) deleteSowMutation.mutate(s.id) }}>
                        Delete
                      </Button>
                    </div>
                    <iframe title={s.sow_title ?? 'SOW'} srcDoc={s.content_html ?? ''} className="h-80 w-full rounded-xl border border-slate-200 bg-white" />
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState message="No SOWs generated for this opportunity yet" />
        )}
      </Panel>

      {preview && (
        <FilePreviewModal
          filename={preview.filename}
          content={preview.content}
          blobUrl={preview.blobUrl}
          loading={preview.loading}
          error={preview.error}
          onClose={() => {
            if (preview.blobUrl) URL.revokeObjectURL(preview.blobUrl)
            setPreview(null)
          }}
        />
      )}
    </div>
  )
}

function FinancialsTab({ customerId }: { customerId: number }) {
  const queryClient = useQueryClient()
  const { data: fin } = useQuery({
    queryKey: ['financials', customerId],
    queryFn: () => customerApi.financials(customerId),
  })
  const [form, setForm] = useState({
    expected_mrr: '',
    expected_arr: '',
    credits_requested: '',
    credits_gets: '',
    phases_to_distribute: '',
  })

  useEffect(() => {
    if (fin) {
      setForm({
        expected_mrr: fin.expected_mrr != null ? String(fin.expected_mrr) : '',
        expected_arr: fin.expected_arr != null ? String(fin.expected_arr) : '',
        credits_requested: fin.credits_requested != null ? String(fin.credits_requested) : '',
        credits_gets: fin.credits_gets != null ? String(fin.credits_gets) : '',
        phases_to_distribute: fin.phases_to_distribute != null ? String(fin.phases_to_distribute) : '',
      })
    }
  }, [fin])

  const saveMutation = useMutation({
    mutationFn: () =>
      customerApi.updateFinancials(customerId, {
        expected_mrr: form.expected_mrr === '' ? null : Number(form.expected_mrr),
        expected_arr: form.expected_arr === '' ? null : Number(form.expected_arr),
        credits_requested: form.credits_requested === '' ? null : Number(form.credits_requested),
        credits_gets: form.credits_gets === '' ? null : Number(form.credits_gets),
        phases_to_distribute: form.phases_to_distribute === '' ? null : Number(form.phases_to_distribute),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['financials', customerId] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })

  const cards = [
    { label: 'Expected MRR', value: fin?.expected_mrr, bg: 'from-brand-cyan to-brand-teal', sign: true },
    { label: 'Expected ARR', value: fin?.expected_arr, bg: 'from-brand-teal to-brand-teal-dark', sign: true },
    { label: 'Credits requested', value: fin?.credits_requested, bg: 'from-amber-400 to-orange-500', sign: true },
    { label: 'Credits gets', value: fin?.credits_gets, bg: 'from-violet-500 to-purple-600', sign: true },
    { label: 'Phases to distribute', value: fin?.phases_to_distribute, bg: 'from-sky-500 to-cyan-600', sign: false },
  ]

  function field(key: keyof typeof form, fallback: string) {
    return {
      placeholder: fallback,
      value: form[key],
      onChange: (e: React.ChangeEvent<HTMLInputElement>) =>
        setForm((f) => ({ ...f, [key]: e.target.value })),
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Panel className="scroll-fade">
        <PanelTitle><Banknote size={15} className="text-brand-teal" /> Financial snapshot</PanelTitle>
        <div className="stagger grid grid-cols-1 gap-4 sm:grid-cols-2">
          {cards.map((c) => (
            <div key={c.label} className="relative overflow-hidden rounded-2xl border border-slate-200 p-4 transition-all duration-300 hover:-translate-y-0.5 hover:shadow-lg">
              <div className={`absolute -right-5 -top-5 h-20 w-20 rounded-full bg-gradient-to-br ${c.bg} opacity-10`} />
              <div className="font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">{c.label}</div>
              <div className={`mt-1 font-display text-2xl font-bold ${c.sign ? 'text-navy-900' : 'text-navy-900'}`}>
                {c.value != null ? `$${Number(c.value).toLocaleString()}` : '—'}
              </div>
            </div>
          ))}
        </div>
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.1s' }}>
        <PanelTitle><Banknote size={15} className="text-brand-teal" /> Update figures</PanelTitle>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Field label="Expected MRR ($)">
            <input type="number" step="0.01" className={inputCls} {...field('expected_mrr', fin?.expected_mrr != null ? String(fin.expected_mrr) : '')} />
          </Field>
          <Field label="Expected ARR ($)">
            <input type="number" step="0.01" className={inputCls} {...field('expected_arr', fin?.expected_arr != null ? String(fin.expected_arr) : '')} />
          </Field>
          <Field label="Credits requested ($)">
            <input type="number" step="0.01" className={inputCls} {...field('credits_requested', fin?.credits_requested != null ? String(fin.credits_requested) : '')} />
          </Field>
          <Field label="Credits gets ($)">
            <input type="number" step="0.01" className={inputCls} {...field('credits_gets', fin?.credits_gets != null ? String(fin.credits_gets) : '')} />
          </Field>
          <Field label="Phases to distribute">
            <input type="number" min="1" step="1" className={inputCls} {...field('phases_to_distribute', fin?.phases_to_distribute != null ? String(fin.phases_to_distribute) : '')} />
          </Field>
        </div>
        <div className="mt-5">
          <Button onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? 'Saving…' : 'Save financials'}
          </Button>
        </div>
      </Panel>
    </div>
  )
}
function AssistOneTab({ customerId }: { customerId: number }) {
  const queryClient = useQueryClient()
  const [title, setTitle] = useState('')
  const [error, setError] = useState<string | null>(null)
  const meetings = useQuery({
    queryKey: ['assistone-meetings', customerId],
    queryFn: () => assistoneApi.meetings(customerId),
  })
  const tasks = useQuery({
    queryKey: ['crm-tasks', customerId],
    queryFn: () => assistoneApi.tasks(customerId),
  })
  const createTask = useMutation({
    mutationFn: () => assistoneApi.createTask(customerId, { title: title.trim() }),
    onSuccess: () => {
      setTitle('')
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['crm-tasks', customerId] })
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Could not create task'),
  })
  const createFromActionItem = useMutation({
    mutationFn: (payload: { meetingId: string; versionId: string; item: { id: string; title: string; details: string | null; owner_email: string | null; due_at: string | null } }) =>
      assistoneApi.createTaskFromAction(customerId, {
        source_meeting_id: payload.meetingId,
        summary_version_id: payload.versionId,
        crm_customer_id: customerId,
        action_items: [{
          idempotency_key: `action_item:${payload.item.id}`,
          title: payload.item.title,
          description: payload.item.details,
          owner_email: payload.item.owner_email,
          due_at: payload.item.due_at,
        }],
      }),
    onSuccess: () => {
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['crm-tasks', customerId] })
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Could not create task from action item'),
  })

  return (
    <div className="space-y-6">
      <Panel className="scroll-fade">
        <PanelTitle><Bot size={15} className="text-brand-teal" /> AssistOne meeting history</PanelTitle>
        {meetings.isLoading ? <Spinner label="Loading AssistOne meetings" /> : meetings.isError ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
            AssistOne meetings are unavailable. Check AssistOne API configuration and permissions.
          </div>
        ) : !meetings.data?.meetings.length ? (
          <EmptyState message="No approved AssistOne meetings linked to this customer yet" />
        ) : (
          <div className="space-y-3">
            {meetings.data.meetings.map((m) => (
              <div key={m.meeting_id} className="rounded-xl border border-slate-200 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-display text-sm font-bold text-navy-900">{m.subject || 'Untitled meeting'}</span>
                  <Badge tone="teal">{m.status}</Badge>
                  {m.start_at && <span className="text-xs text-slate-400">{new Date(m.start_at).toLocaleString()}</span>}
                </div>
                {m.approved_summary ? (
                  <div className="mt-3 space-y-2">
                    <p className="text-sm whitespace-pre-wrap text-slate-700">{m.approved_summary.summary_text}</p>
                    {m.approved_summary.action_items.length > 0 && (
                      <div className="space-y-1">
                        {m.approved_summary.action_items.map((item) => {
                          const linked = (tasks.data ?? []).some((t) => t.source_action_item_id === item.id)
                          return (
                            <div key={item.id} className="flex flex-wrap items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
                              <span className="font-semibold text-slate-800">{item.title}</span>
                              {item.owner_email ? <span>owner: {item.owner_email}</span> : null}
                              {item.due_at ? <span>due: {new Date(item.due_at).toLocaleString()}</span> : null}
                              <span className="text-slate-400">({item.origin})</span>
                              <button
                                type="button"
                                disabled={linked || createFromActionItem.isPending}
                                onClick={() => m.approved_summary && createFromActionItem.mutate({ meetingId: m.meeting_id, versionId: m.approved_summary.id, item })}
                                className="ml-auto rounded-md border border-slate-200 px-2 py-1 font-semibold text-slate-700 hover:bg-white disabled:opacity-50"
                              >
                                {linked ? 'Task created' : 'Create CRM task'}
                              </button>
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                ) : <p className="mt-2 text-sm text-slate-400">No approved summary yet.</p>}
              </div>
            ))}
          </div>
        )}
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.05s' }}>
        <PanelTitle><CheckCircle2 size={15} className="text-brand-teal" /> CRM tasks from AssistOne/manual</PanelTitle>
        <div className="mb-4 flex flex-col gap-2 sm:flex-row">
          <input className={inputCls} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Add a manual follow-up task" />
          <Button icon={<Plus size={14} />} disabled={createTask.isPending || !title.trim()} onClick={() => { setError(null); createTask.mutate() }}>
            {createTask.isPending ? 'Adding...' : 'Add task'}
          </Button>
        </div>
        {error && <div className="mb-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{error}</div>}
        {tasks.isLoading ? <Spinner label="Loading tasks" /> : !tasks.data?.length ? (
          <EmptyState message="No tasks for this customer yet" />
        ) : (
          <div className="space-y-2">
            {tasks.data.map((task) => (
              <div key={task.id} className="rounded-xl border border-slate-200 px-4 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-display text-sm font-bold text-navy-900">{task.title}</span>
                  <Badge tone={task.source === 'assistone' ? 'teal' : 'neutral'}>{task.source}</Badge>
                  <Badge tone="neutral">{task.status}</Badge>
                  {task.due_at && <span className="text-xs text-slate-400">due {new Date(task.due_at).toLocaleString()}</span>}
                </div>
                {task.description && <p className="mt-1 text-sm text-slate-600">{task.description}</p>}
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  )
}
