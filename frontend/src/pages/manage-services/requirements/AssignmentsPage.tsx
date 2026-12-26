import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Plus, Save } from 'lucide-react'
import { discoveryApi } from '../../../api/discovery'
import { Button, EmptyState, Field, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId } from './discoveryState'

export default function AssignmentsPage() {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const assessmentId = getSelectedAssessmentId()
  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessment = useQuery({ queryKey: ['discovery', 'assessment', assessmentId], queryFn: () => discoveryApi.assessment(assessmentId!), enabled: !!assessmentId })
  const [newFlag, setNewFlag] = useState({ red_flag: '', risk_followup: '', status: 'Open' })

  const saveRedFlag = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveRedFlag(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const createRedFlag = useMutation({ mutationFn: () => discoveryApi.createRedFlag(assessmentId!, newFlag), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); setNewFlag({ red_flag: '', risk_followup: '', status: 'Open' }); showToast('Red flag added.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveDeliverable = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveDeliverable(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveSignoff = useMutation({ mutationFn: (payload: any) => discoveryApi.saveSignoff(assessmentId!, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Sign-off saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveSignoffCheck = useMutation({ mutationFn: ({ id, checked }: any) => discoveryApi.saveSignoffChecklist(assessmentId!, id, checked), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); }, onError: (e) => showToast(e.message, 'error') })

  if (!assessmentId) return <EmptyState message="Select a discovery assessment first." action={<Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link>} />
  if (template.isLoading || assessment.isLoading) return <Spinner label="Loading..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  const t = template.data!
  const a = assessment.data!

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-lg font-bold text-navy-900">Assignments, Risks & Sign-off</h2>
        <p className="text-sm text-slate-500">Appendix F/G and final sign-off for {a.title}.</p>
      </div>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Red Flags / Follow-up (Appendix F)</h3>
        <div className="mt-4 space-y-3">
          {a.red_flag_items.map((item) => <RedFlagRow key={item.id} item={item} onSave={(payload) => saveRedFlag.mutate({ id: item.id, payload })} />)}
          <div className="rounded-xl border border-dashed border-slate-300 p-3">
            <div className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-400">Add custom red flag</div>
            <div className="grid gap-2 md:grid-cols-[1fr_1fr_160px_auto]">
              <input className={inputCls} value={newFlag.red_flag} onChange={(e)=>setNewFlag((c)=>({ ...c, red_flag: e.target.value }))} placeholder="Red flag" />
              <input className={inputCls} value={newFlag.risk_followup} onChange={(e)=>setNewFlag((c)=>({ ...c, risk_followup: e.target.value }))} placeholder="Risk / follow-up" />
              <select className={selectCls} value={newFlag.status} onChange={(e)=>setNewFlag((c)=>({ ...c, status: e.target.value }))}>{['Open','In Review','Mitigated','Accepted'].map((s)=><option key={s} value={s}>{s}</option>)}</select>
              <Button onClick={() => createRedFlag.mutate()} disabled={!newFlag.red_flag.trim() || createRedFlag.isPending}><Plus size={14} /> Add</Button>
            </div>
          </div>
        </div>
      </Panel>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Deliverables (Appendix G)</h3>
        <div className="mt-4 space-y-3">
          {a.deliverable_items.map((item) => <DeliverableRow key={item.id} item={item} onSave={(payload) => saveDeliverable.mutate({ id: item.id, payload })} />)}
          {a.deliverable_items.length === 0 && <EmptyState message="Deliverables will appear after the assessment is loaded from template." />}
        </div>
      </Panel>

      <SignoffPanel
        template={t}
        assessment={a}
        onSave={(payload) => saveSignoff.mutate(payload)}
        onToggle={(id, checked) => saveSignoffCheck.mutate({ id, checked })}
        saving={saveSignoff.isPending}
      />
    </div>
  )
}

function RedFlagRow({ item, onSave }: { item: any; onSave: (p: any) => void }) {
  const [status, setStatus] = useState(item.status ?? 'Open')
  const [remarks, setRemarks] = useState(item.remarks ?? '')
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="text-sm font-semibold text-navy-900">{item.red_flag}</div>
      <div className="mt-1 text-xs text-slate-500">{item.risk_followup || 'No follow-up text'}</div>
      <div className="mt-2 grid gap-2 md:grid-cols-[180px_1fr_auto]">
        <select className={selectCls} value={status} onChange={(e)=>setStatus(e.target.value)}>{['Open','In Review','Mitigated','Accepted'].map((s)=><option key={s} value={s}>{s}</option>)}</select>
        <input className={inputCls} value={remarks} onChange={(e)=>setRemarks(e.target.value)} placeholder="Remarks / owner / next step" />
        <Button variant="secondary" onClick={() => onSave({ status, remarks })}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function DeliverableRow({ item, onSave }: { item: any; onSave: (p: any) => void }) {
  const [status, setStatus] = useState(item.status ?? 'Pending')
  const [evidence, setEvidence] = useState(item.evidence ?? '')
  const [remarks, setRemarks] = useState(item.remarks ?? '')
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="text-sm font-semibold text-navy-900">{item.deliverable}</div>
      <div className="mt-1 text-xs text-slate-500">{item.description || ''}</div>
      <div className="mt-2 grid gap-2 md:grid-cols-[180px_1fr_1fr_auto]">
        <select className={selectCls} value={status} onChange={(e)=>setStatus(e.target.value)}>{['Pending','In Progress','Ready','Delivered','N/A'].map((s)=><option key={s} value={s}>{s}</option>)}</select>
        <input className={inputCls} value={evidence} onChange={(e)=>setEvidence(e.target.value)} placeholder="Evidence / link" />
        <input className={inputCls} value={remarks} onChange={(e)=>setRemarks(e.target.value)} placeholder="Remarks" />
        <Button variant="secondary" onClick={() => onSave({ status, evidence, remarks })}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function SignoffPanel({ template, assessment, onSave, onToggle, saving }: any) {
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
  const checks = new Map((s?.checklist_items ?? []).map((i: any) => [i.checklist_id, i]))
  return (
    <Panel className="p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-display text-sm font-bold text-navy-900">Final Discovery Sign-off</h3>
        <Button onClick={() => onSave(form)} disabled={saving}><Save size={14} /> {saving ? 'Saving...' : 'Save sign-off'}</Button>
      </div>
      <div className="mt-4 grid gap-4 xl:grid-cols-2">
        <div className="rounded-xl border border-slate-200 p-4">
          <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Customer confirmation</div>
          <div className="grid gap-3">
            {([['customer_name','Customer name'],['authorized_representative','Authorized representative'],['designation','Designation'],['customer_date','Date'],['customer_signature','Signature']] as const).map(([k,l]) => (
              <Field key={k} label={l}><input className={inputCls} value={form[k] ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, [k]: e.target.value }))} /></Field>
            ))}
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 p-4">
          <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Ambifo confirmation</div>
          <div className="grid gap-3">
            {([['engagement_owner','Engagement owner'],['technical_reviewer','Technical reviewer'],['ambifo_date','Date'],['ambifo_signature','Signature']] as const).map(([k,l]) => (
              <Field key={k} label={l}><input className={inputCls} value={form[k] ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, [k]: e.target.value }))} /></Field>
            ))}
            <Field label="Document status">
              <select className={selectCls} value={form.document_status ?? 'Draft'} onChange={(e)=>setForm((c:any)=>({ ...c, document_status: e.target.value }))}>
                {(template.signoff.document_status || ['Draft','Under Review','Approved']).map((s:string)=><option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
          </div>
        </div>
      </div>
      <div className="mt-4 rounded-xl border border-slate-200 p-4">
        <div className="mb-3 text-xs font-bold uppercase tracking-wide text-slate-400">Final validation checklist</div>
        <div className="grid gap-2 md:grid-cols-2">
          {template.signoff.checklist.map((item: any) => {
            const row: any = checks.get(item.id)
            return (
              <label key={item.id} className="flex items-start gap-2 text-sm text-slate-700">
                <input type="checkbox" className="mt-1" checked={!!row?.checked} onChange={(e)=>onToggle(item.id, e.target.checked)} />
                <span>{item.label}</span>
              </label>
            )
          })}
        </div>
      </div>
      <div className="mt-4">
        <Field label="Important note">
          <textarea className={`${inputCls} min-h-[80px]`} value={form.important_note ?? ''} onChange={(e)=>setForm((c:any)=>({ ...c, important_note: e.target.value }))} />
        </Field>
      </div>
    </Panel>
  )
}
