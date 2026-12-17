import { NavLink, Outlet } from 'react-router-dom'
import {
  Activity,
  BarChart3,
  Boxes,
  ClipboardList,
  FileQuestion,
  GitCompare,
  HardDrive,
  Layers,
  ListChecks,
  RefreshCw,
  Server,
  ShieldCheck,
  UserCheck,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { Badge } from '../../components/ui'

interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  planned?: boolean
}

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: 'Configuration',
    items: [
      { to: '/manage-services/configuration/categories', label: 'Categories', icon: Layers },
      { to: '/manage-services/configuration/catalog', label: 'Service Catalog', icon: ListChecks },
      { to: '/manage-services/configuration/plans', label: 'Plans', icon: Boxes },
      { to: '/manage-services/configuration/comparison', label: 'Comparison', icon: GitCompare },
      { to: '/manage-services/configuration/sla', label: 'SLA', icon: ShieldCheck },
      { to: '/manage-services/configuration/change-sla', label: 'Change SLA', icon: RefreshCw },
    ],
  },
  {
    label: 'Requirements',
    items: [
      { to: '/manage-services/requirements/discovery', label: 'Discovery', icon: ClipboardList, planned: true },
      { to: '/manage-services/requirements/questionnaire', label: 'Questionnaire', icon: FileQuestion, planned: true },
      { to: '/manage-services/requirements/infrastructure', label: 'Infrastructure', icon: Server, planned: true },
      { to: '/manage-services/requirements/workloads', label: 'Workloads', icon: HardDrive, planned: true },
      { to: '/manage-services/requirements/assignments', label: 'Assignments', icon: UserCheck, planned: true },
    ],
  },
  {
    label: 'Service Operations',
    items: [
      { to: '/manage-services/operations/incidents', label: 'Incidents', icon: Activity, planned: true },
      { to: '/manage-services/operations/changes', label: 'Changes', icon: RefreshCw, planned: true },
    ],
  },
  {
    label: 'Governance & Reporting',
    items: [
      { to: '/manage-services/governance/reports', label: 'Reports', icon: BarChart3, planned: true },
      { to: '/manage-services/governance/audit', label: 'Audit History', icon: ShieldCheck, planned: true },
    ],
  },
]

export default function ManageServicesPage() {
  return (
    <div className="space-y-5">
      <section className="scroll-fade rounded-2xl border border-brand-teal/20 bg-gradient-to-br from-white via-white to-brand-teal/5 p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-teal/12 text-brand-teal-dark">
              <Boxes size={22} />
            </span>
            <div>
              <h1 className="font-display text-xl font-bold text-navy-900">Manage Services</h1>
              <p className="text-sm text-slate-500">Configure the MSP catalog, plans and service matrix.</p>
            </div>
          </div>
          <Badge tone="teal">Phases 1–2 · Configuration & SLA</Badge>
        </div>

        <nav className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <p className="mb-2 px-1 font-display text-[10px] font-bold uppercase tracking-[0.16em] text-slate-400">
                {group.label}
              </p>
              <div className="flex flex-col gap-1">
                {group.items.map((item) =>
                  item.planned ? (
                    <span
                      key={item.to}
                      title="Planned"
                      className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold text-slate-300"
                    >
                      <item.icon size={15} /> {item.label}
                      <span className="ml-auto text-[9px] uppercase tracking-wide text-slate-300">planned</span>
                    </span>
                  ) : (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      className={({ isActive }) =>
                        `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
                          isActive
                            ? 'bg-navy-900 text-white shadow-sm'
                            : 'text-slate-600 hover:bg-brand-teal/10 hover:text-brand-teal-dark'
                        }`
                      }
                    >
                      <item.icon size={15} /> {item.label}
                    </NavLink>
                  ),
                )}
              </div>
            </div>
          ))}
        </nav>
      </section>

      <Outlet />
    </div>
  )
}
