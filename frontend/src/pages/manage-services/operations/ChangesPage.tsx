import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { GitPullRequest, Pencil, Plus, Trash2 } from 'lucide-react'
import { customerApi, manageServicesApi } from '../../../api'
import {
  serviceOperationsApi,
  type ApprovalStatus,
  type ChangeStatus,
  type RiskLevel,
  type ServiceChangeCreate,
  type ServiceChangeRecord,
  type ServiceChangeUpdate,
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
import { formatDateTime, fromInputDateTime, toInputDateTime } from './operationUtils'

const PAGE_SIZE = 50
const STATUSES: { value: ChangeStatus; label: string; tone: 'neutral' | 'cyan' | 'teal' | 'green' | 'coral' }[] = [
  { value: 'draft', label: 'Draft', tone: 'neutral' },
  { value: 'pending_approval', label: 'Pending approval', tone: 'cyan' },
  { value: 'approved', label: 'Approved', tone: 'teal' },
  { value: 'scheduled', label: 'Scheduled', tone: 'cyan' },
  { value: 'in_progress', label: 'In progress', tone: 'teal' },
  { value: 'completed', label: 'Completed', tone: 'green' },
  { value: 'rejected', label: 'Rejected', tone: 'coral' },
  { value: 'cancelled', label: 'Cancelled', tone: 'neutral' },
]
const APPROVALS: { value: ApprovalStatus; label: string; tone: 'neutral' | 'cyan' | 'green' | 'coral' }[] = [
  { value: 'pending', label: 'Pending', tone: 'cyan' },
  { value: 'approved', label: 'Approved', tone: 'green' },
  { value: 'rejected', label: 'Rejected', tone: 'coral' },
  { value: 'not_required', label: 'Not required', tone: 'neutral' },
]
const CHANGE_TYPES = ['Standard', 'Minor', 'Major', 'Emergency'] as const
const RISKS: RiskLevel[] = ['low', 'medium', 'high']

interface ChangeForm {
  customer_id: number | ''
  service_id: number | ''
  title: string
  description: string
  change_type: string
  status: ChangeStatus
  risk_level: RiskLevel | ''
  requested_by: string
  assigned_to: string
  approval_status: ApprovalStatus
  approved_by: string
  requested_at: string
  approved_at: string
  scheduled_at: string
  completed_at: string
  implementation_plan: string
  rollback_plan: string
  notes: string
}

const EMPTY_FORM: ChangeForm = {
  customer_id: '',
  service_id: '',
  title: '',
  description: '',
  change_type: 'Standard',
  status: 'draft',
  risk_level: '',
  requested_by: '',
  assigned_to: '',
  approval_status: 'pending',
  approved_by: '',
  requested_at: '',
  approved_at: '',
  scheduled_at: '',
  completed_at: '',
  implementation_plan: '',
  rollback_plan: '',
  notes: '',
}

function blank(v: string | null | undefined): string {
  return v ?? ''
}

function nullable(v: string): string | null {
  return v.trim() ? v.trim() : null
}

function toForm(row: ServiceChangeRecord): ChangeForm {
  return {
    customer_id: row.customer_id,
    service_id: row.service_id ?? '',
    title: row.title,
    description: blank(row.description),
    change_type: row.change_type,
    status: row.status,
    risk_level: row.risk_level ?? '',
    requested_by: blank(row.requested_by),
    assigned_to: blank(row.assigned_to),
    approval_status: row.approval_status,
    approved_by: blank(row.approved_by),
    requested_at: toInputDateTime(row.requested_at),
    approved_at: toInputDateTime(row.approved_at),
    scheduled_at: toInputDateTime(row.scheduled_at),
    completed_at: toInputDateTime(row.completed_at),
    implementation_plan: blank(row.implementation_plan),
    rollback_plan: blank(row.rollback_plan),
    notes: blank(row.notes),
  }
}

function toPayload(form: ChangeForm): ServiceChangeCreate {
  return {
    customer_id: Number(form.customer_id),
    service_id: form.service_id === '' ? null : Number(form.service_id),
    title: form.title.trim(),
    description: nullable(form.description),
    change_type: form.change_type,
    status: form.status,
    risk_level: form.risk_level === '' ? null : form.risk_level,
    requested_by: nullable(form.requested_by),
    assigned_to: nullable(form.assigned_to),
    approval_status: form.approval_status,
    approved_by: nullable(form.approved_by),
    requested_at: fromInputDateTime(form.requested_at),
    approved_at: fromInputDateTime(form.approved_at),
    scheduled_at: fromInputDateTime(form.scheduled_at),
    completed_at: fromInputDateTime(form.completed_at),
    implementation_plan: nullable(form.implementation_plan),
    rollback_plan: nullable(form.rollback_plan),
    notes: nullable(form.notes),
  }
}

function statusTone(status: ChangeStatus) {
  return STATUSES.find((s) => s.value === status)?.tone ?? 'neutral'
}

function statusLabel(status: ChangeStatus) {
  return STATUSES.find((s) => s.value === status)?.label ?? status
}

function approvalTone(status: ApprovalStatus) {
  return APPROVALS.find((a) => a.value === status)?.tone ?? 'neutral'
}

function approvalLabel(status: ApprovalStatus) {
  return APPROVALS.find((a) => a.value === status)?.label ?? status
}

export default function ChangesPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const { user } = useAuth()
  const canEdit = !!user?.is_admin
  const [params, setParams] = useSearchParams()
  const customerIdParam = Number(params.get('customer_id'))
  const customerId = Number.isFinite(customerIdParam) && customerIdParam > 0 ? customerIdParam : undefined

  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<ChangeStatus | ''>('')
  const [changeType, setChangeType] = useState('')
  const [offset, setOffset] = useState(0)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [editing, setEditing] = useState<ServiceChangeRecord | null>(null)
  const [form, setForm] = useState<ChangeForm>(EMPTY_FORM)
  const [deleteTarget, setDeleteTarget] = useState<ServiceChangeRecord | null>(null)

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
    queryKey: ['service-operations', 'changes', search, status, changeType, customerId, offset],
    queryFn: () =>
      serviceOperationsApi.changes({
        search: search || undefined,
        status: status || undefined,
        change_type: changeType || undefined,
        customer_id: customerId,
        limit: PAGE_SIZE,
        offset,
      }),
  })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['service-operations', 'changes'] })

  const save = useMutation({
    mutationFn: (payload: ServiceChangeCreate) =>
      editing
        ? serviceOperationsApi.updateChange(editing.id, payload as ServiceChangeUpdate)
        : serviceOperationsApi.createChange(payload),
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Change updated.' : 'Change created.')
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => serviceOperationsApi.deleteChange(id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Change deleted.')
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

  const startEdit = (row: ServiceChangeRecord) => {
    setEditing(row)
    setForm(toForm(row))
    setDrawerOpen(true)
  }

  const setField = <K extends keyof ChangeForm>(key: K, value: ChangeForm[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const columns: DataTableColumn<ServiceChangeRecord>[] = [
    {
      key: 'title',
      header: 'Change',
      render: (row) => (
        <div>
          <div className="font-semibold text-navy-900">{row.title}</div>
          <div className="font-mono text-xs text-slate-400">{row.change_number}</div>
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
      key: 'type',
      header: 'Type / risk',
      render: (row) => (
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone="navy">{row.change_type}</Badge>
          {row.risk_level && <Badge tone={row.risk_level === 'high' ? 'coral' : row.risk_level === 'medium' ? 'cyan' : 'green'}>{row.risk_level}</Badge>}
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (row) => <Badge tone={statusTone(row.status)}>{statusLabel(row.status)}</Badge>,
    },
    {
      key: 'approval',
      header: 'Approval',
      render: (row) => (
        <div className="text-xs">
          <Badge tone={approvalTone(row.approval_status)}>{approvalLabel(row.approval_status)}</Badge>
          {row.approval_body && <div className="mt-1 text-slate-500">{row.approval_body}</div>}
          {row.approved_by && <div className="mt-0.5 text-[11px] text-slate-400">by {row.approved_by} · {formatDateTime(row.approved_at)}</div>}
        </div>
      ),
    },
    {
      key: 'due',
      header: 'Schedule / SLA',
      render: (row) => (
        <div className="text-xs text-slate-600">
          <div>Due: {formatDateTime(row.due_at)}</div>
          <div className="mt-0.5">Scheduled: {formatDateTime(row.scheduled_at)}</div>
          {row.resolution_target_label && <div className="mt-0.5 text-[11px] text-slate-400">Target: {row.resolution_target_label}</div>}
        </div>
      ),
    },
    ...(canEdit ? [{
      key: 'actions',
      header: '',
      className: 'w-24 text-right',
      render: (row: ServiceChangeRecord) => (
        <div className="flex justify-end gap-1">
          <IconButton title="Edit change" onClick={() => startEdit(row)}><Pencil size={14} /></IconButton>
          <IconButton title="Delete change" danger onClick={() => setDeleteTarget(row)}><Trash2 size={14} /></IconButton>
        </div>
      ),
    }] : []),
  ]

  const items = data?.items ?? []

  return (
    <div className="space-y-5">
      <PageHead
        title="Changes"
        subtitle="Manage customer change requests, approvals, scheduling and resolution targets."
        actions={canEdit
          ? <Button onClick={startCreate}><Plus size={15} /> New change</Button>
          : <Badge tone="coral">Read-only · admin required</Badge>}
      />

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Total</div>
          <div className="mt-1 font-display text-xl font-bold text-navy-900">{data?.total ?? 0}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Awaiting approval (page)</div>
          <div className="mt-1 font-display text-xl font-bold text-brand-teal-dark">{items.filter((r) => r.approval_status === 'pending').length}</div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">In progress (page)</div>
          <div className="mt-1 font-display text-xl font-bold text-navy-800">{items.filter((r) => r.status === 'in_progress' || r.status === 'scheduled').length}</div>
        </div>
      </div>

      <Panel className="p-0">
        <FilterBar
          search={search}
          onSearch={(v) => { setSearch(v); setOffset(0) }}
          placeholder="Search number, title, description…"
        >
          <select className={`${selectCls} w-44`} value={status} onChange={(e) => { setStatus(e.target.value as ChangeStatus | ''); setOffset(0) }}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
          </select>
          <select className={`${selectCls} w-36`} value={changeType} onChange={(e) => { setChangeType(e.target.value); setOffset(0) }}>
            <option value="">All types</option>
            {CHANGE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <select className={`${selectCls} w-52`} value={customerId ?? ''} onChange={(e) => setCustomerFilter(e.target.value ? Number(e.target.value) : undefined)}>
            <option value="">All customers</option>
            {(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}</option>)}
          </select>
        </FilterBar>

        {isLoading ? <Spinner label="Loading changes..." /> : error ? (
          <EmptyState message={error.message} />
        ) : (
          <DataTable columns={columns} rows={items} rowKey={(r) => r.id} empty="No changes found." />
        )}
        <Pagination total={data?.total ?? 0} limit={PAGE_SIZE} offset={offset} onPage={setOffset} />
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? `Edit ${editing.change_number}` : 'New change'}
        subtitle="Approval body and resolution target are derived from the change type."
        onClose={() => setDrawerOpen(false)}
        footer={(
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button
              onClick={() => save.mutate(toPayload(form))}
              disabled={save.isPending || !form.customer_id || !form.title.trim()}
            >
              {save.isPending ? 'Saving...' : editing ? 'Save change' : 'Create change'}
            </Button>
          </div>
        )}
      >
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Customer"><select className={selectCls} value={form.customer_id} onChange={(e) => setField('customer_id', e.target.value ? Number(e.target.value) : '')}><option value="">Select customer</option>{(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}</option>)}</select></Field>
            <Field label="Managed service"><select className={selectCls} value={form.service_id} onChange={(e) => setField('service_id', e.target.value ? Number(e.target.value) : '')}><option value="">None</option>{(services.data?.items ?? []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></Field>
          </div>
          <Field label="Title"><input className={inputCls} value={form.title} onChange={(e) => setField('title', e.target.value)} placeholder="Brief change summary" /></Field>
          <Field label="Description"><textarea className={`${inputCls} min-h-[80px]`} value={form.description} onChange={(e) => setField('description', e.target.value)} /></Field>
          <div className="grid gap-3 sm:grid-cols-3">
            <Field label="Change type"><select className={selectCls} value={form.change_type} onChange={(e) => setField('change_type', e.target.value)}>{CHANGE_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}</select></Field>
            <Field label="Status"><select className={selectCls} value={form.status} onChange={(e) => setField('status', e.target.value as ChangeStatus)}>{STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}</select></Field>
            <Field label="Risk"><select className={selectCls} value={form.risk_level} onChange={(e) => setField('risk_level', e.target.value as RiskLevel | '')}><option value="">Unset</option>{RISKS.map((r) => <option key={r} value={r}>{r}</option>)}</select></Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Requested by"><input className={inputCls} value={form.requested_by} onChange={(e) => setField('requested_by', e.target.value)} /></Field>
            <Field label="Assigned to"><input className={inputCls} value={form.assigned_to} onChange={(e) => setField('assigned_to', e.target.value)} /></Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Approval status"><select className={selectCls} value={form.approval_status} onChange={(e) => setField('approval_status', e.target.value as ApprovalStatus)}>{APPROVALS.map((a) => <option key={a.value} value={a.value}>{a.label}</option>)}</select></Field>
            <Field label="Approved by"><input className={inputCls} value={form.approved_by} onChange={(e) => setField('approved_by', e.target.value)} /></Field>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Requested at"><input type="datetime-local" className={inputCls} value={form.requested_at} onChange={(e) => setField('requested_at', e.target.value)} /></Field>
            <Field label="Approved at"><input type="datetime-local" className={inputCls} value={form.approved_at} onChange={(e) => setField('approved_at', e.target.value)} /></Field>
            <Field label="Scheduled at"><input type="datetime-local" className={inputCls} value={form.scheduled_at} onChange={(e) => setField('scheduled_at', e.target.value)} /></Field>
            <Field label="Completed at"><input type="datetime-local" className={inputCls} value={form.completed_at} onChange={(e) => setField('completed_at', e.target.value)} /></Field>
          </div>
          <Field label="Implementation plan"><textarea className={`${inputCls} min-h-[80px]`} value={form.implementation_plan} onChange={(e) => setField('implementation_plan', e.target.value)} /></Field>
          <Field label="Rollback plan"><textarea className={`${inputCls} min-h-[80px]`} value={form.rollback_plan} onChange={(e) => setField('rollback_plan', e.target.value)} /></Field>
          <Field label="Notes"><textarea className={`${inputCls} min-h-[80px]`} value={form.notes} onChange={(e) => setField('notes', e.target.value)} /></Field>
          {editing && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
              <div className="flex items-center gap-1.5 font-semibold text-navy-900"><GitPullRequest size={13} className="text-brand-teal" /> Approval &amp; SLA</div>
              <div className="mt-1">Approval body: {editing.approval_body || '-'} · Resolution target: {editing.resolution_target_label || '-'}</div>
              <div className="mt-1">Due: {formatDateTime(editing.due_at)}</div>
            </div>
          )}
        </div>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete change"
        message={deleteTarget ? `Delete change "${deleteTarget.change_number}"?` : ''}
        confirmLabel="Delete change"
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
