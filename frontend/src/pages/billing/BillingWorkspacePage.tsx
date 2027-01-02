import { NavLink, Outlet } from "react-router-dom";
import { BadgeDollarSign, CreditCard, FileText, Landmark, ReceiptText, Repeat, Settings2 } from "lucide-react";
import { Badge } from "../../components/ui";

const ITEMS = [
  { to: "/billing", label: "Dashboard", icon: Landmark, end: true },
  { to: "/billing/customers", label: "Customers", icon: BadgeDollarSign, end: false },
  { to: "/billing/invoices", label: "Invoices", icon: ReceiptText, end: false },
  { to: "/billing/estimates", label: "Estimates", icon: FileText, end: false },
  { to: "/billing/payments", label: "Payments", icon: CreditCard, end: false },
  { to: "/billing/recurring", label: "Recurring", icon: Repeat, end: false },
  { to: "/billing/settings", label: "Settings", icon: Settings2, end: false },
];

export default function BillingWorkspacePage() {
  return (
    <div className="space-y-5">
      <section className="scroll-fade rounded-2xl border border-brand-teal/20 bg-gradient-to-br from-white via-white to-brand-teal/5 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-xl font-bold text-navy-900">Billing</h1>
            <p className="text-sm text-slate-500">Invoices, payments, estimates and billing settings foundation.</p>
          </div>
          <Badge tone="teal">Finance</Badge>
        </div>
        <nav className="mt-5 flex flex-wrap gap-2">
          {ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `inline-flex items-center gap-2 rounded-lg px-3 py-2 font-display text-sm font-semibold transition-colors ${
                  isActive ? "bg-navy-900 text-white shadow-sm" : "text-slate-600 hover:bg-brand-teal/10 hover:text-brand-teal-dark"
                }`
              }
            >
              <item.icon size={15} /> {item.label}
            </NavLink>
          ))}
        </nav>
      </section>
      <Outlet />
    </div>
  );
}
