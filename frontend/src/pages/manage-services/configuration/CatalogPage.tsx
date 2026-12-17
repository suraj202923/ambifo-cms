import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Power, Trash2 } from 'lucide-react'
import {
  manageServicesApi,
  type ConfigurationType,
  type ManagedService,
  type ManagedServiceCreate,
  type ManageStatus,
} from '../../../api/manageServices'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import FilterBar from '../../../components/manage-services/FilterBar'
import FormSection from '../../../components/manage-services/FormSection'
import IconButton from '../../../components/manage-services/IconButton'
import Pagination from '../../../components/manage-services/Pagination'
import StatusBadge from '../../../components/manage-services/StatusBadge'
import { useToast } from '../../../components/ToastProvider'

const PAGE_SIZE = 50
const CONFIG_TYPES: ConfigurationType[] = ['boolean', 'coverage', 'frequency', 'conditional', 'sla', 'custom']
const EMPTY_FORM: ManagedServiceCreate = {
  category_id: 0,
  code: '',
  name: '',
  description: '',
  service_type: 'managed',
  configuration_type: 'conditional',
  default_value_text: '',
  status: 'active',
  sort_order: 0,
  allowed_values: [],
}

const parseValues = (value: string) =>
  value
    .split(/[\n,]+/)
    .map((item) => item.trim())
    .filter(Boolean)

