import { PageHead } from '../../components/ui'
import { InvoiceSection } from './InvoicePage'

export default function PaymentReceivedPage() {
  return (
    <div>
      <PageHead title="Payment Received" subtitle="Paid invoices recorded in billing." />
      <InvoiceSection title="Received payments" emptyMessage="No payments received yet" status="paid" />
    </div>
  )
}
