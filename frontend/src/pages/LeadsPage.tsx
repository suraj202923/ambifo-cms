import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Mail,
  MapPin,
  Pencil,
  Phone,
  Plus,
  Search,
  Tag,
  Target,
  Trash2,
  Users,
  X,
} from 'lucide-react'
import { leadApi } from '../api'
import type { Customer, Lead, LeadCreate, LeadStats } from '../api/types'
import { Badge, Button, EmptyState, Field, inputCls, PageHead, selectCls, Spinner } from '../components/ui'

const PAGE_SIZE = 20
const EDITABLE_STATUSES = ['new', 'contacted', 'qualified', 'lost'] as const

type Tone = 'neutral' | 'teal' | 'cyan' | 'green' | 'coral' | 'navy'

const STATUS_TONES: Record<string, Tone> = {
  new: 'teal',
  contacted: 'cyan',
  qualified: 'green',
  converted: 'navy',
  lost: 'coral',
}

const statusLabel = (s: string) => (s === 'converted' ? 'Opportunity' : s.charAt(0).toUpperCase() + s.slice(1))
const statusTone = (s: string): Tone => STATUS_TONES[s] ?? 'neutral'

type WebLeadSubmission = {
  form: string
  submitted_at: string
  payload: Record<string, unknown>
}

function parseWebLeadPayload(raw: string | null | undefined): WebLeadSubmission[] {
  if (!raw) return []
  try {
    const parsed = JSON.parse(raw)
    const submissions = parsed?.submissions
    if (!Array.isArray(submissions)) return []
    return submissions
      .filter((item) => item && typeof item.payload === 'object' && item.payload !== null)
      .reverse() as WebLeadSubmission[]
  } catch {
    return []
  }
}

function displayWebValue(value: unknown): string {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (Array.isArray(value)) return value.map(displayWebValue).join(', ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function webLabel(key: string): string {
  return key.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

function useDebounced<T>(value: T, delay = 300): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}

function formatRelative(iso: string) {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  const days = Math.floor(hrs / 24)
  if (days < 30) return `${days}d ago`
  return new Date(iso).toLocaleDateString()
}

const EMPTY_FORM: LeadCreate = {
  lead_name: '',
  email: '',
  phone: '',
  company: '',
  city: '',
  source: '',
  tags: '',
  notes: '',
  lead_status: 'new',
}

function toForm(l: Lead): LeadCreate {
  return {
    lead_name: l.lead_name,
    email: l.email,
    phone: l.phone,
    company: l.company,
    city: l.city,
    source: l.source,
    tags: l.tags,
    notes: l.notes,
    lead_status: l.lead_status,
  }
}

type DrawerState =
  | { mode: 'view'; lead: Lead }
  | { mode: 'edit'; lead: Lead }
  | { mode: 'create' }
  | null

function InfoRow({ icon, label, value }: { icon: ReactNode; label: string; value: string | null }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5">
      <div className="flex items-center gap-1.5 text-[11px] font-bold tracking-wide text-slate-400 uppercase">
        {icon}
        {label}
      </div>
      <div className="mt-0.5 truncate text-sm font-semibold text-navy-900">{value || '—'}</div>
    </div>
  )
}

