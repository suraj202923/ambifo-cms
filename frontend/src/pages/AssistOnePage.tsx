import { useState } from 'react'
import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHead, Panel } from '../components/ui'

type Tab = 'configuration' | 'assistone'

const TABS: { key: Tab; label: string }[] = [
  { key: 'configuration', label: 'Configuration of AI' },
  { key: 'assistone', label: 'AssistOne' },
]

export default function AssistOnePage() {
  const [tab, setTab] = useState<Tab>('configuration')

  return (
    <div>
      <PageHead
        title="AssistOne"
        subtitle="AI Assistant subpage"
        actions={
          <Link
            to="/ai/generate"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 font-display text-xs font-bold text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft size={14} /> Back to AI Assistant
          </Link>
        }
      />

      <nav className="mb-5 flex gap-1 rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
        {TABS.map((item) => (
          <button
            key={item.key}
            type="button"
            onClick={() => setTab(item.key)}
            className={`flex-1 rounded-lg px-4 py-2 font-display text-sm font-bold transition-colors ${
              tab === item.key
                ? 'bg-navy-900 text-white shadow-sm'
                : 'text-slate-600 hover:bg-brand-teal/10 hover:text-brand-teal-dark'
            }`}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <Panel className="scroll-fade">
        <p className="text-sm text-slate-500">{TABS.find((item) => item.key === tab)?.label}</p>
      </Panel>
    </div>
  )
}
