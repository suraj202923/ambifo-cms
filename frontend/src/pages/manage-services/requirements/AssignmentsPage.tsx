import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Save } from 'lucide-react'
import { discoveryApi, type DiscoveryTemplate, type DiscoveryAssessmentDetail } from '../../../api/discovery'
import { Badge, Button, EmptyState, Field, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId, useCanEditDiscovery } from './discoveryState'

export default function AssignmentsPage() {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const canEdit = useCanEditDiscovery()
  const assessmentId = getSelectedAssessmentId()
  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessment = useQuery({ queryKey: ['discovery', 'assessment', assessmentId], queryFn: () => discoveryApi.assessment(assessmentId!), enabled: !!assessmentId })

  const saveRedFlag = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveRedFlag(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveDeliverable = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveDeliverable(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveSignoff = useMutation({ mutationFn: (payload: any) => discoveryApi.saveSignoff(assessmentId!, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Sign-off saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveSignoffCheck = useMutation({ mutationFn: ({ id, checked }: any) => discoveryApi.saveSignoffChecklist(assessmentId!, id, checked), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); }, onError: (e) => showToast(e.message, 'error') })

  if (!assessmentId) return <div className="space-y-3"><EmptyState message="Select a discovery assessment first." /><div className="text-center"><Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link></div></div>
  if (template.isLoading || assessment.isLoading) return <Spinner label="Loading..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  const t = template.data!
  const a = assessment.data!

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">Assignments, Risks & Sign-off</h2>
          <p className="text-sm text-slate-500">Appendix F/G and final sign-off for {a.title}.</p>
        </div>
        {!canEdit && <Badge tone="coral">Read-only · admin required</Badge>}
      </div>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Red Flags / Follow-up (Appendix F)</h3>
        <div className="mt-4 space-y-3">
          {t.appendices.appendix_f.map((rf) => {
            const row = a.red_flags.find((r) => r.template_id === rf.id)
            return <RedFlagRow key={`${rf.id}-${row?.status ?? ''}-${row?.notes ?? ''}`} title={rf.red_flag} followup={rf.risk_followup} status={row?.status ?? ''} notes={row?.notes ?? ''} canEdit={canEdit} onSave={(payload) => saveRedFlag.mutate({ id: rf.id, payload })} />
          })}
        </div>
      </Panel>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Deliverables (Appendix G)</h3>
        <div className="mt-4 space-y-3">
          {t.appendices.appendix_g.map((d) => {
            const row = a.deliverables.find((r) => r.template_id === d.id)
            return <DeliverableRow key={`${d.id}-${row?.status ?? ''}-${row?.evidence ?? ''}-${row?.remarks ?? ''}`} title={d.deliverable} description={d.description} status={row?.status ?? ''} evidence={row?.evidence ?? ''} remarks={row?.remarks ?? ''} canEdit={canEdit} onSave={(payload) => saveDeliverable.mutate({ id: d.id, payload })} />
          })}
        </div>
      </Panel>

      <SignoffPanel key={`${a.id}-${a.signoff?.document_status ?? ''}-${a.last_saved_at ?? ''}`} template={t} assessment={a} canEdit={canEdit} onSave={(payload) => saveSignoff.mutate(payload)} onToggle={(id, checked) => saveSignoffCheck.mutate({ id, checked })} saving={saveSignoff.isPending} />
    </div>
  )
}

function RedFlagRow({ title, followup, status, notes, canEdit, onSave }: { title: string; followup: string | null; status: string; notes: string; canEdit: boolean; onSave: (p: any) => void }) {
  const [st, setSt] = useState(status)
  const [n, setN] = useState(notes)
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="text-sm font-semibold text-navy-900">{title}</div>
      <div className="mt-1 text-xs text-slate-500">{followup || 'No follow-up text'}</div>
      <div className="mt-2 grid gap-2 md:grid-cols-[180px_1fr_auto]">
        <select className={selectCls} disabled={!canEdit} value={st} onChange={(e)=>setSt(e.target.value)}><option value="">Status</option>{['Open','In Review','Mitigated','Accepted','N/A'].map((s)=><option key={s} value={s}>{s}</option>)}</select>
        <input className={inputCls} disabled={!canEdit} value={n} onChange={(e)=>setN(e.target.value)} placeholder="Notes / owner / next step" />
        <Button variant="secondary" onClick={() => onSave({ status: st || null, notes: n || null })} disabled={!canEdit}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function DeliverableRow({ title, description, status, evidence, remarks, canEdit, onSave }: { title: string; description: string | null; status: string; evidence: string; remarks: string; canEdit: boolean; onSave: (p: any) => void }) {
  const [st, setSt] = useState(status)
  const [ev, setEv] = useState(evidence)
  const [re, setRe] = useState(remarks)
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="text-sm font-semibold text-navy-900">{title}</div>
      <div className="mt-1 text-xs text-slate-500">{description || ''}</div>
      <div className="mt-2 grid gap-2 md:grid-cols-[180px_1fr_1fr_auto]">
        <select className={selectCls} disabled={!canEdit} value={st} onChange={(e)=>setSt(e.target.value)}><option value="">Status</option>{['Pending','In Progress','Ready','Delivered','N/A'].map((s)=><option key={s} value={s}>{s}</option>)}</select>
        <input className={inputCls} disabled={!canEdit} value={ev} onChange={(e)=>setEv(e.target.value)} placeholder="Evidence / link" />
        <input className={inputCls} disabled={!canEdit} value={re} onChange={(e)=>setRe(e.target.value)} placeholder="Remarks" />
        <Button variant="secondary" onClick={() => onSave({ status: st || null, evidence: ev || null, remarks: re || null })} disabled={!canEdit}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function SignoffPanel({ template, assessment, canEdit, onSave, onToggle, saving }: { template: DiscoveryTemplate; assessment: DiscoveryAssessmentDetail; canEdit: boolean; onSave: (p: any) => void; onToggle: (id: number, checked: boolean) => void; saving: boolean }) {
  const s = assessment.signoff
  const [form, setForm] = useState<any>({
    customer_name: s?.customer_name ?? assessment.customer_name ?? '',
    authorized_representative: s?.authorized_representative ?? '',
    designation: s?.designation ?? '',
    customer_date: s?.customer_date ?? '',
    customer_signature: s?.customer_signature ?? '',
    engagement_owner: s?.engagement_owner ?? '',
    technical_reviewer: s?.technical_reviewer ?? '',
    ambifo_date: s?.ambifo_date ?? '',
    ambifo_signature: s?.ambifo_signature ?? '',
    document_status: s?.document_status ?? 'Draft',
    important_note: s?.important_note ?? template.signoff.important_note ?? '',
  })
  const checks = new Map((assessment.signoff_checklist ?? []).map((i) => [i.template_id, i]))
  return (
    <Panel className="p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-display text-sm font-bold text-navy-900">Final Discovery Sign-off</h3>
        <Button onClick={() => onSave(form)} disabled={!canEdit || saving}><Save size={14} /> {saving ? 'Saving...' : 'Save sign-off'}</Button>
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 p-4">
          <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Customer confirmation</div>
          <div className="grid gap-3">
            {([['customer_name','Customer name'],['authorized_representative','Authorized representative'],['designation','Designation'],['customer_date','Date'],['customer_signature','Signature']] as const).map(([k,l]) => (
              <Field key={k} label={l}><input className={inputCls} disabled={!canEdit} value={form[k] ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, [k]: e.target.value }))} /></Field>
            ))}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 p-4">
          <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Ambifo confirmation</div>
          <div className="grid gap-3">
            {([['engagement_owner','Engagement owner'],['technical_reviewer','Technical reviewer'],['ambifo_date','Date'],['ambifo_signature','Signature']] as const).map(([k,l]) => (
              <Field key={k} label={l}><input className={inputCls} disabled={!canEdit} value={form[k] ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, [k]: e.target.value }))} /></Field>
            ))}
            <Field label="Document status">
              <select className={selectCls} disabled={!canEdit} value={form.document_status ?? 'Draft'} onChange={(e)=>setForm((c:any)=>({ ...c, document_status: e.target.value }))}>
                {(template.signoff.document_status || ['Draft','Under Review','Approved']).map((s:string)=><option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
          </div>
        </div>
      </div>
      <div className="mt-4 rounded-xl border border-slate-200 p-4">
        <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Final validation checklist</div>
        <div className="grid gap-2 md:grid-cols-2">
          {template.signoff.checklist.map((item) => {
            const row = checks.get(item.id)
            return (
              <label key={item.id} className="flex items-start gap-2 text-sm text-slate-700">
                <input type="checkbox" className="mt-1" disabled={!canEdit} checked={!!row?.checked} onChange={(e)=>onToggle(item.id, e.target.checked)} />
                <span>{item.label}</span>
              </label>
            )
          })}
        </div>
      </div>
      <div className="mt-4">
        <Field label="Important note">
          <textarea className={`${inputCls} min-h-[80px]`} disabled={!canEdit} value={form.important_note ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, important_note: e.target.value }))} />
        </Field>
      </div>
    </Panel>
  )
}