export default function CatalogPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [search, setSearch] = useState('')
  const [categoryId, setCategoryId] = useState<number | ''>('')
  const [configType, setConfigType] = useState<ConfigurationType | ''>('')
  const [status, setStatus] = useState<ManageStatus | ''>('')
  const [offset, setOffset] = useState(0)
  const [editing, setEditing] = useState<ManagedService | null>(null)
  const [form, setForm] = useState<ManagedServiceCreate>(EMPTY_FORM)
  const [valuesText, setValuesText] = useState('')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<ManagedService | null>(null)

  const categories = useQuery({
    queryKey: ['manage-services', 'categories', 'all'],
    queryFn: () => manageServicesApi.categories({ limit: 500 }),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: ['manage-services', 'services', search, categoryId, configType, status, offset],
    queryFn: () =>
      manageServicesApi.services({
        search,
        category_id: categoryId || undefined,
        configuration_type: configType || undefined,
        status: status || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'services'] })
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'comparison'] })
  }

  const save = useMutation({
    mutationFn: (payload: ManagedServiceCreate) =>
      editing
        ? manageServicesApi.updateService(editing.id, payload)
        : manageServicesApi.createService(payload),
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Service updated.' : 'Service created.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const toggle = useMutation({
    mutationFn: ({ id, next }: { id: number; next: ManageStatus }) =>
      manageServicesApi.setServiceStatus(id, next),
    onSuccess: () => {
      invalidate()
      showToast('Status updated.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => manageServicesApi.deleteService(id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Service deleted.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const startCreate = () => {
    setEditing(null)
    setForm({ ...EMPTY_FORM, category_id: categories.data?.items[0]?.id ?? 0 })
    setValuesText('')
    setDrawerOpen(true)
  }

  const startEdit = (service: ManagedService) => {
    setEditing(service)
    setForm({
      category_id: service.category_id,
      code: service.code,
      name: service.name,
      description: service.description ?? '',
      service_type: service.service_type,
      configuration_type: service.configuration_type,
      coverage: service.coverage ?? '',
      frequency: service.frequency ?? '',
      default_value_text: service.default_value_text ?? '',
      default_value_number: service.default_value_number ?? undefined,
      unit: service.unit ?? '',
      status: service.status,
      sort_order: service.sort_order,
      allowed_values: service.allowed_value_values,
    })
    setValuesText(service.allowed_value_values.join('\n'))
    setDrawerOpen(true)
  }

  const setField = <K extends keyof ManagedServiceCreate>(key: K, value: ManagedServiceCreate[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const submit = () => save.mutate({ ...form, allowed_values: parseValues(valuesText) })

  const columns: DataTableColumn<ManagedService>[] = [
    {
      key: 'service',
      header: 'Service',
      render: (row) => (
        <div>
          <div className="font-semibold text-navy-900">{row.name}</div>
          <div className="font-mono text-xs text-slate-400">{row.code}</div>
        </div>
      ),
    },
    { key: 'category', header: 'Category', render: (row) => row.category_name || '—' },
    {
      key: 'type',
      header: 'Type',
      render: (row) => <Badge tone="cyan">{row.configuration_type}</Badge>,
    },
    {
      key: 'default',
      header: 'Default',
      render: (row) => row.default_value_text || row.coverage || row.frequency || '—',
    },
    {
      key: 'values',
      header: 'Allowed values',
      render: (row) => (
        <div className="flex flex-wrap gap-1">
          {row.allowed_value_values.length ? (
            row.allowed_value_values.map((value) => (
              <span key={value} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-600">
                {value}
              </span>
            ))
          ) : (
            <span className="text-slate-400">—</span>
          )}
        </div>
      ),
    },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      render: (row) => (
        <div className="flex justify-end gap-2">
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
        title="Service Catalog"
        subtitle="Section 6 service definitions, configuration types and allowed values."
        actions={<Button icon={<Plus size={16} />} onClick={startCreate}>Add service</Button>}
      />

      <Panel className="overflow-hidden p-0">
        <FilterBar
          search={search}
          onSearch={(value) => {
            setSearch(value)
            setOffset(0)
          }}
          placeholder="Search service name or code…"
        >
          <select
            className={`${selectCls} min-w-[170px]`}
            value={categoryId}
            onChange={(event) => {
              setCategoryId(event.target.value ? Number(event.target.value) : '')
              setOffset(0)
            }}
          >
            <option value="">All categories</option>
            {categories.data?.items.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </select>
          <select
            className={`${selectCls} min-w-[160px]`}
            value={configType}
            onChange={(event) => {
              setConfigType(event.target.value as ConfigurationType | '')
              setOffset(0)
            }}
          >
            <option value="">All types</option>
            {CONFIG_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
          </select>
          <select
            className={`${selectCls} min-w-[140px]`}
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
        </FilterBar>

        {isLoading ? (
          <Spinner label="Loading catalog…" />
        ) : error ? (
          <EmptyState message={error instanceof Error ? error.message : 'Failed to load catalog.'} />
        ) : (
          <DataTable columns={columns} rows={data?.items ?? []} rowKey={(row) => row.id} empty="No services match this filter." />
        )}

        <Pagination total={data?.total ?? 0} limit={PAGE_SIZE} offset={offset} onPage={setOffset} />
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? 'Edit service' : 'New service'}
        subtitle="Values are used by the plan comparison matrix."
        onClose={() => setDrawerOpen(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button onClick={submit} disabled={save.isPending}>
              {save.isPending ? 'Saving…' : 'Save service'}
            </Button>
          </div>
        }
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault()
            submit()
          }}
        >
          <FormSection title="Identity">
            <Field label="Category">
              <select
                className={selectCls}
                value={form.category_id}
                onChange={(event) => setField('category_id', Number(event.target.value))}
                required
              >
                {categories.data?.items.map((category) => (
                  <option key={category.id} value={category.id}>{category.name}</option>
                ))}
              </select>
            </Field>
            <Field label="Name">
              <input className={inputCls} value={form.name} onChange={(event) => setField('name', event.target.value)} required />
            </Field>
            <Field label="Code">
              <input
                className={inputCls}
                value={form.code}
                onChange={(event) => setField('code', event.target.value.toUpperCase().replace(/\s+/g, '_'))}
                required
              />
            </Field>
            <Field label="Sort order">
              <input
                type="number"
                min={0}
                className={inputCls}
                value={form.sort_order ?? 0}
                onChange={(event) => setField('sort_order', Number(event.target.value))}
              />
            </Field>
            <Field label="Status">
              <select
                className={selectCls}
                value={form.status ?? 'active'}
                onChange={(event) => setField('status', event.target.value as ManageStatus)}
              >
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </Field>
            <Field label="Service type">
              <input className={inputCls} value={form.service_type ?? 'managed'} onChange={(event) => setField('service_type', event.target.value)} />
            </Field>
          </FormSection>

          <FormSection title="Configuration">
            <Field label="Configuration type">
              <select
                className={selectCls}
                value={form.configuration_type ?? 'custom'}
                onChange={(event) => setField('configuration_type', event.target.value as ConfigurationType)}
              >
                {CONFIG_TYPES.map((type) => <option key={type} value={type}>{type}</option>)}
              </select>
            </Field>
            <Field label="Default value">
              <input
                className={inputCls}
                value={form.default_value_text ?? ''}
                onChange={(event) => setField('default_value_text', event.target.value)}
              />
            </Field>
            <Field label="Coverage">
              <input className={inputCls} value={form.coverage ?? ''} onChange={(event) => setField('coverage', event.target.value)} />
            </Field>
            <Field label="Frequency">
              <input className={inputCls} value={form.frequency ?? ''} onChange={(event) => setField('frequency', event.target.value)} />
            </Field>
            <Field label="Unit">
              <input className={inputCls} value={form.unit ?? ''} onChange={(event) => setField('unit', event.target.value)} />
            </Field>
            <Field label="Default number">
              <input
                type="number"
                step="0.01"
                className={inputCls}
                value={form.default_value_number ?? ''}
                onChange={(event) =>
                  setField('default_value_number', event.target.value ? Number(event.target.value) : undefined)
                }
              />
            </Field>
          </FormSection>

          <FormSection title="Allowed values">
            <Field label="One value per line" className="sm:col-span-2">
              <textarea
                className={inputCls}
                rows={6}
                value={valuesText}
                onChange={(event) => setValuesText(event.target.value)}
                placeholder={'Yes\nNo\nBased on Need'}
              />
            </Field>
          </FormSection>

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

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete service?"
        message={`“${deleteTarget?.name}” will be removed from the catalog and all plan features.`}
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
