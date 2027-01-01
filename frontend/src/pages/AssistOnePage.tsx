import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, Bot, Link2, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { assistoneApi, customerApi } from '../api'
import { Badge, Button, EmptyState, Field, PageHead, Panel, PanelTitle, Spinner, selectCls } from '../components/ui'

export default function AssistOnePage() {
  const qc = useQueryClient()
  const [customerId, setCustomerId] = useState('')
  const [status, setStatus] = useState('')
  const [error, setError] = useState<string | null>(null)

  const statusQuery = useQuery({ queryKey: ['assistone-status'], queryFn: () => assistoneApi.status() })
  const customers = useQuery({ queryKey: ['customers-for-assistone'], queryFn: () => customerApi.list() })
  const meetings = useQuery({ queryKey: ['assistone-meetings', status], queryFn: () => assistoneApi.listMeetings(status || undefined), enabled: !!statusQuery.data?.configured })

  const link = useMutation({
    mutationFn: (meetingId: string) => assistoneApi.linkMeeting(meetingId, Number(customerId)),
    onSuccess: () => { setError(null); qc.invalidateQueries({ queryKey: ['assistone-meetings'] }) },
    onError: (e) => setError(e instanceof Error ? e.message : 'Failed to link meeting'),
  })
  const connect = useMutation({
    mutationFn: () => assistoneApi.connect(),
    onSuccess: () => { setError(null); void statusQuery.refetch() },
    onError: (e) => setError(e instanceof Error ? e.message : 'Failed to connect CRM to AssistOne'),
  })

  const selectedCustomer = useMemo(() => customers.data?.find((c) => String(c.id) === customerId), [customers.data, customerId])

  return (
    <div>
      <PageHead
        title="AssistOne"
        subtitle="Connect CRM customers to AssistOne meetings and review sync status"
        actions={<Link to="/ai/generate" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-display text-xs font-bold text-slate-700 hover:bg-slate-50"><ArrowLeft size={14} /> Back to AI Assistant</Link>}
      />

      <Panel className="scroll-fade mb-6">
        <PanelTitle><Bot size={15} className="text-brand-teal" /> Integration status</PanelTitle>
        {statusQuery.isLoading ? <Spinner label="Checking AssistOne" /> : statusQuery.isError ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">Could not check AssistOne status.</div>
        ) : (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <Badge tone={statusQuery.data?.configured ? 'teal' : 'neutral'}>{statusQuery.data?.configured ? 'Configured' : 'Not configured'}</Badge>
            <span className="text-slate-500">CRM user: {statusQuery.data?.user_email}</span>
            {!statusQuery.data?.configured && <span className="text-slate-500">Set `ASSISTONE_API_URL`, `ASSISTONE_API_SIGNING_KEY`, and `ASSISTONE_SERVICE_SIGNING_KEY` in backend env.</span>}
          </div>
        )}
      </Panel>

      <Panel className="scroll-fade">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <div className="min-w-[260px] flex-1">
            <Field label="Link selected meeting to CRM customer">
              <select className={selectCls} value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
                <option value="">Select customer...</option>
                {(customers.data ?? []).map((c) => <option key={c.id} value={c.id}>{c.customer_name}{c.account_name ? ` (${c.account_name})` : ''}</option>)}
              </select>
            </Field>
          </div>
          <div className="w-[220px]">
            <Field label="Filter meetings">
              <select className={selectCls} value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">All statuses</option>
                {['DISCOVERED','CAPTURE_PENDING','READY_FOR_CAPTURE','TRANSCRIPT_READY','REVIEW_REQUIRED','APPROVED','CAPTURE_BLOCKED','CAPTURE_FAILED'].map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </Field>
          </div>
          <Button variant="outline" icon={<RefreshCw size={14} />} onClick={() => { void meetings.refetch(); void statusQuery.refetch() }}>Refresh</Button>
          <Button variant="primary" icon={<Link2 size={14} />} disabled={!statusQuery.data?.configured || connect.isPending} onClick={() => connect.mutate()}>{connect.isPending ? 'Connecting...' : 'Connect CRM user'}</Button>
        </div>
        {error && <div className="mb-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-600">{error}</div>}
        {!statusQuery.data?.configured ? (
          <EmptyState message="AssistOne integration is not configured yet." />
        ) : meetings.isLoading ? <Spinner label="Loading AssistOne meetings" /> : meetings.isError ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">Could not load meetings from AssistOne.</div>
        ) : !meetings.data?.length ? (
          <EmptyState message="No meetings found for this CRM user in AssistOne." />
        ) : (
          <div className="space-y-3">
            {meetings.data.map((m) => (
              <div key={m.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 p-4">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-display text-sm font-bold text-navy-900">{m.subject || 'Untitled meeting'}</span>
                    <Badge tone={m.status === 'APPROVED' ? 'teal' : 'neutral'}>{m.status}</Badge>
                    {m.crm_customer_id ? <Badge tone="teal">Linked #{m.crm_customer_id}</Badge> : <Badge tone="neutral">Unlinked</Badge>}
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {m.start_at ? new Date(m.start_at).toLocaleString() : 'No start time'} {m.blocked_code ? `• ${m.blocked_code}` : ''} {m.transcript_ready ? '• transcript ready' : ''}
                  </div>
                </div>
                <Button
                  variant="outline"
                  icon={<Link2 size={14} />}
                  disabled={!customerId || link.isPending}
                  onClick={() => { setError(null); link.mutate(m.id) }}
                >
                  {link.isPending ? 'Linking...' : selectedCustomer ? `Link to ${selectedCustomer.customer_name}` : 'Link to customer'}
                </Button>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  )
}
