import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import {
  manageServicesApi,
  type ChangeSlaRule,
  type ChangeSlaRuleCreate,
} from '../../../api/manageServices'
import {
  Button,
  EmptyState,
  Field,
  PageHead,
  Panel,
  PanelTitle,
  Spinner,
  inputCls,
  selectCls,
} from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import DataTable, { type DataTableColumn } from '../../../components/manage-services/DataTable'
import Drawer from '../../../components/manage-services/Drawer'
import IconButton from '../../../components/manage-services/IconButton'
import { useToast } from '../../../components/ToastProvider'

const EMPTY_RULE: ChangeSlaRuleCreate = {
  change_type: '',
  approval_body: '',
  resolution_value: '',
  resolution_unit: 'days',
  sort_order: 0,
}

export default function ChangeSlaPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [selectedProfile, setSelectedProfile] = useState<number | ''>('')
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [editing, setEditing] = useState<ChangeSlaRule | null>(null)
  const [form, setForm] = useState<ChangeSlaRuleCreate>(EMPTY_RULE)
  const [deleteTarget, setDeleteTarget] = useState<ChangeSlaRule | null>(null)

  const profiles = useQuery({
    queryKey: ['manage-services', 'sla-profiles', 'all'],
    queryFn: () => manageServicesApi.slaProfiles({ limit: 500 }),
  })

  const changeProfiles = (profiles.data?.items ?? []).filter((item) => item.scope === 'change_request')
  const activeProfile = selectedProfile || changeProfiles[0]?.id || 0

  const rules = useQuery({
    queryKey: ['manage-services', 'change-sla-rules', activeProfile],
    queryFn: () => manageServicesApi.changeSlaRules(activeProfile),
    enabled: !!activeProfile,
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'sla-profiles'] })
    queryClient.invalidateQueries({ queryKey: ['manage-services', 'change-sla-rules'] })
  }

  const save = useMutation({
    mutationFn: (payload: ChangeSlaRuleCreate) => {
      if (!activeProfile) throw new Error('Select a profile first.')
      return editing
        ? manageServicesApi.updateChangeSlaRule(activeProfile, editing.id, payload)
        : manageServicesApi.createChangeSlaRule(activeProfile, payload)
    },
    onSuccess: () => {
      invalidate()
      setDrawerOpen(false)
      setEditing(null)
      showToast(editing ? 'Change SLA rule updated.' : 'Change SLA rule created.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (id: number) => manageServicesApi.deleteChangeSlaRule(activeProfile, id),
    onSuccess: () => {
      invalidate()
      setDeleteTarget(null)
      showToast('Change SLA rule deleted.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const startEdit = (rule: ChangeSlaRule) => {
    setEditing(rule)
    setForm({
      change_type: rule.change_type,
      approval_body: rule.approval_body ?? '',
      resolution_value: rule.resolution_value ?? '',
      resolution_unit: rule.resolution_unit ?? 'days',
      sort_order: rule.sort_order,
    })
    setDrawerOpen(true)
  }

  const startCreate = () => {
    setEditing(null)
    setForm(EMPTY_RULE)
    setDrawerOpen(true)
  }

  const columns: DataTableColumn<ChangeSlaRule>[] = [
    { key: 'type', header: 'Change type', render: (row) => <span className="font-semibold text-navy-900">{row.change_type}</span> },
    { key: 'approval', header: 'Approval body', render: (row) => row.approval_body || '—' },
    { key: 'resolution', header: 'Resolution', render: (row) => row.display_resolution || '—' },
    { key: 'order', header: 'Order', render: (row) => row.sort_order },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      render: (row) => (
        <div className="flex justify-end gap-2">
          <IconButton title="Edit" onClick={() => startEdit(row)}><Pencil size={15} /></IconButton>
          <IconButton title="Delete" danger onClick={() => setDeleteTarget(row)}><Trash2 size={15} /></IconButton>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <PageHead
        title="Change SLA"
        subtitle="Approval bodies and resolution targets for change requests."
        actions={<Button icon={<Plus size={16} />} onClick={startCreate}>Add rule</Button>}
      />

      <Panel className="overflow-hidden p-0">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <PanelTitle>Change request rules</PanelTitle>
          <select className={`${selectCls} min-w-[240px]`} value={activeProfile} onChange={(event) => setSelectedProfile(Number(event.target.value))}>
            {changeProfiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
          </select>
        </div>
        {profiles.isLoading || rules.isLoading ? (
          <Spinner label="Loading change SLA rules…" />
        ) : profiles.error || rules.error ? (
          <EmptyState message="Failed to load change SLA rules." />
        ) : (
          <DataTable columns={columns} rows={rules.data?.items ?? []} rowKey={(row) => row.id} empty="No change SLA rules configured." />
        )}
      </Panel>

      <Drawer
        open={drawerOpen}
        title={editing ? 'Edit change SLA rule' : 'New change SLA rule'}
        onClose={() => setDrawerOpen(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setDrawerOpen(false)}>Cancel</Button>
            <Button disabled={save.isPending} onClick={() => save.mutate(form)}>
              {save.isPending ? 'Saving…' : 'Save rule'}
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
          <Field label="Change type">
            <input className={inputCls} value={form.change_type} onChange={(event) => setForm((current) => ({ ...current, change_type: event.target.value }))} required />
          </Field>
          <Field label="Approval body">
            <input className={inputCls} value={form.approval_body ?? ''} onChange={(event) => setForm((current) => ({ ...current, approval_body: event.target.value }))} />
          </Field>
          <Field label="Resolution value">
            <input className={inputCls} value={form.resolution_value ?? ''} onChange={(event) => setForm((current) => ({ ...current, resolution_value: event.target.value }))} />
          </Field>
          <Field label="Resolution unit">
            <input className={inputCls} value={form.resolution_unit ?? ''} onChange={(event) => setForm((current) => ({ ...current, resolution_unit: event.target.value }))} />
          </Field>
          <Field label="Sort order">
            <input type="number" min={0} className={inputCls} value={form.sort_order ?? 0} onChange={(event) => setForm((current) => ({ ...current, sort_order: Number(event.target.value) }))} />
          </Field>
        </form>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete change SLA rule?"
        message={`“${deleteTarget?.change_type}” will be removed.`}
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)}
      />
    </div>
  )
}
