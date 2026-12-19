import { useEffect, useMemo, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Briefcase,
  CalendarDays,
  Download,
  Eye,
  FileText,
  Globe,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  Search,
  X,
} from 'lucide-react'
import { leadApi, webLeadApi } from '../api'
import type { Lead } from '../api/types'
import {
  Badge,
  Button,
  EmptyState,
  FilePreviewModal,
  inputCls,
  PageHead,
  Panel,
  Spinner,
} from '../components/ui'

type FormKey = 'contact' | 'newsletter' | 'career'
type SectionKey = FormKey | 'all'
type Tone = 'neutral' | 'teal' | 'cyan' | 'green' | 'coral' | 'navy'

type ResumeMeta = {
  filename: string
  stored_filename: string
  content_type: string
  size: number
}

type WebsiteRecord = {
  id: string
  lead: Lead
  form: FormKey
  submittedAt: string
  payload: Record<string, unknown>
  metadata: Record<string, unknown>
  name: string
  email: string
  detail: string
  resume: ResumeMeta | null
}

const FORM_LABELS: Record<FormKey, string> = {
  contact: 'Contact Us',
  newsletter: 'Newsletter',
  career: 'Career',
}

const FORM_TONES: Record<FormKey, Tone> = {
  contact: 'teal',
  newsletter: 'cyan',
  career: 'green',
}

const SECTIONS: { key: FormKey; label: string; icon: typeof Mail }[] = [
  { key: 'contact', label: 'Contact Us', icon: MessageSquare },
  { key: 'newsletter', label: 'Newsletter', icon: Mail },
  { key: 'career', label: 'Career', icon: Briefcase },
]

