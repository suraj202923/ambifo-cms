import { useQuery } from "@tanstack/react-query";
import { billingApi } from "../../api";
import { Badge, EmptyState, PageHead, Panel, Spinner } from "../../components/ui";

function money(v: number) { return new Intl.NumberFormat(undefined,{style:"currency",currency:"USD",maximumFractionDigits:2}).format(v||0); }

export default function BillingInvoicesPage() {
  const q = useQuery({ queryKey: ["billing-invoices"], queryFn: () => billingApi.invoices() });
  return (
    <div className="space-y-4">
      <PageHead title="Invoices" subtitle="Existing invoice records (read foundation). Full invoice engine comes in Phase 2." />
      <Panel className="p-0">
        {q.isLoading ? <Spinner label="Loading invoices..." /> : q.isError ? <div className="p-5 text-sm text-red-600">Could not load invoices.</div> : !q.data?.length ? <EmptyState message="No invoices yet." /> : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead><tr className="border-b border-slate-100 text-[11px] font-bold uppercase tracking-wide text-slate-400"><th className="px-5 py-3">Number</th><th className="px-5 py-3">Customer</th><th className="px-5 py-3">Issue</th><th className="px-5 py-3">Due</th><th className="px-5 py-3">Total</th><th className="px-5 py-3">Status</th></tr></thead>
              <tbody>{q.data.map((inv) => (
                <tr key={inv.id} className="border-b border-slate-50 last:border-0">
                  <td className="px-5 py-3 font-semibold text-navy-900">{inv.number}</td>
                  <td className="px-5 py-3 text-slate-600">{inv.billing_customer_name || "—"}</td>
                  <td className="px-5 py-3 text-slate-500">{inv.issue_date || "—"}</td>
                  <td className="px-5 py-3 text-slate-500">{inv.due_date || "—"}</td>
                  <td className="px-5 py-3 text-slate-700">{money(inv.total)}</td>
                  <td className="px-5 py-3"><Badge tone={inv.status === "paid" ? "green" : inv.status === "overdue" ? "coral" : "neutral"}>{inv.status}</Badge></td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
