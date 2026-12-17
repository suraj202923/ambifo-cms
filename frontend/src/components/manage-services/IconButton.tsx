import type { ReactNode } from 'react'

interface IconButtonProps {
  title: string
  onClick: () => void
  children: ReactNode
  disabled?: boolean
  danger?: boolean
}

export default function IconButton({ title, onClick, children, disabled, danger }: IconButtonProps) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      onClick={onClick}
      disabled={disabled}
      className={`inline-flex h-8 w-8 items-center justify-center rounded-lg border transition-colors disabled:opacity-40 ${
        danger
          ? 'border-red-200 text-red-500 hover:bg-red-50'
          : 'border-slate-200 text-slate-500 hover:bg-brand-teal/10 hover:text-brand-teal-dark'
      }`}
    >
      {children}
    </button>
  )
}
