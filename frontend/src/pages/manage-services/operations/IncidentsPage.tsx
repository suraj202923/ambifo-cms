import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { Activity, Pencil, Plus, Trash2 } from 'lucide-react'
import { customerApi, manageServicesApi } from '../../../api'
import {
  serviceOperationsApi,
  type IncidentStatus,
  type ServiceIncident,
  type ServiceIncidentCreate,
  type ServiceIncidentUpdate,
} from '../../../api/serviceOperations'
import { useAuth } from '../../../auth'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import FilterBar from '../../../components/manage-services/FilterBar'
import IconButton from '../../../components/manage-services/IconButton'
import Pagination from '../../../components/manage-services/Pagination'
import { useToast } from '../../../components/ToastProvider'
import { formatDateTime, fromInputDateTime, slaTone, toInputDateTime } from './operationUtils'

const PAGE_SIZE = 50
const STATUSES: { value: IncidentStatus; label: string; tone: 'coral' | 'cyan' | 'teal' | 'green' | 'neutral' }[] = [
  { value: 'open', label: 'Open', tone: 'coral' },
  { value: 'investigating', label: 'Investigating', tone: 'cyan' },
  { value: 'waiting_customer', label: 'Waiting customer', tone: 'teal' },
  { value: 'resolved', label: 'Resolved', tone: 'green' },
  { value: 'closed', label: 'Closed', tone: 'neutral' },
]
const PRIORITIES = ['P1', 'P2', 'P3', 'P4'] as const

interface IncidentForm {
  customer_id: number | ''
  service_id: number | ''
  title: string
  description: string
  category: string
  priority_code: string
  status: IncidentStatus
  reported_by: string
  assigned_to: string
  reported_at: string
  response_at: string
  resolved_at: string
  closed_at: string
  root_cause: string
  resolution_notes: string
  notes: string
}

const EMPTY_FORM: IncidentForm = {
  customer_id: '',
  service_id: '',
  title: '',
  description: '',
  category: '',
  priority_code: 'P3',
  status: 'open',
  reported_by: '',
  assigned_to: '',
  reported_at: '',
  response_at: '',
  resolved_at: '',
  closed_at: '',
  root_cause: '',
  resolution_notes: '',
  notes: '',
}

function blank(v: string | null | undefined): string {
  return v ?? ''
}

function nullable(v: string): string | null {
  return v.trim() ? v.trim() : null
}

function toForm(row: ServiceIncident): IncidentForm {
  return {
    customer_id: row.customer_id,
    service_id: row.service_id ?? '',
    title: row.title,
    description: blank(row.description),
    category: blank(row.category),
    priority_code: row.priority_code,
    status: row.status,
    reported_by: blank(row.reported_by),
    assigned_to: blank(row.assigned_to),
    reported_at: toInputDateTime(row.reported_at),
    response_at: toInputDateTime(row.response_at),
    resolved_at: toInputDateTime(row.resolved_at),
    closed_at: toInputDateTime(row.closed_at),
    root_cause: blank(row.root_cause),
    resolution_notes: blank(row.resolution_notes),
    notes: blank(row.notes),
  }
}

function toPayload(form: IncidentForm): ServiceIncidentCreate {
  return {
    customer_id: Number(form.customer_id),
    service_id: form.service_id === '' ? null : Number(form.service_id),
    title: form.title.trim(),
    description: nullable(form.description),
    category: nullable(form.category),
    priority_code: form.priority_code,
    status: form.status,
    reported_by: nullable(form.reported_by),
    assigned_to: nullable(form.assigned_to),
    reported_at: fromInputDateTime(form.reported_at),
    response_at: fromInputDateTime(form.response_at),
    resolved_at: fromInputDateTime(form.resolved_at),
    closed_at: fromInputDateTime(form.closed_at),
    root_cause: nullable(form.root_cause),
    resolution_notes: nullable(form.resolution_notes),
    notes: nullable(form.notes),
  }
}

function statusTone(status: IncidentStatus) {
  return STATUSES.find((s) => s.value === status)?.tone ?? 'neutral'
}

function statusLabel(status: IncidentStatus) {
  return STATUSES.find((s) => s.value === status)?.label ?? status
}

