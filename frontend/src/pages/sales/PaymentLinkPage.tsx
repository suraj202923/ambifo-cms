import { EmptyState, PageHead, Panel, PanelTitle } from '../../components/ui'

export default function PaymentLinkPage() {
  return (
    <div>
      <PageHead title="Payment Link" subtitle="Shareable links for collecting payments." />
      <Panel>
        <PanelTitle>Payment Links</PanelTitle>
        <EmptyState message="No payment links yet" />
      </Panel>
    </div>
  )
}
