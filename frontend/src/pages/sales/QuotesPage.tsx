import { EmptyState, PageHead, Panel, PanelTitle } from '../../components/ui'

export default function QuotesPage() {
  return (
    <div>
      <PageHead title="Quotes" subtitle="Create and track sales quotes." />
      <Panel>
        <PanelTitle>Quotes</PanelTitle>
        <EmptyState message="No quotes yet" />
      </Panel>
    </div>
  )
}