export default function IncidentsPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const { user } = useAuth()
  const canEdit = !!user?.is_admin
  const [params, setParams] = useSearchParams()
  const customerIdParam = Number(params.get('customer_id'))
  const customerId = Number.isFinite(customerIdParam) && customerIdParam > 0 ? customerIdParam : undefined

  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<IncidentStatus | ''>('')
  const [priority, setPriority] = useState('')
  const [offset, setOffset] = useState(0)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [editing, setEditing] = useState<ServiceIncident | null>(null)
  const [form, setForm] = useState<IncidentForm>(EMPTY_FORM)
  const [deleteTarget, setDeleteTarget] = useState<ServiceIncident | null>(null)

  const setCustomerFilter = (value: number | undefined) => {
    const next = new URLSearchParams(params)
    if (value === undefined) next.delete('customer_id')
    else next.set('customer_id', String(value))
    setParams(next, { replace: true })
    setOffset(0)
  }

  const customers = useQuery({ queryKey: ['customers', 'all'], queryFn: () => customerApi.list() })
  const services = useQuery({
    queryKey: ['manage-services', 'services', 'all'],
    queryFn: () => manageServicesApi.services({ limit: 1000 }),
  })
  const { data, isLoading, error } = useQuery({
    queryKey: ['service-operations', 'incidents', search, status, priority, customerId, offset],
    queryFn: () =>
      serviceOperationsApi.incidents({
        search: search || undefined,
        status: status || undefined,
        priority_code: priority || undefined,
        customer_id: customerId,
        limit: PAGE_SIZE,
        offset,
      }),
  })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['service-operations', 'incidents'] })

  const save = useMutation({
    mutationFn: (payload: ServiceIncidentCreate) =>
      editing
        ? serviceOperationsApi.updateIncident(editing.id, payload as ServiceIncidentUpdate)
        : serviceOperationsApi.createIncident(payload),
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Incident updated.' : 'Incident created.')
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => serviceOperationsApi.deleteIncident(id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Incident deleted.')
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const startCreate = () => {
    setEditing(null)
    setForm({
      ...EMPTY_FORM,
      customer_id: customerId ?? customers.data?.[0]?.id ?? '',
    })
    setDrawerOpen(true)
  }

  const startEdit = (row: ServiceIncident) => {
    setEditing(row)
    setForm(toForm(row))
    setDrawerOpen(true)
  }

  const setField = <K extends keyof IncidentForm>(key: K, value: IncidentForm[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const columns: DataTableColumn<ServiceIncident>[] = [
    {
      key: 'title',
      header: 'Incident',
      render: (row) => (
        <div>
          <div className="font-semibold text-navy-900">{row.title}</div>
          <div className="font-mono text-xs text-slate-400">{row.incident_number}</div>
        </div>
      ),
    },
    {
      key: 'customer',
      header: 'Customer / service',
      render: (row) => (
        <div>
          <div className="text-slate-700">{row.customer_name || `Customer #${row.customer_id}`}</div>
          {row.service_name && <div className="text-xs text-slate-400">{row.service_name}</div>}
        </div>
      ),
    },
    {
      key: 'priority',
      header: 'Priority',
      render: (row) => <Badge tone={row.priority_code === 'P1' || row.priority_code === 'P2' ? 'coral' : 'neutral'}>{row.priority_code}{row.priority_label ? ` · ${row.priority_label}` : ''}</Badge>,
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <Badge tone={statusTone(row.status)}>{statusLabel(row.status)}</Badge>,
    },
    {
      key: 'sla',
      header: 'SLA',
      render: (row) => (
        <div className="text-xs">
          <div className="text-slate-600">Response: {formatDateTime(row.response_due_at)}</div>
          <div className="mt-0.5 flex items-center gap-1.5 text-slate-600">
            Resolution: {formatDateTime(row.resolution_due_at)}
            {row.response_sla_met != null && <Badge tone={slaTone(row.response_sla_met)}>R {row.response_sla_met ? 'met' : 'breached'}</Badge>}
            {row.resolution_sla_met != null && <Badge tone={slaTone(row.resolution_sla_met)}>Res {row.resolution_sla_met ? 'met' : 'breached'}</Badge>}
          </div>
          {row.sla_profile_code && <div className="mt-0.5 text-[11px] text-slate-400">{row.sla_profile_code}</div>}
        </div>
      ),
    },
    { key: 'assigned', header: 'Assigned', render: (row) => <span className="text-slate-600">{row.assigned_to || '-'}</span> },
    ...(canEdit ? [{
      key: 'actions',
      header: '',
      className: 'w-24 text-right',
      render: (row: ServiceIncident) => (
        <div className="flex justify-end gap-1">
          <IconButton title="Edit incident" onClick={() => startEdit(row)}><Pencil size={14} /></IconButton>
          <IconButton title="Delete incident" danger onClick={() => setDeleteTarget(row)}><Trash2 size={14} /></IconButton>
        </div>
      ),
    }] : []),
  ]

  const items = data?.items ?? []
  const breached = items.filter((row) => row.response_sla_met === false || row.resolution_sla_met === false).length

  return (
    <div className="space-y-5">
      <PageHead
        title="Incidents"
        subtitle="Track customer incidents, priority SLA targets and resolution."
        actions={canEdit
          ? <Button onClick={startCreate}><Plus size={15} /> New incident</Button>
          : <Badge tone="coral">Read-only · admin required</Badge>}
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">On this page</div>
          <div className="mt-1 font-display text-xl font-bold text-navy-900">{data?.total ?? 0} total</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Active</div>
          <div className="mt-1 font-display text-xl font-bold text-brand-teal-dark">{items.filter((r) => ['open', 'investigating', 'waiting_customer'].includes(r.status)).length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">SLA breached (page)</div>
          <div className="mt-1 font-display text-xl font-bold text-red-600">{breached}</div>
        </div>
      </div>

      <Panel className="p-0">
        <FilterBar
          search={search}
          onSearch={(v) => { setSearch(v); setOffset(0) }}
          placeholder="Search number, title, description…"
        >
          <select className={`${selectCls} w-44`} value={status} onChange={(e) => { setStatus(e.target.value as IncidentStatus | ''); setOffset(0) }}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </select>
          <select className={`${selectCls} w-32`} value={priority} onChange={(e) => { setPriority(e.target.value); setOffset(0) }}>
            <option value="">All priorities</option>
            {PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}
          </select>
          <select className={`${selectCls} w-52`} value={customerId ?? ''} onChange={(e) => setCustomerFilter(e.target.value ? Number(e.target.value) : undefined)}>
            <option value="">All customers</option>
            {(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}</option>)}
          </select>
        </FilterBar>

        {isLoading ? <Spinner label="Loading incidents..." /> : error ? (
          <EmptyState message={error.message} />
        ) : (
          <DataTable columns={columns} rows={items} rowKey={(r) => r.id} empty="No incidents found." />
        )}
        <Pagination total={data?.total ?? 0} limit={PAGE_SIZE} offset={offset} onPage={setOffset} />
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? `Edit ${editing.incident_number}` : 'New incident'}
        subtitle="SLA due times are derived from priority and reported time."
        onClose={() => setDrawerOpen(false)}
        footer={(
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button
              onClick={() => save.mutate(toPayload(form))}
              disabled={save.isPending || !form.customer_id || !form.title.trim()}
            >
              {save.isPending ? 'Saving...' : editing ? 'Save incident' : 'Create incident'}
            </Button>
          </div>
        )}
      >
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Customer"><select className={selectCls} value={form.customer_id} onChange={(e) => setField('customer_id', e.target.value ? Number(e.target.value) : '')}><option value="">Select customer</option>{(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}</option>)}</select></Field>
            <Field label="Managed service"><select className={selectCls} value={form.service_id} onChange={(e) => setField('service_id', e.target.value ? Number(e.target.value) : '')}><option value="">None</option>{(services.data?.items ?? []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          </div>
          <Field label="Title"><input className={inputCls} value={form.title} onChange={(e) => setField('title', e.target.value)} placeholder="Brief incident summary" /></Field>
          <Field label="Description"><textarea className={`${inputCls} min-h-[80px]`} value={form.description} onChange={(e) => setField('description', e.target.value)} /></Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Priority"><select className={selectCls} value={form.priority_code} onChange={(e) => setField('priority_code', e.target.value)}>{PRIORITIES.map((p) => <option key={p} value={p}>{p}</option>)}</select></Field>
            <Field label="Status"><select className={selectCls} value={form.status} onChange={(e) => setField('status', e.target.value as IncidentStatus)}>{STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}</select></Field>
            <Field label="Category"><input className={inputCls} value={form.category} onChange={(e) => setField('category', e.target.value)} /></Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Reported by"><input className={inputCls} value={form.reported_by} onChange={(e) => setField('reported_by', e.target.value)} /></Field>
            <Field label="Assigned to"><input className={inputCls} value={form.assigned_to} onChange={(e) => setField('assigned_to', e.target.value)} /></Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Reported at"><input type="datetime-local" className={inputCls} value={form.reported_at} onChange={(e) => setField('reported_at', e.target.value)} /></Field>
            <Field label="First response at"><input type="datetime-local" className={inputCls} value={form.response_at} onChange={(e) => setField('response_at', e.target.value)} /></Field>
            <Field label="Resolved at"><input type="datetime-local" className={inputCls} value={form.resolved_at} onChange={(e) => setField('resolved_at', e.target.value)} /></Field>
            <Field label="Closed at"><input type="datetime-local" className={inputCls} value={form.closed_at} onChange={(e) => setField('closed_at', e.target.value)} /></Field>
          </div>
          <Field label="Root cause"><input className={inputCls} value={form.root_cause} onChange={(e) => setField('root_cause', e.target.value)} /></Field>
          <Field label="Resolution notes"><textarea className={`${inputCls} min-h-[80px]`} value={form.resolution_notes} onChange={(e) => setField('resolution_notes', e.target.value)} /></Field>
          <Field label="Notes"><textarea className={`${inputCls} min-h-[80px]`} value={form.notes} onChange={(e) => setField('notes', e.target.value)} /></Field>
          {editing && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <div className="flex items-center gap-1.5 font-semibold text-navy-900"><Activity size={13} className="text-brand-teal" /> SLA targets</div>
              <div className="mt-1">Profile: {editing.sla_profile_code || '-'} · Response: {editing.response_target_label || '-'} · Resolution: {editing.resolution_target_label || '-'}</div>
              <div className="mt-1">Response due: {formatDateTime(editing.response_due_at)} · Resolution due: {formatDateTime(editing.resolution_due_at)}</div>
            </div>
          )}
        </div>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete incident"
        message={deleteTarget ? `Delete incident "${deleteTarget.incident_number}"?` : ''}
        confirmLabel="Delete incident"
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
