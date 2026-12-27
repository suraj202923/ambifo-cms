import { useEffect, useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { ClipboardList, ExternalLink, Plus, Trash2 } from 'lucide-react'
import { discoveryApi, type DiscoveryAssessment, type DiscoveryAssessmentCreate } from '../../../api/discovery'
import { customerApi } from '../../../api'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId, setSelectedAssessmentId, useCanEditDiscovery } from './discoveryState'

const EMPTY: DiscoveryAssessmentCreate = { customer_id: 0, title: '', owner: '', notes: '' }

function fmtDate(v: string | null | undefined) {
  if (!v) return '-'
  const d = new Date(v)
  return Number.isNaN(d.getTime()) ? v : d.toLocaleDateString()
}

export default function DiscoveryPage() {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const canEdit = useCanEditDiscovery()
  const [params] = useSearchParams()
  const customerIdParam = Number(params.get('customer_id'))
  const customerId = Number.isFinite(customerIdParam) && customerIdParam > 0 ? customerIdParam : undefined
  const [selectedId, setSelectedId] = useState<number | null>(getSelectedAssessmentId())
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [form, setForm] = useState<DiscoveryAssessmentCreate>(EMPTY)
  const [deleteTarget, setDeleteTarget] = useState<DiscoveryAssessment | null>(null)

  const customers = useQuery({ queryKey: ['customers', 'all'], queryFn: () => customerApi.list() })
  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessments = useQuery({
    queryKey: ['discovery', 'assessments', customerId ?? null],
    queryFn: () => discoveryApi.assessments(customerId ? { customer_id: customerId } : {}),
  })
  const activeId = assessments.data?.find((a) => a.id === selectedId)?.id ?? assessments.data?.[0]?.id ?? null
  const progress = useQuery({
    queryKey: ['discovery', 'progress', activeId],
    queryFn: () => discoveryApi.progress(activeId!),
    enabled: !!activeId,
  })

  useEffect(() => {
    if (activeId && activeId !== getSelectedAssessmentId()) {
      setSelectedAssessmentId(activeId)
    }
  }, [activeId])

  const selected = useMemo(
    () => assessments.data?.find((a) => a.id === activeId) ?? null,
    [assessments.data, activeId],
  )

  const create = useMutation({
    mutationFn: (payload: DiscoveryAssessmentCreate) => discoveryApi.createAssessment(payload),
    onSuccess: (row) => {
      qc.invalidateQueries({ queryKey: ['discovery', 'assessments'] })
      setSelectedId(row.id)
      setSelectedAssessmentId(row.id)
      setDrawerOpen(false)
      setForm(EMPTY)
      showToast('Discovery assessment created.')
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => discoveryApi.deleteAssessment(id),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['discovery', 'assessments'] })
      if (deleteTarget?.id === activeId) {
        setSelectedId(null)
        setSelectedAssessmentId(null)
      }
      setDeleteTarget(null)
      showToast('Assessment deleted.')
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const columns: DataTableColumn<DiscoveryAssessment>[] = [
    {
      key: 'title',
      header: 'Assessment',
      render: (row) => (
        <button
          type="button"
          onClick={() => {
            setSelectedId(row.id)
            setSelectedAssessmentId(row.id)
          }}
          className="text-left"
        >
          <div className={`font-semibold ${row.id === activeId ? 'text-brand-teal-dark' : 'text-navy-900'}`}>{row.title}</div>
          <div className="text-xs text-slate-400">{row.customer_name || `Customer #${row.customer_id}`}</div>
        </button>
      ),
    },
    { key: 'status', header: 'Status', render: (row) => <Badge tone={row.status === 'approved' ? 'green' : row.status === 'completed' ? 'cyan' : 'teal'}>{row.status}</Badge> },
    { key: 'owner', header: 'Owner', render: (row) => <span className="text-slate-600">{row.owner || '-'}</span> },
    { key: 'updated', header: 'Updated', render: (row) => <span className="text-slate-500">{fmtDate(row.updated_at)}</span> },
    ...(canEdit ? [{
      key: 'actions',
      header: '',
      className: 'w-20 text-right',
      render: (row: DiscoveryAssessment) => (
        <button type="button" onClick={() => setDeleteTarget(row)} className="rounded-lg p-2 text-slate-400 hover:bg-red-50 hover:text-red-600" title="Delete">
          <Trash2 size={15} />
        </button>
      ),
    }] : []),
  ]

  const openCreate = () => {
    const firstCustomer = customerId ?? customers.data?.[0]?.id ?? 0
    setForm({ ...EMPTY, customer_id: firstCustomer, title: `Cloud Discovery - ${new Date().toLocaleDateString()}` })
    setDrawerOpen(true)
  }

  return (
    <div className="space-y-5">
      <PageHead
        title="Discovery Workspace"
        subtitle={customerId ? `Cloud requirement gathering assessments for customer #${customerId}.` : 'Create and manage cloud requirement gathering assessments per customer.'}
        actions={canEdit
          ? <Button onClick={openCreate}><Plus size={15} /> New assessment</Button>
          : <Badge tone="coral">Read-only · admin required</Badge>}
      />

      <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
        <Panel className="p-0">
          <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
            <div className="flex items-center gap-2 font-display text-sm font-bold text-navy-900"><ClipboardList size={16} className="text-brand-teal" /> Assessments</div>
            <span className="text-xs text-slate-400">{assessments.data?.length ?? 0} total</span>
          </div>
          {assessments.isLoading ? <Spinner label="Loading assessments..." /> : assessments.error ? <EmptyState message={assessments.error.message} /> : (
            <DataTable columns={columns} rows={assessments.data ?? []} rowKey={(r) => r.id} empty="No discovery assessments yet. Create one to start gathering requirements." />
          )}
        </Panel>

        <Panel className="p-5">
          <div className="mb-4 flex items-center justify-between gap-3">
            <div>
              <h2 className="font-display text-sm font-bold text-navy-900">Selected assessment</h2>
              <p className="text-xs text-slate-500">Used by Questionnaire/Workloads/Assignments pages.</p>
            </div>
            {template.data && <Badge tone="neutral">Template v{template.data.version}</Badge>}
          </div>
          {!selected ? (
            <EmptyState message="Select or create an assessment." />
          ) : (
            <div className="space-y-4">
              <div>
                <div className="font-display text-base font-bold text-navy-900">{selected.title}</div>
                <div className="text-sm text-slate-500">{selected.customer_name || `Customer #${selected.customer_id}`}</div>
              </div>
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div><div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Status</div><div className="mt-1 text-slate-700">{selected.status}</div></div>
                <div><div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Owner</div><div className="mt-1 text-slate-700">{selected.owner || '-'}</div></div>
                <div><div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Start</div><div className="mt-1 text-slate-700">{fmtDate(selected.start_date)}</div></div>
                <div><div className="text-[11px] font-bold uppercase tracking-wide text-slate-400">Target</div><div className="mt-1 text-slate-700">{fmtDate(selected.target_date)}</div></div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-semibold text-slate-700">Questionnaire progress</span>
                  <span className="font-display font-bold text-brand-teal-dark">{progress.data?.completion_percent ?? 0}%</span>
                </div>
                <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-200">
                  <div className="h-full rounded-full bg-brand-teal" style={{ width: `${Math.min(100, progress.data?.completion_percent ?? 0)}%` }} />
                </div>
                <div className="mt-2 text-xs text-slate-500">
                  {progress.data?.answered ?? 0} answered / {progress.data?.total ?? 0} total · {progress.data?.partial ?? 0} partial · {progress.data?.unknown ?? 0} unknown
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <Link to="/manage-services/requirements/questionnaire" className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-3 py-2 font-display text-xs font-bold text-white hover:bg-navy-800">Open questionnaire <ExternalLink size={13} /></Link>
                <Link to="/manage-services/requirements/workloads" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-display text-xs font-bold text-slate-700 hover:bg-slate-50">Workloads</Link>
                <Link to="/manage-services/requirements/infrastructure" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-display text-xs font-bold text-slate-700 hover:bg-slate-50">Evidence</Link>
                <Link to={`/manage-services/requirements/summary?assessment_id=${selected.id}`} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-display text-xs font-bold text-slate-700 hover:bg-slate-50">Summary / Print</Link>
              </div>
            </div>
          )}
        </Panel>
      </div>

      <Drawer
        open={drawerOpen}
        title="New discovery assessment"
        subtitle="Creates a customer-linked assessment from the active cloud requirement template."
        onClose={() => setDrawerOpen(false)}
        footer={(
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button
              onClick={() => create.mutate(form)}
              disabled={create.isPending || !form.customer_id || !form.title.trim()}
            >
              {create.isPending ? 'Creating...' : 'Create assessment'}
            </Button>
          </div>
        )}
      >
        <div className="space-y-4">
          <Field label="Customer">
            <select className={selectCls} value={form.customer_id || ''} onChange={(e) => setForm((c) => ({ ...c, customer_id: Number(e.target.value) }))}>
              <option value="">Select customer</option>
              {(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}{c.account_name ? ` (${c.account_name})` : ''}</option>)}
            </select>
          </Field>
          <Field label="Assessment title">
            <input className={inputCls} value={form.title} onChange={(e) => setForm((c) => ({ ...c, title: e.target.value }))} />
          </Field>
          <Field label="Owner">
            <input className={inputCls} value={form.owner ?? ''} onChange={(e) => setForm((c) => ({ ...c, owner: e.target.value }))} placeholder="Ambifo owner" />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Start date"><input type="date" className={inputCls} value={form.start_date ?? ''} onChange={(e) => setForm((c) => ({ ...c, start_date: e.target.value || null }))} /></Field>
            <Field label="Target date"><input type="date" className={inputCls} value={form.target_date ?? ''} onChange={(e) => setForm((c) => ({ ...c, target_date: e.target.value || null }))} /></Field>
          </div>
          <Field label="Notes">
            <textarea className={`${inputCls} min-h-[90px]`} value={form.notes ?? ''} onChange={(e) => setForm((c) => ({ ...c, notes: e.target.value }))} />
          </Field>
          {customers.isError && <p className="text-sm text-red-600">Could not load customers.</p>}
        </div>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete assessment"
        message={deleteTarget ? `Delete "${deleteTarget.title}"? Answers and workload data will be removed.` : ''}
        confirmLabel="Delete assessment"
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
