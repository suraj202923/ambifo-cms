import type { ReactNode } from 'react'
import { Search } from 'lucide-react'
import { inputCls } from '../ui'

interface FilterBarProps {
  search: string
  onSearch: (value: string) => void
  placeholder?: string
  children?: ReactNode
}

export default function FilterBar({ search, onSearch, placeholder = 'Search…', children }: FilterBarProps) {
  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-slate-100 bg-slate-50/50 px-4 py-4">
      <label className="relative min-w-[220px] flex-1">
        <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          className={`${inputCls} pl-9`}
          value={search}
          onChange={(event) => onSearch(event.target.value)}
          placeholder={placeholder}
        />
      </label>
      {children}
    </div>
  )
}
