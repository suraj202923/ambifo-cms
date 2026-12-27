import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { CheckCircle2, Save } from 'lucide-react'
import { discoveryApi, type DiscoveryAnswerUpdate, type DiscoveryAssessmentDetail, type DiscoveryProgress, type DiscoveryQuestion, type DiscoveryTemplate } from '../../../api/discovery'
import { Badge, Button, EmptyState, Field, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import { useToast } from '../../../components/ToastProvider'
import { getSelectedAssessmentId, useCanEditDiscovery } from './discoveryState'

const STATUSES = ['Answered', 'Partial', 'Unknown', 'N/A'] as const

type Draft = Record<number, DiscoveryAnswerUpdate>

function buildDrafts(answers: DiscoveryAssessmentDetail['answers']): Draft {
  const next: Draft = {}
  for (const a of answers) {
    next[a.question_id] = {
      status: (a.status as any) ?? null,
      answer: a.answer ?? '',
      source: a.source ?? '',
      evidence_attachment: a.evidence_attachment ?? '',
      remarks: a.remarks ?? '',
      validation_owner: a.validation_owner ?? '',
      last_updated: a.last_updated ?? '',
    }
  }
  return next
}

export default function QuestionnairePage() {
  const assessmentId = getSelectedAssessmentId()
  const canEdit = useCanEditDiscovery()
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

  if (!assessmentId) {
    return <div className="space-y-3"><EmptyState message="Select a discovery assessment first." /><div className="text-center"><Link to="/manage-services/requirements/discovery" className="text-brand-teal-dark underline">Go to Discovery</Link></div></div>
  }
  if (template.isLoading || assessment.isLoading) return <Spinner label="Loading questionnaire..." />
  if (template.error || assessment.error) return <EmptyState message={(template.error || assessment.error)?.message ?? 'Failed to load.'} />

  return (
    <QuestionnaireWorkspace
      key={`${assessmentId}-${assessment.data!.last_saved_at ?? ''}`}
      assessmentId={assessmentId}
      template={template.data!}
      assessment={assessment.data!}
      progress={progress.data}
      canEdit={canEdit}
    />
  )
}

function QuestionnaireWorkspace({ assessmentId, template, assessment, progress, canEdit }: {
  assessmentId: number
  template: DiscoveryTemplate
  assessment: DiscoveryAssessmentDetail
  progress: DiscoveryProgress | undefined
  canEdit: boolean
}) {
  const qc = useQueryClient()
  const { showToast } = useToast()
  const [activeSection, setActiveSection] = useState<number | null>(null)
  const [drafts, setDrafts] = useState<Draft>(() => buildDrafts(assessment.answers))
  const [dirty, setDirty] = useState<Record<number, boolean>>({})
  const draftsRef = useRef<Draft>(drafts)
  const timers = useRef<Record<number, number>>({})

  useEffect(() => () => {
    Object.values(timers.current).forEach((t) => window.clearTimeout(t))
  }, [])

  const autosave = useMutation({
    mutationFn: ({ questionId, payload }: { questionId: number; payload: DiscoveryAnswerUpdate }) =>
      discoveryApi.saveAnswer(assessmentId, questionId, payload),
    onSuccess: (_, vars) => {
      setDirty((d) => ({ ...d, [vars.questionId]: false }))
      qc.invalidateQueries({ queryKey: ['discovery', 'progress', assessmentId] })
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const saveOne = useMutation({
    mutationFn: ({ questionId, payload }: { questionId: number; payload: DiscoveryAnswerUpdate }) =>
      discoveryApi.saveAnswer(assessmentId, questionId, payload),
    onSuccess: (_, vars) => {
      setDirty((d) => ({ ...d, [vars.questionId]: false }))
      qc.invalidateQueries({ queryKey: ['discovery', 'progress', assessmentId] })
      qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] })
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const saveAll = useMutation({
    mutationFn: async () => {
      Object.values(timers.current).forEach((t) => window.clearTimeout(t))
      timers.current = {}
      const answers = Object.entries(dirty)
        .filter(([, v]) => v)
        .map(([qid]) => ({ question_id: Number(qid), ...(drafts[Number(qid)] ?? {}) }))
      if (!answers.length) return []
      return discoveryApi.saveAnswersBulk(assessmentId, answers)
    },
    onSuccess: (res: any[]) => {
      if (res.length) showToast(`Saved ${res.length} answer(s).`)
      setDirty({})
      qc.invalidateQueries({ queryKey: ['discovery', 'progress', assessmentId] })
      qc.invalidateQueries({ queryKey: ['discovery', 'assessment', assessmentId] })
    },
    onError: (e) => showToast(e.message, 'error'),
  })

  const sections = template.sections ?? []
  const current = sections.find((s) => s.id === activeSection) ?? sections[0]
  const sectionQuestions = useMemo(() => {
    if (!current) return [] as DiscoveryQuestion[]
    const subs = [...(current.subsections ?? [])].sort((a, b) => a.display_order - b.display_order)
    const top = (current.questions ?? []).filter((q) => !q.subsection_id).sort((a, b) => a.display_order - b.display_order)
    const nested = subs.flatMap((sub) => [...(sub.questions ?? [])].sort((a, b) => a.display_order - b.display_order))
    const seen = new Set<number>()
    return [...top, ...nested].filter((q) => (seen.has(q.id) ? false : (seen.add(q.id), true)))
  }, [current])

  const setField = (questionId: number, patch: DiscoveryAnswerUpdate) => {
    const next = { ...(drafts[questionId] ?? {}), ...patch }
    draftsRef.current = { ...draftsRef.current, [questionId]: next }
    setDrafts((d) => ({ ...d, [questionId]: next }))
    setDirty((d) => ({ ...d, [questionId]: true }))
    window.clearTimeout(timers.current[questionId])
    timers.current[questionId] = window.setTimeout(() => {
      autosave.mutate({ questionId, payload: draftsRef.current[questionId] ?? next })
    }, 900)
  }

  const dirtyCount = Object.values(dirty).filter(Boolean).length

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-lg font-bold text-navy-900">Questionnaire</h2>
          <p className="text-sm text-slate-500">{assessment.title} · {assessment.customer_name || `Customer #${assessment.customer_id}`}</p>
        </div>
        <div className="flex items-center gap-2">
          {!canEdit && <Badge tone="coral">Read-only · admin required</Badge>}
          <Badge tone={dirtyCount ? 'coral' : 'green'}>{dirtyCount ? `${dirtyCount} unsaved` : 'All saved'}</Badge>
          <Button variant="secondary" onClick={() => saveAll.mutate()} disabled={!canEdit || saveAll.isPending || dirtyCount === 0}>
            <Save size={15} /> {saveAll.isPending ? 'Saving...' : 'Save section changes'}
          </Button>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[280px_1fr]">
        <Panel className="p-3">
          <div className="mb-2 px-2 font-display text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">Sections</div>
          <div className="space-y-1">
            {sections.map((s) => {
              const sp = progress?.sections.find((x) => x.section_id === s.id)
              const active = s.id === current?.id
              return (
                <button key={s.id} type="button" onClick={() => setActiveSection(s.id)}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm ${active ? 'bg-navy-900 text-white' : 'text-slate-700 hover:bg-slate-100'}`}>
                  <span className="min-w-0">
                    <span className="block truncate font-semibold">{s.code}. {s.title.replace(/^SECTION\s+\d+\s*[–-]\s*/i, '')}</span>
                    <span className={`block text-[11px] ${active ? 'text-white/70' : 'text-slate-400'}`}>{sp ? `${sp.answered}/${sp.total} answered` : ''}</span>
                  </span>
                  {sp && sp.total > 0 && sp.answered === sp.total && <CheckCircle2 size={14} className={active ? 'text-green-300' : 'text-green-600'} />}
                </button>
              )
            })}
          </div>
          <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
            <div className="font-semibold text-slate-700">Overall: {progress?.completion_percent ?? 0}%</div>
            <div className="mt-1">Answered {progress?.answered ?? 0} / {progress?.total ?? 0}</div>
          </div>
        </Panel>

        <Panel className="p-0">
          <div className="border-b border-slate-100 px-5 py-4">
            <div className="font-display text-sm font-bold text-navy-900">{current?.code}. {current?.title}</div>
            <p className="mt-1 text-xs text-slate-500">Mark every question as Answered/Partial/Unknown/N/A. Capture source, evidence, remarks, validation owner.</p>
          </div>
          <div className="divide-y divide-slate-100">
            {sectionQuestions.map((q) => {
              const d = drafts[q.id] ?? {}
              const isDirty = !!dirty[q.id]
              return (
                <div key={q.id} className="px-5 py-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-display text-xs font-bold text-brand-teal-dark">Q{q.number}</span>
                        <Badge tone={q.classification === 'Core' ? 'coral' : q.classification === 'Optional' ? 'neutral' : 'cyan'}>{q.label || q.classification}</Badge>
                        {isDirty && <span className="text-[11px] font-semibold text-amber-600">unsaved</span>}
                      </div>
                      <p className="mt-1 text-sm font-medium text-navy-900">{q.question_text}</p>
                      {q.options?.length > 0 && <p className="mt-1 text-xs text-slate-400">Options: {q.options.join(' · ')}</p>}
                    </div>
                    <div className="flex items-center gap-2">
                      <select className={`${selectCls} w-36`} value={(d.status as string) ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { status: (e.target.value || null) as any })}>
                        <option value="">Status</option>
                        {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
                      </select>
                      <Button variant="ghost" className="px-2" onClick={() => saveOne.mutate({ questionId: q.id, payload: drafts[q.id] ?? {} })} disabled={!canEdit || saveOne.isPending || !isDirty} title="Save this answer">
                        <Save size={15} />
                      </Button>
                    </div>
                  </div>
                  <div className="mt-3 grid gap-3 md:grid-cols-2">
                    <Field label="Answer">
                      {q.options?.length > 0 ? (
                        <select className={selectCls} value={d.answer ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { answer: e.target.value })}>
                          <option value="">Select / type below</option>
                          {q.options.map((o) => <option key={o} value={o}>{o}</option>)}
                        </select>
                      ) : (
                        <textarea className={`${inputCls} min-h-[72px]`} value={d.answer ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { answer: e.target.value })} placeholder="Customer response" />
                      )}
                    </Field>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="Source"><input className={inputCls} value={d.source ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { source: e.target.value })} placeholder="Customer / doc / discovery / tool" /></Field>
                      <Field label="Validation owner"><input className={inputCls} value={d.validation_owner ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { validation_owner: e.target.value })} /></Field>
                      <Field label="Evidence / attachment"><input className={inputCls} value={d.evidence_attachment ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { evidence_attachment: e.target.value })} placeholder="Link or reference" /></Field>
                      <Field label="Last updated"><input className={inputCls} value={d.last_updated ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { last_updated: e.target.value })} placeholder="YYYY-MM-DD / note" /></Field>
                    </div>
                  </div>
                  <div className="mt-3">
                    <Field label="Remarks"><input className={inputCls} value={d.remarks ?? ''} disabled={!canEdit} onChange={(e) => setField(q.id, { remarks: e.target.value })} placeholder="Clarifications / follow-up" /></Field>
                  </div>
                </div>
              )
            })}
            {sectionQuestions.length === 0 && <EmptyState message="No questions in this section." />}
          </div>
        </Panel>
      </div>
    </div>
  )
}