export default function LeadsPage({ sourceFilter }: { sourceFilter?: string } = {}) {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebounced(search)
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [sortKey, setSortKey] = useState<'name' | 'status' | 'created'>('created')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [drawer, setDrawer] = useState<DrawerState>(null)
  const [form, setForm] = useState<LeadCreate>(EMPTY_FORM)
  const [formError, setFormError] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<Lead | null>(null)
  const [convertTarget, setConvertTarget] = useState<Lead | null>(null)
  const [convertResult, setConvertResult] = useState<Customer | null>(null)
  const [convertError, setConvertError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const { data: leads, isLoading, isError } = useQuery({
    queryKey: ['leads', sourceFilter ?? '', debouncedSearch, status, page],
    queryFn: () =>
      leadApi.list({
        search: debouncedSearch || undefined,
        lead_status: status || undefined,
        source: sourceFilter || undefined,
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
      }),
  })
  const { data: stats } = useQuery<LeadStats>({
    queryKey: ['lead-stats', sourceFilter ?? '', debouncedSearch],
    queryFn: () => leadApi.stats(debouncedSearch || undefined, sourceFilter || undefined),
  })

  const editingLead = drawer?.mode === 'edit' ? drawer.lead : null

  const createMutation = useMutation({
    mutationFn: (payload: LeadCreate) =>
      editingLead ? leadApi.update(editingLead.id, payload) : leadApi.create(payload),
    onSuccess: (saved) => {
      queryClient.invalidateQueries({ queryKey: ['leads'] })
      queryClient.invalidateQueries({ queryKey: ['lead-stats'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      setForm({ ...EMPTY_FORM, source: sourceFilter ?? '' })
      setFormError(null)
      setDrawer({ mode: 'view', lead: saved })
    },
    onError: (e) => setFormError(e instanceof Error ? e.message : 'Save failed'),
  })

  const deleteMutation = useMutation({
    mutationFn: (lead: Lead) => leadApi.remove(lead.id),
    onSuccess: (_res, lead) => {
      setConfirmDelete(null)
      queryClient.invalidateQueries({ queryKey: ['leads'] })
      queryClient.invalidateQueries({ queryKey: ['lead-stats'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      setDrawer((d) => {
        if (!d || d.mode === 'create') return d
        return d.lead.id === lead.id ? null : d
      })
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Delete failed'),
  })

  const statusMutation = useMutation({
    mutationFn: ({ id, lead_status }: { id: number; lead_status: string }) =>
      leadApi.update(id, { lead_status }),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['leads'] })
      queryClient.invalidateQueries({ queryKey: ['lead-stats'] })
      setDrawer((d) => (d && d.mode === 'view' && d.lead.id === updated.id ? { mode: 'view', lead: updated } : d))
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Status update failed'),
  })

  const convertMutation = useMutation({
    mutationFn: async ({ lead, qualify }: { lead: Lead; qualify: boolean }) => {
      if (qualify) await leadApi.update(lead.id, { lead_status: 'qualified' })
      return leadApi.convert(lead.id)
    },
    onSuccess: (customer) => {
      queryClient.invalidateQueries({ queryKey: ['leads'] })
      queryClient.invalidateQueries({ queryKey: ['lead-stats'] })
      queryClient.invalidateQueries({ queryKey: ['customers'] })
      queryClient.invalidateQueries({ queryKey: ['dashboard'] })
      setDrawer(null)
      setConvertResult(customer)
    },
    onError: (e) => setConvertError(e instanceof Error ? e.message : 'Conversion failed'),
  })

  function set<K extends keyof LeadCreate>(key: K, value: LeadCreate[K]) {
    setForm((f) => ({ ...f, [key]: value }))
  }

  function openCreate() {
    setForm({ ...EMPTY_FORM, source: sourceFilter ?? '' })
    setFormError(null)
    setDrawer({ mode: 'create' })
  }

  function openView(lead: Lead) {
    setDrawer({ mode: 'view', lead })
  }

  function startEdit(lead: Lead) {
    setForm(toForm(lead))
    setFormError(null)
    setDrawer({ mode: 'edit', lead })
  }

  function closeDrawer() {
    setDrawer(null)
    setFormError(null)
  }

  function requestConvert(lead: Lead) {
    setError(null)
    setConvertError(null)
    setConvertResult(null)
    setConvertTarget(lead)
  }

  function closeConvert() {
    setConvertTarget(null)
    setConvertResult(null)
    setConvertError(null)
  }

  function submitForm(e: React.FormEvent) {
    e.preventDefault()
    setFormError(null)
    if (!form.lead_name?.trim() && !form.email?.trim()) {
      setFormError('Provide at least a name or an email address')
      return
    }
    createMutation.mutate(form)
  }

  const isConverted = (l: Lead) => l.converted_customer_id != null

  const total = stats?.total ?? leads?.length ?? 0
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))
  const pageLeads = leads
    ? [...leads].sort((a, b) => {
        let cmp = 0
        if (sortKey === 'name') cmp = (a.lead_name ?? '').localeCompare(b.lead_name ?? '')
        else if (sortKey === 'status') cmp = a.lead_status.localeCompare(b.lead_status)
        else if (sortKey === 'created') cmp = new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
        return sortDir === 'asc' ? cmp : -cmp
      })
    : []

  function toggleSort(key: 'name' | 'status' | 'created') {
    if (sortKey === key) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    else {
      setSortKey(key)
      setSortDir('asc')
    }
  }
  const sortArrow = (key: 'name' | 'status' | 'created') =>
    sortKey === key ? (sortDir === 'asc' ? ' ▲' : ' ▼') : ''

  const kpiStrip = [
    { label: 'Total leads', value: stats?.total ?? 0, sub: 'across your funnel', icon: Users, bg: 'from-brand-teal to-brand-teal-dark' },
    { label: 'New', value: stats?.new ?? 0, sub: `${stats?.contacted ?? 0} contacted`, icon: Plus, bg: 'from-brand-cyan to-brand-teal' },
    { label: 'Qualified', value: stats?.qualified ?? 0, sub: 'ready to convert', icon: Target, bg: 'from-green-500 to-emerald-600' },
    { label: 'Opportunities', value: stats?.converted ?? 0, sub: 'moved to opportunity', icon: CheckCircle2, bg: 'from-navy-700 to-navy-900' },
  ]

  const statusTabs = [
    { key: '', label: 'All', count: stats?.total ?? 0 },
    { key: 'new', label: 'New', count: stats?.new ?? 0 },
    { key: 'contacted', label: 'Contacted', count: stats?.contacted ?? 0 },
    { key: 'qualified', label: 'Qualified', count: stats?.qualified ?? 0 },
    { key: 'converted', label: 'Opportunity', count: stats?.converted ?? 0 },
    { key: 'lost', label: 'Lost', count: stats?.lost ?? 0 },
  ]

  const hasFilter = search.trim() !== '' || status !== ''
  const isQualified = convertTarget?.lead_status === 'qualified'
  const drawerTitle =
    drawer?.mode === 'create'
      ? 'New lead'
      : drawer?.mode === 'edit'
        ? 'Edit lead'
        : drawer?.mode === 'view'
          ? drawer.lead.lead_name || 'Lead'
          : ''
  const drawerSubtitle =
    drawer?.mode === 'create'
      ? 'Add a new prospect to your funnel'
      : drawer?.mode === 'edit'
        ? 'Update lead details'
        : drawer?.mode === 'view'
          ? drawer.lead.company || drawer.lead.email || `Lead #${drawer.lead.id}`
          : ''

  return (
    <div>
      <PageHead
        title={sourceFilter ? 'Website Leads' : 'Leads'}
        subtitle={`${total.toLocaleString()} ${sourceFilter ? 'website leads' : 'leads across your funnel'}`}
        actions={
          <Button icon={<Plus size={16} />} onClick={openCreate}>
            Add lead
          </Button>
        }
      />

      <div className="stagger mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpiStrip.map((k) => (
          <div
            key={k.label}
            className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-navy-900/10"
          >
            <div className={`absolute -right-6 -top-6 h-24 w-24 rounded-full bg-gradient-to-br ${k.bg} opacity-[0.08] transition-transform duration-500 group-hover:scale-150`} />
            <div className="flex items-center justify-between">
              <span className="font-display text-xs font-bold tracking-widest text-slate-500 uppercase">{k.label}</span>
              <span className={`flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br ${k.bg} text-white shadow-md`}>
                <k.icon size={17} />
              </span>
            </div>
            <div className="mt-3 font-display text-3xl font-bold text-navy-900">{k.value}</div>
            <div className="mt-1 text-xs text-slate-500">{k.sub}</div>
          </div>
        ))}
      </div>

      <div className="stagger mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm">
          {statusTabs.map((t) => (
            <button
              key={t.key}
              type="button"
              onClick={() => {
                setStatus(t.key)
                setPage(1)
              }}
              className={`flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 font-display text-xs font-bold transition-all ${
                status === t.key ? 'bg-navy-900 text-white shadow-sm' : 'text-slate-500 hover:bg-slate-100'
              }`}
            >
              {t.label}
              <span className={`rounded-full px-1.5 text-[10px] ${status === t.key ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'}`}>
                {t.count}
              </span>
            </button>
          ))}
        </div>
        <div className="relative min-w-[240px] flex-1 sm:max-w-xs">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            className={`${inputCls} pl-9`}
            placeholder="Search name, email, company…"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value)
              setPage(1)
            }}
          />
        </div>
      </div>

      {error && (
        <div className="mb-4 flex items-center justify-between rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
          <span>{error}</span>
          <button type="button" className="font-semibold text-red-500 hover:text-red-700" onClick={() => setError(null)}>
            Dismiss
          </button>
        </div>
      )}

      {isError ? (
        <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-red-600">Failed to load leads. Please try again.</div>
      ) : isLoading ? (
        <Spinner label="Loading leads" />
      ) : (
        <div className="scroll-fade brand-card overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-brand-teal/5 via-white to-white px-5 py-3">
            <span className="font-display text-xs font-bold tracking-widest text-slate-500 uppercase">Lead funnel</span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-teal/10 px-2.5 py-1 text-xs font-bold text-brand-teal-dark">
              {pageLeads.length} shown{hasFilter ? ' · filtered' : ''}
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                  <th className="px-5 py-3.5">
                    <button type="button" className="hover:text-brand-teal-dark" onClick={() => toggleSort('name')}>
                      Lead{sortArrow('name')}
                    </button>
                  </th>
                  <th className="px-5 py-3.5">Contact</th>
                  <th className="px-5 py-3.5">Source</th>
                  <th className="px-5 py-3.5">
                    <button type="button" className="hover:text-brand-teal-dark" onClick={() => toggleSort('status')}>
                      Status{sortArrow('status')}
                    </button>
                  </th>
                  <th className="px-5 py-3.5">Tags</th>
                  <th className="px-5 py-3.5 text-right">
                    <button type="button" className="hover:text-brand-teal-dark" onClick={() => toggleSort('created')}>
                      Added{sortArrow('created')}
                    </button>
                  </th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {pageLeads.map((lead) => (
                  <tr
                    key={lead.id}
                    onClick={() => openView(lead)}
                    className="group cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-brand-teal/[0.04]"
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-teal to-brand-teal-dark font-display text-sm font-bold text-white shadow-sm transition-transform duration-300 group-hover:scale-105">
                          {(lead.lead_name ?? lead.email ?? '?').slice(0, 1).toUpperCase()}
                        </span>
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-navy-900">{lead.lead_name ?? '—'}</div>
                          <div className="truncate text-xs text-slate-400">{lead.company || lead.city || 'No company'}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="min-w-0">
                        <div className="truncate text-slate-600">{lead.email ?? '—'}</div>
                        {lead.phone && <div className="truncate text-xs text-slate-400">{lead.phone}</div>}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="min-w-0">
                        {lead.source ? <Badge tone="navy">{lead.source}</Badge> : <span className="text-slate-400">—</span>}
                        {lead.source_log_subject && (
                          <div
                            className="mt-1 max-w-[180px] truncate text-[11px] text-slate-400"
                            title={`${lead.source_log_subject}${
                              lead.source_log_sent_at ? ' · ' + new Date(lead.source_log_sent_at).toLocaleString() : ''
                            }`}
                          >
                            {lead.source_log_subject}
                          </div>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge tone={statusTone(lead.lead_status)}>{statusLabel(lead.lead_status)}</Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      {lead.tags ? (
                        <div className="flex max-w-[160px] flex-wrap gap-1">
                          {lead.tags.split(',').slice(0, 3).map((t) => (
                            <Badge key={t} tone="neutral">
                              {t.trim()}
                            </Badge>
                          ))}
                        </div>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <span className="text-xs text-slate-400" title={new Date(lead.created_at).toLocaleString()}>
                        {formatRelative(lead.created_at)}
                      </span>
                    </td>
                    <td className="px-5 py-3.5" onClick={(e) => e.stopPropagation()}>
                      <div className="flex items-center justify-end gap-1">
                        {isConverted(lead) ? (
                          <Link
                            to={`/customers/${lead.converted_customer_id}`}
                            className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 font-display text-xs font-bold text-brand-teal-dark transition-colors hover:bg-brand-teal/10"
                          >
                            Opportunity <ArrowRight size={13} />
                          </Link>
                        ) : (
                          lead.lead_status === 'qualified' && (
                            <Button variant="outline" className="!px-2.5 !py-1.5 !text-xs" onClick={() => requestConvert(lead)}>
                              Convert
                            </Button>
                          )
                        )}
                        <button
                          type="button"
                          className="rounded-lg p-1.5 text-slate-300 transition-colors hover:bg-brand-teal/10 hover:text-brand-teal-dark"
                          title="Edit"
                          onClick={() => startEdit(lead)}
                        >
                          <Pencil size={14} />
                        </button>
                        <button
                          type="button"
                          className="rounded-lg p-1.5 text-slate-300 transition-colors hover:bg-red-50 hover:text-red-600"
                          title="Delete"
                          onClick={() => setConfirmDelete(lead)}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {pageLeads.length === 0 && (
            <EmptyState message={hasFilter ? 'No leads match your filter' : 'No leads yet — add one with the button above'} />
          )}
        </div>
      )}

      {totalPages > 1 && pageLeads.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
          <span className="text-sm text-slate-500">
            Showing{' '}
            <span className="font-semibold text-navy-900">
              {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, total)}
            </span>{' '}
            of <span className="font-semibold text-navy-900">{total.toLocaleString()}</span>
          </span>
          <div className="flex items-center gap-1">
            <Button variant="ghost" icon={<ChevronLeft size={16} />} disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
              Prev
            </Button>
            <span className="min-w-[80px] text-center font-display text-xs font-bold tracking-widest text-slate-500 uppercase">
              Page {page} / {totalPages}
            </span>
            <Button variant="ghost" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page >= totalPages}>
              Next <ChevronRight size={16} />
            </Button>
          </div>
        </div>
      )}

      {drawer && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-navy-900/50 backdrop-blur-sm" onClick={closeDrawer} />
          <aside className="scroll-fade relative flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-slate-200 bg-white shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div className="flex min-w-0 items-center gap-3">
                <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-teal to-brand-teal-dark font-display text-base font-bold text-white shadow-sm">
                  {drawer.mode === 'create'
                    ? '+'
                    : (drawer.lead.lead_name ?? drawer.lead.email ?? '?').slice(0, 1).toUpperCase()}
                </span>
                <div className="min-w-0">
                  <h2 className="truncate font-display text-lg font-bold text-navy-900">{drawerTitle}</h2>
                  <p className="truncate text-sm text-slate-500">{drawerSubtitle}</p>
                </div>
              </div>
              <button className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900" title="Close" onClick={closeDrawer}>
                <X size={18} />
              </button>
            </div>

            {drawer.mode === 'view' ? (
              <>
                <div className="flex-1 space-y-5 px-5 py-5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={statusTone(drawer.lead.lead_status)}>{statusLabel(drawer.lead.lead_status)}</Badge>
                    {isConverted(drawer.lead) && <Badge tone="green">Linked to opportunity</Badge>}
                    {!isConverted(drawer.lead) && (
                      <select
                        className="ml-auto cursor-pointer rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 outline-none transition-all focus:ring-2 focus:ring-brand-teal/30"
                        value={drawer.lead.lead_status}
                        disabled={statusMutation.isPending}
                        onChange={(e) => statusMutation.mutate({ id: drawer.lead.id, lead_status: e.target.value })}
                      >
                        {EDITABLE_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {statusLabel(s)}
                          </option>
                        ))}
                      </select>
                    )}
                  </div>

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <InfoRow icon={<Mail size={13} />} label="Email" value={drawer.lead.email} />
                    <InfoRow icon={<Phone size={13} />} label="Phone" value={drawer.lead.phone} />
                    <InfoRow icon={<Building2 size={13} />} label="Company" value={drawer.lead.company} />
                    <InfoRow icon={<MapPin size={13} />} label="City" value={drawer.lead.city} />
                    <InfoRow icon={<Tag size={13} />} label="Source" value={drawer.lead.source} />
                    <InfoRow
                      icon={<CheckCircle2 size={13} />}
                      label="Added"
                      value={new Date(drawer.lead.created_at).toLocaleDateString()}
                    />
                  </div>

                  {drawer.lead.source_log_id != null && (
                    <div>
                      <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">Source email</div>
                      <div className="rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5">
                        <div className="flex items-start gap-2">
                          <Mail size={15} className="mt-0.5 shrink-0 text-brand-teal" />
                          <div className="min-w-0 flex-1">
                            <div className="truncate text-sm font-semibold text-navy-900" title={drawer.lead.source_log_subject ?? undefined}>
                              {drawer.lead.source_log_subject || `Email log #${drawer.lead.source_log_id}`}
                            </div>
                            {drawer.lead.source_log_sent_at && (
                              <div className="mt-0.5 text-xs text-slate-400">
                                {new Date(drawer.lead.source_log_sent_at).toLocaleString()}
                              </div>
                            )}
                          </div>
                          <Link to="/email" className="shrink-0 text-xs font-semibold text-brand-teal-dark hover:underline">
                            Logs
                          </Link>
                        </div>
                      </div>
                    </div>
                  )}

                  {drawer.lead.tags && (
                    <div>
                      <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">Tags</div>
                      <div className="flex flex-wrap gap-1.5">
                        {drawer.lead.tags.split(',').map((t) => (
                          <Badge key={t} tone="neutral">
                            {t.trim()}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  )}

                  <div>
                    <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">Notes</div>
                    <div className="whitespace-pre-wrap rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5 text-sm text-slate-600">
                      {drawer.lead.notes || 'No notes yet.'}
                    </div>
                  </div>

                  {parseWebLeadPayload(drawer.lead.raw_payload).length > 0 && (
                    <div>
                      <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">
                        Website form data
                      </div>
                      <div className="space-y-3">
                        {parseWebLeadPayload(drawer.lead.raw_payload).map((submission, index) => (
                          <div key={`${submission.submitted_at}-${index}`} className="rounded-xl border border-brand-teal/20 bg-brand-teal/[0.04] px-3 py-2.5">
                            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                              <Badge tone="teal">{webLabel(submission.form)}</Badge>
                              <span className="text-[11px] text-slate-400">
                                {new Date(submission.submitted_at).toLocaleString()}
                              </span>
                            </div>
                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                              {Object.entries(submission.payload).map(([key, value]) => (
                                <div key={key} className="min-w-0 rounded-lg border border-slate-200 bg-white/80 px-2.5 py-2">
                                  <div className="text-[10px] font-bold tracking-wide text-slate-400 uppercase">
                                    {webLabel(key)}
                                  </div>
                                  <div className="mt-0.5 break-words text-xs font-semibold text-navy-900">
                                    {displayWebValue(value)}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {isConverted(drawer.lead) && drawer.lead.converted_customer_id != null && (
                    <div className="rounded-xl border border-green-200 bg-green-50 px-4 py-3">
                      <div className="flex items-center gap-2 font-display text-sm font-bold text-green-700">
                        <CheckCircle2 size={16} /> Opportunity created
                      </div>
                      <Link
                        to={`/customers/${drawer.lead.converted_customer_id}`}
                        className="mt-2 inline-flex items-center gap-1 text-sm font-semibold text-brand-teal-dark hover:underline"
                      >
                        View opportunity <ArrowRight size={14} />
                      </Link>
                    </div>
                  )}
                </div>

                <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-slate-100 px-5 py-4">
                  <Button variant="outline" icon={<Pencil size={15} />} onClick={() => startEdit(drawer.lead)}>
                    Edit
                  </Button>
                  {!isConverted(drawer.lead) && (
                    <Button icon={<ArrowRight size={15} />} onClick={() => requestConvert(drawer.lead)}>
                      Move to Opportunity
                    </Button>
                  )}
                  <Button
                    variant="ghost"
                    className="ml-auto !text-red-600"
                    icon={<Trash2 size={15} />}
                    onClick={() => setConfirmDelete(drawer.lead)}
                  >
                    Delete
                  </Button>
                </div>
              </>
            ) : (
              <form className="flex flex-1 flex-col" onSubmit={submitForm}>
                <div className="flex-1 space-y-4 px-5 py-5">
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                    <Field label="Lead name">
                      <input className={inputCls} value={form.lead_name ?? ''} onChange={(e) => set('lead_name', e.target.value)} placeholder="Jane Doe" />
                    </Field>
                    <Field label="Email">
                      <input type="email" className={inputCls} value={form.email ?? ''} onChange={(e) => set('email', e.target.value)} placeholder="jane@company.com" />
                    </Field>
                    <Field label="Phone">
                      <input className={inputCls} value={form.phone ?? ''} onChange={(e) => set('phone', e.target.value)} placeholder="+1 555 0100" />
                    </Field>
                    <Field label="Company">
                      <input className={inputCls} value={form.company ?? ''} onChange={(e) => set('company', e.target.value)} placeholder="Acme Inc." />
                    </Field>
                    <Field label="City">
                      <input className={inputCls} value={form.city ?? ''} onChange={(e) => set('city', e.target.value)} />
                    </Field>
                    <Field label="Status">
                      <select
                        className={selectCls}
                        value={form.lead_status ?? 'new'}
                        onChange={(e) => set('lead_status', e.target.value)}
                      >
                        {EDITABLE_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {statusLabel(s)}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Source">
                      <input className={inputCls} value={form.source ?? ''} onChange={(e) => set('source', e.target.value)} list="lead-sources" />
                      <datalist id="lead-sources">
                        <option value="website" />
                        <option value="referral" />
                        <option value="linkedin" />
                        <option value="email" />
                        <option value="event" />
                        <option value="direct call" />
                      </datalist>
                    </Field>
                    <Field label="Tags">
                      <input className={inputCls} value={form.tags ?? ''} onChange={(e) => set('tags', e.target.value)} placeholder="comma, separated" />
                    </Field>
                  </div>
                  <Field label="Notes">
                    <textarea
                      className={`${inputCls} min-h-[96px]`}
                      value={form.notes ?? ''}
                      onChange={(e) => set('notes', e.target.value)}
                      placeholder="Context, requirements, follow-up…"
                    />
                  </Field>
                  {formError && <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{formError}</div>}
                </div>
                <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-slate-100 px-5 py-4">
                  <Button type="submit" disabled={createMutation.isPending}>
                    {createMutation.isPending ? 'Saving…' : editingLead ? 'Save changes' : 'Save lead'}
                  </Button>
                  <Button type="button" variant="ghost" onClick={closeDrawer}>
                    Cancel
                  </Button>
                  {editingLead && !isConverted(editingLead) && (
                    <Button
                      type="button"
                      variant="outline"
                      className="ml-auto"
                      icon={<ArrowRight size={15} />}
                      onClick={() => requestConvert(editingLead)}
                    >
                      Move to Opportunity
                    </Button>
                  )}
                </div>
              </form>
            )}
          </aside>
        </div>
      )}

      {convertTarget && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-navy-900/60 p-4 backdrop-blur-sm" onClick={closeConvert}>
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl" onClick={(e) => e.stopPropagation()}>
            {convertResult ? (
              <div className="text-center">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-green-100 text-green-600">
                  <Check size={24} />
                </div>
                <h3 className="font-display text-lg font-bold text-navy-900">Opportunity created</h3>
                <p className="mt-2 text-sm text-slate-500">
                  <span className="font-semibold text-navy-800">{convertResult.customer_name}</span> is now in your opportunity pipeline.
                </p>
                <div className="mt-5 flex justify-center gap-2">
                  {convertResult.id != null && (
                    <Link
                      to={`/customers/${convertResult.id}`}
                      onClick={closeConvert}
                      className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-brand-teal to-brand-teal-dark px-4 py-2 font-display text-sm font-bold text-white shadow-lg shadow-brand-teal/25 transition-all duration-300 hover:-translate-y-0.5"
                    >
                      View opportunity <ArrowRight size={15} />
                    </Link>
                  )}
                  <Button variant="ghost" onClick={closeConvert}>
                    Close
                  </Button>
                </div>
              </div>
            ) : (
              <>
                <div className={`mb-3 flex h-12 w-12 items-center justify-center rounded-xl ${isQualified ? 'bg-brand-teal/10 text-brand-teal-dark' : 'bg-amber-50 text-amber-600'}`}>
                  {isQualified ? <CheckCircle2 size={22} /> : <AlertTriangle size={22} />}
                </div>
                <h3 className="font-display text-lg font-bold text-navy-900">
                  {isQualified ? 'Move to Opportunity?' : 'Qualify and move?'}
                </h3>
                <p className="mt-2 text-sm text-slate-500">
                  <span className="font-semibold text-navy-800">{convertTarget.lead_name ?? convertTarget.email ?? 'This lead'}</span> will become an opportunity
                  record in your customer pipeline.
                </p>
                {!isQualified && (
                  <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-sm text-amber-700">
                    This lead is currently <span className="font-semibold">{statusLabel(convertTarget.lead_status)}</span>. Leads must be qualified
                    before they can move to an opportunity.
                  </div>
                )}
                {convertError && <div className="mt-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-600">{convertError}</div>}
                <div className="mt-5 flex justify-end gap-2">
                  <Button variant="ghost" onClick={closeConvert} disabled={convertMutation.isPending}>
                    Cancel
                  </Button>
                  <Button
                    onClick={() => convertMutation.mutate({ lead: convertTarget, qualify: !isQualified })}
                    disabled={convertMutation.isPending}
                  >
                    {convertMutation.isPending ? 'Moving…' : isQualified ? 'Move to Opportunity' : 'Qualify & move'}
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {confirmDelete && (
        <div className="fixed inset-0 z-[60] flex items-center justify-center bg-navy-900/50 p-4 backdrop-blur-sm" onClick={() => setConfirmDelete(null)}>
          <div
            className="brand-card w-full max-w-sm rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
            role="alertdialog"
            aria-modal="true"
            aria-label="Confirm delete lead"
          >
            <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-red-50 text-red-600">
              <Trash2 size={22} />
            </div>
            <h3 className="font-display text-lg font-bold text-navy-900">Delete lead?</h3>
            <p className="mt-2 text-sm text-slate-500">
              <span className="font-semibold text-navy-800">{confirmDelete.lead_name ?? 'This lead'}</span> (
              {confirmDelete.email ?? 'no email'}) will be removed from your funnel.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setConfirmDelete(null)}>
                Cancel
              </Button>
              <button
                type="button"
                className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 font-display text-sm font-semibold text-white transition-all duration-300 hover:-translate-y-0.5 hover:bg-red-700 disabled:opacity-60"
                onClick={() => deleteMutation.mutate(confirmDelete)}
                disabled={deleteMutation.isPending}
              >
                <Trash2 size={15} />
                {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
