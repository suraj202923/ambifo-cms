import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import {
  manageServicesApi,
  type ComparisonRow,
  type ConfigurationType,
  type PlanFeatureInput,
} from '../../../api/manageServices'
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from '../../../components/ui'
import Drawer from '../../../components/manage-services/Drawer'
import FilterBar from '../../../components/manage-services/FilterBar'
import IconButton from '../../../components/manage-services/IconButton'
import { useToast } from '../../../components/ToastProvider'

interface CellEditor {
  planId: number
  planName: string
  serviceId: number
  serviceName: string
  configurationType: ConfigurationType
  currentValue: string | null
}

const EMPTY_FEATURE: PlanFeatureInput = {
  value_text: '',
  coverage: '',
  frequency: '',
  sla_percent: undefined,
  notes: '',
}

export default function ComparisonPage() {
  const queryClient = useQueryClient()
  const { showToast } = useToast()
  const [search, setSearch] = useState('')
  const [categoryId, setCategoryId] = useState<number | ''>('')
  const [expand, setExpand] = useState(false)
  const [editor, setEditor] = useState<CellEditor | null>(null)
  const [featureForm, setFeatureForm] = useState<PlanFeatureInput>(EMPTY_FEATURE)

  const categories = useQuery({
    queryKey: ['manage-services', 'categories', 'all'],
    queryFn: () => manageServicesApi.categories({ limit: 500 }),
  })

  const { data, isLoading, error } = useQuery({
    queryKey: ['manage-services', 'comparison', search, categoryId, expand],
    queryFn: () => manageServicesApi.comparison({ search, category_id: categoryId || undefined, expand }),
  })

  const save = useMutation({
    mutationFn: ({ planId, serviceId, payload }: { planId: number; serviceId: number; payload: PlanFeatureInput }) =>
      manageServicesApi.savePlanFeature(planId, serviceId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['manage-services', 'comparison'] })
      queryClient.invalidateQueries({ queryKey: ['manage-services', 'plans'] })
      setEditor(null)
      showToast('Feature value saved.')
    },
    onError: (mutationError) => showToast(mutationError.message, 'error'),
  })

  const startEdit = (planId: number, planName: string, row: ComparisonRow, index: number) => {
    const value = row.values[index]?.value ?? null
    setEditor({
      planId,
      planName,
      serviceId: row.service_id,
      serviceName: row.service_name,
      configurationType: row.configuration_type,
      currentValue: value,
    })
    setFeatureForm({ ...EMPTY_FEATURE, value_text: value ?? '', allowed_value: value ?? '' })
  }

  const setField = <K extends keyof PlanFeatureInput>(key: K, value: PlanFeatureInput[K]) =>
    setFeatureForm((current) => ({ ...current, [key]: value }))

  return (
    <div className="space-y-4">
      <PageHead
        title="Plan Comparison"
        subtitle="Compare Basic, Advanced and Premium coverage across the service catalog."
        actions={<Badge tone="cyan">{data?.groups.length ?? 0} categories</Badge>}
      />

      <Panel className="overflow-hidden p-0">
        <FilterBar
          search={search}
          onSearch={setSearch}
          placeholder="Search service name or code…"
        >
          <select
            className={`${selectCls} min-w-[180px]`}
            value={categoryId}
            onChange={(event) => setCategoryId(event.target.value ? Number(event.target.value) : '')}
          >
            <option value="">All categories</option>
            {categories.data?.items.map((category) => (
              <option key={category.id} value={category.id}>{category.name}</option>
            ))}
          </select>
          <label className="flex items-center gap-2 text-sm font-semibold text-slate-600">
            <input
              type="checkbox"
              className="h-4 w-4 accent-brand-teal"
              checked={expand}
              onChange={(event) => setExpand(event.target.checked)}
            />
            Show inactive
          </label>
        </FilterBar>

        {isLoading ? (
          <Spinner label="Loading comparison…" />
        ) : error ? (
          <EmptyState message={error instanceof Error ? error.message : 'Failed to load comparison.'} />
        ) : !data?.groups.length ? (
          <EmptyState message="No services match this filter." />
        ) : (
          <div className="space-y-6 p-4">
            {data.groups.map((group) => (
              <section key={group.category_id} className="overflow-hidden rounded-xl border border-slate-200">
                <header className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-3">
                  <h2 className="font-display text-sm font-bold text-navy-900">{group.category_name}</h2>
                  <span className="text-xs text-slate-400">{group.rows.length} services</span>
                </header>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-100 bg-white">
                        <th className="min-w-[240px] px-4 py-3 font-display text-[11px] font-bold uppercase tracking-wide text-slate-500">
                          Service
                        </th>
                        <th className="px-4 py-3 font-display text-[11px] font-bold uppercase tracking-wide text-slate-500">
                          Type
                        </th>
                        {data.plans.map((plan) => (
                          <th key={plan.id} className="min-w-[160px] px-4 py-3 font-display text-[11px] font-bold uppercase tracking-wide text-slate-500">
                            {plan.name}
                            <span className="ml-1 font-normal normal-case text-slate-400">v{plan.version}</span>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {group.rows.map((row) => (
                        <tr key={row.service_id} className="border-b border-slate-100 last:border-0 hover:bg-slate-50/60">
                          <td className="px-4 py-3">
                            <div className="font-semibold text-navy-900">{row.service_name}</div>
                            <div className="font-mono text-[11px] text-slate-400">{row.service_code}</div>
                          </td>
                          <td className="px-4 py-3"><Badge tone="cyan">{row.configuration_type}</Badge></td>
                          {row.values.map((value, index) => {
                            const plan = data.plans[index]
                            return (
                              <td key={`${row.service_id}-${plan?.id}`} className="px-4 py-3">
                                <div className="flex items-center justify-between gap-2">
                                  <span className={value.value ? 'text-slate-700' : 'text-slate-300'}>
                                    {value.value ?? '—'}
                                  </span>
                                  {plan && (
                                    <IconButton
                                      title={`Edit ${row.service_name} for ${plan.name}`}
                                      onClick={() => startEdit(plan.id, plan.name, row, index)}
                                    >
                                      <Pencil size={13} />
                                    </IconButton>
                                  )}
                                </div>
                              </td>
                            )
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </div>
        )}
      </Panel>

      <Drawer
        open={!!editor}
        title={`${editor?.planName ?? ''} · ${editor?.serviceName ?? ''}`}
        subtitle={`Configuration type: ${editor?.configurationType ?? ''}`}
        onClose={() => setEditor(null)}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setEditor(null)}>Cancel</Button>
            <Button
              disabled={save.isPending}
              onClick={() =>
                editor && save.mutate({ planId: editor.planId, serviceId: editor.serviceId, payload: featureForm })
              }
            >
              {save.isPending ? 'Saving…' : 'Save value'}
            </Button>
          </div>
        }
      >
        <form
          className="grid gap-4 sm:grid-cols-2"
          onSubmit={(event) => {
            event.preventDefault()
            if (editor) save.mutate({ planId: editor.planId, serviceId: editor.serviceId, payload: featureForm })
          }}
        >
          <Field label="Allowed / display value">
            <input
              className={inputCls}
              value={featureForm.value_text ?? ''}
              onChange={(event) => setField('value_text', event.target.value)}
            />
          </Field>
          <Field label="Coverage">
            <input
              className={inputCls}
              value={featureForm.coverage ?? ''}
              onChange={(event) => setField('coverage', event.target.value)}
            />
          </Field>
          <Field label="Frequency">
            <input
              className={inputCls}
              value={featureForm.frequency ?? ''}
              onChange={(event) => setField('frequency', event.target.value)}
            />
          </Field>
          <Field label="SLA %">
            <input
              type="number"
              min={0}
              max={100}
              step="0.01"
              className={inputCls}
              value={featureForm.sla_percent ?? ''}
              onChange={(event) =>
                setField('sla_percent', event.target.value ? Number(event.target.value) : undefined)
              }
            />
          </Field>
          <Field label="Notes" className="sm:col-span-2">
            <textarea
              className={inputCls}
              rows={3}
              value={featureForm.notes ?? ''}
              onChange={(event) => setField('notes', event.target.value)}
            />
          </Field>
        </form>
      </Drawer>
    </div>
  )
}
