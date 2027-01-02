import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight, Building2, CreditCard, FileText, ReceiptText, Repeat } from "lucide-react";
import { billingApi } from "../../api";
import { Badge, Button, EmptyState, PageHead, Panel, Spinner } from "../../components/ui";

function money(v: number) {
  return new Intl.NumberFormat(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 2 }).format(v || 0);
}

export default function BillingDashboardPage() {
  const stats = useQuery({ queryKey: ["billing-stats"], queryFn: billingApi.stats });
  const access = useQuery({ queryKey: ["billing-access"], queryFn: billingApi.billingAccess });
  const company = useQuery({ queryKey: ["billing-company-settings"], queryFn: billingApi.billingCompanySettings });

  if (stats.isLoading) return <Spinner label="Loading billing dashboard..." />;

  const s = stats.data;
  const cards = [
    { label: "Billing customers", value: s?.billing_customers ?? 0, icon: Building2 },
    { label: "Active subscriptions", value: s?.active_subscriptions ?? 0, icon: Repeat },
    { label: "Invoices", value: s?.invoices ?? 0, icon: ReceiptText },
    { label: "Outstanding", value: money(s?.outstanding_total ?? 0), icon: FileText },
    { label: "Paid", value: money(s?.paid_total ?? 0), icon: CreditCard },
  ];

  return (
    <div className="space-y-5">
      <PageHead
        title="Billing Dashboard"
        subtitle="Foundation view for billing operations. Full invoice/payment engines come in later phases."
        actions={access.data ? <Badge tone="navy">Role: {access.data.billing_role}</Badge> : null}
      />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {cards.map((c) => (
          <Panel key={c.label} className="p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="font-display text-[11px] font-bold uppercase tracking-wide text-slate-400">{c.label}</span>
              <c.icon size={16} className="text-brand-teal" />
            </div>
            <div className="mt-2 font-display text-2xl font-bold text-navy-900">{c.value}</div>
          </Panel>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel>
          <h2 className="font-display text-sm font-bold uppercase tracking-wide text-navy-900">Company billing settings</h2>
          <p className="mt-1 text-xs text-slate-500">Used by invoice/estimate foundations and numbering defaults.</p>
          {company.isLoading ? <Spinner label="Loading settings..." /> : company.data ? (
            <div className="mt-4 space-y-2 text-sm">
              <div><span className="text-slate-400">Company:</span> <span className="font-semibold text-slate-700">{company.data.company_name}</span></div>
              <div><span className="text-slate-400">Default currency:</span> {company.data.default_currency}</div>
              <div><span className="text-slate-400">Invoice prefix:</span> {company.data.invoice_prefix}</div>
              <div><span className="text-slate-400">GSTIN:</span> {company.data.gstin || "—"}</div>
            </div>
          ) : <EmptyState message="Company settings not configured yet." />}
          <div className="mt-4">
            <Link to="/billing/settings"><Button variant="outline" icon={<ArrowRight size={14} />}>Open settings</Button></Link>
          </div>
        </Panel>

        <Panel>
          <h2 className="font-display text-sm font-bold uppercase tracking-wide text-navy-900">Phase 1 foundation scope</h2>
          <ul className="mt-3 space-y-2 text-sm text-slate-600">
            <li>• Billing workspace/navigation and permissions foundation.</li>
            <li>• Company billing settings, currencies, exchange rates.</li>
            <li>• Audit log foundation for billing setting changes.</li>
            <li>• Existing customer/billing profile integration preserved.</li>
            <li>• Invoices/payments/recurring engines are Phase 2+.</li>
          </ul>
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/billing/customers"><Button variant="ghost">Billing customers</Button></Link>
            <Link to="/sales/invoice"><Button variant="ghost">Current invoices view</Button></Link>
          </div>
        </Panel>
      </div>
    </div>
  );
}
