import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Plus, Save, Trash2 } from 'lucide-react'
import { discoveryApi, type DiscoveryWorkload, type DiscoveryWorkloadPayload, type DiscoveryWorkloadScore } from '../../../api/discovery'
import { Badge, Button, EmptyState, Field, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import ConfirmDialog from '../../../components/manage-services/ConfirmDialog'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId, useCanEditDiscovery } from './discoveryState'

const EMPTY: DiscoveryWorkloadPayload = {
  workload_id: '', application_name: '', business_owner: '', technical_owner: '', business_criticality: 'Tier 2',
  business_function: '', technology_stack: '', operating_system: '', database_name: '', hosting_location: '',
  cpu: '', memory: '', storage: '', user_count: '', data_volume: '', growth_rate: '', dependencies: '',
  network_requirements: '', compliance_scope: '', rto: '', rpo: '', licensing: '', migration_strategy: 'Rehost',
  migration_wave: '', target_environment: '', remarks: '',
}

export default function WorkloadsPage() {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const canEdit = useCanEditDiscovery()
  const assessmentId = getSelectedAssessmentId()
  const [draft, setDraft] = useState<DiscoveryWorkloadPayload>(EMPTY)
  const [deleteTarget, setDeleteTarget] = useState<DiscoveryWorkload | null>(null)

  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessment = useQuery({
    queryKey: ['discovery', 'assessment', assessmentId],
    queryFn: () => discoveryApi.assessment(assessmentId!),
    enabled: !!assessmentId,
  })

  const create = useMutation({
    mutationFn: () => discoveryApi.createWorkload(assessmentId!, draft),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); setDraft(EMPTY); showToast('Workload added.') },
    onError: (e) => showToast(e.message, 'error'),
  })
  const update = useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: DiscoveryWorkloadPayload }) => discoveryApi.updateWorkload(assessmentId!, id, payload),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Workload saved.') },
    onError: (e) => showToast(e.message, 'error'),
  })
  const remove = useMutation({
    mutationFn: (id: number) => discoveryApi.deleteWorkload(assessmentId!, id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); setDeleteTarget(null); showToast('Workload deleted.') },
    onError: (e) => showToast(e.message, 'error'),
  })
  const saveScore = useMutation({
    mutationFn: ({ workloadId, criterionId, score }: { workloadId: number; criterionId: number; score: number }) =>
      discoveryApi.saveWorkloadScore(assessmentId!, workloadId, criterionId, { score }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); },
    onError: (e) => showToast(e.message, 'error'),
  })

  if (!assessmentId) return <div className="space-y-3"><EmptyState message="Select a discovery assessment first." /><div className="text-center"><Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link></div></div>
  if (assessment.isLoading || template.isLoading) return <Spinner label="Loading workloads..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  const workloads = assessment.data?.workloads ?? []
  const criteria = template.data?.appendices.appendix_b.criteria ?? []

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">Workloads & Scoring</h2>
          <p className="text-sm text-slate-500">Appendix A inventory + Appendix B prioritization for {assessment.data?.title}.</p>
        </div>
        {!canEdit && <Badge tone="coral">Read-only · admin required</Badge>}
      </div>

      {canEdit && <Panel className="p-5">
        <div className="mb-4 flex items-center justify-between gap-3">
          <h3 className="font-display text-sm font-bold text-navy-900">Add workload</h3>
          <Button onClick={() => create.mutate()} disabled={create.isPending || !draft.application_name?.trim()}><Plus size={15} /> {create.isPending ? 'Adding...' : 'Add workload'}</Button>
        </div>
        <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-4">
          {([
            ['workload_id', 'Workload ID'], ['application_name', 'Application name'], ['business_owner', 'Business owner'], ['technical_owner', 'Technical owner'],
            ['business_function', 'Business function'], ['technology_stack', 'Technology stack'], ['operating_system', 'Operating system'], ['database_name', 'Database'],
            ['hosting_location', 'Hosting location'], ['cpu', 'CPU'], ['memory', 'Memory'], ['storage', 'Storage'], ['user_count', 'Users'], ['data_volume', 'Data volume'],
            ['growth_rate', 'Growth rate'], ['rto', 'RTO'], ['rpo', 'RPO'], ['migration_wave', 'Migration wave'], ['target_environment', 'Target environment'],
          ] as const).map(([key, label]) => (
            <Field key={key} label={label}><input className={inputCls} value={(draft as any)[key] ?? ''} onChange={(e) => setDraft((d) => ({ ...d, [key]: e.target.value }))} /></Field>
          ))}
          <Field label="Criticality">
            <select className={selectCls} value={draft.business_criticality ?? ''} onChange={(e) => setDraft((d) => ({ ...d, business_criticality: e.target.value }))}>
              {['Tier 0', 'Tier 1', 'Tier 2', 'Tier 3'].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </Field>
          <Field label="Migration strategy">
            <select className={selectCls} value={draft.migration_strategy ?? ''} onChange={(e) => setDraft((d) => ({ ...d, migration_strategy: e.target.value }))}>
              {['Rehost', 'Replatform', 'Refactor', 'Repurchase', 'Retain', 'Retire'].map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </Field>
          <Field label="Dependencies"><input className={inputCls} value={draft.dependencies ?? ''} onChange={(e) => setDraft((d) => ({ ...d, dependencies: e.target.value }))} /></Field>
          <Field label="Compliance scope"><input className={inputCls} value={draft.compliance_scope ?? ''} onChange={(e) => setDraft((d) => ({ ...d, compliance_scope: e.target.value }))} /></Field>
          <Field label="Licensing"><input className={inputCls} value={draft.licensing ?? ''} onChange={(e) => setDraft((d) => ({ ...d, licensing: e.target.value }))} /></Field>
          <Field label="Network requirements"><input className={inputCls} value={draft.network_requirements ?? ''} onChange={(e) => setDraft((d) => ({ ...d, network_requirements: e.target.value }))} /></Field>
          <Field label="Remarks"><input className={inputCls} value={draft.remarks ?? ''} onChange={(e) => setDraft((d) => ({ ...d, remarks: e.target.value }))} /></Field>
        </div>
      </Panel>}

      {workloads.length === 0 ? <EmptyState message="No workloads captured yet." /> : workloads.map((w) => (
        <WorkloadCard key={`${w.id}-${w.application_name}-${w.workload_id}-${w.business_criticality}-${w.business_owner}-${w.technical_owner}-${w.migration_strategy}-${w.rto}-${w.rpo}-${w.hosting_location}-${w.target_environment}-${w.remarks}`} workload={w} scores={(assessment.data?.workload_scores ?? []).filter((s) => s.workload_id === w.id)} criteria={criteria} canEdit={canEdit} onSave={(payload) => update.mutate({ id: w.id, payload })} onDelete={() => setDeleteTarget(w)} onScore={(criterionId, score) => saveScore.mutate({ workloadId: w.id, criterionId, score })} saving={update.isPending} />
      ))}

      <ConfirmDialog open={!!deleteTarget} title="Delete workload" message={deleteTarget ? `Delete workload "${deleteTarget.application_name || deleteTarget.workload_id || deleteTarget.id}"?` : ''} confirmLabel="Delete workload" busy={remove.isPending} onCancel={() => setDeleteTarget(null)} onConfirm={() => deleteTarget && remove.mutate(deleteTarget.id)} />
    </div>
  )
}

