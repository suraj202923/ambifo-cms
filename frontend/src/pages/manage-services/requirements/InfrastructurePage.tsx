import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Save } from 'lucide-react'
import { discoveryApi } from '../../../api/discovery'
import { Badge, Button, EmptyState, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId, useCanEditDiscovery } from './discoveryState'

export default function InfrastructurePage() {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const canEdit = useCanEditDiscovery()
  const assessmentId = getSelectedAssessmentId()
  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessment = useQuery({ queryKey: ['discovery', 'assessment', assessmentId], queryFn: () => discoveryApi.assessment(assessmentId!), enabled: !!assessmentId })

  const saveDoc = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveDocumentStatus(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveCheck = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveChecklistItem(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveReadiness = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveReadiness(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })
  const saveResp = useMutation({ mutationFn: ({ id, payload }: any) => discoveryApi.saveResponsibility(assessmentId!, id, payload), onSuccess: () => { qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] }); showToast('Saved.'); }, onError: (e) => showToast(e.message, 'error') })

  if (!assessmentId) return <div className="space-y-3"><EmptyState message="Select a discovery assessment first." /><div className="text-center"><Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link></div></div>
  if (template.isLoading || assessment.isLoading) return <Spinner label="Loading..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  const t = template.data!
  const a = assessment.data!
  const docByReq = new Map(a.documents.map((d) => [d.request_id, d]))
  const checkByTpl = new Map(a.checklist.map((d) => [d.template_id, d]))
  const readinessByArea = new Map(a.readiness_scores.map((d) => [d.area_id, d]))
  const respByArea = new Map(a.responsibilities.map((d) => [d.area_id, d]))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">Infrastructure & Evidence</h2>
          <p className="text-sm text-slate-500">Appendix C/D/E + readiness for {a.title}.</p>
        </div>
        {!canEdit && <Badge tone="coral">Read-only · admin required</Badge>}
      </div>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Organizational Readiness (Appendix B2)</h3>
        {t.appendices.appendix_b.readiness_interpretation.length > 0 && (
          <ul className="mt-2 list-disc pl-5 text-xs text-slate-500">
            {t.appendices.appendix_b.readiness_interpretation.map((line, i) => <li key={i}>{line}</li>)}
          </ul>
        )}
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {t.appendices.appendix_b.readiness_areas.map((area) => {
            const row = readinessByArea.get(area.id)
            return <ReadinessRow key={`${area.id}-${row?.score ?? ''}-${row?.remarks ?? ''}`} name={area.name} score={row?.score ?? 0} remarks={row?.remarks ?? ''} canEdit={canEdit} onSave={(payload) => saveReadiness.mutate({ id: area.id, payload })} />
          })}
        </div>
      </Panel>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Requested Documents (Appendix C)</h3>
        <div className="mt-4 space-y-3">
          {t.appendices.appendix_c.map((req) => {
            const row = docByReq.get(req.id)
            return <DocRow key={`${req.id}-${row?.status ?? ''}-${row?.evidence ?? ''}-${row?.remarks ?? ''}`} title={req.name} group={req.group_title} status={row?.status ?? ''} evidence={row?.evidence ?? ''} remarks={row?.remarks ?? ''} canEdit={canEdit} onSave={(payload) => saveDoc.mutate({ id: req.id, payload })} />
          })}
        </div>
      </Panel>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Automated Discovery Checklist (Appendix D)</h3>
        {t.appendices.appendix_d_guidelines.length > 0 && (
          <ul className="mt-2 list-disc pl-5 text-xs text-slate-500">
            {t.appendices.appendix_d_guidelines.map((line, i) => <li key={i}>{line}</li>)}
          </ul>
        )}
        <div className="mt-4 space-y-3">
          {t.appendices.appendix_d.map((item) => {
            const row = checkByTpl.get(item.id)
            return <DocRow key={`${item.id}-${row?.status ?? ''}-${row?.evidence ?? ''}-${row?.remarks ?? ''}`} title={item.activity} group={item.purpose || 'Checklist'} status={row?.status ?? item.default_status} evidence={row?.evidence ?? ''} remarks={row?.remarks ?? ''} canEdit={canEdit} onSave={(payload) => saveCheck.mutate({ id: item.id, payload })} />
          })}
        </div>
      </Panel>

      <Panel className="p-5">
        <h3 className="font-display text-sm font-bold text-navy-900">Shared Responsibility Matrix (Appendix E)</h3>
        <p className="mt-1 text-xs text-slate-500">{t.appendices.appendix_e_note}</p>
        <div className="mt-4 space-y-2">
          {t.appendices.appendix_e.map((area) => {
            const row = respByArea.get(area.id)
            return <RespRow key={`${area.id}-${!!row?.customer}-${!!row?.ambifo}-${!!row?.shared}-${row?.remarks ?? ''}`} name={area.service_area} value={{ customer: !!row?.customer, ambifo: !!row?.ambifo, shared: !!row?.shared, remarks: row?.remarks ?? '' }} canEdit={canEdit} onSave={(payload) => saveResp.mutate({ id: area.id, payload })} />
          })}
        </div>
      </Panel>
    </div>
  )
}

