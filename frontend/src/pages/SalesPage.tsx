import { NavLink, Outlet } from 'react-router-dom'
import { CheckCircle2, FileText, Link2, Receipt } from 'lucide-react'
import { Badge } from '../components/ui'

const SALES_ITEMS = [
  { to: '/sales/quotes', label: 'Quotes', icon: FileText },
  { to: '/sales/invoice', label: 'Invoice', icon: Receipt },
  { to: '/sales/payment-received', label: 'Payment Received', icon: CheckCircle2 },
  { to: '/sales/payment-link', label: 'Payment Link', icon: Link2 },
]

export default function SalesPage() {
  return (
    <div className="space-y-5">
      <section className="scroll-fade rounded-2xl border border-brand-teal/20 bg-gradient-to-br from-white via-white to-brand-teal/5 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="font-display text-xl font-bold text-navy-900">Sales</h1>
            <p className="text-sm text-slate-500">Quotes, invoices, received payments and payment links.</p>
          </div>
          <Badge tone="teal">Sales</Badge>
        </div>

        <nav className="mt-5 flex flex-wrap gap-2">
          {SALES_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `inline-flex items-center gap-2 rounded-lg px-3 py-2 font-display text-sm font-semibold transition-colors ${
                  isActive
                    ? 'bg-navy-900 text-white shadow-sm'
                    : 'text-slate-600 hover:bg-brand-teal/10 hover:text-brand-teal-dark'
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
  )
}
