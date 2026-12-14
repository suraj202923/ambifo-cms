import { useEffect, useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { FileText, Mail, Plus, Send, Trash2, Copy, Settings, UserMinus, RefreshCcw, Eye, X, Lock, ChevronLeft, ChevronRight, Search, AlertCircle, Clock, FileSpreadsheet, Check, AlertTriangle, Download, UserPlus } from 'lucide-react'
import { emailApi } from '../api'
import type { EmailCsvExecution, EmailCsvResult, EmailLog, EmailTemplate } from '../api/types'
import { Badge, Button, EmptyState, Field, inputCls, PageHead, Panel, selectCls, Spinner } from '../components/ui'
import { EMAIL_MACROS, EmailMacroPalette } from '../components/EmailMacroPalette'

function invalidateLeadViews(queryClient: QueryClient) {
  queryClient.invalidateQueries({ queryKey: ['leads'] })
  queryClient.invalidateQueries({ queryKey: ['lead-stats'] })
  queryClient.invalidateQueries({ queryKey: ['dashboard'] })
}

export default function EmailPage() {
  const [tab, setTab] = useState<'templates' | 'compose' | 'csv' | 'logs' | 'settings' | 'unsubscribed'>('logs')

  const TABS = [
    { key: 'templates', label: 'Templates' },
    { key: 'compose', label: 'Compose' },
    { key: 'csv', label: 'Bulk CSV' },
    { key: 'logs', label: 'Logs' },
    { key: 'settings', label: 'Settings' },
    { key: 'unsubscribed', label: 'Unsubscribed' },
  ] as const

  return (
    <div>
      <PageHead title="Email" subtitle="Engine-rendered templates, composer, bulk sends and delivery log" />

      <div className="scroll-fade mb-5 flex gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm w-fit flex-wrap">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`flex items-center gap-2 rounded-xl px-4 py-2 font-display text-sm font-bold transition-all duration-300 ${
              tab === t.key ? 'bg-navy-900 text-white shadow-md' : 'text-slate-500 hover:bg-slate-100'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div key={tab} className="animate-fade-in">
        {tab === 'templates' && <TemplatesTab />}
        {tab === 'compose' && <ComposeTab />}
        {tab === 'csv' && <CsvBulkTab />}
        {tab === 'logs' && <LogsTab />}
        {tab === 'settings' && <SettingsTab />}
        {tab === 'unsubscribed' && <UnsubscribedTab />}
      </div>
    </div>
  )
}

const TEMPLATE_FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'system', label: 'System' },
  { key: 'custom', label: 'Custom' },
  { key: 'inactive', label: 'Inactive' },
] as const

type TemplateFilter = (typeof TEMPLATE_FILTERS)[number]['key']

type TemplateDraft = {
  id: number | null
  name: string
  subject_template: string
  body_template: string
  is_active: boolean
  is_system: boolean
}

const EMPTY_TEMPLATE: TemplateDraft = {
  id: null,
  name: '',
  subject_template: '',
  body_template: '',
  is_active: true,
  is_system: false,
}

const SUPPORTED_MACROS = new Set(EMAIL_MACROS)

function macroNames(text: string): string[] {
  const found = new Set<string>()
  for (const match of text.matchAll(/\{\{\s*([\w.]+)\s*\}\}/g)) {
    found.add(match[1])
  }
  return [...found]
}

function draftFromTemplate(template: EmailTemplate): TemplateDraft {
  return {
    id: template.id,
    name: template.name,
    subject_template: template.subject_template,
    body_template: template.body_template,
    is_active: template.is_active,
    is_system: !!template.is_system,
  }
}

function TemplateSectionTitle({ label }: { label: string }) {
  return (
    <div className="mb-1 mt-2 px-2 font-display text-[10px] font-bold tracking-widest text-slate-400 uppercase first:mt-0">
      {label}
    </div>
  )
}

function TemplateRow({
  template,
  selected,
  busy,
  onSelect,
  onToggleActive,
  onDuplicate,
  onDownload,
  onDelete,
}: {
  template: EmailTemplate
  selected: boolean
  busy: boolean
  onSelect: () => void
  onToggleActive: () => void
  onDuplicate: () => void
  onDownload: () => void
  onDelete: () => void
}) {
  const usage = template.usage_count ?? 0
  return (
    <div
      role="button"
      tabIndex={0}
      onClick={onSelect}
      onKeyDown={(event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault()
          onSelect()
        }
      }}
      className={`mb-1 cursor-pointer rounded-xl border p-3 transition-colors ${
        selected ? 'border-brand-teal bg-brand-teal/[0.06]' : 'border-slate-100 hover:border-slate-200 hover:bg-slate-50'
      }`}
    >
      <div className="flex items-start gap-2">
        <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${template.is_active ? 'bg-green-500' : 'bg-slate-300'}`} />
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5">
            <span className="truncate font-display text-sm font-bold text-navy-900">{template.name}</span>
            {template.is_system && <Lock size={11} className="shrink-0 text-slate-400" />}
          </div>
          <div className="truncate text-xs text-slate-500">{template.subject_template}</div>
          <div className="mt-1 flex flex-wrap gap-1.5 text-[10px] text-slate-400">
            <span>{template.is_system ? 'System' : 'Custom'}</span>
            <span>·</span>
            <span>{usage} send{usage === 1 ? '' : 's'}</span>
            <span>·</span>
            <span>{macroNames(`${template.subject_template} ${template.body_template}`).length} macros</span>
          </div>
        </div>
      </div>
      <div className="mt-2 flex items-center justify-end gap-1">
        <button
          type="button"
          disabled={busy}
          onClick={(event) => { event.stopPropagation(); onToggleActive() }}
          className="rounded-lg px-2 py-1 text-[10px] font-bold text-slate-500 hover:bg-slate-100 hover:text-navy-900 disabled:opacity-40"
        >
          {template.is_active ? 'Disable' : 'Enable'}
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={(event) => { event.stopPropagation(); onDuplicate() }}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900 disabled:opacity-40"
          title="Duplicate"
        >
          <Copy size={13} />
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={(event) => { event.stopPropagation(); onDownload() }}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900 disabled:opacity-40"
          title="Download CSV sample"
        >
          <Download size={13} />
        </button>
        {!template.is_system && (
          <button
            type="button"
            disabled={busy}
            onClick={(event) => { event.stopPropagation(); onDelete() }}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
            title="Delete"
          >
            <Trash2 size={13} />
          </button>
        )}
      </div>
    </div>
  )
}

