import { ChevronLeft, ChevronRight } from 'lucide-react'

interface PaginationProps {
  total: number
  limit: number
  offset: number
  onPage: (offset: number) => void
}

export default function Pagination({ total, limit, offset, onPage }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(total / Math.max(limit, 1)))
  const current = Math.min(pages, Math.floor(offset / Math.max(limit, 1)) + 1)
  const previous = Math.max(0, offset - limit)
  const next = current < pages ? offset + limit : offset

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-500">
      <span>
        Showing <strong className="text-navy-900">{total ? offset + 1 : 0}</strong>–
        <strong className="text-navy-900">{Math.min(offset + limit, total)}</strong> of{' '}
        <strong className="text-navy-900">{total}</strong>
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={current <= 1}
          onClick={() => onPage(previous)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-40"
        >
          <ChevronLeft size={14} /> Previous
        </button>
        <span className="font-semibold text-slate-600">
          Page {current} / {pages}
        </span>
        <button
          type="button"
          disabled={current >= pages}
          onClick={() => onPage(next)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 font-semibold text-slate-600 transition-colors hover:bg-slate-100 disabled:opacity-40"
        >
          Next <ChevronRight size={14} />
        </button>
      </div>
    </div>
  )
}