function WorkloadCard({ workload, scores, criteria, canEdit, onSave, onDelete, onScore, saving }: { workload: DiscoveryWorkload; scores: DiscoveryWorkloadScore[]; criteria: { id: number; name: string; weight: number; scoring_guidance: string | null }[]; canEdit: boolean; onSave: (p: DiscoveryWorkloadPayload) => void; onDelete: () => void; onScore: (criterionId: number, score: number) => void; saving: boolean }) {
  const [local, setLocal] = useState<DiscoveryWorkloadPayload>({
    workload_id: workload.workload_id, application_name: workload.application_name, business_owner: workload.business_owner,
    technical_owner: workload.technical_owner, business_criticality: workload.business_criticality, migration_strategy: workload.migration_strategy,
    rto: workload.rto, rpo: workload.rpo, hosting_location: workload.hosting_location, target_environment: workload.target_environment, remarks: workload.remarks,
  })
  const scoreMap = new Map(scores.map((s) => [s.criterion_id, s.score]))
  return (
    <Panel className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="font-display text-sm font-bold text-navy-900">{workload.application_name || 'Untitled workload'}</div>
          <div className="text-xs text-slate-500">{workload.workload_id || `#${workload.id}`} · {workload.business_criticality || 'Unclassified'} · weighted score <span className="font-semibold text-brand-teal-dark">{workload.weighted_score.toFixed(2)}</span></div>
        </div>
        {canEdit && <div className="flex gap-2">
          <Button variant="secondary" onClick={() => onSave(local)} disabled={saving}><Save size={14} /> Save</Button>
          <Button variant="ghost" onClick={onDelete} className="text-red-600 hover:bg-red-50"><Trash2 size={14} /></Button>
        </div>}
      </div>
      <div className="mt-4 grid gap-3 md:grid-cols-4">
        {([['application_name','Application'],['workload_id','Workload ID'],['business_owner','Business owner'],['technical_owner','Technical owner'],['hosting_location','Hosting'],['target_environment','Target env'],['rto','RTO'],['rpo','RPO']] as const).map(([k,l]) => (
          <Field key={k} label={l}><input className={inputCls} disabled={!canEdit} value={(local as any)[k] ?? ''} onChange={(e) => setLocal((d) => ({ ...d, [k]: e.target.value }))} /></Field>
        ))}
        <Field label="Criticality"><select className={selectCls} disabled={!canEdit} value={local.business_criticality ?? ''} onChange={(e) => setLocal((d) => ({ ...d, business_criticality: e.target.value }))}>{['Tier 0','Tier 1','Tier 2','Tier 3'].map((t)=><option key={t} value={t}>{t}</option>)}</select></Field>
        <Field label="Migration strategy"><select className={selectCls} disabled={!canEdit} value={local.migration_strategy ?? ''} onChange={(e) => setLocal((d) => ({ ...d, migration_strategy: e.target.value }))}>{['Rehost','Replatform','Refactor','Repurchase','Retain','Retire'].map((t)=><option key={t} value={t}>{t}</option>)}</select></Field>
        <Field label="Remarks"><input className={inputCls} disabled={!canEdit} value={local.remarks ?? ''} onChange={(e) => setLocal((d) => ({ ...d, remarks: e.target.value }))} /></Field>
      </div>
      {criteria.length > 0 && (
        <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
          <div className="mb-3 font-display text-xs font-bold uppercase tracking-wide text-slate-500">Appendix B scoring (1-5)</div>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
            {criteria.map((c) => {
              const val = scoreMap.get(c.id) ?? 0
              return (
                <label key={c.id} className="block">
                  <div className="mb-1 text-xs font-semibold text-slate-700">{c.name} <span className="text-slate-400">({Math.round(c.weight * 100)}%)</span>{val > 0 && val <= 2 && <span className="ml-1 text-red-600">Low</span>}</div>
                  <select className={selectCls} disabled={!canEdit} value={val || ''} onChange={(e) => onScore(c.id, Number(e.target.value))}>
                    <option value="">Score</option>
                    {[1,2,3,4,5].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                  {c.scoring_guidance && <div className="mt-1 text-[11px] text-slate-400">{c.scoring_guidance}</div>}
                </label>
              )
            })}
          </div>
        </div>
      )}
    </Panel>
  )
}