function TemplatesTab() {
  const queryClient = useQueryClient()
  const templates = useQuery({ queryKey: ['email-templates'], queryFn: emailApi.templates })

  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState<TemplateFilter>('all')
  const [draft, setDraft] = useState<TemplateDraft | null>(null)
  const [previewMode, setPreviewMode] = useState<'rendered' | 'source'>('rendered')
  const [sample, setSample] = useState({ customer_name: 'Acme Corp', cloud: 'AWS', segment: 'Enterprise' })
  const [testEmail, setTestEmail] = useState('')
  const [notice, setNotice] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<EmailTemplate | null>(null)
  const [confirmRemoveAll, setConfirmRemoveAll] = useState(false)
  const [downloadingId, setDownloadingId] = useState<number | null>(null)

  const subjectRef = useRef<HTMLInputElement>(null)
  const bodyRef = useRef<HTMLTextAreaElement>(null)
  const [activeField, setActiveField] = useState<'subject' | 'body'>('body')

  const current = useMemo(
    () => (draft?.id == null ? null : templates.data?.find((template) => template.id === draft.id) ?? null),
    [draft, templates.data]
  )

  const isDirty = useMemo(() => {
    if (!draft) return false
    if (draft.id === null) {
      return Boolean(draft.name.trim() || draft.subject_template.trim() || draft.body_template.trim()) || !draft.is_active
    }
    if (!current) return true
    return (
      draft.name !== current.name
      || draft.subject_template !== current.subject_template
      || draft.body_template !== current.body_template
      || draft.is_active !== current.is_active
    )
  }, [draft, current])

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()
    return (templates.data ?? []).filter((template) => {
      if (filter === 'system' && !template.is_system) return false
      if (filter === 'custom' && template.is_system) return false
      if (filter === 'inactive' && template.is_active) return false
      if (!query) return true
      return (
        template.name.toLowerCase().includes(query)
        || template.subject_template.toLowerCase().includes(query)
        || template.body_template.toLowerCase().includes(query)
      )
    })
  }, [templates.data, filter, search])

  const systemTemplates = filtered.filter((template) => template.is_system)
  const customTemplates = filtered.filter((template) => !template.is_system)

  const usedMacros = useMemo(
    () => macroNames(`${draft?.subject_template ?? ''}\n${draft?.body_template ?? ''}`),
    [draft?.subject_template, draft?.body_template]
  )
  const unknownMacros = usedMacros.filter((macro) => !SUPPORTED_MACROS.has(macro))

  const previewKey = useMemo(
    () => JSON.stringify({ id: draft?.id ?? null, subject: draft?.subject_template ?? '', body: draft?.body_template ?? '', context: sample }),
    [draft?.id, draft?.subject_template, draft?.body_template, sample]
  )
  const debouncedPreviewKey = useDebounced(previewKey, 450)

  const preview = useQuery({
    queryKey: ['email-template-preview', debouncedPreviewKey],
    queryFn: () => {
      const parsed = JSON.parse(debouncedPreviewKey) as {
        id: number | null
        subject: string
        body: string
        context: Record<string, string>
      }
      return emailApi.render({
        recipient_email: 'preview@example.com',
        template_id: parsed.id,
        subject: parsed.subject || undefined,
        body: parsed.body || undefined,
        context: parsed.context,
      })
    },
    enabled: Boolean(draft && draft.subject_template.trim() && draft.body_template.trim()),
    retry: false,
  })

  function cacheTemplate(saved: EmailTemplate) {
    queryClient.setQueryData<EmailTemplate[]>(['email-templates'], (old) => {
      if (!old) return old
      return old.some((template) => template.id === saved.id)
        ? old.map((template) => (template.id === saved.id ? { ...template, ...saved } : template))
        : [...old, saved]
    })
  }

  function refreshTemplates() {
    void queryClient.invalidateQueries({ queryKey: ['email-templates'] })
  }

  function canDiscard(): boolean {
    return !isDirty || window.confirm('Discard unsaved changes?')
  }

  function selectTemplate(template: EmailTemplate) {
    if (!canDiscard()) return
    setDraft(draftFromTemplate(template))
    setNotice(null)
    setTestEmail('')
    testMutation.reset()
    setPreviewMode('rendered')
  }

  function startNew() {
    if (!canDiscard()) return
    setDraft({ ...EMPTY_TEMPLATE })
    setNotice(null)
    setTestEmail('')
    testMutation.reset()
    setPreviewMode('rendered')
  }

  function insertMacro(macro: string) {
    if (!draft) return
    const target = activeField
    const field = target === 'subject' ? subjectRef.current : bodyRef.current
    if (!field) return
    const start = field.selectionStart ?? field.value.length
    const end = field.selectionEnd ?? field.value.length
    const next = field.value.slice(0, start) + macro + field.value.slice(end)
    setDraft((value) => {
      if (!value) return value
      return target === 'subject' ? { ...value, subject_template: next } : { ...value, body_template: next }
    })
    requestAnimationFrame(() => {
      const position = start + macro.length
      field.focus()
      field.setSelectionRange(position, position)
    })
  }

  async function downloadSample(template: EmailTemplate) {
    setDownloadingId(template.id)
    try {
      const blob = await emailApi.csvSample(template.id)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `template_${template.id}_sample.csv`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (error) {
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to download CSV sample' })
    } finally {
      setDownloadingId(null)
    }
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      if (!draft) throw new Error('No template selected')
      const payload = {
        name: draft.name.trim(),
        subject_template: draft.subject_template,
        body_template: draft.body_template,
        is_active: draft.is_active,
      }
      return draft.id === null ? emailApi.createTemplate(payload) : emailApi.updateTemplate(draft.id, payload)
    },
    onSuccess: (saved) => {
      const wasNew = draft?.id === null
      cacheTemplate(saved)
      refreshTemplates()
      setDraft(draftFromTemplate(saved))
      setNotice({ kind: 'ok', text: wasNew ? 'Template created' : 'Template saved' })
    },
    onError: (error) => {
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to save template' })
    },
  })

  const toggleActiveMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: number; is_active: boolean }) =>
      emailApi.updateTemplate(id, { is_active }),
    onSuccess: (saved) => {
      cacheTemplate(saved)
      refreshTemplates()
      setDraft((value) => (value && value.id === saved.id ? { ...value, is_active: saved.is_active } : value))
      setNotice({ kind: 'ok', text: saved.is_active ? 'Template enabled' : 'Template disabled — hidden from Compose and Bulk CSV' })
    },
    onError: (error) => {
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to update template' })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (template: EmailTemplate) => emailApi.deleteTemplate(template.id),
    onSuccess: (_data, template) => {
      refreshTemplates()
      setDraft((value) => (value?.id === template.id ? null : value))
      setDeleteTarget(null)
      setNotice({ kind: 'ok', text: `Deleted “${template.name}”` })
    },
    onError: (error) => {
      setDeleteTarget(null)
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to delete template' })
    },
  })

  const duplicateMutation = useMutation({
    mutationFn: (template: EmailTemplate) => {
      const taken = new Set((templates.data ?? []).map((row) => row.name.toLowerCase()))
      let candidate = `${template.name} (copy)`
      let index = 2
      while (taken.has(candidate.toLowerCase())) {
        candidate = `${template.name} (copy ${index})`
        index += 1
      }
      return emailApi.createTemplate({
        name: candidate,
        subject_template: template.subject_template,
        body_template: template.body_template,
        is_active: template.is_active,
      })
    },
    onSuccess: (saved) => {
      cacheTemplate(saved)
      refreshTemplates()
      setDraft(draftFromTemplate(saved))
      setNotice({ kind: 'ok', text: 'Template duplicated' })
    },
    onError: (error) => {
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to duplicate template' })
    },
  })

  const removeAllMutation = useMutation({
    mutationFn: () => emailApi.removeAllTemplates(),
    onSuccess: () => {
      refreshTemplates()
      setDraft(null)
      setConfirmRemoveAll(false)
      setNotice({ kind: 'ok', text: 'All templates removed. System templates will be re-created on next load.' })
    },
    onError: (error) => {
      setConfirmRemoveAll(false)
      setNotice({ kind: 'err', text: error instanceof Error ? error.message : 'Failed to remove templates' })
    },
  })

  const testMutation = useMutation({
    mutationFn: () => {
      if (!draft || draft.id === null) throw new Error('Save the template before sending a test')
      return emailApi.testTemplate({ to_email: testEmail, template_id: draft.id, context: sample })
    },
    onSuccess: () => invalidateLeadViews(queryClient),
  })

  const rowBusy = toggleActiveMutation.isPending || duplicateMutation.isPending || deleteMutation.isPending || downloadingId !== null

  return (
    <div className="space-y-5">
      <Panel className="scroll-fade">
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div>
            <h2 className="flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
              <FileText size={15} className="text-brand-teal" /> Template manager
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Create, edit and preview templates. Active templates appear in Compose and Bulk CSV.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button icon={<Plus size={15} />} onClick={startNew}>New template</Button>
            {(templates.data?.length ?? 0) > 0 && (
              <Button
                variant="outline"
                className="!px-3 !py-1.5 !text-xs"
                icon={<Trash2 size={14} />}
                onClick={() => setConfirmRemoveAll(true)}
              >
                Remove all
              </Button>
            )}
          </div>
        </div>

        {notice && (
          <div className={`mt-4 flex items-start justify-between gap-2 rounded-xl border px-4 py-2.5 text-sm ${notice.kind === 'ok' ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-600'}`}>
            <span>{notice.text}</span>
            <button className="shrink-0 rounded p-0.5 opacity-70 hover:opacity-100" onClick={() => setNotice(null)} title="Dismiss">
              <X size={15} />
            </button>
          </div>
        )}

        {templates.isLoading ? (
          <Spinner label="Loading templates" />
        ) : (
          <div className="mt-4 grid grid-cols-1 gap-5 lg:grid-cols-[340px_minmax(0,1fr)]">
            <div className="flex min-h-[300px] flex-col rounded-2xl border border-slate-200 bg-white">
              <div className="border-b border-slate-100 p-3">
                <div className="relative">
                  <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <input
                    className={`${inputCls} w-full pl-9`}
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search templates…"
                  />
                </div>
                <div className="mt-2 flex flex-wrap gap-1">
                  {TEMPLATE_FILTERS.map((option) => (
                    <button
                      key={option.key}
                      type="button"
                      onClick={() => setFilter(option.key)}
                      className={`rounded-lg px-2.5 py-1 font-display text-[11px] font-bold transition-colors ${
                        filter === option.key ? 'bg-navy-900 text-white' : 'text-slate-500 hover:bg-slate-100'
                      }`}
                    >
                      {option.label}
                    </button>
                  ))}
                </div>
              </div>
              <div className="min-h-0 flex-1 overflow-y-auto p-2">
                {filtered.length === 0 ? (
                  <EmptyState message={templates.data?.length ? 'No templates match your filters' : 'No templates yet — create one'} />
                ) : (
                  <>
                    {systemTemplates.length > 0 && <TemplateSectionTitle label={`System (${systemTemplates.length})`} />}
                    {systemTemplates.map((template) => (
                      <TemplateRow
                        key={template.id}
                        template={template}
                        selected={draft?.id === template.id}
                        busy={rowBusy}
                        onSelect={() => selectTemplate(template)}
                        onToggleActive={() => toggleActiveMutation.mutate({ id: template.id, is_active: !template.is_active })}
                        onDuplicate={() => duplicateMutation.mutate(template)}
                        onDownload={() => void downloadSample(template)}
                        onDelete={() => setDeleteTarget(template)}
                      />
                    ))}
                    {customTemplates.length > 0 && <TemplateSectionTitle label={`My templates (${customTemplates.length})`} />}
                    {customTemplates.map((template) => (
                      <TemplateRow
                        key={template.id}
                        template={template}
                        selected={draft?.id === template.id}
                        busy={rowBusy}
                        onSelect={() => selectTemplate(template)}
                        onToggleActive={() => toggleActiveMutation.mutate({ id: template.id, is_active: !template.is_active })}
                        onDuplicate={() => duplicateMutation.mutate(template)}
                        onDownload={() => void downloadSample(template)}
                        onDelete={() => setDeleteTarget(template)}
                      />
                    ))}
                  </>
                )}
              </div>
            </div>

            {draft ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-5">
                <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h3 className="font-display text-base font-bold text-navy-900">
                      {draft.id === null ? 'New template' : draft.name}
                    </h3>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {draft.id === null
                        ? 'Create a reusable template for Compose and Bulk CSV.'
                        : draft.is_system
                          ? 'System template — the name is locked, but you can edit the content.'
                          : 'Custom template.'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-bold ${draft.is_active ? 'bg-green-50 text-green-700' : 'bg-slate-100 text-slate-500'}`}>
                      <span className={`h-1.5 w-1.5 rounded-full ${draft.is_active ? 'bg-green-500' : 'bg-slate-400'}`} />
                      {draft.is_active ? 'Active' : 'Inactive'}
                    </span>
                    {draft.id !== null && (
                      <Button
                        variant="ghost"
                        className="!px-2 !py-1 text-xs"
                        disabled={toggleActiveMutation.isPending}
                        onClick={() => toggleActiveMutation.mutate({ id: draft.id!, is_active: !draft.is_active })}
                      >
                        {draft.is_active ? 'Disable' : 'Enable'}
                      </Button>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
                  <div className="flex flex-col gap-4">
                    <Field label="Name">
                      <div className="relative">
                        <input
                          className={`${inputCls} ${draft.is_system ? 'pr-9' : ''}`}
                          value={draft.name}
                          disabled={draft.is_system}
                          onChange={(event) => setDraft({ ...draft, name: event.target.value })}
                        />
                        {draft.is_system && <Lock size={14} className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400" />}
                      </div>
                      {draft.is_system && (
                        <p className="mt-1 text-[11px] text-slate-400">System template names are protected.</p>
                      )}
                    </Field>
                    <Field label="Subject">
                      <input
                        ref={subjectRef}
                        className={inputCls}
                        value={draft.subject_template}
                        onFocus={() => setActiveField('subject')}
                        onChange={(event) => setDraft({ ...draft, subject_template: event.target.value })}
                      />
                    </Field>
                    <Field label="Body (HTML supported)">
                      <textarea
                        ref={bodyRef}
                        className={`${inputCls} min-h-[220px] font-mono text-xs`}
                        value={draft.body_template}
                        onFocus={() => setActiveField('body')}
                        onChange={(event) => setDraft({ ...draft, body_template: event.target.value })}
                      />
                    </Field>
                    <EmailMacroPalette onInsert={insertMacro} used={usedMacros} />
                    {unknownMacros.length > 0 && (
                      <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-700">
                        <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                        <span>
                          Unknown macro{unknownMacros.length > 1 ? 's' : ''}: {unknownMacros.map((macro) => `{{${macro}}}`).join(', ')}.
                          They will render empty.
                        </span>
                      </div>
                    )}
                    <Field label="Sample values for preview">
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                        <input className={inputCls} value={sample.customer_name} onChange={(event) => setSample({ ...sample, customer_name: event.target.value })} placeholder="customer_name" />
                        <input className={inputCls} value={sample.cloud} onChange={(event) => setSample({ ...sample, cloud: event.target.value })} placeholder="cloud" />
                        <input className={inputCls} value={sample.segment} onChange={(event) => setSample({ ...sample, segment: event.target.value })} placeholder="segment" />
                      </div>
                    </Field>
                  </div>

                  <div className="flex flex-col gap-3">
                    <div className="flex items-center justify-between">
                      <h4 className="font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">Preview</h4>
                      <div className="flex gap-1 rounded-lg border border-slate-200 bg-white p-0.5">
                        {(['rendered', 'source'] as const).map((mode) => (
                          <button
                            key={mode}
                            type="button"
                            onClick={() => setPreviewMode(mode)}
                            className={`rounded px-2 py-0.5 font-display text-[10px] font-bold uppercase ${previewMode === mode ? 'bg-navy-900 text-white' : 'text-slate-500 hover:bg-slate-100'}`}
                          >
                            {mode}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="min-h-[300px] rounded-xl border border-slate-200 bg-slate-50 p-4">
                      {!draft.subject_template.trim() || !draft.body_template.trim() ? (
                        <p className="text-sm text-slate-400">Add a subject and body to see the preview.</p>
                      ) : preview.isFetching ? (
                        <Spinner label="Rendering preview" />
                      ) : preview.isError ? (
                        <p className="text-sm text-red-600">
                          {preview.error instanceof Error ? preview.error.message : 'Preview failed'}
                        </p>
                      ) : preview.data ? (
                        <div className="space-y-3">
                          <div className="rounded-lg border border-slate-200 bg-white p-3">
                            <div className="mb-1 font-display text-[10px] font-bold tracking-widest text-slate-400 uppercase">Subject</div>
                            <p className="font-display text-sm font-semibold text-navy-900">{preview.data.subject}</p>
                          </div>
                          <div className="overflow-hidden rounded-lg border border-slate-200 bg-white">
                            {previewMode === 'source' ? (
                              <pre className="max-h-[360px] overflow-auto p-3 text-xs whitespace-pre-wrap text-slate-700">{preview.data.body}</pre>
                            ) : (
                              <div className="email-body max-h-[360px] overflow-auto p-4" dangerouslySetInnerHTML={{ __html: preview.data.body }} />
                            )}
                          </div>
                        </div>
                      ) : null}
                    </div>

                    <div className="rounded-xl border border-slate-200 p-3">
                      <div className="mb-2 flex items-center gap-1.5 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                        <Send size={12} className="text-brand-teal" /> Test send
                      </div>
                      <div className="flex flex-col gap-2 sm:flex-row">
                        <input
                          className={inputCls}
                          type="email"
                          value={testEmail}
                          onChange={(event) => setTestEmail(event.target.value)}
                          placeholder="you@example.com"
                        />
                        <Button
                          disabled={!testEmail || draft.id === null || isDirty || testMutation.isPending}
                          onClick={() => testMutation.mutate()}
                        >
                          {testMutation.isPending ? 'Sending…' : 'Send test'}
                        </Button>
                      </div>
                      {draft.id === null ? (
                        <p className="mt-1 text-[11px] text-slate-400">Save the template before sending a test.</p>
                      ) : isDirty ? (
                        <p className="mt-1 text-[11px] text-slate-400">Save your changes before sending a test.</p>
                      ) : (
                        <p className="mt-1 text-[11px] text-slate-400">
                          Sends the saved template using the current SMTP settings (dev mode if SMTP is blank).
                        </p>
                      )}
                      {testMutation.data && (
                        <div className={`mt-2 rounded-lg border px-3 py-2 text-xs ${testMutation.data.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-600'}`}>
                          {testMutation.data.ok ? `Sent (${testMutation.data.status})` : `Failed: ${testMutation.data.error}`}
                        </div>
                      )}
                      {testMutation.error && (
                        <div className="mt-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-600">
                          {testMutation.error instanceof Error ? testMutation.error.message : 'Test send failed'}
                        </div>
                      )}
                    </div>
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                  <Button
                    onClick={() => saveMutation.mutate()}
                    disabled={saveMutation.isPending || !draft.name.trim() || !draft.subject_template.trim() || !draft.body_template.trim()}
                  >
                    {saveMutation.isPending ? 'Saving…' : draft.id === null ? 'Create template' : 'Save changes'}
                  </Button>
                  <Button
                    variant="ghost"
                    onClick={() => {
                      if (draft.id !== null) {
                        const source = templates.data?.find((template) => template.id === draft.id)
                        if (source) setDraft(draftFromTemplate(source))
                      } else {
                        setDraft({ ...EMPTY_TEMPLATE })
                      }
                      setNotice(null)
                    }}
                  >
                    Reset
                  </Button>
                  {draft.id !== null && (
                    <>
                      <Button
                        variant="outline"
                        icon={<Copy size={14} />}
                        disabled={duplicateMutation.isPending}
                        onClick={() => {
                          const source = templates.data?.find((template) => template.id === draft.id)
                          if (source) duplicateMutation.mutate(source)
                        }}
                      >
                        Duplicate
                      </Button>
                      <Button
                        variant="outline"
                        icon={<Download size={14} />}
                        disabled={downloadingId === draft.id}
                        onClick={() => {
                          const source = templates.data?.find((template) => template.id === draft.id)
                          if (source) void downloadSample(source)
                        }}
                      >
                        CSV sample
                      </Button>
                    </>
                  )}
                  {draft.id !== null && !draft.is_system && (
                    <Button
                      variant="ghost"
                      className="!text-red-600"
                      icon={<Trash2 size={14} />}
                      onClick={() => {
                        const source = templates.data?.find((template) => template.id === draft.id)
                        if (source) setDeleteTarget(source)
                      }}
                    >
                      Delete
                    </Button>
                  )}
                </div>
              </div>
            ) : (
              <div className="flex min-h-[300px] items-center justify-center rounded-2xl border border-dashed border-slate-200 bg-slate-50/50 p-6">
                <div className="text-center">
                  <FileText size={28} className="mx-auto text-slate-300" />
                  <p className="mt-2 font-display text-sm font-bold text-navy-900">Select a template</p>
                  <p className="mt-1 text-xs text-slate-500">Pick a template from the list or create a new one.</p>
                  <Button className="mt-3" icon={<Plus size={15} />} onClick={startNew}>New template</Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Panel>

      {deleteTarget && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/60 p-4 backdrop-blur-sm"
          role="alertdialog"
          aria-modal="true"
          onClick={() => !deleteMutation.isPending && setDeleteTarget(null)}
        >
          <div
            className="scroll-fade w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-2 flex items-center gap-2">
              <Trash2 size={18} className="text-red-500" />
              <h3 className="font-display text-base font-bold text-navy-900">Delete template?</h3>
            </div>
            <p className="mb-5 text-sm text-slate-600">
              “{deleteTarget.name}” will be deleted. Emails already logged keep their content. This cannot be undone.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setDeleteTarget(null)}>Cancel</Button>
              <Button
                className="!bg-red-500 hover:!bg-red-600"
                icon={<Trash2 size={15} />}
                disabled={deleteMutation.isPending}
                onClick={() => deleteMutation.mutate(deleteTarget)}
              >
                {deleteMutation.isPending ? 'Deleting…' : 'Delete'}
              </Button>
            </div>
          </div>
        </div>
      )}

      {confirmRemoveAll && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/60 p-4 backdrop-blur-sm"
          role="alertdialog"
          aria-modal="true"
          onClick={() => setConfirmRemoveAll(false)}
        >
          <div
            className="scroll-fade w-full max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="mb-2 flex items-center gap-2">
              <Trash2 size={18} className="text-red-500" />
              <h3 className="font-display text-base font-bold text-navy-900">Remove all templates?</h3>
            </div>
            <p className="mb-5 text-sm text-slate-600">
              This removes every template. The required system templates are re-created automatically the next time
              the template list loads. Email history is kept; template links are cleared. This cannot be undone.
            </p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setConfirmRemoveAll(false)}>Cancel</Button>
              <Button
                className="!bg-red-500 hover:!bg-red-600"
                icon={<Trash2 size={15} />}
                disabled={removeAllMutation.isPending}
                onClick={() => removeAllMutation.mutate()}
              >
                {removeAllMutation.isPending ? 'Removing…' : 'Remove all'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function ComposeTab() {
  const queryClient = useQueryClient()
  const templates = useQuery({ queryKey: ['email-templates'], queryFn: emailApi.templates })

  const [form, setForm] = useState({
    recipient_email: '',
    template_id: '',
    subject: '',
    body: '',
    varNames: '',
    cc_emails: '',
    bcc_emails: '',
  })
  const [preview, setPreview] = useState<{ subject: string; body: string } | null>(null)

  function contextFromVars(): Record<string, string> {
    const ctx: Record<string, string> = {}
    for (const pair of form.varNames.split(',')) {
      const [k, ...rest] = pair.trim().split('=')
      if (k) ctx[k.trim()] = rest.join('=').trim()
    }
    return ctx
  }

  const renderMutation = useMutation({
    mutationFn: () =>
      emailApi.render({
        recipient_email: form.recipient_email || 'preview@example.com',
        template_id: form.template_id ? Number(form.template_id) : null,
        subject: form.subject || undefined,
        body: form.body || undefined,
        context: contextFromVars(),
      }),
    onSuccess: (data) => setPreview(data),
  })

  const sendMutation = useMutation({
    mutationFn: () =>
      emailApi.send({
        email_type: 'general',
        recipient_email: form.recipient_email,
        template_id: form.template_id ? Number(form.template_id) : null,
        subject: form.subject || undefined,
        body: form.body || undefined,
        context: contextFromVars(),
        cc_emails: form.cc_emails ? form.cc_emails.split(',').map(e => e.trim()).filter(Boolean) : undefined,
      }),
    onSuccess: () => {
      setPreview(null)
      setForm({ recipient_email: '', template_id: '', subject: '', body: '', varNames: '', cc_emails: '', bcc_emails: '' })
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
      invalidateLeadViews(queryClient)
    },
  })

  const templateId = form.template_id ? Number(form.template_id) : null

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Panel className="scroll-fade">
        <h2 className="mb-4 flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
          <Send size={15} className="text-brand-teal" /> Compose
        </h2>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault()
            sendMutation.mutate()
          }}
        >
          <Field label="Template (optional)">
            <select
              className={selectCls}
              value={form.template_id}
              onChange={(e) => setForm((f) => ({ ...f, template_id: e.target.value }))}
            >
              <option value="">— blank template —</option>
              {templates.data?.filter((t) => t.is_active).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} · {t.subject_template}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Recipient *">
            <input className={inputCls} type="email" required value={form.recipient_email} onChange={(e) => setForm((f) => ({ ...f, recipient_email: e.target.value }))} placeholder="client@company.com" />
          </Field>
          <Field label="CC emails (comma separated)">
            <input className={inputCls} value={form.cc_emails} onChange={(e) => setForm((f) => ({ ...f, cc_emails: e.target.value }))} placeholder="cc1@x.com, cc2@y.com" />
          </Field>
          <Field label="Variables (comma-separated name=value)">
            <input className={inputCls} value={form.varNames} onChange={(e) => setForm((f) => ({ ...f, varNames: e.target.value }))} placeholder="customer_name=Acme Corp, cloud=AWS" />
          </Field>
          <Field label="Subject override">
            <input className={inputCls} value={form.subject} onChange={(e) => setForm((f) => ({ ...f, subject: e.target.value }))} placeholder={templateId ? undefined : 'Hello {{customer_name}}'} />
          </Field>
          <Field label="Body override">
            <textarea className={`${inputCls} min-h-[120px]`} value={form.body} onChange={(e) => setForm((f) => ({ ...f, body: e.target.value }))} placeholder={templateId ? undefined : 'Hi {{customer_name}},…'} />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" icon={<Mail size={15} />} onClick={(e) => { e.preventDefault(); renderMutation.mutate() }} disabled={renderMutation.isPending}>
              {renderMutation.isPending ? 'Rendering…' : 'Preview'}
            </Button>
            <Button type="submit" icon={<Send size={15} />} disabled={sendMutation.isPending || !form.recipient_email}>
              {sendMutation.isPending ? 'Sending…' : 'Send via engine'}
            </Button>
          </div>
        </form>
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.1s' }}>
        <h2 className="mb-4 flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
          <Mail size={15} className="text-brand-teal" /> Preview
        </h2>
        {preview ? (
          <div className="space-y-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="mb-1 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">Subject</div>
              <p className="font-display font-semibold text-navy-900">{preview.subject}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="mb-1 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">Body</div>
              <p className="whitespace-pre-wrap text-sm text-slate-700">{preview.body}</p>
            </div>
          </div>
        ) : (
          <EmptyState message="Rendered output will appear here" />
        )}
      </Panel>
    </div>
  )
}

