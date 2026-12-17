import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { History, Pencil, Plus, Power, Trash2 } from 'lucide-react'
import {
  manageServicesApi,
  type ManageStatus,
  type PlanVersionCreate,
  type ServicePlan,
  type ServicePlanCreate,
} from '../../../api/manageServices'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import FilterBar from '../../../components/manage-services/FilterBar'
import IconButton from '../../../components/manage-services/IconButton'
import Pagination from '../../../components/manage-services/Pagination'
import StatusBadge from '../../../components/manage-services/StatusBadge'
import { useToast } from '../../../components/ToastProvider'

const PAGE_SIZE = 50
const EMPTY_FORM: ServicePlanCreate = {
  plan_key: '',
  name: '',
  description: '',
  price_amount: 0,
  price_period: 'monthly',
  currency: 'USD',
  status: 'active',
}
const EMPTY_VERSION: PlanVersionCreate = { copy_features: true }

export default function PlansPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<ManageStatus | ''>('')
  const [currentOnly, setCurrentOnly] = useState(false)
  const [offset, setOffset] = useState(0)
  const [editing, setEditing] = useState<ServicePlan | null>(null)
  const [form, setForm] = useState<ServicePlanCreate>(EMPTY_FORM)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [versionPlan, setVersionPlan] = useState<ServicePlan | null>(null)
  const [versionForm, setVersionForm] = useState<PlanVersionCreate>(EMPTY_VERSION)
  const [deleteTarget, setDeleteTarget] = useState<ServicePlan | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['manage-services', 'plans', search, status, currentOnly, offset],
    queryFn: () =>
      manageServicesApi.plans({
        search,
        status: status || undefined,
        current_only: currentOnly || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
  })

  const versions = useQuery({
    queryKey: ['manage-services', 'plans', versionPlan?.id, 'versions'],
    queryFn: () => manageServicesApi.planVersions(versionPlan!.id),
    enabled: !!versionPlan,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'plans'] })
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'comparison'] })
  }

  const save = useMutation({
    mutationFn: (payload: ServicePlanCreate) =>
      editing
        ? manageServicesApi.updatePlan(editing.id, payload)
        : manageServicesApi.createPlan(payload),
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Plan updated.' : 'Plan created.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const toggle = useMutation({
    mutationFn: ({ id, next }: { id: number; next: ManageStatus }) => manageServicesApi.setPlanStatus(id, next),
    onSuccess: () => {
      invalidate()
      showToast('Status updated.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const createVersion = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: PlanVersionCreate }) =>
      manageServicesApi.createPlanVersion(id, payload),
    onSuccess: () => {
      invalidate()
      queryClient.invalidateQueries({ queryKey: ['manage-services', 'plans', versionPlan?.id, 'versions'] })
      setVersionPlan(null)
      setVersionForm(EMPTY_VERSION)
      showToast('New plan version created.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => manageServicesApi.deletePlan(id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Plan deleted.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const startCreate = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setDrawerOpen(true)
  }

  const startEdit = (plan: ServicePlan) => {
    setEditing(plan)
    setForm({
      plan_key: plan.plan_key,
      name: plan.name,
      description: plan.description ?? '',
      price_amount: plan.price_amount,
      price_period: plan.price_period,
      currency: plan.currency,
      status: plan.status,
    })
    setDrawerOpen(true)
  }

  const setField = <K extends keyof ServicePlanCreate>(key: K, value: ServicePlanCreate[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const columns: DataTableColumn<ServicePlan>[] = [
    {
      key: 'name',
      header: 'Plan',
      render: (row) => (
        <div>
          <div className="flex items-center gap-2 font-semibold text-navy-900">
            {row.name}
            {row.is_current && <Badge tone="teal">current</Badge>}
          </div>
          <div className="font-mono text-xs text-slate-400">{row.plan_key}</div>
        </div>
      ),
    },
    { key: 'version', header: 'Version', render: (row) => `v${row.version}` },
    {
      key: 'price',
      header: 'Price',
      render: (row) => `${Number(row.price_amount).toFixed(2)} ${row.currency} / ${row.price_period}`,
    },
    { key: 'features', header: 'Features', render: (row) => row.feature_count },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      render: (row) => (
        <div className="flex justify-end gap-2">
          <IconButton title="Versions" onClick={() => { setVersionPlan(row); setVersionForm(EMPTY_VERSION) }}>
            <History size={15} />
          </IconButton>
          <IconButton title="Toggle status" onClick={() => toggle.mutate({ id: row.id, next: row.status === 'active' ? 'inactive' : 'active' })}>
            <Power size={15} />
          </IconButton>
          <IconButton title="Edit" onClick={() => startEdit(row)}>
            <Pencil size={15} />
          </IconButton>
          <IconButton title="Delete" danger onClick={() => setDeleteTarget(row)}>
            <Trash2 size={15} />
          </IconButton>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <PageHead
        title="Service Plans"
        subtitle="Basic, Advanced and Premium plan definitions with version history."
        actions={<Button icon={<Plus size={16} />} onClick={startCreate}>Add plan</Button>}
      />

      <Panel className="overflow-hidden p-0">
        <FilterBar
          search={search}
          onSearch={(value) => {
            setSearch(value)
            setOffset(0)
          }}
          placeholder="Search plan name or key…"
        >
          <select
            className={`${selectCls} min-w-[150px]`}
            value={status}
            onChange={(event) => {
              setStatus(event.target.value as ManageStatus | '')
              setOffset(0)
            }}
          >
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
          </select>
          <label className="flex items-center gap-2 text-sm font-semibold text-slate-600">
            <input
              type="checkbox"
              className="h-4 w-4 accent-brand-teal"
              checked={currentOnly}
              onChange={(event) => {
                setCurrentOnly(event.target.checked)
                setOffset(0)
              }}
            />
            Current only
          </label>
        </FilterBar>

        {isLoading ? (
          <Spinner label="Loading plans…" />
        ) : error ? (
          <EmptyState message={error instanceof Error ? error.message : 'Failed to load plans.'} />
        ) : (
          <DataTable columns={columns} rows={data?.items ?? []} rowKey={(row) => row.id} empty="No plans match this filter." />
        )}

        <Pagination total={data?.total ?? 0} limit={PAGE_SIZE} offset={offset} onPage={setOffset} />
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? 'Edit plan' : 'New plan'}
        subtitle="Plan values are the defaults shown in the comparison matrix."
        onClose={() => setDrawerOpen(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button onClick={() => save.mutate(form)} disabled={save.isPending}>
              {save.isPending ? 'Saving…' : 'Save plan'}
            </Button>
          </div>
        }
      >
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault()
            save.mutate(form)
          }}
        >
          <Field label="Plan key">
            <input
              className={inputCls}
              value={form.plan_key}
              onChange={(event) => setField('plan_key', event.target.value.toLowerCase().replace(/\s+/g, '_'))}
              required
            />
          </Field>
          <Field label="Name">
            <input className={inputCls} value={form.name} onChange={(event) => setField('name', event.target.value)} required />
          </Field>
          <Field label="Price">
            <input
              type="number"
              min={0}
              step="0.01"
              className={inputCls}
              value={form.price_amount ?? 0}
              onChange={(event) => setField('price_amount', Number(event.target.value))}
            />
          </Field>
          <Field label="Currency">
            <input className={inputCls} value={form.currency ?? 'USD'} onChange={(event) => setField('currency', event.target.value)} />
          </Field>
          <Field label="Price period">
            <select className={selectCls} value={form.price_period ?? 'monthly'} onChange={(event) => setField('price_period', event.target.value)}>
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
              <option value="one_time">One time</option>
            </select>
          </Field>
          <Field label="Status">
            <select className={selectCls} value={form.status ?? 'active'} onChange={(event) => setField('status', event.target.value as ManageStatus)}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </Field>
          <Field label="Description" className="sm:col-span-2">
            <textarea
              className={inputCls}
              rows={3}
              value={form.description ?? ''}
              onChange={(event) => setField('description', event.target.value)}
            />
          </Field>
        </form>
      </Drawer>

      <Drawer
        open={!!versionPlan}
        title={`${versionPlan?.name ?? ''} versions`}
        subtitle="Create a current version and copy existing features."
        onClose={() => setVersionPlan(null)}
      >
        <div className="space-y-5">
          {versions.isLoading ? (
            <Spinner label="Loading versions…" />
          ) : (
            <div className="overflow-hidden rounded-xl border border-slate-200">
              <DataTable
                columns={[
                  { key: 'version', header: 'Version', render: (row) => `v${row.version}` },
                  { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
                  { key: 'current', header: 'Current', render: (row) => (row.is_current ? 'Yes' : 'No') },
                  { key: 'features', header: 'Features', render: (row) => row.feature_count },
                ]}
                rows={versions.data?.items ?? []}
                rowKey={(row) => row.id}
                empty="No versions found."
              />
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Description">
              <textarea
                className={inputCls}
                rows={2}
                value={versionForm.description ?? ''}
                onChange={(event) => setVersionForm((current) => ({ ...current, description: event.target.value }))}
              />
            </Field>
            <Field label="Price override">
              <input
                type="number"
                min={0}
                step="0.01"
                className={inputCls}
                value={versionForm.price_amount ?? ''}
                onChange={(event) =>
                  setVersionForm((current) => ({
                    ...current,
                    price_amount: event.target.value ? Number(event.target.value) : undefined,
                  }))
                }
              />
            </Field>
            <label className="flex items-center gap-2 text-sm font-semibold text-slate-600 sm:col-span-2">
              <input
                type="checkbox"
                className="h-4 w-4 accent-brand-teal"
                checked={versionForm.copy_features ?? true}
                onChange={(event) => setVersionForm((current) => ({ ...current, copy_features: event.target.checked }))}
              />
              Copy features from the selected version
            </label>
          </div>

          <Button
            icon={<Plus size={16} />}
            disabled={!versionPlan || createVersion.isPending}
            onClick={() =>
              versionPlan && createVersion.mutate({ id: versionPlan.id, payload: versionForm })
            }
          >
            {createVersion.isPending ? 'Creating…' : 'Create version'}
          </Button>
        </div>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete plan?"
        message={`“${deleteTarget?.name}” and its feature values will be removed.`}
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
