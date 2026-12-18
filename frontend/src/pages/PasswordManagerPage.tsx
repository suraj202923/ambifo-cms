import { useRef, useState, type ChangeEvent } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertTriangle,
  Boxes,
  CalendarClock,
  Copy,
  Download,
  Eye,
  EyeOff,
  FileUp,
  Globe,
  History,
  KeyRound,
  Landmark,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Share2,
  ShieldCheck,
  Sparkles,
  Timer,
  Trash2,
  Users,
  X,
} from 'lucide-react'
import { passwordApi } from '../api'
import {
  PASSWORD_CATEGORIES,
  passwordAuditLabels,
  passwordCategoryLabels,
  type PasswordCategory,
  type PasswordEntry,
  type PasswordPermission,
} from '../api/types'
import { useToast } from '../components/ToastProvider'
import {
  Badge,
  Button,
  EmptyState,
  Field,
  inputCls,
  PageHead,
  Panel,
  Spinner,
} from '../components/ui'

const categoryIcons = {
  aws_account: Globe,
  banking_account: Landmark,
  contact: Users,
  other: Boxes,
}

interface FormState {
  category: PasswordCategory
  title: string
  username: string
  password: string
  website: string
  tag: string
  notes: string
  rotation_days: number
  totp_secret: string
  clear_totp: boolean
}

interface GeneratorOptions {
  length: number
  upper: boolean
  lower: boolean
  digits: boolean
  symbols: boolean
}

const emptyForm = (category: PasswordCategory): FormState => ({
  category,
  title: '',
  username: '',
  password: '',
  website: '',
  tag: '',
  notes: '',
  rotation_days: 90,
  totp_secret: '',
  clear_totp: false,
})