function asText(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function asObject(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

function parseResume(value: unknown): ResumeMeta | null {
  const resume = asObject(value)
  const stored_filename = asText(resume.stored_filename)
  if (!stored_filename) return null
  return {
    filename: asText(resume.filename) || stored_filename,
    stored_filename,
    content_type: asText(resume.content_type) || 'application/pdf',
    size: Number(resume.size) || 0,
  }
}

function parseRecords(leads: Lead[] | undefined): WebsiteRecord[] {
  const records: WebsiteRecord[] = []
  for (const lead of leads ?? []) {
    if (!lead.raw_payload) continue
    try {
      const parsed = JSON.parse(lead.raw_payload) as Record<string, unknown>
      const submissions = Array.isArray(parsed.submissions) ? parsed.submissions : []
      for (const item of submissions) {
        const submission = asObject(item)
        const form = asText(submission.form) as FormKey
        if (form !== 'contact' && form !== 'newsletter' && form !== 'career') continue
        const payload = asObject(submission.payload)
        const metadata = asObject(submission.metadata)
        const name =
          asText(payload.name) ||
          asText(payload.full_name) ||
          lead.lead_name ||
          lead.email ||
          `Lead #${lead.id}`
        const email = asText(payload.email) || lead.email || ''
        const detail =
          form === 'contact'
            ? asText(payload.subject) || asText(payload.message)
            : form === 'newsletter'
              ? asText(payload.interests) || 'Newsletter signup'
              : asText(payload.position) || asText(payload.department) || asText(payload.current_company)
        records.push({
          id: `${lead.id}-${form}-${asText(submission.submitted_at)}-${records.length}`,
          lead,
          form,
          submittedAt: asText(submission.submitted_at) || metadata.submitted_at || lead.created_at,
          payload,
          metadata,
          name,
          email,
          detail,
          resume: form === 'career' ? parseResume(payload.resume) : null,
        })
      }
    } catch {
      continue
    }
  }
  return records.sort((a, b) => b.submittedAt.localeCompare(a.submittedAt))
}

function formatDate(value: string): string {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString()
}

function formatSize(bytes: number): string {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

function displayValue(value: unknown): string {
  if (value === undefined || value === null) return '—'
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (Array.isArray(value)) return value.map(displayValue).join(', ')
  if (typeof value === 'object') {
    const object = asObject(value)
    return Object.entries(object)
      .map(([key, item]) => `${key}: ${displayValue(item)}`)
      .join(' · ')
  }
  return String(value)
}

function cleanLabel(key: string): string {
  return key.replace(/_/g, ' ').replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export default function WebsiteDataPage() {
  const [section, setSection] = useState<SectionKey>('contact')
  const [search, setSearch] = useState('')
  const [selected, setSelected] = useState<WebsiteRecord | null>(null)
  const [previewOpen, setPreviewOpen] = useState(false)
  const [resumeUrl, setResumeUrl] = useState<string | null>(null)
  const [resumeLoading, setResumeLoading] = useState(false)
  const [resumeError, setResumeError] = useState<string | null>(null)
  const resumeUrlRef = useRef<string | null>(null)

  const { data, isLoading, isError } = useQuery({
    queryKey: ['leads', 'website-data'],
    queryFn: () => leadApi.list({ source: 'website', limit: 1000 }),
  })

  const records = useMemo(() => parseRecords(data), [data])
  const counts = useMemo(
    () => ({
      all: records.length,
      contact: records.filter((record) => record.form === 'contact').length,
      newsletter: records.filter((record) => record.form === 'newsletter').length,
      career: records.filter((record) => record.form === 'career').length,
    }),
    [records],
  )

  const visibleRecords = useMemo(() => {
    const needle = search.trim().toLowerCase()
    return records.filter((record) => {
      if (section !== 'all' && record.form !== section) return false
      if (!needle) return true
      return [
        record.name,
        record.email,
        record.detail,
        FORM_LABELS[record.form],
        JSON.stringify(record.payload),
      ]
        .join(' ')
        .toLowerCase()
        .includes(needle)
    })
  }, [records, search, section])

  useEffect(
    () => () => {
      if (resumeUrlRef.current) URL.revokeObjectURL(resumeUrlRef.current)
    },
    [],
  )

  function storeResumeUrl(url: string | null) {
    if (resumeUrlRef.current) URL.revokeObjectURL(resumeUrlRef.current)
    resumeUrlRef.current = url
    setResumeUrl(url)
  }

  function closeDrawer() {
    setSelected(null)
    setPreviewOpen(false)
    setResumeError(null)
    setResumeLoading(false)
    storeResumeUrl(null)
  }

  async function loadResume(record: WebsiteRecord): Promise<string | null> {
    if (!record.resume) return null
    if (resumeUrl && selected?.resume?.stored_filename === record.resume.stored_filename) {
      return resumeUrl
    }
    setResumeLoading(true)
    setResumeError(null)
    try {
      const blob = await webLeadApi.resume(record.resume.stored_filename)
      const url = URL.createObjectURL(blob)
      storeResumeUrl(url)
      return url
    } catch (error) {
      setResumeError(error instanceof Error ? error.message : 'Could not load resume')
      return null
    } finally {
      setResumeLoading(false)
    }
  }

  async function openResume(record: WebsiteRecord) {
    setPreviewOpen(true)
    await loadResume(record)
  }

  async function downloadResume(record: WebsiteRecord) {
    const stored = record.resume?.stored_filename
    if (!stored) return
    try {
      const blob = await webLeadApi.resume(stored)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = record.resume?.filename || stored
      link.click()
      window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (error) {
      setResumeError(error instanceof Error ? error.message : 'Could not download resume')
    }
  }

  const cards = [
    { label: 'Total submissions', value: counts.all, icon: Globe, color: 'bg-navy-900/8 text-navy-800' },
    { label: 'Contact Us', value: counts.contact, icon: MessageSquare, color: 'bg-brand-teal/12 text-brand-teal-dark' },
    { label: 'Newsletter', value: counts.newsletter, icon: Mail, color: 'bg-brand-cyan/12 text-cyan-700' },
    { label: 'Career', value: counts.career, icon: Briefcase, color: 'bg-green-100 text-green-700' },
  ]

  return (
    <div>
      <PageHead
        title="Website Data"
        subtitle="Contact Us, newsletter signups, and career applications from your website"
      />

      <div className="stagger mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="group relative overflow-hidden rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-navy-900/10"
          >
            <div className="flex items-center justify-between">
              <span className="font-display text-xs font-bold tracking-widest text-slate-500 uppercase">
                {card.label}
              </span>
              <span className={`flex h-9 w-9 items-center justify-center rounded-xl ${card.color}`}>
                <card.icon size={17} />
              </span>
            </div>
            <div className="mt-3 font-display text-3xl font-bold text-navy-900">{card.value}</div>
            <div className="mt-1 text-xs text-slate-500">Received from website forms</div>
          </div>
        ))}
      </div>

      <div className="stagger mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1 rounded-2xl border border-slate-200 bg-white p-1 shadow-sm">
          {SECTIONS.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => setSection(item.key)}
              className={`flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 font-display text-xs font-bold transition-all ${
                section === item.key
                  ? 'bg-navy-900 text-white shadow-sm'
                  : 'text-slate-500 hover:bg-slate-100'
              }`}
            >
              <item.icon size={14} />
              {item.label}
              <span
                className={`rounded-full px-1.5 text-[10px] ${
                  section === item.key ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'
                }`}
              >
                {counts[item.key]}
              </span>
            </button>
          ))}
        </div>
        <div className="relative min-w-[240px] flex-1 sm:max-w-xs">
          <Search
            size={15}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
          <input
            className={`${inputCls} pl-9`}
            placeholder="Search name, email, form data…"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
        </div>
      </div>

      {errorMessage && (
        <div className="mb-4 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">
          {errorMessage}
        </div>
      )}

      {isError ? (
        <Panel>
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-red-600">
            Failed to load website data. Please try again.
          </div>
        </Panel>
      ) : isLoading ? (
        <Panel>
          <Spinner label="Loading website data" />
        </Panel>
      ) : (
        <Panel className="!p-0">
          <div className="flex items-center justify-between border-b border-slate-100 bg-gradient-to-r from-brand-teal/5 via-white to-white px-5 py-3">
            <span className="font-display text-xs font-bold tracking-widest text-slate-500 uppercase">
              {section === 'all' ? 'All submissions' : FORM_LABELS[section]}
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-teal/10 px-2.5 py-1 text-xs font-bold text-brand-teal-dark">
              {visibleRecords.length} shown
            </span>
          </div>
          {visibleRecords.length === 0 ? (
            <EmptyState message="No website submissions found" />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50/80 font-display text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                    <th className="px-5 py-3.5">Name</th>
                    <th className="px-5 py-3.5">Email</th>
                    <th className="px-5 py-3.5">
                      {section === 'newsletter'
                        ? 'Interests'
                        : section === 'career'
                          ? 'Position'
                          : 'Subject'}
                    </th>
                    {section === 'career' && <th className="px-5 py-3.5">Resume</th>}
                    <th className="px-5 py-3.5">Submitted</th>
                    <th className="px-5 py-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleRecords.map((record) => (
                    <tr
                      key={record.id}
                      onClick={() => setSelected(record)}
                      className="group cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-brand-teal/[0.04]"
                    >
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-teal to-brand-teal-dark font-display text-sm font-bold text-white shadow-sm">
                            {record.name.slice(0, 1).toUpperCase()}
                          </span>
                          <div className="min-w-0">
                            <div className="truncate font-semibold text-navy-900">{record.name}</div>
                            <div className="truncate text-xs text-slate-400">
                              {FORM_LABELS[record.form]}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="max-w-[240px] truncate text-slate-600">{record.email || '—'}</div>
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="max-w-[280px] truncate text-slate-600" title={record.detail}>
                          {record.detail || '—'}
                        </div>
                      </td>
                      {section === 'career' && (
                        <td className="px-5 py-3.5" onClick={(event) => event.stopPropagation()}>
                          {record.resume ? (
                            <button
                              type="button"
                              onClick={() => void openResume(record)}
                              className="inline-flex items-center gap-1.5 rounded-lg bg-brand-teal/10 px-2.5 py-1.5 text-xs font-bold text-brand-teal-dark transition-colors hover:bg-brand-teal/20"
                            >
                              <FileText size={14} /> PDF
                            </button>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                      )}
                      <td className="px-5 py-3.5">
                        <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
                          <CalendarDays size={13} />
                          {formatDate(record.submittedAt)}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right" onClick={(event) => event.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => setSelected(record)}
                          className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 font-display text-xs font-bold text-brand-teal-dark transition-colors hover:bg-brand-teal/10"
                        >
                          View <ArrowRight size={13} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>
      )}

      {selected && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <div className="absolute inset-0 bg-navy-900/50 backdrop-blur-sm" onClick={closeDrawer} />
          <aside className="scroll-fade relative flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-slate-200 bg-white shadow-2xl">
            <div className="flex items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
              <div className="flex min-w-0 items-center gap-3">
                <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-brand-teal to-brand-teal-dark font-display text-base font-bold text-white shadow-sm">
                  {selected.name.slice(0, 1).toUpperCase()}
                </span>
                <div className="min-w-0">
                  <h2 className="truncate font-display text-lg font-bold text-navy-900">
                    {selected.name}
                  </h2>
                  <p className="truncate text-sm text-slate-500">{selected.email || 'No email'}</p>
                </div>
              </div>
              <button
                className="shrink-0 rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-navy-900"
                title="Close"
                onClick={closeDrawer}
              >
                <X size={18} />
              </button>
            </div>

            <div className="flex-1 space-y-5 px-5 py-5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={FORM_TONES[selected.form]}>{FORM_LABELS[selected.form]}</Badge>
                <Badge tone="navy">{selected.lead.lead_status}</Badge>
                <span className="ml-auto text-xs text-slate-400">
                  {formatDate(selected.submittedAt)}
                </span>
              </div>

              {selected.resume && (
                <div className="rounded-xl border border-brand-teal/20 bg-brand-teal/[0.04] p-3">
                  <div className="flex items-start gap-3">
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-white text-brand-teal-dark shadow-sm">
                      <FileText size={18} />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-display text-sm font-bold text-navy-900">
                        {selected.resume.filename}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-500">
                        PDF resume · {formatSize(selected.resume.size)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <Button
                      variant="outline"
                      icon={<Eye size={15} />}
                      onClick={() => void openResume(selected)}
                      disabled={resumeLoading}
                    >
                      {resumeLoading ? 'Opening…' : 'Open PDF'}
                    </Button>
                    <Button
                      variant="ghost"
                      icon={<Download size={15} />}
                      onClick={() => void downloadResume(selected)}
                    >
                      Download
                    </Button>
                  </div>
                  {resumeError && (
                    <div className="mt-2 text-xs font-semibold text-red-600">{resumeError}</div>
                  )}
                </div>
              )}

              <div>
                <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">
                  Submitted information
                </div>
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {Object.entries(selected.payload)
                    .filter(([key]) => key !== 'resume')
                    .map(([key, value]) => (
                      <div
                        key={key}
                        className="min-w-0 rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5"
                      >
                        <div className="text-[10px] font-bold tracking-wide text-slate-400 uppercase">
                          {cleanLabel(key)}
                        </div>
                        <div className="mt-0.5 break-words text-sm font-semibold text-navy-900">
                          {displayValue(value)}
                        </div>
                      </div>
                    ))}
                </div>
              </div>

              <div>
                <div className="mb-1.5 font-display text-[11px] font-bold tracking-wide text-slate-400 uppercase">
                  Submission metadata
                </div>
                <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5 text-xs text-slate-600">
                  <div className="flex items-center gap-2">
                    <Globe size={13} className="text-slate-400" />
                    IP: {asText(selected.metadata.ip) || '—'}
                  </div>
                  <div className="flex items-start gap-2">
                    <Briefcase size={13} className="mt-0.5 shrink-0 text-slate-400" />
                    <span className="break-all">
                      Agent: {asText(selected.metadata.user_agent) || '—'}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Mail size={13} className="text-slate-400" />
                    Referer: {asText(selected.metadata.referer) || '—'}
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-xs text-slate-500">
                <div className="flex items-center gap-2">
                  <Phone size={13} className="text-slate-400" />
                  Lead #{selected.lead.id} · {FORM_LABELS[selected.form]}
                </div>
                <div className="mt-1 flex items-center gap-2">
                  <MapPin size={13} className="text-slate-400" />
                  {selected.lead.company || selected.lead.city || 'Captured from website form'}
                </div>
              </div>
            </div>

            <div className="mt-auto flex flex-wrap items-center gap-2 border-t border-slate-100 px-5 py-4">
              <Link
                to="/leads"
                className="inline-flex items-center gap-2 rounded-lg bg-navy-900 px-4 py-2 font-display text-sm font-bold text-white transition-colors hover:bg-navy-800"
              >
                Open in Leads <ArrowRight size={15} />
              </Link>
              <Button variant="ghost" onClick={closeDrawer}>
                Close
              </Button>
            </div>
          </aside>
        </div>
      )}

      <FilePreviewModal
        filename={selected?.resume?.filename || 'Resume.pdf'}
        blobUrl={resumeUrl ?? undefined}
        loading={resumeLoading}
        error={resumeError}
        downloadName={selected?.resume?.filename}
        onClose={() => setPreviewOpen(false)}
      />
    </div>
  )
}