function useDebounced<T>(value: T, delay = 350): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), delay)
    return () => clearTimeout(t)
  }, [value, delay])
  return debounced
}

function formatRelative(iso: string) {
  const then = new Date(iso).getTime()
  const diff = Date.now() - then
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  const days = Math.floor(hrs / 24)
  if (days < 30) return `${days}d ago`
  return new Date(iso).toLocaleDateString()
}

function logStatusTone(status: string) {
  if (status === 'sent') return 'green'
  if (status === 'failed') return 'coral'
  if (status === 'queued') return 'cyan'
  if (status === 'processing') return 'navy'
  return 'neutral'
}

const LOG_PAGE_SIZE = 25

function LogsTab() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [page, setPage] = useState(1)
  const [viewing, setViewing] = useState<EmailLog | null>(null)
  const debouncedSearch = useDebounced(search)

  const stats = useQuery({
    queryKey: ['email-log-stats'],
    queryFn: emailApi.stats,
    refetchInterval: (query) => {
      const s = query.state.data as { queued?: number; processing?: number } | undefined
      return (s?.queued ?? 0) > 0 || (s?.processing ?? 0) > 0 ? 1200 : false
    },
  })

  const statsActive = (stats.data?.queued ?? 0) > 0 || (stats.data?.processing ?? 0) > 0

  const logs = useQuery({
    queryKey: ['email-logs', { q: debouncedSearch, status, page }],
    queryFn: () =>
      emailApi.logs({
        q: debouncedSearch || undefined,
        status: status || undefined,
        page,
        page_size: LOG_PAGE_SIZE,
      }),
    refetchInterval: statsActive ? 1200 : false,
  })

  const kpis = useMemo(() => {
    const s = stats.data
    if (!s) return { total: 0, sent: 0, failed: 0, queued: 0, processing: 0 }
    return { total: s.total, sent: s.sent, failed: s.failed, queued: s.queued, processing: s.processing }
  }, [stats.data])

  const retryMutation = useMutation({
    mutationFn: (logId: number) => emailApi.retryLog(logId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
    },
  })

  const resendMutation = useMutation({
    mutationFn: (logId: number) => emailApi.resendLog(logId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
      invalidateLeadViews(queryClient)
    },
  })

  const convertMutation = useMutation({
    mutationFn: (logId: number) => emailApi.convertToLead(logId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
      invalidateLeadViews(queryClient)
      queryClient.invalidateQueries({ queryKey: ['customers'] })
    },
  })

  const totalPages = Math.max(1, Math.ceil((logs.data?.total ?? 0) / LOG_PAGE_SIZE))
  const items = logs.data?.items ?? []

  const statusTabs = [
    { key: '', label: 'All' },
    { key: 'sent', label: 'Sent' },
    { key: 'failed', label: 'Failed' },
    { key: 'queued', label: 'Queued' },
    { key: 'processing', label: 'Processing' },
    { key: 'dev-mode', label: 'Dev mode' },
  ]

  const kpiStrip = [
    { label: 'Total sends', value: kpis.total, sub: `${kpis.sent} sent · ${kpis.failed} failed`, icon: Send, bg: 'from-brand-teal to-brand-teal-dark' },
    { label: 'Sent', value: kpis.sent, sub: kpis.sent > 0 ? `${Math.round((kpis.total ? kpis.sent / kpis.total : 0) * 100)}% of total` : 'no SMTP sent yet', icon: Mail, bg: 'from-green-500 to-emerald-600' },
    { label: 'Failed', value: kpis.failed, sub: 'need attention', icon: AlertCircle, bg: 'from-red-500 to-rose-600' },
    { label: 'Queued', value: kpis.queued + kpis.processing, sub: `${kpis.queued} queued · ${kpis.processing} processing`, icon: Clock, bg: 'from-navy-700 to-navy-900' },
  ]

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {kpiStrip.map((k) => {
          const Icon = k.icon
          return (
            <div key={k.label} className={`rounded-2xl bg-gradient-to-br ${k.bg} p-4 text-white shadow-lg`}>
              <div className="flex items-center justify-between">
                <span className="font-display text-[11px] font-bold tracking-widest text-white/70 uppercase">{k.label}</span>
                <Icon size={16} className="text-white/50" />
              </div>
              <div className="mt-1 font-display text-3xl font-extrabold">{k.value.toLocaleString()}</div>
              <div className="mt-1 text-xs text-white/70">{k.sub}</div>
            </div>
          )
        })}
      </div>

      <Panel className="scroll-fade">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1">
            {statusTabs.map((t) => (
              <button
                key={t.key}
                onClick={() => { setStatus(t.key); setPage(1) }}
                className={`rounded-xl px-3.5 py-1.5 font-display text-xs font-bold transition-all ${status === t.key ? 'bg-navy-900 text-white shadow-sm' : 'text-slate-500 hover:bg-slate-100'}`}
              >
                {t.label}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input
                className={`${inputCls} w-60 pl-9`}
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1) }}
                placeholder="Search recipient or subject…"
              />
            </div>
            <Button variant="outline" icon={<RefreshCcw size={15} />} disabled={logs.isFetching} onClick={() => { queryClient.invalidateQueries({ queryKey: ['email-logs'] }); queryClient.invalidateQueries({ queryKey: ['email-log-stats'] }) }}>
              Refresh
            </Button>
          </div>
        </div>

        {logs.isLoading ? (
          <Spinner label="Loading sent logs" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Subject</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Queue</th>
                  <th className="px-4 py-3">Sent</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((l) => (
                  <tr key={l.id} className="border-b border-slate-50 last:border-0 hover:bg-brand-teal/[0.04]">
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2.5">
                        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-brand-teal to-brand-teal-dark text-xs font-bold text-white">
                          {(l.recipient_email ?? '?').charAt(0).toUpperCase()}
                        </span>
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-navy-900 max-w-[180px]">{l.recipient_email ?? '—'}</div>
                          {l.retry_count > 0 && <div className="text-[11px] text-red-500">{l.retry_count} retr{l.retry_count === 1 ? 'y' : 'ies'}</div>}
                        </div>
                      </div>
                    </td>
                    <td className="max-w-[220px] truncate px-4 py-3 text-slate-600">{l.subject}</td>
                    <td className="px-4 py-3"><Badge tone="neutral">{l.email_type}</Badge></td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span className={`h-2 w-2 rounded-full ${l.status === 'sent' ? 'bg-green-500' : l.status === 'failed' ? 'bg-red-500' : l.status === 'queued' ? 'bg-cyan-400' : l.status === 'processing' ? 'bg-navy-500 animate-pulse' : 'bg-slate-400'}`} />
                        <Badge tone={logStatusTone(l.status)}>{l.status}</Badge>
                      </span>
                    </td>
                    <td className="px-4 py-3"><Badge tone="neutral">{l.queue_status}</Badge></td>
                    <td className="px-4 py-3 text-xs text-slate-400" title={new Date(l.created_at).toLocaleString()}>{formatRelative(l.created_at)}</td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1">
                        <button className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-brand-teal/10 hover:text-brand-teal-dark" title="View email" onClick={() => setViewing(l)}>
                          <Eye size={15} />
                        </button>
                        {l.lead_id ? (
                          <Link to="/leads" className="inline-flex items-center gap-1 rounded-lg px-2 py-1 font-display text-xs font-bold text-brand-teal-dark transition-colors hover:bg-brand-teal/10" title={`Linked to lead #${l.lead_id}`}>
                            <UserPlus size={12} /> Lead
                          </Link>
                        ) : l.recipient_email ? (
                          <Button variant="ghost" className="!px-2 !py-1 text-xs" disabled={convertMutation.isPending} onClick={() => convertMutation.mutate(l.id)}>
                            <UserPlus size={12} /> {convertMutation.isPending ? 'Creating…' : 'Lead'}
                          </Button>
                        ) : null}
                        {l.status === 'failed' && (
                          <Button variant="ghost" className="!px-2 !py-1 text-xs" disabled={retryMutation.isPending} onClick={() => retryMutation.mutate(l.id)}>
                            <RefreshCcw size={12} /> Retry
                          </Button>
                        )}
                        <Button variant="ghost" className="!px-2 !py-1 text-xs" disabled={resendMutation.isPending} onClick={() => resendMutation.mutate(l.id)}>
                          <Send size={12} /> Resend
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
                {items.length === 0 && (
                  <tr><td colSpan={7}><EmptyState message={logs.data?.total ? 'No matching emails' : 'No emails sent yet'} /></td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {totalPages > 1 && items.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-slate-50/60 px-4 py-3">
            <span className="text-sm text-slate-500">
              Showing <span className="font-semibold text-navy-900">{(page - 1) * LOG_PAGE_SIZE + 1}–{Math.min(page * LOG_PAGE_SIZE, logs.data?.total ?? 0)}</span>{' '}
              of <span className="font-semibold text-navy-900">{(logs.data?.total ?? 0).toLocaleString()}</span>
            </span>
            <div className="flex items-center gap-1">
              <Button variant="ghost" icon={<ChevronLeft size={16} />} disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>Prev</Button>
              <span className="min-w-[80px] text-center font-display text-xs font-bold tracking-widest text-slate-500 uppercase">Page {page} / {totalPages}</span>
              <Button variant="ghost" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page >= totalPages}>Next <ChevronRight size={16} /></Button>
            </div>
          </div>
        )}
      </Panel>

      {viewing && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-navy-900/60 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          onClick={() => setViewing(null)}
        >
          <div
            className="scroll-fade max-h-[90vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h3 className="flex items-center gap-2 font-display text-base font-bold text-navy-900">
                  <Mail size={16} className="text-brand-teal" /> {viewing.subject}
                </h3>
                <p className="mt-1 text-sm text-slate-500">To {viewing.recipient_email ?? '—'}</p>
              </div>
              <button className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700" title="Close" onClick={() => setViewing(null)}>
                <X size={18} />
              </button>
            </div>

            <div className="mb-4 flex flex-wrap gap-2">
              <Badge tone={logStatusTone(viewing.status)}>{viewing.status}</Badge>
              <Badge tone="neutral">{viewing.queue_status}</Badge>
              <Badge tone="neutral">{viewing.email_type}</Badge>
              {viewing.replied_at && <Badge tone="green">Replied</Badge>}
              {viewing.lead_id && <Badge tone="navy">Lead #{viewing.lead_id}</Badge>}
              <span className="text-xs text-slate-400" title={new Date(viewing.created_at).toLocaleString()}>{formatRelative(viewing.created_at)}</span>
            </div>

            {viewing.error_message && (
              <div className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-600">{viewing.error_message}</div>
            )}

            <div className="overflow-hidden rounded-xl border border-slate-200">
              <div className="border-b border-slate-200 bg-slate-50 px-4 py-2 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">Body</div>
              {viewing.body.includes('<') ? (
                <div className="email-body p-6" dangerouslySetInnerHTML={{ __html: viewing.body }} />
              ) : (
                <pre className="whitespace-pre-wrap p-6 text-sm text-slate-700">{viewing.body}</pre>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function SettingsTab() {
  const queryClient = useQueryClient()
  const settings = useQuery({ queryKey: ['email-settings'], queryFn: emailApi.settings })

  const [form, setForm] = useState({
    smtp_host: '',
    smtp_port: 587,
    smtp_username: '',
    smtp_password: '',
    smtp_use_tls: true,
    smtp_mail_from: '',
    app_base_url: '',
  })
  const [testEmail, setTestEmail] = useState('')
  const [loaded, setLoaded] = useState(false)

  if (settings.data && !loaded) {
    setForm({
      smtp_host: settings.data.smtp_host,
      smtp_port: settings.data.smtp_port,
      smtp_username: settings.data.smtp_username,
      smtp_password: '',
      smtp_use_tls: settings.data.smtp_use_tls,
      smtp_mail_from: settings.data.smtp_mail_from,
      app_base_url: settings.data.app_base_url,
    })
    setLoaded(true)
  }

  const saveMutation = useMutation({
    mutationFn: () => emailApi.updateSettings({
      smtp_host: form.smtp_host || null,
      smtp_port: form.smtp_port,
      smtp_username: form.smtp_username || null,
      smtp_password: form.smtp_password || null,
      smtp_use_tls: form.smtp_use_tls,
      smtp_mail_from: form.smtp_mail_from || null,
      app_base_url: form.app_base_url || null,
    }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-settings'] })
    },
  })

  const testMutation = useMutation({
    mutationFn: () => emailApi.testSmtp(testEmail),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
      invalidateLeadViews(queryClient)
    },
  })

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <Panel className="scroll-fade">
        <h2 className="mb-4 flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
          <Settings size={15} className="text-brand-teal" /> SMTP Settings
        </h2>
        {settings.isLoading ? <Spinner label="Loading settings" /> : (
          <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); saveMutation.mutate() }}>
            <Field label="SMTP Host">
              <input className={inputCls} value={form.smtp_host} onChange={(e) => setForm((f) => ({ ...f, smtp_host: e.target.value }))} placeholder="smtp.gmail.com" />
            </Field>
            <div className="grid grid-cols-2 gap-4">
              <Field label="Port">
                <input className={inputCls} type="number" value={form.smtp_port} onChange={(e) => setForm((f) => ({ ...f, smtp_port: Number(e.target.value) }))} />
              </Field>
              <Field label="Use TLS">
                <select className={selectCls} value={String(form.smtp_use_tls)} onChange={(e) => setForm((f) => ({ ...f, smtp_use_tls: e.target.value === 'true' }))}>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </select>
              </Field>
            </div>
            <Field label="Username">
              <input className={inputCls} value={form.smtp_username} onChange={(e) => setForm((f) => ({ ...f, smtp_username: e.target.value }))} />
            </Field>
            <Field label="Password">
              <input className={inputCls} type="password" value={form.smtp_password} onChange={(e) => setForm((f) => ({ ...f, smtp_password: e.target.value }))} placeholder={settings.data?.smtp_password_set ? '(set)' : ''} />
            </Field>
            <Field label="Mail From">
              <input className={inputCls} value={form.smtp_mail_from} onChange={(e) => setForm((f) => ({ ...f, smtp_mail_from: e.target.value }))} placeholder="noreply@ambifo.com" />
            </Field>
            <Field label="App Base URL">
              <input className={inputCls} value={form.app_base_url} onChange={(e) => setForm((f) => ({ ...f, app_base_url: e.target.value }))} placeholder="http://127.0.0.1:8000" />
            </Field>
            <Button type="submit" disabled={saveMutation.isPending}>{saveMutation.isPending ? 'Saving…' : 'Save settings'}</Button>
          </form>
        )}
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.1s' }}>
        <h2 className="mb-4 flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
          <Send size={15} className="text-brand-teal" /> Test SMTP
        </h2>
        <div className="flex flex-col gap-4">
          <Field label="Send test to">
            <input className={inputCls} type="email" value={testEmail} onChange={(e) => setTestEmail(e.target.value)} placeholder="your@email.com" />
          </Field>
          <Button disabled={testMutation.isPending || !testEmail} onClick={() => testMutation.mutate()}>
            {testMutation.isPending ? 'Sending…' : 'Send test email'}
          </Button>
          {testMutation.data && (
            <div className={`rounded-xl border p-4 text-sm ${testMutation.data.ok ? 'border-green-200 bg-green-50 text-green-700' : 'border-red-200 bg-red-50 text-red-600'}`}>
              {testMutation.data.ok ? `Sent successfully (${testMutation.data.status})` : `Failed: ${testMutation.data.error}`}
            </div>
          )}
        </div>
      </Panel>
    </div>
  )
}

function csvExecutionStatus(execution: EmailCsvExecution): { label: string; tone: 'neutral' | 'cyan' | 'green' | 'coral' } {
  const scheduledTime = execution.scheduled_at ? new Date(execution.scheduled_at).getTime() : null
  if (scheduledTime !== null && scheduledTime > Date.now() && (execution.pending ?? 0) > 0) {
    return { label: 'Scheduled', tone: 'neutral' }
  }
  if ((execution.pending ?? 0) > 0) return { label: 'Sending', tone: 'cyan' }
  if (execution.failed_rows > 0) return { label: 'Completed with errors', tone: 'coral' }
  if (execution.sent_rows > 0) return { label: 'Completed', tone: 'green' }
  if (execution.total_rows > 0) return { label: 'No sends', tone: 'neutral' }
  return { label: 'Empty', tone: 'neutral' }
}

function csvRefetchInterval(execution: EmailCsvExecution): number | false {
  if ((execution.pending ?? 0) <= 0) return false
  const scheduledTime = execution.scheduled_at ? new Date(execution.scheduled_at).getTime() : null
  return scheduledTime !== null && scheduledTime > Date.now() ? 15000 : 1200
}

function CsvBulkTab() {
  const queryClient = useQueryClient()
  const templates = useQuery({ queryKey: ['email-templates'], queryFn: emailApi.templates })
  const fileRef = useRef<HTMLInputElement>(null)
  const [templateId, setTemplateId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [scheduleAt, setScheduleAt] = useState('')
  const [result, setResult] = useState<EmailCsvResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [downloading, setDownloading] = useState<string | null>(null)

  const uploadMutation = useMutation({
    mutationFn: (scheduledAt?: string) => emailApi.bulkCsv(file!, Number(templateId), scheduledAt),
    onSuccess: (res) => {
      setResult(res)
      setScheduleAt('')
      setError(null)
      queryClient.invalidateQueries({ queryKey: ['email-logs'] })
      queryClient.invalidateQueries({ queryKey: ['email-log-stats'] })
      queryClient.invalidateQueries({ queryKey: ['email-csv-executions'] })
      invalidateLeadViews(queryClient)
    },
    onError: (e) => setError(e instanceof Error ? e.message : 'Upload failed'),
  })

  const currentExecution = useQuery({
    queryKey: ['email-csv-execution', result?.execution_id],
    queryFn: () => emailApi.csvExecution(result!.execution_id),
    enabled: result !== null,
    refetchInterval: (query) => (query.state.data ? csvRefetchInterval(query.state.data) : false),
  })

  const history = useQuery({
    queryKey: ['email-csv-executions'],
    queryFn: emailApi.csvExecutions,
    refetchInterval: (query) => {
      const active = (query.state.data ?? []).filter((execution) => (execution.pending ?? 0) > 0)
      if (active.length === 0) return false
      return active.some((execution) => csvRefetchInterval(execution) === 1200) ? 1200 : 15000
    },
  })

  const csvExecutionComplete = result !== null && !!currentExecution.data && (currentExecution.data.pending ?? 0) === 0

  useEffect(() => {
    if (!csvExecutionComplete) return
    invalidateLeadViews(queryClient)
    queryClient.invalidateQueries({ queryKey: ['email-csv-executions'] })
  }, [csvExecutionComplete, queryClient])

  function resetAll() {
    setFile(null)
    setScheduleAt('')
    setResult(null)
    setError(null)
    if (fileRef.current) fileRef.current.value = ''
  }

  function startUpload(mode: 'now' | 'schedule') {
    let scheduledAt: string | undefined
    if (mode === 'schedule') {
      if (!scheduleAt) {
        setError('Choose a date and time before scheduling this CSV.')
        return
      }
      const scheduledTime = new Date(scheduleAt).getTime()
      if (Number.isNaN(scheduledTime) || scheduledTime <= Date.now()) {
        setError('Scheduled time must be in the future.')
        return
      }
      scheduledAt = new Date(scheduledTime).toISOString()
    }
    setError(null)
    uploadMutation.mutate(scheduledAt)
  }

  function templateName(id: number | null) {
    if (id == null) return '—'
    return templates.data?.find((template) => template.id === id)?.name ?? `Template #${id}`
  }

  async function downloadExecution(execution: EmailCsvExecution, kind: 'success' | 'bad') {
    setDownloading(`${execution.id}:${kind}`)
    try {
      const blob = await emailApi.csvExecutionDownload(execution.id, kind)
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `${execution.uploaded_filename.replace(/\.[^.]+$/, '')}_${kind}.csv`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Download failed')
    } finally {
      setDownloading(null)
    }
  }

  const ready = !!templateId && !!file
  const live = currentExecution.data
  const liveTotal = live?.total_rows ?? result?.total_rows ?? 0
  const liveSent = live?.sent_rows ?? 0
  const liveFailed = live?.failed_rows ?? 0
  const livePending = live?.pending ?? result?.queued ?? 0
  const liveInvalid = live?.invalid_rows ?? result?.invalid_rows ?? 0
  const liveUnsub = live?.unsubscribed_rows ?? result?.unsubscribed_rows ?? 0
  const liveScheduledAt = live?.scheduled_at ?? result?.scheduled_at ?? null
  const liveStatus = live
    ? csvExecutionStatus(live)
    : liveScheduledAt
      ? { label: 'Scheduled', tone: 'neutral' as const }
      : { label: 'Queued', tone: 'cyan' as const }
  const processed = liveSent + liveFailed + liveUnsub
  const sendable = liveTotal - liveInvalid
  const progress = sendable > 0 ? Math.min(100, Math.round((processed / sendable) * 100)) : 0
  const recentExecutions = history.data?.slice(0, 10) ?? []

  return (
    <div className="space-y-5">
      <Panel className="scroll-fade">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div className="flex items-center gap-2.5">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-gradient-to-br from-brand-teal to-brand-teal-dark text-white">
              <FileSpreadsheet size={15} />
            </span>
            <div>
              <h2 className="font-display text-sm font-bold text-navy-900">CSV Bulk Send</h2>
              <p className="text-xs text-slate-500">Upload a contact list and push every row through SMTP about one every 2 seconds, retrying failed sends up to 3 times (3s/5s backoff).</p>
            </div>
          </div>
          <Badge tone={file ? 'green' : 'neutral'}>{file ? `${file.name}` : 'No file selected'}</Badge>
        </div>

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_300px]">
          <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4">
            <div className="mb-2.5 flex items-center gap-2">
              <span className="rounded-lg bg-brand-teal/10 px-2 py-0.5 font-display text-[11px] font-bold tracking-wider text-brand-teal-dark uppercase">Step 1 · File</span>
            </div>

            <input ref={fileRef} type="file" accept=".csv,.txt" className="hidden" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setResult(null); setError(null) }} />

            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className={`group flex flex-1 items-center justify-center gap-3 rounded-2xl border-2 border-dashed px-4 py-5 text-center transition-colors ${file ? 'border-green-300 bg-green-50/50 hover:border-green-400' : 'border-slate-200 bg-slate-50/70 hover:border-brand-teal hover:bg-brand-teal/[0.04]'}`}
            >
              {file ? (
                <>
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-green-500 text-white"><Check size={18} /></span>
                  <div className="min-w-0 text-left">
                    <div className="truncate font-display text-sm font-bold text-navy-900">{file.name}</div>
                    <div className="text-xs text-slate-500">{(file.size / 1024).toFixed(1)} KB · click to change</div>
                  </div>
                </>
              ) : (
                <>
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white text-brand-teal-dark shadow-sm ring-1 ring-slate-200 transition-transform group-hover:scale-105">
                    <FileSpreadsheet size={18} />
                  </span>
                  <div className="text-left">
                    <div className="font-display text-sm font-bold text-navy-900">Choose a CSV file</div>
                    <div className="text-xs text-slate-500">.csv, .txt (UTF-8)</div>
                  </div>
                </>
              )}
            </button>

            {file && (
              <button className="mt-2 self-start text-xs font-semibold text-red-500 hover:underline" onClick={resetAll}>
                Remove file
              </button>
            )}
          </div>

          <div className="flex flex-col rounded-2xl border border-slate-200 bg-white p-4">
            <div className="mb-2.5 flex items-center gap-2">
              <span className="rounded-lg bg-brand-teal/10 px-2 py-0.5 font-display text-[11px] font-bold tracking-wider text-brand-teal-dark uppercase">Step 2 · Send</span>
            </div>

            <Field label="Template">
              <select className={selectCls} value={templateId} onChange={(e) => setTemplateId(e.target.value)}>
                <option value="">— select —</option>
                {templates.data?.filter((t) => t.is_active).map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </Field>

            <Field label="Schedule for later">
              <input
                className={inputCls}
                type="datetime-local"
                step="1"
                value={scheduleAt}
                onChange={(event) => { setScheduleAt(event.target.value); setError(null) }}
              />
              <p className="mt-1 flex items-center gap-1 text-[11px] text-slate-400">
                <Clock size={11} /> Pick a date and time, then press Schedule. Uses your local timezone.
              </p>
            </Field>

            <div className="mt-auto grid grid-cols-1 gap-2 sm:grid-cols-2">
              <Button
                disabled={!ready || uploadMutation.isPending}
                icon={<Send size={15} />}
                onClick={() => startUpload('now')}
              >
                {uploadMutation.isPending ? 'Uploading…' : 'Send now'}
              </Button>
              <Button
                variant="outline"
                disabled={!ready || !scheduleAt || uploadMutation.isPending}
                icon={<Clock size={15} />}
                onClick={() => startUpload('schedule')}
              >
                {uploadMutation.isPending ? 'Uploading…' : 'Schedule'}
              </Button>
            </div>
          </div>
        </div>

        {error && <div className="mt-3 rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-600">⚠ {error}</div>}

        {result && (
          <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-display text-sm font-bold text-navy-900">Run #{result.execution_id}</div>
                <div className="text-xs text-slate-500">
                  {liveScheduledAt
                    ? `Scheduled for ${new Date(liveScheduledAt).toLocaleString()} · ${liveTotal} rows ready`
                    : `${liveTotal} rows · updates live while the worker sends`}
                </div>
              </div>
              <Badge tone={liveStatus.tone}>{liveStatus.label}</Badge>
            </div>

            <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
              <div className="rounded-xl border border-green-200 bg-green-50 px-3 py-2 text-green-700">
                <div className="font-display text-xl font-extrabold">{liveSent}</div>
                <div className="text-[10px] font-bold tracking-wider uppercase opacity-70">Sent</div>
              </div>
              <div className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-red-600">
                <div className="font-display text-xl font-extrabold">{liveFailed}</div>
                <div className="text-[10px] font-bold tracking-wider uppercase opacity-70">Failed</div>
              </div>
              <div className="rounded-xl border border-cyan-200 bg-cyan-50 px-3 py-2 text-cyan-700">
                <div className="font-display text-xl font-extrabold">{livePending}</div>
                <div className="text-[10px] font-bold tracking-wider uppercase opacity-70">Pending</div>
              </div>
              <div className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-slate-600">
                <div className="font-display text-xl font-extrabold">{liveUnsub}</div>
                <div className="text-[10px] font-bold tracking-wider uppercase opacity-70">Skipped</div>
              </div>
              <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-amber-700">
                <div className="font-display text-xl font-extrabold">{liveInvalid}</div>
                <div className="text-[10px] font-bold tracking-wider uppercase opacity-70">Invalid</div>
              </div>
            </div>

            <div className="mt-3">
              <div className="h-2 overflow-hidden rounded-full bg-slate-200">
                <div className="h-full rounded-full bg-gradient-to-r from-brand-teal to-brand-teal-dark transition-all" style={{ width: `${progress}%` }} />
              </div>
              <div className="mt-1 flex flex-wrap justify-between gap-2 text-[11px] text-slate-400">
                <span>{progress}% processed</span>
                <span>{liveSent + liveFailed + liveUnsub}/{sendable > 0 ? sendable : liveTotal} sendable rows finished</span>
              </div>
            </div>

            {result.errors?.length > 0 && (
              <ul className="mt-2 max-h-24 list-inside list-disc space-y-0.5 overflow-y-auto text-xs text-red-600">{result.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
            )}
          </div>
        )}

        {!file && !result && (
          <p className="mt-3 flex items-center gap-1.5 text-xs text-slate-400">
            <AlertTriangle size={13} /> Pick your CSV and hit Send — we push each row through SMTP automatically.
          </p>
        )}
      </Panel>

      <Panel className="scroll-fade" style={{ animationDelay: '0.1s' }}>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
            <Clock size={15} className="text-brand-teal" /> Recent CSV runs
          </h2>
          <Button
            variant="ghost"
            icon={<RefreshCcw size={14} />}
            disabled={history.isFetching}
            onClick={() => {
              queryClient.invalidateQueries({ queryKey: ['email-csv-executions'] })
              if (result) queryClient.invalidateQueries({ queryKey: ['email-csv-execution', result.execution_id] })
            }}
          >
            Refresh
          </Button>
        </div>

        {history.isLoading ? <Spinner label="Loading CSV runs" /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/80 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                  <th className="px-4 py-3">File</th>
                  <th className="px-4 py-3">Template</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Rows</th>
                  <th className="px-4 py-3 text-right">Sent</th>
                  <th className="px-4 py-3 text-right">Failed</th>
                  <th className="px-4 py-3 text-right">Pending</th>
                  <th className="px-4 py-3">Timing</th>
                  <th className="px-4 py-3 text-right">Logs</th>
                </tr>
              </thead>
              <tbody>
                {recentExecutions.map((execution) => {
                  const status = csvExecutionStatus(execution)
                  return (
                    <tr key={execution.id} className="border-b border-slate-50 last:border-0 hover:bg-brand-teal/[0.04]">
                      <td className="max-w-[220px] truncate px-4 py-3 font-semibold text-navy-900" title={execution.uploaded_filename}>{execution.uploaded_filename}</td>
                      <td className="max-w-[180px] truncate px-4 py-3 text-slate-600" title={templateName(execution.template_id)}>{templateName(execution.template_id)}</td>
                      <td className="px-4 py-3"><Badge tone={status.tone}>{status.label}</Badge></td>
                      <td className="px-4 py-3 text-right font-display font-bold text-navy-900">{execution.total_rows.toLocaleString()}</td>
                      <td className="px-4 py-3 text-right text-green-700">{execution.sent_rows.toLocaleString()}</td>
                      <td className={`px-4 py-3 text-right ${execution.failed_rows > 0 ? 'text-red-600' : 'text-slate-400'}`}>{execution.failed_rows.toLocaleString()}</td>
                      <td className="px-4 py-3 text-right text-slate-500">{(execution.pending ?? 0).toLocaleString()}</td>
                      <td className="px-4 py-3 text-xs text-slate-400">
                        <div title={new Date(execution.created_at).toLocaleString()}>{formatRelative(execution.created_at)}</div>
                        {execution.scheduled_at && (
                          <div className="text-[10px] text-amber-600" title={new Date(execution.scheduled_at).toLocaleString()}>
                            Scheduled {new Date(execution.scheduled_at).toLocaleString()}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1">
                          <button
                            type="button"
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-brand-teal/10 hover:text-brand-teal-dark disabled:opacity-40"
                            title="Download success log"
                            disabled={downloading === `${execution.id}:success`}
                            onClick={() => void downloadExecution(execution, 'success')}
                          >
                            <Download size={14} />
                          </button>
                          <button
                            type="button"
                            className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-40"
                            title="Download bad rows"
                            disabled={downloading === `${execution.id}:bad`}
                            onClick={() => void downloadExecution(execution, 'bad')}
                          >
                            <AlertTriangle size={14} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
                {recentExecutions.length === 0 && (
                  <tr><td colSpan={9}><EmptyState message="No CSV runs yet" /></td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  )
}

function UnsubscribedTab() {
  const unsub = useQuery({ queryKey: ['email-unsubscribed'], queryFn: emailApi.unsubscribed })

  return (
    <Panel className="scroll-fade">
      <h2 className="mb-4 flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
        <UserMinus size={15} className="text-brand-teal" /> Unsubscribed ({unsub.data?.total ?? 0})
      </h2>
      {unsub.isLoading ? <Spinner label="Loading" /> : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/80 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                <th className="px-4 py-3">Email</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3 text-right">Date</th>
              </tr>
            </thead>
            <tbody>
              {unsub.data?.items.map((u) => (
                <tr key={u.id} className="border-b border-slate-50 last:border-0">
                  <td className="px-4 py-3 font-semibold text-navy-900">{u.email}</td>
                  <td className="px-4 py-3"><Badge tone="neutral">{u.source ?? '—'}</Badge></td>
                  <td className="px-4 py-3 text-right text-xs text-slate-400">{new Date(u.unsubscribed_at).toLocaleString()}</td>
                </tr>
              ))}
              {unsub.data?.items.length === 0 && <tr><td colSpan={3}><EmptyState message="No unsubscribed emails" /></td></tr>}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  )
}
