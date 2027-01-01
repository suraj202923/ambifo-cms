import { useQuery } from '@tanstack/react-query'
import { billingApi } from '../../api'
import type { Invoice } from '../../api/types'
import { Badge, EmptyState, PageHead, Panel, PanelTitle, Spinner } from '../../components/ui'

type Tone = 'neutral' | 'teal' | 'cyan' | 'green' | 'coral' | 'navy'

function statusTone(status: string): Tone {
  const key = status.toLowerCase()
  if (key === 'paid') return 'green'
  if (key === 'sent' || key === 'issued') return 'cyan'
  if (key === 'overdue' || key === 'cancelled') return 'coral'
  if (key === 'draft') return 'neutral'
  return 'navy'
}

function money(amount: number) {
  return new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD' }).format(amount)
}

function fmtDate(value: string | null) {
  return value ? new Date(value).toLocaleDateString() : '—'
}

export function InvoiceTable({
  invoices,
  emptyMessage,
}: {
  invoices: Invoice[]
  emptyMessage: string
}) {
  if (invoices.length === 0) return <EmptyState message={emptyMessage} />
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200">
      <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
        <thead className="bg-slate-50">
          <tr className="text-xs font-bold uppercase tracking-wide text-slate-500">
            <th className="px-4 py-3">Invoice</th>
            <th className="px-4 py-3">Customer</th>
            <th className="px-4 py-3">Issued</th>
            <th className="px-4 py-3">Due</th>
            <th className="px-4 py-3">Subtotal</th>
            <th className="px-4 py-3">Tax</th>
            <th className="px-4 py-3">Total</th>
            <th className="px-4 py-3">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100 bg-white">
          {invoices.map((invoice) => (
            <tr key={invoice.id} className="hover:bg-slate-50/70">
              <td className="px-4 py-3 font-semibold text-navy-900">{invoice.number}</td>
              <td className="px-4 py-3 text-slate-700">{invoice.billing_customer_name ?? '—'}</td>
              <td className="px-4 py-3 text-slate-600">{fmtDate(invoice.issue_date)}</td>
              <td className="px-4 py-3 text-slate-600">{fmtDate(invoice.due_date)}</td>
              <td className="px-4 py-3 text-slate-700">{money(invoice.subtotal)}</td>
              <td className="px-4 py-3 text-slate-700">{money(invoice.tax)}</td>
              <td className="px-4 py-3 font-semibold text-navy-900">{money(invoice.total)}</td>
              <td className="px-4 py-3"><Badge tone={statusTone(invoice.status)}>{invoice.status}</Badge></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function useInvoices(status?: string) {
  return useQuery({
    queryKey: ['sales', 'invoices', status ?? 'all'],
    queryFn: () => billingApi.invoices(status ? { status } : undefined),
  })
}

export function InvoiceSection({
  title,
  emptyMessage,
  status,
}: {
  title: string
  emptyMessage: string
  status?: string
}) {
  const { data, isLoading, error } = useInvoices(status)
  return (
    <Panel>
      <PanelTitle>{title}</PanelTitle>
      {isLoading ? (
        <Spinner label="Loading invoices" />
      ) : error ? (
        <EmptyState message="Could not load invoices" />
      ) : (
        <InvoiceTable invoices={data ?? []} emptyMessage={emptyMessage} />
      )}
    </Panel>
  )
}

export default function InvoicePage() {
  return (
    <div>
      <PageHead title="Invoice" subtitle="Invoices issued to billing customers." />
      <InvoiceSection title="Invoices" emptyMessage="No invoices yet" />
    </div>
  )
}
