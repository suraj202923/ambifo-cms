import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil, Plus, Power, Trash2 } from 'lucide-react'
import {
  manageServicesApi,
  type ManageStatus,
  type SlaProfile,
  type SlaProfileCreate,
  type SlaRule,
  type SlaRuleCreate,
  type SlaScope,
} from '../../../api/manageServices'
import {
  Badge,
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
import FormSection from '../../../components/manage-services/FormSection'
import IconButton from '../../../components/manage-services/IconButton'
import StatusBadge from '../../../components/manage-services/StatusBadge'
import { useToast } from '../../../components/ToastProvider'

const SCOPES: SlaScope[] = ['general_incident', 'package_incident', 'change_request']
const EMPTY_PROFILE: SlaProfileCreate = {
  code: '',
  name: '',
  scope: 'general_incident',
  description: '',
  status: 'active',
}
const EMPTY_RULE: SlaRuleCreate = {
  plan_id: null,
  priority_code: 'P1',
  priority_label: '',
  response_value: '',
  response_unit: 'minutes',
  resolution_value: '',
  resolution_unit: 'minutes',
  sort_order: 0,
}

type Target = { type: 'profile' | 'rule'; item: SlaProfile | SlaRule }

export default function SlaPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [profileDrawer, setProfileDrawer] = useState(false)
  const [editingProfile, setEditingProfile] = useState<SlaProfile | null>(null)
  const [profileForm, setProfileForm] = useState<SlaProfileCreate>(EMPTY_PROFILE)
  const [selectedProfile, setSelectedProfile] = useState<number | ''>('')
  const [ruleDrawer, setRuleDrawer] = useState(false)
  const [editingRule, setEditingRule] = useState<SlaRule | null>(null)
  const [ruleForm, setRuleForm] = useState<SlaRuleCreate>(EMPTY_RULE)
  const [deleteTarget, setDeleteTarget] = useState<Target | null>(null)

  const profiles = useQuery({
    queryKey: ['manage-services', 'sla-profiles', 'all'],
    queryFn: () => manageServicesApi.slaProfiles({ limit: 500 }),
  })

  const activeProfile = selectedProfile || profiles.data?.items.find((item) => item.scope === 'general_incident')?.id || profiles.data?.items[0]?.id || 0

  const rules = useQuery({
    queryKey: ['manage-services', 'sla-rules', activeProfile],
    queryFn: () => manageServicesApi.slaRules(activeProfile),
    enabled: !!activeProfile,
  })

  const plans = useQuery({
    queryKey: ['manage-services', 'plans', 'all'],
    queryFn: () => manageServicesApi.plans({ limit: 500 }),
  })

  const invalidateProfiles = () => queryClient.invalidateQueries({ queryKey: ['manage-services', 'sla-profiles'] })
  const invalidateRules = () => queryClient.invalidateQueries({ queryKey: ['manage-services', 'sla-rules'] })

  const saveProfile = useMutation({
    mutationFn: (payload: SlaProfileCreate) =>
      editingProfile
        ? manageServicesApi.updateSlaProfile(editingProfile.id, payload)
        : manageServicesApi.createSlaProfile(payload),
    onSuccess: () => {
      invalidateProfiles()
      setProfileDrawer(false)
      setEditingProfile(null)
      showToast(editingProfile ? 'SLA profile updated.' : 'SLA profile created.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const toggleProfile = useMutation({
    mutationFn: ({ id, next }: { id: number; next: ManageStatus }) => manageServicesApi.setSlaProfileStatus(id, next),
    onSuccess: () => {
      invalidateProfiles()
      showToast('SLA profile status updated.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const saveRule = useMutation({
    mutationFn: ({ payload }: { payload: SlaRuleCreate }) => {
      if (!activeProfile) throw new Error('Select a profile first.')
      return editingRule
        ? manageServicesApi.updateSlaRule(activeProfile, editingRule.id, payload)
        : manageServicesApi.createSlaRule(activeProfile, payload)
    },
    onSuccess: () => {
      invalidateProfiles()
      invalidateRules()
      setRuleDrawer(false)
      setEditingRule(null)
      showToast(editingRule ? 'SLA rule updated.' : 'SLA rule created.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const remove = useMutation({
    mutationFn: (target: Target) => {
      if (target.type === 'profile') return manageServicesApi.deleteSlaProfile(target.item.id)
      return manageServicesApi.deleteSlaRule(activeProfile, target.item.id)
    },
    onSuccess: () => {
      invalidateProfiles()
      invalidateRules()
      setDeleteTarget(null)
      showToast('Record deleted.')
    },
    onError: (error) => showToast(error.message, 'error'),
  })

  const startProfile = (profile?: SlaProfile) => {
    setEditingProfile(profile ?? null)
    setProfileForm(
      profile
        ? {
            code: profile.code,
            name: profile.name,
            scope: profile.scope,
            description: profile.description ?? '',
            status: profile.status,
          }
        : EMPTY_PROFILE,
    )
    setProfileDrawer(true)
  }

  const startRule = (rule?: SlaRule) => {
    setEditingRule(rule ?? null)
    setRuleForm(
      rule
        ? {
            plan_id: rule.plan_id,
            priority_code: rule.priority_code,
            priority_label: rule.priority_label ?? '',
            response_value: rule.response_value ?? '',
            response_unit: rule.response_unit ?? 'minutes',
            resolution_value: rule.resolution_value ?? '',
            resolution_unit: rule.resolution_unit ?? 'minutes',
            sort_order: rule.sort_order,
          }
        : EMPTY_RULE,
    )
    setRuleDrawer(true)
  }

  const profileColumns: DataTableColumn<SlaProfile>[] = [
    {
      key: 'name',
      header: 'Profile',
      render: (row) => (
        <div>
          <div className="font-semibold text-navy-900">{row.name}</div>
          <div className="font-mono text-xs text-slate-400">{row.code}</div>
        </div>
      ),
    },
    { key: 'scope', header: 'Scope', render: (row) => <Badge tone="cyan">{row.scope}</Badge> },
    { key: 'rules', header: 'Rules', render: (row) => row.rules_count },
    { key: 'status', header: 'Status', render: (row) => <StatusBadge status={row.status} /> },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      render: (row) => (
        <div className="flex justify-end gap-2">
          <IconButton title="Toggle status" onClick={() => toggleProfile.mutate({ id: row.id, next: row.status === 'active' ? 'inactive' : 'active' })}>
            <Power size={15} />
          </IconButton>
          <IconButton title="Edit" onClick={() => startProfile(row)}><Pencil size={15} /></IconButton>
          <IconButton title="Delete" danger onClick={() => setDeleteTarget({ type: 'profile', item: row })}>
            <Trash2 size={15} />
          </IconButton>
        </div>
      ),
    },
  ]

  const ruleColumns: DataTableColumn<SlaRule>[] = [
    { key: 'priority', header: 'Priority', render: (row) => <Badge tone="navy">{row.priority_code}</Badge> },
    { key: 'label', header: 'Label', render: (row) => row.priority_label || '—' },
    { key: 'plan', header: 'Plan', render: (row) => row.plan_name || 'General' },
    { key: 'response', header: 'Response', render: (row) => row.display_response || '—' },
    { key: 'resolution', header: 'Resolution', render: (row) => row.display_resolution || '—' },
    {
      key: 'actions',
      header: '',
      className: 'text-right',
      render: (row) => (
        <div className="flex justify-end gap-2">
          <IconButton title="Edit" onClick={() => startRule(row)}><Pencil size={15} /></IconButton>
          <IconButton title="Delete" danger onClick={() => setDeleteTarget({ type: 'rule', item: row })}>
            <Trash2 size={15} />
          </IconButton>
        </div>
      ),
    },
  ]

  return (
    <div className="space-y-4">
      <PageHead
        title="SLA Profiles"
        subtitle="General incident and package-wise response/resolution targets."
        actions={<Button icon={<Plus size={16} />} onClick={() => startProfile()}>Add profile</Button>}
      />

      <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
        Exact response/resolution minutes are not present in the repository. P4 is seeded with “Based on agreed due date”; edit other values here once confirmed.
      </div>

      <Panel className="overflow-hidden p-0">
        <div className="border-b border-slate-100 px-5 py-4">
          <PanelTitle>Profiles</PanelTitle>
        </div>
        {profiles.isLoading ? (
          <Spinner label="Loading SLA profiles…" />
        ) : profiles.error ? (
          <EmptyState message={profiles.error instanceof Error ? profiles.error.message : 'Failed to load profiles.'} />
        ) : (
          <DataTable columns={profileColumns} rows={profiles.data?.items ?? []} rowKey={(row) => row.id} empty="No SLA profiles configured." />
        )}
      </Panel>

      <Panel className="overflow-hidden p-0">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 px-5 py-4">
          <PanelTitle>Incident rules</PanelTitle>
          <div className="flex items-center gap-2">
            <select
              className={selectCls}
              value={activeProfile}
              onChange={(event) => setSelectedProfile(Number(event.target.value))}
            >
              {profiles.data?.items.map((profile) => (
                <option key={profile.id} value={profile.id}>{profile.name}</option>
              ))}
            </select>
            <Button icon={<Plus size={16} />} onClick={() => startRule()}>Add rule</Button>
          </div>
        </div>
        {rules.isLoading ? (
          <Spinner label="Loading rules…" />
        ) : (
          <DataTable columns={ruleColumns} rows={rules.data?.items ?? []} rowKey={(row) => row.id} empty="No rules for this profile." />
        )}
      </Panel>

      <Drawer
        open={profileDrawer}
        title={editingProfile ? 'Edit SLA profile' : 'New SLA profile'}
        onClose={() => setProfileDrawer(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setProfileDrawer(false)}>Cancel</Button>
            <Button disabled={saveProfile.isPending} onClick={() => saveProfile.mutate(profileForm)}>
              {saveProfile.isPending ? 'Saving…' : 'Save profile'}
            </Button>
          </div>
        }
      >
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault()
            saveProfile.mutate(profileForm)
          }}
        >
          <Field label="Code">
            <input className={inputCls} value={profileForm.code} onChange={(event) => setProfileForm((current) => ({ ...current, code: event.target.value.toUpperCase() }))} required />
          </Field>
          <Field label="Name">
            <input className={inputCls} value={profileForm.name} onChange={(event) => setProfileForm((current) => ({ ...current, name: event.target.value }))} required />
          </Field>
          <Field label="Scope">
            <select className={selectCls} value={profileForm.scope} onChange={(event) => setProfileForm((current) => ({ ...current, scope: event.target.value as SlaScope }))}>
              {SCOPES.map((scope) => <option key={scope} value={scope}>{scope}</option>)}
            </select>
          </Field>
          <Field label="Status">
            <select className={selectCls} value={profileForm.status ?? 'active'} onChange={(event) => setProfileForm((current) => ({ ...current, status: event.target.value as ManageStatus }))}>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </Field>
          <Field label="Description" className="sm:col-span-2">
            <textarea className={inputCls} rows={3} value={profileForm.description ?? ''} onChange={(event) => setProfileForm((current) => ({ ...current, description: event.target.value }))} />
          </Field>
        </form>
      </Drawer>

      <Drawer
        open={ruleDrawer}
        title={editingRule ? 'Edit SLA rule' : 'New SLA rule'}
        onClose={() => setRuleDrawer(false)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setRuleDrawer(false)}>Cancel</Button>
            <Button disabled={saveRule.isPending} onClick={() => saveRule.mutate({ payload: ruleForm })}>
              {saveRule.isPending ? 'Saving…' : 'Save rule'}
            </Button>
          </div>
        }
      >
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault()
            saveRule.mutate({ payload: ruleForm })
          }}
        >
          <FormSection title="Rule identity">
            <Field label="Plan (blank = general)">
              <select
                className={selectCls}
                value={ruleForm.plan_id ?? ''}
                onChange={(event) => setRuleForm((current) => ({ ...current, plan_id: event.target.value ? Number(event.target.value) : null }))}
              >
                <option value="">General</option>
                {plans.data?.items.map((plan) => <option key={plan.id} value={plan.id}>{plan.name} v{plan.version}</option>)}
              </select>
            </Field>
            <Field label="Priority code">
              <input className={inputCls} value={ruleForm.priority_code} onChange={(event) => setRuleForm((current) => ({ ...current, priority_code: event.target.value.toUpperCase() }))} required />
            </Field>
            <Field label="Priority label">
              <input className={inputCls} value={ruleForm.priority_label ?? ''} onChange={(event) => setRuleForm((current) => ({ ...current, priority_label: event.target.value }))} />
            </Field>
            <Field label="Sort order">
              <input type="number" min={0} className={inputCls} value={ruleForm.sort_order ?? 0} onChange={(event) => setRuleForm((current) => ({ ...current, sort_order: Number(event.target.value) }))} />
            </Field>
          </FormSection>
          <FormSection title="Targets">
            <Field label="Response value">
              <input className={inputCls} value={ruleForm.response_value ?? ''} onChange={(event) => setRuleForm((current) => ({ ...current, response_value: event.target.value }))} />
            </Field>
            <Field label="Response unit">
              <input className={inputCls} value={ruleForm.response_unit ?? ''} onChange={(event) => setRuleForm((current) => ({ ...current, response_unit: event.target.value }))} />
            </Field>
            <Field label="Resolution value">
              <input className={inputCls} value={ruleForm.resolution_value ?? ''} onChange={(event) => setRuleForm((current) => ({ ...current, resolution_value: event.target.value }))} />
            </Field>
            <Field label="Resolution unit">
              <input className={inputCls} value={ruleForm.resolution_unit ?? ''} onChange={(event) => setRuleForm((current) => ({ ...current, resolution_unit: event.target.value }))} />
            </Field>
          </FormSection>
        </form>
      </Drawer>

      <ConfirmDialog
        open={!!deleteTarget}
        title="Delete record?"
        message={deleteTarget?.type === 'profile' ? 'The profile and all its rules will be removed.' : 'This SLA rule will be removed.'}
        busy={remove.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => deleteTarget && remove.mutate(deleteTarget)}
      />
    </div>
  )
}
