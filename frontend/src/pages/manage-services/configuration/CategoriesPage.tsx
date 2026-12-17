import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Power, Trash2 } from 'lucide-react'
import {
  manageServicesApi,
  type ManageStatus,
  type ServiceCategory,
  type ServiceCategoryCreate,
} from '../../../api/manageServices'
import { Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import FilterBar from '../../../components/manage-services/FilterBar'
import IconButton from '../../../components/manage-services/IconButton'
import Pagination from '../../../components/manage-services/Pagination'
import StatusBadge from '../../../components/manage-services/StatusBadge'
import { useToast } from '../../../components/ToastProvider'

const PAGE_SIZE = 50
const EMPTY_FORM: ServiceCategoryCreate = {
  name: '',
  code: '',
  description: '',
  display_order: 0,
  status: 'active',
}

export default function CategoriesPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<ManageStatus | ''>('')
  const [offset, setOffset] = useState(0)
  const [editing, setEditing] = useState<ServiceCategory | null>(null)
  const [form, setForm] = useState<ServiceCategoryCreate>(EMPTY_FORM)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<ServiceCategory | null>(null)

  const { data, isLoading, error } = useQuery({
    queryKey: ['manage-services', 'categories', search, status, offset],
    queryFn: () =>
      manageServicesApi.categories({
        search,
        status: status || undefined,
        limit: PAGE_SIZE,
        offset,
      }),
  })

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['manage-services', 'categories'] })

  const save = useMutation({
    mutationFn: (payload: ServiceCategoryCreate) =>
      editing
        ? manageServicesApi.updateCategory(editing.id, payload)
        : manageServicesApi.createCategory(payload),
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Category updated.' : 'Category created.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const toggle = useMutation({
    mutationFn: ({ id, next }: { id: number; next: ManageStatus }) =>
      manageServicesApi.setCategoryStatus(id, next),
    onSuccess: () => {
      invalidate()
      showToast('Status updated.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => manageServicesApi.deleteCategory(id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Category deleted.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const startCreate = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setDrawerOpen(true)
  }

  const startEdit = (category: ServiceCategory) => {
    setEditing(category)
    setForm({
      name: category.name,
      code: category.code,
      description: category.description ?? '',
      display_order: category.display_order,
      status: category.status,
    })
    setDrawerOpen(true)
  }

  const setField = <K extends keyof ServiceCategoryCreate>(key: K, value: ServiceCategoryCreate[K]) =>
    setForm((current) => ({ ...current, [key]: value }))

  const columns: DataTableColumn<ServiceCategory>[] = [
    {
      key: 'name',
      header: 'Category',
      render: (row) => (
        <div>
          <div className="font-semibold text-navy-900">{row.name}</div>
          <div className="text-xs text-slate-400">{row.description || '—'}</div>
        </div>
      ),
    },
    {
      key: 'code',
      header: 'Code',
      render: (row) => <span className="font-mono text-xs text-slate-500">{row.code}</span>,
    },
    {
      key: 'order',
      header: 'Order',
      render: (row) => <span className="text-slate-500">{row.display_order}</span>,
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
        title="Service Categories"
        subtitle="Manage the nine service groups used by the managed-services catalog."
        actions={<Button icon={<Plus size={16} />} onClick={startCreate}>Add category</Button>}
      />

      <Panel className="overflow-hidden p-0">
        <FilterBar
          search={search}
          onSearch={(value) => {
            setSearch(value)
            setOffset(0)
          }}
          placeholder="Search name or code…"
        >
          <label className="min-w-[160px]">
            <span className="sr-only">Status</span>
            <select
              className={selectCls}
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
          </label>
        </FilterBar>

        {isLoading ? (
          <Spinner label="Loading categories…" />
        ) : error ? (
          <EmptyState message={error instanceof Error ? error.message : 'Failed to load categories.'} />
        ) : (
          <DataTable columns={columns} rows={data?.items ?? []} rowKey={(row) => row.id} empty="No categories match this filter." />
        )}

        <Pagination
          total={data?.total ?? 0}
          limit={PAGE_SIZE}
          offset={offset}
          onPage={setOffset}
        />
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? 'Edit category' : 'New category'}
        subtitle="Categories group services in the comparison matrix."
        onClose={() => setDrawerOpen(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button onClick={() => save.mutate(form)} disabled={save.isPending}>
              {save.isPending ? 'Saving…' : 'Save category'}
            </Button>
          </div>
        }
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault()
            save.mutate(form)
          }}
        >
          <Field label="Name">
            <input
              className={inputCls}
              value={form.name}
              onChange={(event) => setField('name', event.target.value)}
              required
            />
          </Field>
          <Field label="Code">
            <input
              className={inputCls}
              value={form.code}
              onChange={(event) => setField('code', event.target.value.toUpperCase().replace(/\s+/g, '_'))}
              required
            />
          </Field>
          <Field label="Display order">
            <input
              type="number"
              min={0}
              className={inputCls}
              value={form.display_order ?? 0}
              onChange={(event) => setField('display_order', Number(event.target.value))}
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
          <Field label="Description">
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
        title="Delete category?"
        message={`“${deleteTarget?.name}” and its services will be removed from the managed-services catalog.`}
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
