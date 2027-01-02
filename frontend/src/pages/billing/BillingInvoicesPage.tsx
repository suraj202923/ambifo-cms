import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { billingApi } from "../../api";
import type { BillingInvoiceDocument, BillingInvoiceDocumentPayload, BillingInvoiceItem, BillingTaxType } from "../../api/types";
import { Badge, EmptyState, PageHead, Panel, Spinner } from "../../components/ui";

function money(v: number, currency = "INR") {
  return `${currency} ${Number(v || 0).toFixed(2)}`;
}

function invoiceLabel(inv: { id: number; number?: string | null }) {
  return inv.number && !inv.number.startsWith("DRAFT-") ? inv.number : `Draft #${inv.id}`;
}

function errorText(err: unknown) {
  return err instanceof Error ? err.message : String(err || "Unexpected error");
}

function defaultForm(customerId = 0): BillingInvoiceDocumentPayload {
  return {
    billing_customer_id: customerId,
    currency_code: "INR",
    exchange_rate: 1,
    tax_type: "intra_state",
    is_tax_inclusive: false,
    place_of_supply: "",
    gst_treatment: "",
    notes: "",
    issue_date: new Date().toISOString().slice(0, 10),
    due_date: "",
    items: [emptyItem()],
  };
}

function emptyItem(): BillingInvoiceItem {
  return { description: "", hsn_sac: "", quantity: 1, unit_price: 0, discount_amount: 0, tax_rate: 18, sort_order: 0 };
}

function statusTone(status: string): "green" | "teal" | "coral" | "neutral" {
  if (status === "paid") return "green";
  if (status === "sent" || status === "finalized") return "teal";
  if (status === "overdue" || status === "void") return "coral";
  return "neutral";
}