function ReadinessRow({ name, score, remarks, canEdit, onSave }: { name: string; score: number; remarks: string; canEdit: boolean; onSave: (p: { score: number; remarks?: string | null }) => void }) {
  const [s, setS] = useState<number>(score)
  const [r, setR] = useState(remarks)
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="mb-2 text-sm font-semibold text-navy-900">{name}</div>
      <div className="grid gap-2 sm:grid-cols-[120px_1fr_auto]">
        <select className={selectCls} disabled={!canEdit} value={s || ''} onChange={(e) => setS(Number(e.target.value))}><option value="">Score</option>{[1,2,3,4,5].map((n)=><option key={n} value={n}>{n}</option>)}</select>
        <input className={inputCls} disabled={!canEdit} value={r} onChange={(e) => setR(e.target.value)} placeholder="Remarks" />
        <Button variant="secondary" onClick={() => onSave({ score: s || 1, remarks: r })} disabled={!canEdit || !s}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function DocRow({ title, group, status, evidence, remarks, canEdit, onSave }: { title: string; group: string; status: string; evidence: string; remarks: string; canEdit: boolean; onSave: (p: any) => void }) {
  const [st, setSt] = useState(status)
  const [ev, setEv] = useState(evidence)
  const [re, setRe] = useState(remarks)
  return (
    <div className="rounded-xl border border-slate-200 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2"><div className="text-sm font-semibold text-navy-900">{title}</div><div className="text-[11px] uppercase tracking-wide text-slate-400">{group}</div></div>
      <div className="mt-2 grid gap-2 md:grid-cols-[180px_1fr_1fr_auto]">
        <select className={selectCls} disabled={!canEdit} value={st} onChange={(e)=>setSt(e.target.value)}><option value="">Status</option>{['Pending','Requested','Received','Validated','N/A'].map((o)=><option key={o} value={o}>{o}</option>)}</select>
        <input className={inputCls} disabled={!canEdit} value={ev} onChange={(e)=>setEv(e.target.value)} placeholder="Evidence / link" />
        <input className={inputCls} disabled={!canEdit} value={re} onChange={(e)=>setRe(e.target.value)} placeholder="Remarks" />
        <Button variant="secondary" onClick={() => onSave({ status: st || null, evidence: ev || null, remarks: re || null })} disabled={!canEdit}><Save size={14} /></Button>
      </div>
    </div>
  )
}

function RespRow({ name, value, canEdit, onSave }: { name: string; value: { customer: boolean; ambifo: boolean; shared: boolean; remarks: string }; canEdit: boolean; onSave: (p: any) => void }) {
  const [v, setV] = useState(value)
  return (
    <div className="grid items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 md:grid-cols-[1fr_90px_90px_90px_1fr_auto]">
      <div className="text-sm text-slate-700">{name}</div>
      {(['customer','ambifo','shared'] as const).map((k) => (
        <label key={k} className="flex items-center gap-2 text-xs font-semibold text-slate-600"><input type="checkbox" disabled={!canEdit} checked={v[k]} onChange={(e)=>setV((c)=>({ ...c, [k]: e.target.checked }))} />{k}</label>
      ))}
      <input className={inputCls} disabled={!canEdit} value={v.remarks} onChange={(e)=>setV((c)=>({ ...c, remarks: e.target.value }))} placeholder="Remarks" />
      <Button variant="secondary" onClick={() => onSave(v)} disabled={!canEdit}><Save size={14} /></Button>
    </div>
  )
}
