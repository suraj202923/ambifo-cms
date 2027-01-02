import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { billingApi } from "../../api";
import type { BillingCompanySettings, BillingCurrency, BillingExchangeRate } from "../../api/types";
import { Badge, Button, EmptyState, Field, PageHead, Panel, Spinner, inputCls, selectCls } from "../../components/ui";

const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD"];

export default function BillingSettingsPage() {
  const qc = useQueryClient();
  const company = useQuery({ queryKey: ["billing-company-settings"], queryFn: billingApi.billingCompanySettings });
  const currencies = useQuery({ queryKey: ["billing-currencies"], queryFn: billingApi.currencies });
  const rates = useQuery({ queryKey: ["billing-exchange-rates"], queryFn: () => billingApi.exchangeRates() });
  const access = useQuery({ queryKey: ["billing-access"], queryFn: billingApi.billingAccess });
  const canEdit = access.data?.billing_role === "admin" || access.data?.billing_role === "finance";

  const [form, setForm] = useState<Partial<BillingCompanySettings>>({});
  const [currencyForm, setCurrencyForm] = useState({ code: "USD", name: "US Dollar", symbol: "$", precision: 2, is_active: true });
  const [rateForm, setRateForm] = useState({ base_currency: "USD", quote_currency: "INR", rate: "83", effective_at: new Date().toISOString().slice(0, 10), source: "manual", is_active: true });

  const saveCompany = useMutation({
    mutationFn: (payload: Partial<BillingCompanySettings>) => billingApi.updateBillingCompanySettings(payload),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["billing-company-settings"] }); setForm({}); },
  });
  const createCurrency = useMutation({
    mutationFn: () => billingApi.createCurrency(currencyForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["billing-currencies"] }); },
  });
  const createRate = useMutation({
    mutationFn: () => billingApi.createExchangeRate(rateForm),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["billing-exchange-rates"] }); },
  });

  const data = company.data;
  const f = <K extends keyof BillingCompanySettings>(k: K) => (k in form ? form[k] : data?.[k]) ?? "";
  const set = <K extends keyof BillingCompanySettings>(k: K, v: BillingCompanySettings[K]) => setForm((p) => ({ ...p, [k]: v }));

  return (
    <div className="space-y-5">
      <PageHead title="Billing Settings" subtitle="Company profile, currencies, and exchange rates." actions={access.data ? <Badge tone={canEdit ? "green" : "neutral"}>{access.data.billing_role}</Badge> : null} />

      <Panel>
        <div className="mb-4 flex items-center justify-between gap-3">
          <h2 className="font-display text-sm font-bold uppercase tracking-wide text-navy-900">Company billing profile</h2>
          <Button disabled={!canEdit || saveCompany.isPending || company.isLoading} onClick={() => saveCompany.mutate(form)}>{saveCompany.isPending ? "Saving..." : "Save settings"}</Button>
        </div>
        {company.isLoading ? <Spinner label="Loading company settings..." /> : (
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Company name"><input className={inputCls} value={String(f("company_name"))} onChange={(e) => set("company_name", e.target.value)} disabled={!canEdit} /></Field>
            <Field label="Legal name"><input className={inputCls} value={String(f("legal_name") ?? "")} onChange={(e) => set("legal_name", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="GSTIN"><input className={inputCls} value={String(f("gstin") ?? "")} onChange={(e) => set("gstin", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="PAN"><input className={inputCls} value={String(f("pan") ?? "")} onChange={(e) => set("pan", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="Default currency">
              <select className={selectCls} value={String(f("default_currency") || "INR")} onChange={(e) => set("default_currency", e.target.value)} disabled={!canEdit}>
                {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </Field>
            <Field label="Invoice prefix"><input className={inputCls} value={String(f("invoice_prefix") || "AMB")} onChange={(e) => set("invoice_prefix", e.target.value)} disabled={!canEdit} /></Field>
            <Field label="Payment terms (days)"><input type="number" className={inputCls} value={String(f("payment_terms_days") ?? 30)} onChange={(e) => set("payment_terms_days", Number(e.target.value || 0))} disabled={!canEdit} /></Field>
            <Field label="Fiscal year start month"><input type="number" min={1} max={12} className={inputCls} value={String(f("fiscal_year_start_month") ?? 4)} onChange={(e) => set("fiscal_year_start_month", Number(e.target.value || 4))} disabled={!canEdit} /></Field>
            <Field label="Address line 1" className="sm:col-span-2"><input className={inputCls} value={String(f("address_line1") ?? "")} onChange={(e) => set("address_line1", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="City"><input className={inputCls} value={String(f("city") ?? "")} onChange={(e) => set("city", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="State"><input className={inputCls} value={String(f("state") ?? "")} onChange={(e) => set("state", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="State code"><input className={inputCls} value={String(f("state_code") ?? "")} onChange={(e) => set("state_code", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="Country"><input className={inputCls} value={String(f("country") ?? "")} onChange={(e) => set("country", e.target.value || null)} disabled={!canEdit} /></Field>
            <Field label="Invoice terms" className="sm:col-span-2"><textarea className={`${inputCls} min-h-[80px]`} value={String(f("invoice_terms") ?? "")} onChange={(e) => set("invoice_terms", e.target.value || null)} disabled={!canEdit} /></Field>
          </div>
        )}
        {!canEdit && <p className="mt-3 text-xs text-slate-500">Read-only for your role. Admin/Finance can edit.</p>}
        {saveCompany.isError && <p className="mt-3 text-sm text-red-600">{(saveCompany.error as Error).message}</p>}
      </Panel>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel>
          <h2 className="mb-3 font-display text-sm font-bold uppercase tracking-wide text-navy-900">Currencies</h2>
          {canEdit && (
            <div className="mb-4 grid gap-2 sm:grid-cols-4">
              <input className={inputCls} value={currencyForm.code} onChange={(e) => setCurrencyForm((p) => ({ ...p, code: e.target.value.toUpperCase() }))} placeholder="Code" />
              <input className={inputCls} value={currencyForm.name} onChange={(e) => setCurrencyForm((p) => ({ ...p, name: e.target.value }))} placeholder="Name" />
              <input className={inputCls} value={currencyForm.symbol} onChange={(e) => setCurrencyForm((p) => ({ ...p, symbol: e.target.value }))} placeholder="Symbol" />
              <Button disabled={createCurrency.isPending || !currencyForm.code || !currencyForm.name} onClick={() => createCurrency.mutate()}>Add</Button>
            </div>
          )}
          {currencies.isLoading ? <Spinner label="Loading currencies..." /> : (currencies.data?.length ? (
            <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b border-slate-100 text-[11px] font-bold uppercase tracking-wide text-slate-400"><th className="px-2 py-2">Code</th><th className="px-2 py-2">Name</th><th className="px-2 py-2">Symbol</th><th className="px-2 py-2">Active</th></tr></thead><tbody>
              {currencies.data.map((c: BillingCurrency) => <tr key={c.id} className="border-b border-slate-50"><td className="px-2 py-2 font-semibold">{c.code}</td><td className="px-2 py-2">{c.name}</td><td className="px-2 py-2">{c.symbol || "—"}</td><td className="px-2 py-2">{c.is_active ? "Yes" : "No"}</td></tr>)}
            </tbody></table></div>
          ) : <EmptyState message="No currencies yet." />)}
        </Panel>

        <Panel>
          <h2 className="mb-3 font-display text-sm font-bold uppercase tracking-wide text-navy-900">Exchange rates</h2>
          {canEdit && (
            <div className="mb-4 grid gap-2 sm:grid-cols-3">
              <input className={inputCls} value={rateForm.base_currency} onChange={(e) => setRateForm((p) => ({ ...p, base_currency: e.target.value.toUpperCase() }))} placeholder="Base" />
              <input className={inputCls} value={rateForm.quote_currency} onChange={(e) => setRateForm((p) => ({ ...p, quote_currency: e.target.value.toUpperCase() }))} placeholder="Quote" />
              <input className={inputCls} value={rateForm.rate} onChange={(e) => setRateForm((p) => ({ ...p, rate: e.target.value }))} placeholder="Rate" />
              <input type="date" className={inputCls} value={rateForm.effective_at} onChange={(e) => setRateForm((p) => ({ ...p, effective_at: e.target.value }))} />
              <input className={inputCls} value={rateForm.source} onChange={(e) => setRateForm((p) => ({ ...p, source: e.target.value }))} placeholder="Source" />
              <Button disabled={createRate.isPending} onClick={() => createRate.mutate()}>Add rate</Button>
            </div>
          )}
          {rates.isLoading ? <Spinner label="Loading exchange rates..." /> : (rates.data?.length ? (
            <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="border-b border-slate-100 text-[11px] font-bold uppercase tracking-wide text-slate-400"><th className="px-2 py-2">Pair</th><th className="px-2 py-2">Rate</th><th className="px-2 py-2">Effective</th><th className="px-2 py-2">Source</th></tr></thead><tbody>
              {rates.data.map((r: BillingExchangeRate) => <tr key={r.id} className="border-b border-slate-50"><td className="px-2 py-2 font-semibold">{r.base_currency}/{r.quote_currency}</td><td className="px-2 py-2">{String(r.rate)}</td><td className="px-2 py-2">{r.effective_at}</td><td className="px-2 py-2">{r.source}</td></tr>)}
            </tbody></table></div>
          ) : <EmptyState message="No exchange rates yet." />)}
        </Panel>
      </div>
    </div>
  );
}