function formatDate(value: string | null | undefined) {
  if (!value) return '—'
  return new Date(value).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function rotationBadge(entry: PasswordEntry) {
  if (entry.rotation_status === 'overdue') {
    return <Badge tone="coral">Overdue {Math.abs(entry.days_until_expiry ?? 0)}d</Badge>
  }
  if (entry.rotation_status === 'due_soon') {
    return <Badge tone="cyan">Due in {entry.days_until_expiry ?? 0}d</Badge>
  }
  return <Badge tone="green">Rotates in {entry.days_until_expiry ?? 0}d</Badge>
}

export default function PasswordManagerPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const fileInput = useRef<HTMLInputElement>(null)
  const [category, setCategory] = useState<PasswordCategory>('aws_account')
  const [search, setSearch] = useState('')
  const [tab, setTab] = useState<'vault' | 'audit'>('vault')
  const [auditAction, setAuditAction] = useState('all')
  const [form, setForm] = useState<FormState>(emptyForm('aws_account'))
  const [editing, setEditing] = useState<PasswordEntry | null>(null)
  const [showForm, setShowForm] = useState(false)
  const [revealed, setRevealed] = useState<Record<number, string>>({})
  const [totpCodes, setTotpCodes] = useState<Record<number, { code: string; seconds: number }>>({})
  const [shareEntry, setShareEntry] = useState<PasswordEntry | null>(null)
  const [shareOverrides, setShareOverrides] = useState<Record<number, PasswordPermission | 'none'>>({})
  const [generator, setGenerator] = useState<GeneratorOptions>({
    length: 20,
    upper: true,
    lower: true,
    digits: true,
    symbols: true,
  })

  const isAws = form.category === 'aws_account'

  const entriesQuery = useQuery({ queryKey: ['passwords'], queryFn: () => passwordApi.list() })
  const summaryQuery = useQuery({ queryKey: ['password-summary'], queryFn: () => passwordApi.summary() })
  const usersQuery = useQuery({ queryKey: ['password-users'], queryFn: () => passwordApi.users() })
  const auditQuery = useQuery({
    queryKey: ['password-audit'],
    queryFn: () => passwordApi.audit(),
    enabled: tab === 'audit',
  })
  const sharesQuery = useQuery({
    queryKey: ['password-shares', shareEntry?.id],
    queryFn: () => passwordApi.shares(shareEntry!.id),
    enabled: Boolean(shareEntry),
  })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['passwords'] })
    queryClient.invalidateQueries({ queryKey: ['password-summary'] })
    queryClient.invalidateQueries({ queryKey: ['password-audit'] })
    queryClient.invalidateQueries({ queryKey: ['password-shares'] })
  }

  const saveMutation = useMutation({
    mutationFn: () => {
      const payload = {
        category: form.category,
        title: form.title.trim(),
        username: form.username.trim() || null,
        website: form.website.trim() || null,
        tag: form.tag.trim() || null,
        notes: form.notes.trim() || null,
        rotation_days: form.rotation_days,
        totp_secret: form.totp_secret.trim() || undefined,
        clear_totp: form.clear_totp,
      }
      if (editing) {
        return passwordApi.update(editing.id, {
          ...payload,
          password: form.password || undefined,
        })
      }
      if (!form.password) throw new Error('Password is required')
      return passwordApi.create({ ...payload, password: form.password })
    },
    onSuccess: () => {
      invalidate()
      closeForm()
      showToast(editing ? 'Entry updated' : 'Entry saved')
    },
    onError: (error: Error) => showToast(error.message || 'Could not save entry', 'error'),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => passwordApi.remove(id),
    onSuccess: () => {
      invalidate()
      showToast('Entry deleted')
    },
    onError: (error: Error) => showToast(error.message || 'Could not delete entry', 'error'),
  })

  const revealMutation = useMutation({
    mutationFn: (id: number) => passwordApi.reveal(id),
    onSuccess: (result, id) => {
      setRevealed((current) => ({ ...current, [id]: result.password }))
      invalidate()
    },
  })

  const totpMutation = useMutation({
    mutationFn: (id: number) => passwordApi.totp(id),
    onSuccess: (result, id) => {
      setTotpCodes((current) => ({ ...current, [id]: { code: result.code, seconds: result.seconds_remaining } }))
      invalidate()
    },
    onError: (error: Error) => showToast(error.message || 'Could not generate 2FA code', 'error'),
  })

  const copyLogMutation = useMutation({ mutationFn: (id: number) => passwordApi.logCopy(id) })

  const shareMutation = useMutation({
    mutationFn: ({ id, shares }: { id: number; shares: Array<{ user_id: number; permission: PasswordPermission }> }) =>
      passwordApi.updateShares(id, shares),
    onSuccess: () => {
      invalidate()
      setShareEntry(null)
      setShareOverrides({})
      showToast('Sharing updated')
    },
    onError: (error: Error) => showToast(error.message || 'Could not update sharing', 'error'),
  })

  const generateMutation = useMutation({
    mutationFn: () => passwordApi.generate(generator),
    onSuccess: (result) => setForm((current) => ({ ...current, password: result.password })),
  })

  const totpSecretMutation = useMutation({
    mutationFn: () => passwordApi.generateTotpSecret(),
    onSuccess: (result) => setForm((current) => ({ ...current, totp_secret: result.secret, clear_totp: false })),
  })

  const importMutation = useMutation({
    mutationFn: (payload: unknown) => passwordApi.import(payload as { entries: unknown[] }),
    onSuccess: (result) => {
      invalidate()
      showToast(`Imported ${result.imported}, skipped ${result.skipped}`)
    },
    onError: (error: Error) => showToast(error.message || 'Could not import entries', 'error'),
  })

  const allEntries = entriesQuery.data ?? []
  const summary = summaryQuery.data
  const counts = PASSWORD_CATEGORIES.reduce<Record<PasswordCategory, number>>(
    (acc, key) => ({ ...acc, [key]: allEntries.filter((entry) => entry.category === key).length }),
    { aws_account: 0, banking_account: 0, contact: 0, other: 0 },
  )
  const term = search.trim().toLowerCase()
  const visibleEntries = allEntries.filter((entry) => {
    if (entry.category !== category) return false
    if (!term) return true
    return [entry.title, entry.username, entry.website, entry.tag, entry.notes]
      .filter(Boolean)
      .some((value) => value!.toLowerCase().includes(term))
  })
  const auditEntries = (auditQuery.data ?? []).filter(
    (event) => auditAction === 'all' || event.action === auditAction,
  )

  function closeForm() {
    setShowForm(false)
    setEditing(null)
    setForm(emptyForm(category))
  }

  function openCreate() {
    setEditing(null)
    setForm(emptyForm(category))
    setShowForm(true)
  }

  function openEdit(entry: PasswordEntry) {
    setEditing(entry)
    setForm({
      category: entry.category,
      title: entry.title,
      username: entry.username ?? '',
      password: '',
      website: entry.website ?? '',
      tag: entry.tag ?? '',
      notes: entry.notes ?? '',
      rotation_days: entry.rotation_days,
      totp_secret: '',
      clear_totp: false,
    })
    setRevealed((current) => {
      const copy = { ...current }
      delete copy[entry.id]
      return copy
    })
    setShowForm(true)
  }

  async function copyValue(value: string, label: string, entryId: number) {
    try {
      await navigator.clipboard.writeText(value)
      copyLogMutation.mutate(entryId)
      showToast(`${label} copied`)
    } catch {
      showToast('Clipboard is not available', 'error')
    }
  }

  async function reveal(entry: PasswordEntry) {
    if (revealed[entry.id]) {
      setRevealed((current) => {
        const copy = { ...current }
        delete copy[entry.id]
        return copy
      })
      return
    }
    revealMutation.mutate(entry.id)
  }

  async function handleExport() {
    try {
      const data = await passwordApi.export()
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `ambifo-vault-${new Date().toISOString().slice(0, 10)}.json`
      link.click()
      URL.revokeObjectURL(url)
      invalidate()
      showToast('Encrypted vault backup downloaded')
    } catch {
      showToast('Could not export vault', 'error')
    }
  }

  async function handleImportFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    try {
      const parsed = JSON.parse(await file.text())
      const payload = Array.isArray(parsed) ? { entries: parsed } : parsed
      if (!payload || !Array.isArray(payload.entries)) throw new Error('Invalid vault file')
      importMutation.mutate(payload)
    } catch (error) {
      showToast(error instanceof Error ? error.message : 'Invalid vault file', 'error')
    }
  }

  async function saveShares() {
    if (!shareEntry) return
    const existing = new Map((sharesQuery.data ?? []).map((share) => [share.user_id, share.permission]))
    const shares = (usersQuery.data ?? [])
      .filter((user) => user.id !== shareEntry.owner_id)
      .map((user) => ({
        user_id: user.id,
        permission: shareOverrides[user.id] ?? existing.get(user.id) ?? ('none' as const),
      }))
      .filter((share) => share.permission !== 'none') as Array<{
      user_id: number
      permission: PasswordPermission
    }>
    shareMutation.mutate({ id: shareEntry.id, shares })
  }

  return (
    <div>
      <PageHead
        title="Password Manager"
        subtitle="Team-aware credential vault with encrypted secrets, sharing, rotation, 2FA, and audit history"
        actions={
          <>
            <input
              ref={fileInput}
              type="file"
              accept="application/json,.json"
              className="hidden"
              onChange={handleImportFile}
            />
            <Button variant="ghost" icon={<FileUp size={16} />} onClick={() => fileInput.current?.click()}>
              Import
            </Button>
            <Button variant="outline" icon={<Download size={16} />} onClick={handleExport}>
              Export
            </Button>
            <Button icon={<Plus size={16} />} onClick={openCreate}>
              Add entry
            </Button>
          </>
        }
      />

      <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-5">
        {[
          { label: 'Total entries', value: summary?.total ?? allEntries.length, icon: KeyRound },
          { label: 'Due soon', value: summary?.due_soon ?? 0, icon: CalendarClock },
          { label: 'Overdue', value: summary?.overdue ?? 0, icon: AlertTriangle },
          { label: 'Shared', value: summary?.shared ?? 0, icon: Share2 },
          { label: '2FA enabled', value: summary?.totp_enabled ?? 0, icon: ShieldCheck },
        ].map((stat) => (
          <Panel key={stat.label} className="flex items-center gap-3 p-4">
            <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-teal/10 text-brand-teal-dark">
              <stat.icon size={18} />
            </span>
            <div>
              <div className="font-display text-xl font-bold text-navy-900">{stat.value}</div>
              <div className="text-xs text-slate-500">{stat.label}</div>
            </div>
          </Panel>
        ))}
      </div>

      <div className="mb-5 flex gap-2">
        {(['vault', 'audit'] as const).map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setTab(value)}
            className={`rounded-lg px-4 py-2 font-display text-sm font-bold transition-all ${
              tab === value
                ? 'bg-gradient-to-r from-brand-teal to-brand-teal-dark text-white shadow-lg shadow-brand-teal/20'
                : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
            }`}
          >
            {value === 'vault' ? 'Vault' : 'Audit trail'}
          </button>
        ))}
      </div>

      {tab === 'vault' ? (
        <>
          <Panel className="mb-6">
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              {PASSWORD_CATEGORIES.map((key) => {
                const Icon = categoryIcons[key]
                const active = key === category
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => {
                      setCategory(key)
                      if (!editing) setForm(emptyForm(key))
                    }}
                    className={`flex items-center gap-3 rounded-xl border p-4 text-left transition-all ${
                      active
                        ? 'border-brand-teal bg-brand-teal/10 shadow-sm'
                        : 'border-slate-200 hover:border-brand-teal/40 hover:bg-brand-teal/5'
                    }`}
                  >
                    <span
                      className={`flex h-10 w-10 items-center justify-center rounded-lg ${
                        active ? 'bg-brand-teal text-white' : 'bg-slate-100 text-slate-500'
                      }`}
                    >
                      <Icon size={18} />
                    </span>
                    <span className="min-w-0">
                      <span className="block truncate font-display text-sm font-bold text-navy-900">
                        {passwordCategoryLabels[key]}
                      </span>
                      <span className="text-xs text-slate-500">{counts[key]} entries</span>
                    </span>
                  </button>
                )
              })}
            </div>
          </Panel>

          {showForm && (
            <Panel className="mb-6 border-brand-teal/30">
              <div className="mb-4 flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
                  <KeyRound size={15} className="text-brand-teal" />
                  {editing ? 'Edit entry' : 'New entry'}
                </h2>
                <Button variant="ghost" onClick={closeForm} icon={<X size={15} />}>
                  Cancel
                </Button>
              </div>
              <form
                onSubmit={(event) => {
                  event.preventDefault()
                  saveMutation.mutate()
                }}
                className="grid grid-cols-1 gap-4 md:grid-cols-2"
              >
                <Field label="Category">
                  <select
                    className={inputCls}
                    value={form.category}
                    onChange={(event) =>
                      setForm({ ...form, category: event.target.value as PasswordCategory })
                    }
                  >
                    {PASSWORD_CATEGORIES.map((key) => (
                      <option key={key} value={key}>
                        {passwordCategoryLabels[key]}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label={isAws ? 'Service name' : 'Title'}>
                  <input
                    required
                    className={inputCls}
                    value={form.title}
                    onChange={(event) => setForm({ ...form, title: event.target.value })}
                    placeholder={isAws ? 'e.g. AWS Console' : 'e.g. Account name'}
                  />
                </Field>
                <Field label={isAws ? 'Login name' : 'Username / email / contact'}>
                  <input
                    required={isAws}
                    className={inputCls}
                    value={form.username}
                    onChange={(event) => setForm({ ...form, username: event.target.value })}
                    placeholder={isAws ? 'IAM user / account alias' : 'name@example.com'}
                  />
                </Field>
                <Field label={isAws ? 'Service URL' : 'Website / reference'}>
                  <input
                    required={isAws}
                    className={inputCls}
                    value={form.website}
                    onChange={(event) => setForm({ ...form, website: event.target.value })}
                    placeholder={isAws ? 'https://aws.amazon.com' : 'https://example.com'}
                  />
                </Field>
                <Field label="Tag">
                  <input
                    required={isAws}
                    className={inputCls}
                    value={form.tag}
                    onChange={(event) => setForm({ ...form, tag: event.target.value })}
                    placeholder="e.g. production, billing, client-name"
                  />
                </Field>
                <Field label="Rotation period (days)">
                  <input
                    type="number"
                    min={1}
                    max={3650}
                    className={inputCls}
                    value={form.rotation_days}
                    onChange={(event) => setForm({ ...form, rotation_days: Number(event.target.value) })}
                  />
                </Field>
                <Field label={editing ? 'Password (leave blank to keep current)' : 'Password'} className="md:col-span-2">
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      required={!editing}
                      className={`${inputCls} min-w-[220px] flex-1`}
                      value={form.password}
                      onChange={(event) => setForm({ ...form, password: event.target.value })}
                      placeholder={editing ? 'Unchanged' : 'Enter or generate a password'}
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      icon={<Sparkles size={15} />}
                      disabled={generateMutation.isPending}
                      onClick={() => generateMutation.mutate()}
                    >
                      Generate
                    </Button>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                    <label className="flex items-center gap-1">
                      Length
                      <input
                        type="number"
                        min={8}
                        max={128}
                        className="w-16 rounded border border-slate-200 px-2 py-1"
                        value={generator.length}
                        onChange={(event) =>
                          setGenerator({ ...generator, length: Number(event.target.value) })
                        }
                      />
                    </label>
                    {(['upper', 'lower', 'digits', 'symbols'] as const).map((key) => (
                      <label key={key} className="flex items-center gap-1 capitalize">
                        <input
                          type="checkbox"
                          checked={generator[key]}
                          onChange={(event) => setGenerator({ ...generator, [key]: event.target.checked })}
                        />
                        {key}
                      </label>
                    ))}
                  </div>
                </Field>
                <Field label="TOTP secret (2FA)" className="md:col-span-2">
                  <div className="flex flex-wrap gap-2">
                    <input
                      type="text"
                      className={`${inputCls} min-w-[220px] flex-1`}
                      value={form.totp_secret}
                      onChange={(event) =>
                        setForm({ ...form, totp_secret: event.target.value, clear_totp: false })
                      }
                      placeholder="Base32 secret, e.g. JBSWY3DPEHPK3PXP"
                    />
                    <Button
                      type="button"
                      variant="ghost"
                      icon={<RefreshCw size={15} />}
                      disabled={totpSecretMutation.isPending}
                      onClick={() => totpSecretMutation.mutate()}
                    >
                      New secret
                    </Button>
                    {editing && (
                      <label className="flex items-center gap-1 text-xs text-slate-500">
                        <input
                          type="checkbox"
                          checked={form.clear_totp}
                          onChange={(event) => setForm({ ...form, clear_totp: event.target.checked })}
                        />
                        Clear existing
                      </label>
                    )}
                  </div>
                </Field>
                <Field label="Notes" className="md:col-span-2">
                  <textarea
                    className={`${inputCls} min-h-[42px]`}
                    value={form.notes}
                    onChange={(event) => setForm({ ...form, notes: event.target.value })}
                    placeholder="Recovery codes, account aliases, or context for your team"
                  />
                </Field>
                <div className="md:col-span-2">
                  <Button type="submit" disabled={saveMutation.isPending}>
                    {saveMutation.isPending ? 'Saving…' : editing ? 'Save changes' : 'Add entry'}
                  </Button>
                </div>
              </form>
            </Panel>
          )}

          <Panel>
            <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
                {passwordCategoryLabels[category]}
              </h2>
              <div className="relative w-full max-w-xs">
                <Search
                  size={15}
                  className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  className={`${inputCls} pl-9`}
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Search entries"
                />
              </div>
            </div>

            {entriesQuery.isLoading ? (
              <Spinner label="Loading entries" />
            ) : visibleEntries.length === 0 ? (
              <EmptyState message={term ? 'No entries match your search' : `No ${passwordCategoryLabels[category].toLowerCase()} yet`} />
            ) : (
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {visibleEntries.map((entry) => (
                  <div key={entry.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-4">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <KeyRound size={15} className="shrink-0 text-brand-teal" />
                          <h3 className="truncate font-display text-sm font-bold text-navy-900">{entry.title}</h3>
                          {entry.tag && <Badge tone="teal">{entry.tag}</Badge>}
                          {rotationBadge(entry)}
                          {entry.has_totp && <Badge tone="cyan">2FA</Badge>}
                        </div>
                        <div className="mt-1 text-xs text-slate-500">
                          {entry.is_owner ? 'Owned by you' : `Shared by ${entry.shared_by ?? entry.owner_username ?? 'team'}`}
                          {' · '}Updated {formatDate(entry.updated_at)}
                        </div>
                        {entry.username && (
                          <button
                            type="button"
                            onClick={() => copyValue(entry.username!, entry.category === 'aws_account' ? 'Login name' : 'Username', entry.id)}
                            className="mt-1 block max-w-full truncate text-left text-xs text-slate-600 hover:text-brand-teal-dark"
                            title="Copy username"
                          >
                            {entry.username}
                          </button>
                        )}
                      </div>
                      <div className="flex shrink-0 items-center gap-1">
                        {entry.can_edit && (
                          <>
                            <button
                              type="button"
                              onClick={() => {
                                setShareEntry(entry)
                                setShareOverrides({})
                              }}
                              className="rounded-lg p-2 text-slate-400 hover:bg-white hover:text-brand-teal-dark"
                              title="Share entry"
                            >
                              <Share2 size={15} />
                            </button>
                            <button
                              type="button"
                              onClick={() => openEdit(entry)}
                              className="rounded-lg p-2 text-slate-400 hover:bg-white hover:text-brand-teal-dark"
                              title="Edit"
                            >
                              <Pencil size={15} />
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                if (window.confirm(`Delete "${entry.title}"? This is recorded in the audit trail.`)) {
                                  deleteMutation.mutate(entry.id)
                                }
                              }}
                              className="rounded-lg p-2 text-slate-400 hover:bg-white hover:text-red-600"
                              title="Delete"
                            >
                              <Trash2 size={15} />
                            </button>
                          </>
                        )}
                      </div>
                    </div>

                    <div className="mt-3 flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2">
                      <span className="min-w-0 flex-1 truncate font-mono text-xs text-slate-700">
                        {revealed[entry.id] ?? '••••••••••••'}
                      </span>
                      <button
                        type="button"
                        onClick={() => reveal(entry)}
                        className="rounded p-1 text-slate-400 hover:text-navy-900"
                        title={revealed[entry.id] ? 'Hide password' : 'Reveal password'}
                      >
                        {revealed[entry.id] ? <EyeOff size={15} /> : <Eye size={15} />}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          const value = revealed[entry.id]
                          if (value) copyValue(value, 'Password', entry.id)
                          else revealMutation.mutate(entry.id, { onSuccess: (result) => copyValue(result.password, 'Password', entry.id) })
                        }}
                        className="rounded p-1 text-slate-400 hover:text-navy-900"
                        title="Copy password"
                      >
                        <Copy size={15} />
                      </button>
                    </div>

                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                      {entry.has_totp && (
                        <button
                          type="button"
                          onClick={() => totpMutation.mutate(entry.id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-cyan-50 px-2 py-1 font-semibold text-cyan-700 hover:bg-cyan-100"
                        >
                          <Timer size={13} />
                          {totpCodes[entry.id]
                            ? `2FA ${totpCodes[entry.id].code} (${totpCodes[entry.id].seconds}s)`
                            : 'Show 2FA code'}
                        </button>
                      )}
                      {totpCodes[entry.id] && (
                        <button
                          type="button"
                          onClick={() => copyValue(totpCodes[entry.id].code, '2FA code', entry.id)}
                          className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-slate-500 hover:text-navy-900"
                        >
                          <Copy size={13} /> Copy code
                        </button>
                      )}
                      {entry.website && (
                        <a
                          href={entry.website}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex max-w-full items-center gap-1 truncate text-slate-500 hover:text-brand-teal-dark"
                        >
                          <Globe size={13} />
                          {entry.category === 'aws_account' ? 'Service URL' : 'Website'}
                        </a>
                      )}
                    </div>

                    {entry.notes && (
                      <p className="mt-2 whitespace-pre-wrap text-xs text-slate-500">{entry.notes}</p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </>
      ) : (
        <Panel>
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 font-display text-sm font-bold tracking-wide text-navy-900 uppercase">
              <History size={15} className="text-brand-teal" /> Recent activity
            </h2>
            <select
              className={`${inputCls} max-w-xs`}
              value={auditAction}
              onChange={(event) => setAuditAction(event.target.value)}
            >
              <option value="all">All actions</option>
              {Object.entries(passwordAuditLabels).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </div>
          {auditQuery.isLoading ? (
            <Spinner label="Loading audit trail" />
          ) : auditEntries.length === 0 ? (
            <EmptyState message="No activity recorded yet" />
          ) : (
            <div className="space-y-2">
              {auditEntries.map((event) => (
                <div
                  key={event.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <Badge tone={event.action === 'deleted' || event.action === 'revealed' ? 'coral' : 'teal'}>
                      {passwordAuditLabels[event.action] ?? event.action}
                    </Badge>
                    <div className="min-w-0">
                      <div className="truncate font-display text-sm font-semibold text-navy-900">
                        {event.entry_title}
                      </div>
                      <div className="text-xs text-slate-500">
                        {event.actor ?? 'system'}
                        {event.target ? ` → ${event.target}` : ''}
                        {event.detail ? ` · ${event.detail}` : ''}
                      </div>
                    </div>
                  </div>
                  <span className="shrink-0 text-xs text-slate-400">{formatDate(event.created_at)}</span>
                </div>
              ))}
            </div>
          )}
        </Panel>
      )}

      {shareEntry && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-navy-900/60 backdrop-blur-sm" onClick={() => setShareEntry(null)} />
          <div className="relative max-h-[85vh] w-full max-w-lg overflow-auto rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="font-display text-lg font-bold text-navy-900">Share “{shareEntry.title}”</h2>
              <button
                type="button"
                onClick={() => setShareEntry(null)}
                className="rounded-lg p-2 text-slate-400 hover:bg-slate-100"
              >
                <X size={18} />
              </button>
            </div>
            <p className="mb-4 text-xs text-slate-500">
              View lets teammates see metadata and generate 2FA codes. Edit also allows password changes and resharing.
            </p>
            {usersQuery.isLoading || sharesQuery.isLoading ? (
              <Spinner label="Loading teammates" />
            ) : (
              <div className="space-y-2">
                {(usersQuery.data ?? [])
                  .filter((user) => user.id !== shareEntry.owner_id)
                  .map((user) => {
                    const existing = (sharesQuery.data ?? []).find((share) => share.user_id === user.id)
                    const value = shareOverrides[user.id] ?? existing?.permission ?? 'none'
                    return (
                      <div key={user.id} className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 p-3">
                        <div className="min-w-0">
                          <div className="truncate font-display text-sm font-semibold text-navy-900">
                            {user.full_name || user.username}
                          </div>
                          <div className="truncate text-xs text-slate-500">{user.email}</div>
                        </div>
                        <select
                          className={`${inputCls} w-32`}
                          value={value}
                          onChange={(event) =>
                            setShareOverrides({
                              ...shareOverrides,
                              [user.id]: event.target.value as PasswordPermission | 'none',
                            })
                          }
                        >
                          <option value="none">No access</option>
                          <option value="view">View</option>
                          <option value="edit">Edit</option>
                        </select>
                      </div>
                    )
                  })}
              </div>
            )}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setShareEntry(null)}>
                Cancel
              </Button>
              <Button onClick={saveShares} disabled={shareMutation.isPending}>
                {shareMutation.isPending ? 'Saving…' : 'Save sharing'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