export default function BillingInvoicesPage() {
  const qc = useQueryClient();
  const customersQ = useQuery({ queryKey: ["billing-customers"], queryFn: () => billingApi.customers() });
  const listQ = useQuery({ queryKey: ["billing-invoice-docs"], queryFn: () => billingApi.invoiceDocuments() });
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const detailQ = useQuery({
    queryKey: ["billing-invoice-doc", selectedId],
    queryFn: () => billingApi.invoiceDocument(selectedId!),
    enabled: !!selectedId,
  });
  const [form, setForm] = useState<BillingInvoiceDocumentPayload>(() => defaultForm());
  const [sendEmail, setSendEmail] = useState("");

  const selected = detailQ.data;
  const canEdit = !selected || selected.status === "draft";
  const customers = customersQ.data ?? [];

  function refreshInvoice(inv: BillingInvoiceDocument) {
    qc.invalidateQueries({ queryKey: ["billing-invoice-docs"] });
    qc.setQueryData(["billing-invoice-doc", inv.id], inv);
  }

  const saveMut = useMutation({
    mutationFn: async () => {
      const payload: BillingInvoiceDocumentPayload = {
        ...form,
        billing_customer_id: Number(form.billing_customer_id),
        due_date: form.due_date || null,
        items: form.items.map((it, i) => ({
          description: it.description.trim(),
          hsn_sac: it.hsn_sac || null,
          quantity: Number(it.quantity || 0),
          unit_price: Number(it.unit_price || 0),
          discount_amount: Number(it.discount_amount || 0),
          tax_rate: Number(it.tax_rate || 0),
          sort_order: i,
        })),
      };
      if (!payload.billing_customer_id) throw new Error("Select a billing customer");
      if (!payload.items.length || payload.items.some((i) => !i.description)) {
        throw new Error("Each line item needs a description");
      }
      if (payload.items.some((i) => i.quantity <= 0)) {
        throw new Error("Each line item quantity must be greater than zero");
      }
      return selectedId
        ? billingApi.updateInvoiceDocument(selectedId, payload)
        : billingApi.createInvoiceDocument(payload);
    },
    onSuccess: (inv) => {
      setSelectedId(inv.id);
      refreshInvoice(inv);
    },
  });

  const finalizeMut = useMutation({
    mutationFn: () => billingApi.finalizeInvoiceDocument(selectedId!),
    onSuccess: refreshInvoice,
  });
  const sendMut = useMutation({
    mutationFn: () => billingApi.sendInvoiceDocument(selectedId!, { recipient_email: sendEmail.trim() || null, mark_sent: true }),
    onSuccess: refreshInvoice,
  });
  const voidMut = useMutation({
    mutationFn: (reason: string) => billingApi.voidInvoiceDocument(selectedId!, reason),
    onSuccess: refreshInvoice,
  });
  const dupMut = useMutation({
    mutationFn: () => billingApi.duplicateInvoiceDocument(selectedId!),
    onSuccess: (inv) => {
      qc.invalidateQueries({ queryKey: ["billing-invoice-docs"] });
      loadIntoForm(inv);
      setSelectedId(inv.id);
    },
  });

  function loadIntoForm(inv: BillingInvoiceDocument) {
    setForm({
      billing_customer_id: inv.billing_customer_id,
      number: inv.number && !inv.number.startsWith("DRAFT-") ? inv.number : undefined,
      issue_date: inv.issue_date || "",
      due_date: inv.due_date || "",
      currency_code: inv.currency_code || "INR",
      exchange_rate: Number(inv.exchange_rate || 1),
      tax_type: inv.tax_type || "intra_state",
      place_of_supply: inv.place_of_supply || "",
      gst_treatment: inv.gst_treatment || "",
      is_tax_inclusive: !!inv.is_tax_inclusive,
      notes: inv.notes || "",
      items: inv.items.length ? inv.items.map((i) => ({ ...i })) : [emptyItem()],
    });
    setSendEmail("");
  }

  function newDraft() {
    setSelectedId(null);
    setForm(defaultForm(customers[0]?.id || 0));
    setSendEmail("");
  }

  function pick(inv: BillingInvoiceDocument) {
    setSelectedId(inv.id);
    loadIntoForm(inv);
  }

  function setItem(i: number, patch: Partial<BillingInvoiceItem>) {
    setForm((f) => ({ ...f, items: f.items.map((it, idx) => (idx === i ? { ...it, ...patch } : it)) }));
  }

  const totals = useMemo(() => {
    const taxable = form.tax_type !== "none" && form.tax_type !== "export";
    let subtotal = 0;
    let discount = 0;
    let tax = 0;
    for (const it of form.items) {
      const base = Math.max(Number(it.quantity || 0) * Number(it.unit_price || 0) - Number(it.discount_amount || 0), 0);
      const rate = taxable ? Number(it.tax_rate || 0) : 0;
      discount += Number(it.discount_amount || 0);
      if (form.is_tax_inclusive && rate > 0) {
        const lineTotal = Math.round(base * 100) / 100;
        const lineSub = Math.round((base / (1 + rate / 100)) * 100) / 100;
        subtotal += lineSub;
        tax += lineTotal - lineSub;
      } else {
        const lineSub = Math.round(base * 100) / 100;
        const lineTax = Math.round(((base * rate) / 100) * 100) / 100;
        subtotal += lineSub;
        tax += lineTax;
      }
    }
    subtotal = Math.round(subtotal * 100) / 100;
    tax = Math.round(tax * 100) / 100;
    return { subtotal, discount: Math.round(discount * 100) / 100, tax, total: Math.round((subtotal + tax) * 100) / 100 };
  }, [form.items, form.is_tax_inclusive, form.tax_type]);

  async function download() {
    if (!selectedId) return;
    const blob = await billingApi.downloadInvoiceDocument(selectedId);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener";
    a.download = `invoice-${selectedId}.html`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function confirmVoid() {
    if (!selectedId) return;
    const reason = window.prompt("Reason for voiding this invoice?")?.trim();
    if (reason) voidMut.mutate(reason);
  }

  const actionError = saveMut.error || finalizeMut.error || sendMut.error || voidMut.error || dupMut.error;

  return (
    <div className="space-y-4">
      <PageHead title="Invoices" subtitle="Phase 2: draft invoices, GST calculation, finalize, send, download, void and duplicate." />
      <div className="grid gap-4 xl:grid-cols-[1.1fr_1fr]">
        <Panel className="p-0">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
            <div className="text-sm font-bold text-navy-900">Invoice list</div>
            <button className="btn-secondary !px-3 !py-1.5 !text-xs" onClick={newDraft}>New draft</button>
          </div>
          {listQ.isLoading ? (
            <Spinner label="Loading invoices..." />
          ) : listQ.isError ? (
            <div className="p-5 text-sm text-red-600">Could not load invoices.</div>
          ) : !listQ.data?.length ? (
            <EmptyState message="No invoices yet." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-100 text-[11px] font-bold uppercase tracking-wide text-slate-400">
                    <th className="px-4 py-3">Number</th>
                    <th className="px-4 py-3">Customer</th>
                    <th className="px-4 py-3">Total</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {listQ.data.map((inv) => (
                    <tr
                      key={inv.id}
                      className={`cursor-pointer border-b border-slate-50 last:border-0 hover:bg-slate-50 ${selectedId === inv.id ? "bg-teal-50/40" : ""}`}
                      onClick={() => pick(inv)}
                    >
                      <td className="px-4 py-3 font-semibold text-navy-900">{invoiceLabel(inv)}</td>
                      <td className="px-4 py-3 text-slate-600">{inv.billing_customer_name || "-"}</td>
                      <td className="px-4 py-3 text-slate-700">{money(inv.total, inv.currency_code)}</td>
                      <td className="px-4 py-3"><Badge tone={statusTone(inv.status)}>{inv.status}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <Panel className="p-0">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3">
            <div>
              <div className="text-sm font-bold text-navy-900">
                {selected ? invoiceLabel(selected) : "New draft invoice"}
              </div>
              <div className="text-xs text-slate-500">
                {selected ? `Status: ${selected.status}` : "Create a draft, then finalize or send."}
              </div>
            </div>
            {selectedId && (
              <div className="flex gap-2">
                <button className="btn-secondary !px-3 !py-1.5 !text-xs" onClick={download}>Download</button>
                <button className="btn-secondary !px-3 !py-1.5 !text-xs" onClick={() => dupMut.mutate()} disabled={dupMut.isPending}>
                  Duplicate
                </button>
              </div>
            )}
          </div>

          {selectedId && detailQ.isLoading ? (
            <div className="p-5"><Spinner label="Loading invoice..." /></div>
          ) : (
            <div className="space-y-4 p-5">
              <div className="grid gap-3 md:grid-cols-2">
                <label className="block">
                  <span className="label">Billing customer</span>
                  <select
                    className="input"
                    value={form.billing_customer_id}
                    onChange={(e) => setForm((f) => ({ ...f, billing_customer_id: Number(e.target.value) }))}
                    disabled={!canEdit}
                  >
                    <option value={0}>Select customer...</option>
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>{c.company_name || c.customer_name || `#${c.id}`}</option>
                    ))}
                  </select>
                </label>
                <label className="block">
                  <span className="label">Tax type</span>
                  <select
                    className="input"
                    value={form.tax_type}
                    onChange={(e) => setForm((f) => ({ ...f, tax_type: e.target.value as BillingTaxType }))}
                    disabled={!canEdit}
                  >
                    <option value="intra_state">Intra-state (CGST + SGST)</option>
                    <option value="inter_state">Inter-state (IGST)</option>
                    <option value="export">Export (zero-rated)</option>
                    <option value="none">Non-taxable (no GST)</option>
                  </select>
                </label>
                <label className="block">
                  <span className="label">Issue date</span>
                  <input className="input" type="date" value={form.issue_date || ""} onChange={(e) => setForm((f) => ({ ...f, issue_date: e.target.value }))} disabled={!canEdit} />
                </label>
                <label className="block">
                  <span className="label">Due date</span>
                  <input className="input" type="date" value={form.due_date || ""} onChange={(e) => setForm((f) => ({ ...f, due_date: e.target.value }))} disabled={!canEdit} />
                </label>
                <label className="block">
                  <span className="label">Currency</span>
                  <input className="input" value={form.currency_code || "INR"} onChange={(e) => setForm((f) => ({ ...f, currency_code: e.target.value.toUpperCase() }))} disabled={!canEdit} />
                </label>
                <label className="block">
                  <span className="label">Place of supply</span>
                  <input className="input" value={form.place_of_supply || ""} onChange={(e) => setForm((f) => ({ ...f, place_of_supply: e.target.value }))} disabled={!canEdit} />
                </label>
              </div>

              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={!!form.is_tax_inclusive}
                  onChange={(e) => setForm((f) => ({ ...f, is_tax_inclusive: e.target.checked }))}
                  disabled={!canEdit}
                />
                Prices are tax-inclusive (GST included in unit price)
              </label>

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <span className="label mb-0">Line items</span>
                  {canEdit && (
                    <button className="text-xs font-semibold text-teal-700" onClick={() => setForm((f) => ({ ...f, items: [...f.items, emptyItem()] }))}>
                      + Add item
                    </button>
                  )}
                </div>
                <div className="space-y-2">
                  {form.items.map((it, i) => (
                    <div key={i} className="space-y-2 rounded-lg border border-slate-200 p-3">
                      <div className="flex items-start justify-between gap-2">
                        <input
                          className="input"
                          placeholder="Item / service description"
                          value={it.description}
                          onChange={(e) => setItem(i, { description: e.target.value })}
                          disabled={!canEdit}
                        />
                        {canEdit && form.items.length > 1 && (
                          <button
                            className="btn-secondary !px-2.5 !py-2 !text-xs !text-red-600"
                            onClick={() => setForm((f) => ({ ...f, items: f.items.filter((_, idx) => idx !== i) }))}
                          >
                            Remove
                          </button>
                        )}
                      </div>
                      <div className="grid gap-2 sm:grid-cols-5">
                        <input className="input" placeholder="HSN/SAC" value={it.hsn_sac || ""} onChange={(e) => setItem(i, { hsn_sac: e.target.value })} disabled={!canEdit} />
                        <input className="input" type="number" min="0.01" step="0.01" placeholder="Qty" value={it.quantity} onChange={(e) => setItem(i, { quantity: Number(e.target.value) })} disabled={!canEdit} />
                        <input className="input" type="number" min="0" step="0.01" placeholder="Rate" value={it.unit_price} onChange={(e) => setItem(i, { unit_price: Number(e.target.value) })} disabled={!canEdit} />
                        <input className="input" type="number" min="0" step="0.01" placeholder="Discount" value={it.discount_amount ?? 0} onChange={(e) => setItem(i, { discount_amount: Number(e.target.value) })} disabled={!canEdit} />
                        <input className="input" type="number" min="0" max="100" step="0.01" placeholder="GST %" value={it.tax_rate ?? 0} onChange={(e) => setItem(i, { tax_rate: Number(e.target.value) })} disabled={!canEdit} />
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <label className="block">
                <span className="label">Notes / terms</span>
                <textarea className="input min-h-[80px]" value={form.notes || ""} onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))} disabled={!canEdit} />
              </label>

              <div className="rounded-lg bg-slate-50 p-4 text-sm">
                <div className="flex justify-between"><span className="text-slate-500">Subtotal</span><span>{money(totals.subtotal, form.currency_code)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Discount</span><span>{money(totals.discount, form.currency_code)}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">GST</span><span>{money(totals.tax, form.currency_code)}</span></div>
                <div className="mt-1 flex justify-between border-t border-slate-200 pt-2 font-bold text-navy-900">
                  <span>Total</span><span>{money(totals.total, form.currency_code)}</span>
                </div>
              </div>

              {actionError && <div className="text-sm text-red-600">{errorText(actionError)}</div>}

              <div className="flex flex-wrap items-center gap-2">
                {canEdit && (
                  <button className="btn-primary !px-4 !py-2 !text-sm" onClick={() => saveMut.mutate()} disabled={saveMut.isPending}>
                    {saveMut.isPending ? "Saving..." : selectedId ? "Save draft" : "Create draft"}
                  </button>
                )}
                {selectedId && selected?.status === "draft" && (
                  <button className="btn-secondary !px-4 !py-2 !text-sm" onClick={() => finalizeMut.mutate()} disabled={finalizeMut.isPending}>
                    {finalizeMut.isPending ? "Finalizing..." : "Finalize & assign number"}
                  </button>
                )}
                {selectedId && ["finalized", "sent", "overdue", "draft"].includes(selected?.status || "") && (
                  <>
                    <input
                      className="input !w-auto !min-w-[200px]"
                      placeholder="Recipient email (optional)"
                      value={sendEmail}
                      onChange={(e) => setSendEmail(e.target.value)}
                    />
                    <button className="btn-secondary !px-4 !py-2 !text-sm" onClick={() => sendMut.mutate()} disabled={sendMut.isPending}>
                      {sendMut.isPending ? "Sending..." : "Send invoice"}
                    </button>
                  </>
                )}
                {selectedId && !["void", "paid"].includes(selected?.status || "") && (
                  <button className="btn-secondary !px-4 !py-2 !text-sm !text-red-600" onClick={confirmVoid} disabled={voidMut.isPending}>
                    Void
                  </button>
                )}
              </div>

              {selected?.tax_lines?.length ? (
                <div className="text-xs text-slate-600">
                  <div className="mb-1 font-semibold">Saved tax summary</div>
                  {selected.tax_lines.map((t) => (
                    <div key={t.id}>
                      {t.tax_name} {t.rate}% on {money(t.taxable_amount, selected.currency_code)} = {money(t.tax_amount, selected.currency_code)}
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
