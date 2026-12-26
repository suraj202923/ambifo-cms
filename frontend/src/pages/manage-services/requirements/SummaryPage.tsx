import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Printer } from 'lucide-react'
import { discoveryApi } from '../../../api/discovery'
import { Badge, Button, EmptyState, Panel, Spinner } from '../../../components/ui'
import { getSelectedAssessmentId } from './discoveryState'

export default function SummaryPage() {
  const [params] = useSearchParams()
  const paramId = Number(params.get('assessment_id'))
  const assessmentId = Number.isFinite(paramId) && paramId > 0 ? paramId : getSelectedAssessmentId()

  const template = useQuery({ queryKey: ['discovery', 'template'], queryFn: discoveryApi.template })
  const assessment = useQuery({
    queryKey: ['discovery', 'assessment', assessmentId],
    queryFn: () => discoveryApi.assessment(assessmentId!),
    enabled: !!assessmentId,
  })
  const progress = useQuery({
    queryKey: ['discovery', 'progress', assessmentId],
    queryFn: () => discoveryApi.progress(assessmentId!),
    enabled: !!assessmentId,
  })

  if (!assessmentId) return <div className="space-y-3"><EmptyState message="Select a discovery assessment first." /><div className="text-center no-print"><Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link></div></div>
  if (template.isLoading || assessment.isLoading) return <Spinner label="Loading summary..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  const t = template.data!
  const a = assessment.data!
  const p = progress.data
  const answersByQuestion = new Map(a.answers.map((x) => [x.question_id, x]))
  const readinessByArea = new Map(a.readiness_scores.map((x) => [x.area_id, x]))
  const docByReq = new Map(a.documents.map((x) => [x.request_id, x]))
  const checkByTpl = new Map(a.checklist.map((x) => [x.template_id, x]))
  const respByArea = new Map(a.responsibilities.map((x) => [x.area_id, x]))
  const redFlagByTpl = new Map(a.red_flags.map((x) => [x.template_id, x]))
  const deliverableByTpl = new Map(a.deliverables.map((x) => [x.template_id, x]))

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3 no-print">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">Assessment Summary (Read-only)</h2>
          <p className="text-sm text-slate-500">Review and print the completed discovery record.</p>
        </div>
        <div className="flex gap-2">
          <Link to="/manage-services/requirements/discovery"><Button variant="secondary">Back to Discovery</Button></Link>
          <Button onClick={() => window.print()}><Printer size={15} /> Print / Save PDF</Button>
        </div>
      </div>

      <Panel className="print-full p-5">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <div className="font-display text-xl font-bold text-navy-900">{a.title}</div>
            <div className="mt-1 text-sm text-slate-500">{a.customer_name || `Customer #${a.customer_id}`} · {t.title} v{t.version}</div>
            <div className="mt-1 text-xs text-slate-400">Owner: {a.owner || '-'} · Started: {a.start_date || '-'} · Target: {a.target_date || '-'} · Last saved: {a.last_saved_at || '-'}</div>
          </div>
          <div className="flex items-center gap-2">
            <Badge tone="teal">{a.status}</Badge>
            <Badge tone="cyan">{p?.completion_percent ?? 0}% complete</Badge>
          </div>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          <StatCard label="Answered" value={p?.answered ?? 0} />
          <StatCard label="Partial" value={p?.partial ?? 0} />
          <StatCard label="Unknown" value={p?.unknown ?? 0} />
          <StatCard label="N/A" value={p?.na ?? 0} />
          <StatCard label="Total questions" value={p?.total ?? 0} />
        </div>

        <div className="mt-6">
          <h3 className="font-display text-sm font-bold text-navy-900">Section progress</h3>
          <div className="mt-3 grid gap-2 md:grid-cols-2">
            {(p?.sections ?? []).map((s) => (
              <div key={s.section_id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <span className="font-semibold text-slate-700">{s.section_code}. {s.section_title}</span>
                <span className="text-slate-500">{s.answered}/{s.total} answered</span>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-6">
          <h3 className="font-display text-sm font-bold text-navy-900">Questionnaire responses</h3>
          <div className="mt-3 space-y-3">
            {t.sections.map((s) => (
              <div key={s.id} className="rounded-lg border border-slate-200 p-3">
                <div className="text-xs font-bold uppercase tracking-wide text-slate-500">{s.code}. {s.title}</div>
                <div className="mt-2 space-y-2">
                  {s.questions.map((q) => {
                    const ans = answersByQuestion.get(q.id)
                    return (
                      <div key={q.id} className="border-t border-slate-100 pt-2 text-xs">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-brand-teal-dark">Q{q.number}</span>
                          <span className="font-semibold text-navy-900">{q.question_text}</span>
                          <Badge tone={ans?.status === 'Answered' ? 'green' : ans?.status === 'Partial' ? 'coral' : 'neutral'}>{ans?.status || 'Not set'}</Badge>
                        </div>
                        {ans?.answer && <div className="mt-1 text-slate-700">Answer: {ans.answer}</div>}
                        {(ans?.source || ans?.validation_owner || ans?.evidence_attachment || ans?.remarks) && (
                          <div className="mt-1 text-[11px] text-slate-500">
                            {[ans.source && `Source: ${ans.source}`, ans.validation_owner && `Owner: ${ans.validation_owner}`, ans.evidence_attachment && `Evidence: ${ans.evidence_attachment}`, ans.remarks && `Remarks: ${ans.remarks}`].filter(Boolean).join(' · ')}
                          </div>
                        )}
                      </div>
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <div>
            <h3 className="font-display text-sm font-bold text-navy-900">Workloads & scoring</h3>
            <div className="mt-2 space-y-2">
              {a.workloads.length === 0 && <div className="text-xs text-slate-400">No workloads captured.</div>}
              {a.workloads.map((w) => (
                <div key={w.id} className="rounded-lg border border-slate-200 p-3 text-xs">
                  <div className="flex justify-between gap-2 font-semibold text-navy-900">
                    <span>{w.application_name || w.workload_id || `Workload #${w.id}`}</span>
                    <span>{w.weighted_score.toFixed(2)}</span>
                  </div>
                  <div className="mt-1 text-slate-500">{w.business_criticality || '-'} · {w.migration_strategy || '-'} · {w.hosting_location || '-'}</div>
                </div>
              ))}
            </div>
          </div>
          <div>
            <h3 className="font-display text-sm font-bold text-navy-900">Organizational readiness</h3>
            <div className="mt-2 space-y-2">
              {t.appendices.appendix_b.readiness_areas.map((area) => {
                const row = readinessByArea.get(area.id)
                return (
                  <div key={area.id} className="flex justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs">
                    <span className="font-semibold text-slate-700">{area.name}</span>
                    <span className="text-slate-500">{row ? `${row.score}/5${row.remarks ? ` · ${row.remarks}` : ''}` : 'Not scored'}</span>
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        <div className="mt-6 grid gap-4 lg:grid-cols-2">
          <StatusList title="Documents (Appendix C)" items={t.appendices.appendix_c.map((x) => ({ label: x.name, status: docByReq.get(x.id)?.status || 'Not set' }))} />
          <StatusList title="Checklist (Appendix D)" items={t.appendices.appendix_d.map((x) => ({ label: x.activity, status: checkByTpl.get(x.id)?.status || x.default_status }))} />
          <StatusList title="Shared responsibilities (Appendix E)" items={t.appendices.appendix_e.map((x) => {
            const r = respByArea.get(x.id)
            const owners = [r?.customer && 'Customer', r?.ambifo && 'Ambifo', r?.shared && 'Shared'].filter(Boolean)
            return { label: x.service_area, status: owners.length ? owners.join(', ') : 'Not set' }
          })} />
          <StatusList title="Red flags (Appendix F)" items={t.appendices.appendix_f.map((x) => ({ label: x.red_flag, status: redFlagByTpl.get(x.id)?.status || 'Not set' }))} />
          <StatusList title="Deliverables (Appendix G)" items={t.appendices.appendix_g.map((x) => ({ label: x.deliverable, status: deliverableByTpl.get(x.id)?.status || 'Not set' }))} />
        </div>

        <div className="mt-6 rounded-xl border border-slate-200 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-display text-sm font-bold text-navy-900">Final sign-off</h3>
            <Badge tone={a.signoff?.document_status === 'Approved' ? 'green' : 'neutral'}>{a.signoff?.document_status || 'Draft'}</Badge>
          </div>
          <div className="mt-3 grid gap-2 text-xs text-slate-700 sm:grid-cols-2">
            <div>Customer: {a.signoff?.customer_name || a.customer_name || '-'} · {a.signoff?.authorized_representative || '-'} ({a.signoff?.designation || '-'})</div>
            <div>Customer date / signature: {a.signoff?.customer_date || '-'} · {a.signoff?.customer_signature || '-'}</div>
            <div>Ambifo: {a.signoff?.engagement_owner || '-'} · Reviewer: {a.signoff?.technical_reviewer || '-'}</div>
            <div>Ambifo date / signature: {a.signoff?.ambifo_date || '-'} · {a.signoff?.ambifo_signature || '-'}</div>
          </div>
          {a.signoff?.important_note && <div className="mt-3 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">{a.signoff.important_note}</div>}
          <div className="mt-3 grid gap-1 text-xs text-slate-600 md:grid-cols-2">
            {t.signoff.checklist.map((item) => {
              const checked = a.signoff_checklist.find((x) => x.template_id === item.id)?.checked
              return <div key={item.id}>{checked ? '[x]' : '[ ]'} {item.label}</div>
            })}
          </div>
        </div>
      </Panel>
    </div>
  )
}

function StatCard({ label, value }: { label: string; value: number }) {
  return <div className="rounded-xl border border-slate-200 bg-slate-50 p-3"><div className="text-[11px] uppercase tracking-wide text-slate-400">{label}</div><div className="font-display text-xl font-bold text-navy-900">{value}</div></div>
}

function StatusList({ title, items }: { title: string; items: { label: string; status: string }[] }) {
  return (
    <div>
      <h3 className="font-display text-sm font-bold text-navy-900">{title}</h3>
      <div className="mt-2 max-h-72 overflow-auto rounded-lg border border-slate-200">
        {items.map((item, i) => (
          <div key={i} className="flex items-center justify-between gap-2 border-b border-slate-100 px-3 py-2 text-xs last:border-b-0">
            <span className="min-w-0 truncate text-slate-700">{item.label}</span>
            <span className="shrink-0 font-semibold text-slate-500">{item.status}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
