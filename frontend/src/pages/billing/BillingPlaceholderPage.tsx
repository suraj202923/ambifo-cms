import { Panel, PageHead } from "../../components/ui";

export function BillingPlaceholderPage({ title, note }: { title: string; note: string }) {
  return (
    <div className="space-y-4">
      <PageHead title={title} subtitle="Phase 1 foundation placeholder." />
      <Panel><p className="text-sm text-slate-600">{note}</p></Panel>
    </div>
  );
}
