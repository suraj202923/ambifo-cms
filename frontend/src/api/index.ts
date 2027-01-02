import type {
  User,
  Customer,
  CustomerCreate,
  CustomerUpdate,
  CustomerStats,
  History,
  Lead,
  LeadCreate,
  LeadUpdate,
  LeadStats,
  BillingCustomer,
  BillingCustomerCreate,
  BillingCustomerUpdate,
  Service,
  ServiceCreate,
  ServiceUpdate,
  Subscription,
  SubscriptionCreate,
  SubscriptionUpdate,
  Invoice,
  InvoiceCreate,
  InvoiceUpdate,
  BillingStats,
  AvailableCustomer,
  ManagedCustomer,
  DashboardData,
  Lookups,
  Financial,
  EmailTemplate,
  EmailLog,
  EmailLogStats,
  EmailCsvExecution,
  EmailCsvResult,
  EmailSendPayload,
  EmailBulkPayload,
  EmailBulkResult,
  RenderedEmail,
  EmailTestTemplatePayload,
  EmailTestResult,
  Sow,
  OutlookStatus,
  OutlookConfig,
  SowSectionIn,
  CustomerDocument,
  DocumentType,
  Diagram,
  DiagramGeneratePayload,
  DiagramSavePayload,
DiagramUpdatePayload,
  ImportResult,
  AiGeneratePayload,
  AiResult,
  AdminUserCreate,
  AdminUserUpdate,
  MeetingInvite,
  MeetingInviteCreate,
MeetingAvailability,
  MeetingAvailabilityCreate,
  AvailabilityFormSubmit,
  PasswordEntry,
  PasswordEntryPayload,
  PasswordVaultUser,
  PasswordShare,
  PasswordAudit,
  PasswordVaultSummary,
  PasswordVaultExport,
  PasswordImportResult,
  EmailSettings,
  EmailSettingsUpdate,
  ConfigLookup,
  SegmentConfig,
  TeamsConfig,
  StorageConfig,
  AppUrlConfig,
  AIConfig,
  MeetingAvailabilityConfig,
  DocusignConfig,
  AssistOneMeeting,
  AssistOneMeetingRow,
  AssistOneStatus,
  CrmTask,
} from './types'
import { api, apiBlob, getToken } from './client'

export function billingProfileFromCustomer(
  customer: CustomerCreate,
  customerId: number,
): BillingCustomerCreate {
  const mainAddress = (customer.main_page_address ?? '').trim() || null
  const looksLikeWebsite = (value: string | null) =>
    !!value && (/^(https?:\/\/|www\.)/i.test(value) || value.includes('.'))
  const companyName = (customer.account_name ?? '').trim() || customer.customer_name
  const tradingName = (customer.account_name ?? '').trim()
  return {
    customer_id: customerId,
    company_name: companyName,
    trading_name: tradingName && tradingName !== customer.customer_name ? customer.customer_name : null,
    registration_number: null,
    website: looksLikeWebsite(mainAddress) ? mainAddress : null,
    address_line1: looksLikeWebsite(mainAddress) ? null : mainAddress,
    industry: null,
    billing_contact_name: customer.customer_name,
    billing_email: (customer.email ?? '').trim() || null,
    billing_cc_emails: customer.alternate_emails?.trim() || null,
    billing_phone: customer.phone?.trim() || null,
    city: customer.city?.trim() || null,
    account_manager_name: customer.account_manager_name?.trim() || null,
    account_manager_email: customer.account_manager_email?.trim() || null,
    status: 'active',
    onboarded_at: new Date().toISOString().slice(0, 10),
    payment_terms: 'Net 30',
    currency: 'USD',
    payment_method: 'bank_transfer',
    billing_cycle: 'monthly',
    tax_rate: 0,
    credit_limit: 0,
    invoice_delivery: 'email',
    contract_reference: customer.opportunity_id?.trim() || null,
    notes: customer.comment?.trim() || null,
  }
}

export const authApi = {
  login: (username: string, password: string) =>
    api<{ access_token: string; token_type: string }>('/api/auth/login', {
      method: 'POST',
      body: { username, password },
    }),
  me: () => api<User>('/api/auth/me'),
}

export const adminApi = {
  users: () => api<User[]>('/api/admin/users'),
  createUser: (payload: AdminUserCreate) =>
    api<User>('/api/admin/users', { method: 'POST', body: payload }),
  updateUser: (id: number, payload: AdminUserUpdate) =>
    api<User>(`/api/admin/users/${id}`, { method: 'PUT', body: payload }),
  deleteUser: (id: number) => api<void>(`/api/admin/users/${id}`, { method: 'DELETE' }),
  resetAllPasswords: (newPassword: string) =>
    api<{ updated: number; updated_at: string }>('/api/admin/users/reset-all-passwords', {
      method: 'POST',
      body: { new_password: newPassword },
    }),
}

export const customerApi = {
  list: (params?: Record<string, string | number | undefined>) => {
    const qs = params
      ? '?' + new URLSearchParams(
          Object.entries(params).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)]),
        ).toString()
      : ''
    return api<Customer[]>(`/api/customers${qs}`)
  },
  get: (id: number) => api<Customer>(`/api/customers/${id}`),
  create: (payload: CustomerCreate) =>
    api<Customer>('/api/customers', { method: 'POST', body: payload }),
  update: (id: number, payload: CustomerUpdate) =>
    api<Customer>(`/api/customers/${id}`, { method: 'PUT', body: payload }),
  remove: (id: number) => api<void>(`/api/customers/${id}`, { method: 'DELETE' }),
  removeAll: () => api<{ deleted: number }>('/api/customers', { method: 'DELETE' }),
  history: (id: number) => api<History[]>(`/api/customers/${id}/history`),
  addHistory: (id: number, payload: { action: string; tag_name?: string | null; changes_summary: string; remark?: string | null }) =>
    api<History>(`/api/customers/${id}/history`, { method: 'POST', body: payload }),
financials: (id: number) => api<Financial>(`/api/customers/${id}/financials`),
  updateFinancials: (id: number, payload: Partial<Financial>) =>
    api<Financial>(`/api/customers/${id}/financials`, { method: 'PUT', body: payload }),
  bulkUpdate: (payload: { customer_ids?: number[]; apply_to_all?: boolean; filter_search?: string | null; filter_segment?: string | null; filter_deal_status?: string | null; deal_status?: string | null; segment?: string | null; assign_to_user_id?: number | null }) =>
    api<{ updated: number }>('/api/customers/bulk/update', { method: 'POST', body: payload }),
  stats: (search?: string) => {
    const qs = search && search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ''
    return api<CustomerStats>(`/api/customers/stats${qs}`)
  },
  lookups: () => api<Lookups>('/api/lookups'),
}

export const leadApi = {
  list: (params?: Record<string, string | number | undefined>) => {
    const qs = params
      ? '?' + new URLSearchParams(
          Object.entries(params).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, String(v)]),
        ).toString()
      : ''
    return api<Lead[]>(`/api/leads${qs}`)
  },
  create: (payload: LeadCreate) => api<Lead>('/api/leads', { method: 'POST', body: payload }),
  stats: (search?: string, source?: string) => {
    const qs = new URLSearchParams()
    if (search && search.trim()) qs.set('search', search.trim())
    if (source && source.trim()) qs.set('source', source.trim())
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return api<LeadStats>(`/api/leads/stats${suffix}`)
  },
  get: (id: number) => api<Lead>(`/api/leads/${id}`),
  update: (id: number, payload: LeadUpdate) =>
    api<Lead>(`/api/leads/${id}`, { method: 'PUT', body: payload }),
remove: (id: number) => api<void>(`/api/leads/${id}`, { method: 'DELETE' }),
  convert: (id: number) =>
    api<Customer>(`/api/leads/${id}/convert`, { method: 'POST', body: {} }),
}

export const webLeadApi = {
  resume: (filename: string) =>
    apiBlob(`/api/web-leads/resumes/${encodeURIComponent(filename)}`),
}

export const billingApi = {
  stats: () => api<BillingStats>('/api/billing/stats'),
  customers: (search?: string) => {
    const qs = search && search.trim() ? `?search=${encodeURIComponent(search.trim())}` : ''
    return api<BillingCustomer[]>(`/api/billing/customers${qs}`)
  },
  availableCustomers: () => api<AvailableCustomer[]>('/api/billing/customers/available'),
  managedCustomers: () => api<ManagedCustomer[]>('/api/billing/managed-customers'),
  customer: (id: number) => api<BillingCustomer>(`/api/billing/customers/${id}`),
  customerByCustomer: (customerId: number) =>
    api<BillingCustomer>(`/api/billing/customers/by-customer/${customerId}`),
  createCustomer: (payload: BillingCustomerCreate) =>
    api<BillingCustomer>('/api/billing/customers', { method: 'POST', body: payload }),
  updateCustomer: (id: number, payload: BillingCustomerUpdate) =>
    api<BillingCustomer>(`/api/billing/customers/${id}`, { method: 'PUT', body: payload }),
  deleteCustomer: (id: number) => api<void>(`/api/billing/customers/${id}`, { method: 'DELETE' }),

  services: (params?: { search?: string; category?: string; activeOnly?: boolean }) => {
    const query = new URLSearchParams()
    if (params?.search) query.set('search', params.search)
    if (params?.category) query.set('category', params.category)
    if (params?.activeOnly) query.set('active_only', 'true')
    const qs = query.toString()
    return api<Service[]>(qs ? `/api/billing/services?${qs}` : '/api/billing/services')
  },
  createService: (payload: ServiceCreate) =>
    api<Service>('/api/billing/services', { method: 'POST', body: payload }),
  updateService: (id: number, payload: ServiceUpdate) =>
    api<Service>(`/api/billing/services/${id}`, { method: 'PUT', body: payload }),
  deleteService: (id: number) => api<void>(`/api/billing/services/${id}`, { method: 'DELETE' }),

  subscriptions: (params?: { billingCustomerId?: number; status?: string }) => {
    const query = new URLSearchParams()
    if (params?.billingCustomerId != null) query.set('billing_customer_id', String(params.billingCustomerId))
    if (params?.status) query.set('status', params.status)
    const qs = query.toString()
    return api<Subscription[]>(qs ? `/api/billing/subscriptions?${qs}` : '/api/billing/subscriptions')
  },
  createSubscription: (payload: SubscriptionCreate) =>
    api<Subscription>('/api/billing/subscriptions', { method: 'POST', body: payload }),
  updateSubscription: (id: number, payload: SubscriptionUpdate) =>
    api<Subscription>(`/api/billing/subscriptions/${id}`, { method: 'PUT', body: payload }),
  deleteSubscription: (id: number) => api<void>(`/api/billing/subscriptions/${id}`, { method: 'DELETE' }),

  invoices: (params?: { billingCustomerId?: number; status?: string }) => {
    const query = new URLSearchParams()
    if (params?.billingCustomerId != null) query.set('billing_customer_id', String(params.billingCustomerId))
    if (params?.status) query.set('status', params.status)
    const qs = query.toString()
    return api<Invoice[]>(qs ? `/api/billing/invoices?${qs}` : '/api/billing/invoices')
  },
  createInvoice: (payload: InvoiceCreate) =>
    api<Invoice>('/api/billing/invoices', { method: 'POST', body: payload }),
  updateInvoice: (id: number, payload: InvoiceUpdate) =>
    api<Invoice>(`/api/billing/invoices/${id}`, { method: 'PUT', body: payload }),
  deleteInvoice: (id: number) => api<void>(`/api/billing/invoices/${id}`, { method: 'DELETE' }),

  billingCompanySettings: () => api<import('./types').BillingCompanySettings>('/api/v1/billing/settings/company'),
  updateBillingCompanySettings: (payload: import('./types').BillingCompanySettingsUpdate) =>
    api<import('./types').BillingCompanySettings>('/api/v1/billing/settings/company', { method: 'PUT', body: payload }),
  currencies: () => api<import('./types').BillingCurrency[]>('/api/v1/billing/currencies'),
  createCurrency: (payload: { code: string; name: string; symbol?: string | null; precision?: number; is_active?: boolean }) =>
    api<import('./types').BillingCurrency>('/api/v1/billing/currencies', { method: 'POST', body: payload }),
  exchangeRates: (params?: { base_currency?: string; quote_currency?: string }) => {
    const qs = new URLSearchParams()
    if (params?.base_currency) qs.set('base_currency', params.base_currency)
    if (params?.quote_currency) qs.set('quote_currency', params.quote_currency)
    const s = qs.toString()
    return api<import('./types').BillingExchangeRate[]>(`/api/v1/billing/exchange-rates${s ? `?${s}` : ''}`)
  },
  createExchangeRate: (payload: { base_currency: string; quote_currency: string; rate: number | string; effective_at: string; source?: string; is_active?: boolean }) =>
    api<import('./types').BillingExchangeRate>('/api/v1/billing/exchange-rates', { method: 'POST', body: payload }),
  billingAccess: () => api<import('./types').BillingAccess>('/api/v1/billing/me/access'),

  invoiceDocuments: (params?: { status?: string; billingCustomerId?: number; q?: string }) => {
    const qs = new URLSearchParams()
    if (params?.status) qs.set('status', params.status)
    if (params?.billingCustomerId != null) qs.set('billing_customer_id', String(params.billingCustomerId))
    if (params?.q) qs.set('q', params.q)
    const s = qs.toString()
    return api<import('./types').BillingInvoiceDocument[]>(`/api/v1/billing/invoices${s ? `?${s}` : ''}`)
  },
  invoiceDocument: (id: number) => api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}`),
  createInvoiceDocument: (payload: import('./types').BillingInvoiceDocumentPayload) =>
    api<import('./types').BillingInvoiceDocument>('/api/v1/billing/invoices', { method: 'POST', body: payload }),
  updateInvoiceDocument: (id: number, payload: import('./types').BillingInvoiceDocumentPayload) =>
    api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}`, { method: 'PUT', body: payload }),
  finalizeInvoiceDocument: (id: number) =>
    api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}/finalize`, { method: 'POST', body: {} }),
  sendInvoiceDocument: (id: number, payload: import('./types').BillingInvoiceSendPayload) =>
    api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}/send`, { method: 'POST', body: payload }),
  voidInvoiceDocument: (id: number, reason?: string) =>
    api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}/void${reason ? `?reason=${encodeURIComponent(reason)}` : ''}`, { method: 'POST', body: {} }),
  duplicateInvoiceDocument: (id: number) =>
    api<import('./types').BillingInvoiceDocument>(`/api/v1/billing/invoices/${id}/duplicate`, { method: 'POST', body: {} }),
  downloadInvoiceDocument: (id: number) => apiBlob(`/api/v1/billing/invoices/${id}/download?format=html`),
}

export const dashboardApi = {
  get: () => api<DashboardData>('/api/dashboard'),
}

const API_BASE = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

export const emailApi = {
  templates: () => api<EmailTemplate[]>('/api/email/templates'),
  createTemplate: (payload: Partial<EmailTemplate>) =>
    api<EmailTemplate>('/api/email/templates', { method: 'POST', body: payload }),
  updateTemplate: (id: number, payload: Partial<EmailTemplate>) =>
    api<EmailTemplate>(`/api/email/templates/${id}`, { method: 'PUT', body: payload }),
  deleteTemplate: (id: number) => api<void>(`/api/email/templates/${id}`, { method: 'DELETE' }),
  removeAllTemplates: () => api<{ deleted: number }>('/api/email/templates', { method: 'DELETE' }),
  render: (payload: EmailSendPayload) =>
    api<RenderedEmail>('/api/email/render', { method: 'POST', body: payload }),
  testTemplate: (payload: EmailTestTemplatePayload) =>
    api<EmailTestResult>('/api/email/settings/test-template', { method: 'POST', body: payload }),
  send: (payload: EmailSendPayload) =>
    api<EmailLog>('/api/email/send', { method: 'POST', body: payload }),
  logs: (params?: { customerId?: number; status?: string; q?: string; page?: number; page_size?: number }) => {
    const query = new URLSearchParams()
    if (params?.customerId != null) query.set('customer_id', String(params.customerId))
    if (params?.status) query.set('status', params.status)
    if (params?.q) query.set('q', params.q)
    if (params?.page != null) query.set('page', String(params.page))
    if (params?.page_size != null) query.set('page_size', String(params.page_size))
    const qs = query.toString()
    return api<{ items: EmailLog[]; total: number; page: number; page_size: number }>(
      qs ? `/api/email/logs?${qs}` : '/api/email/logs'
    )
  },
  stats: () => api<EmailLogStats>('/api/email/stats'),
  markReplied: (logId: number, replied = true) =>
    api<EmailLog>(`/api/email/logs/${logId}/reply`, { method: 'POST', body: { replied } }),
  convertToLead: (logId: number) =>
    api<Lead>(`/api/email/logs/${logId}/convert-to-lead`, { method: 'POST', body: {} }),
  retryLog: (logId: number) =>
    api<EmailLog>(`/api/email/logs/${logId}/retry`, { method: 'POST', body: {} }),
  resendLog: (logId: number) =>
    api<EmailLog>(`/api/email/logs/${logId}/resend`, { method: 'POST', body: {} }),
  bulk: (payload: EmailBulkPayload) =>
    api<EmailBulkResult>('/api/email/bulk', { method: 'POST', body: payload }),
  retryFailed: () =>
    api<EmailBulkResult>('/api/email/bulk/retry-failed', { method: 'POST', body: {} }),
  settings: () => api<EmailSettings>('/api/email/settings'),
  updateSettings: (payload: EmailSettingsUpdate) =>
    api<EmailSettings>('/api/email/settings', { method: 'PUT', body: payload }),
  testSmtp: (toEmail: string) =>
    api<{ ok: boolean; status: string; error: string | null }>('/api/email/settings/test', { method: 'POST', body: { to_email: toEmail } }),
  unsubscribed: () =>
    api<{ items: { id: number; email: string; source: string | null; unsubscribed_at: string }[]; total: number }>('/api/email/unsubscribed'),
  csvSample: (templateId: number) => {
    const token = getToken()
    return fetch(`${API_BASE}/api/email/templates/${templateId}/csv-sample`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    }).then(r => r.blob())
  },
  bulkCsv: async (file: File, templateId: number, scheduledAt?: string) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('template_id', String(templateId))
    if (scheduledAt) fd.append('scheduled_at', scheduledAt)
    const token = getToken()
    const resp = await fetch(`${API_BASE}/api/email/bulk/csv`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    })
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      throw new Error(typeof data?.detail === 'string' ? data.detail : `CSV upload failed (${resp.status})`)
    }
    return resp.json() as Promise<EmailCsvResult>
  },
  csvExecutions: () => api<EmailCsvExecution[]>('/api/email/csv-executions'),
  csvExecution: (executionId: number) =>
    api<EmailCsvExecution>(`/api/email/csv-executions/${executionId}`),
  csvExecutionDownload: async (executionId: number, kind: 'success' | 'bad'): Promise<Blob> => {
    const token = getToken()
    const resp = await fetch(`${API_BASE}/api/email/csv-executions/${executionId}/download/${kind}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!resp.ok) throw new Error(`Download failed (${resp.status})`)
    return resp.blob()
  },
}

export const documentApi = {
  sowGenerate: (payload: { customer_id: number; sow_title?: string; company?: string | null; sections: SowSectionIn[] }) =>
    api<Sow>('/api/documents/sow/generate', { method: 'POST', body: payload }),
  sows: (customerId?: number) =>
    api<Sow[]>(customerId ? `/api/documents/sows?customer_id=${customerId}` : '/api/documents/sows'),
  getSow: (id: number) => api<Sow>(`/api/documents/sows/${id}`),
  deleteSow: (id: number) => api<void>(`/api/documents/sows/${id}`, { method: 'DELETE' }),
  downloadSow: async (id: number): Promise<Blob> => {
    const resp = await fetch(`${API_BASE}/api/documents/sows/${id}/download`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    })
    if (!resp.ok) throw new Error(`Download failed (${resp.status})`)
    return resp.blob()
  },
  sendSowEmail: (id: number, recipientEmail?: string) => {
    const qs = recipientEmail ? `?recipient_email=${encodeURIComponent(recipientEmail)}` : ''
    return api<Sow>(`/api/documents/sows/${id}/send${qs}`, { method: 'POST', body: {} })
  },
  list: (customerId?: number, docType?: DocumentType) => {
    const qs = new URLSearchParams()
    if (customerId) qs.set('customer_id', String(customerId))
    if (docType) qs.set('doc_type', docType)
    const suffix = qs.toString()
    return api<CustomerDocument[]>(`/api/documents${suffix ? `?${suffix}` : ''}`)
  },
  update: (id: number, payload: { doc_type?: DocumentType; description?: string | null }) =>
    api<CustomerDocument>(`/api/documents/${id}`, { method: 'PATCH', body: payload }),
  upload: async (customerId: number, file: File, description?: string, docType: DocumentType = 'opportunity') => {
    const fd = new FormData()
    fd.append('file', file)
    const qs = new URLSearchParams({ customer_id: String(customerId), doc_type: docType })
    if (description) qs.set('description', description)
    const resp = await fetch(`${API_BASE}/api/documents?${qs}`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${getToken()}` },
      body: fd,
    })
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      throw new Error(typeof data?.detail === 'string' ? data.detail : `Upload failed (${resp.status})`)
    }
    return resp.json() as Promise<CustomerDocument>
  },
  generateBom: async (customerId: number) => {
    const qs = new URLSearchParams({ customer_id: String(customerId) })
    const resp = await fetch(`${API_BASE}/api/documents/bom/generate?${qs}`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${getToken()}` },
    })
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      throw new Error(typeof data?.detail === 'string' ? data.detail : `BOM generation failed (${resp.status})`)
    }
    return resp.json() as Promise<CustomerDocument>
  },
  download: async (id: number): Promise<Blob> => {
    const resp = await fetch(`${API_BASE}/api/documents/${id}`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    })
    if (!resp.ok) throw new Error(`Download failed (${resp.status})`)
    return resp.blob()
  },
  remove: (id: number) => api<void>(`/api/documents/${id}`, { method: 'DELETE' }),
  awsImport: async (customerId: number, link: string) => {
    const qs = new URLSearchParams({ customer_id: String(customerId), aws_calculator_link: link })
    const token = getToken()
    const resp = await fetch(`${API_BASE}/api/documents/aws-import?${qs}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      throw new Error(typeof data?.detail === 'string' ? data.detail : `AWS import failed (${resp.status})`)
    }
    return resp.json() as Promise<{ customer_id: number; aws_calculator_link: string | null; files_imported: string[]; bom_generated: boolean; bom_filename: string | null }>
  },
}

export const importApi = {
  excelCustomers: (url: string, updateExisting: boolean) =>
    api<ImportResult>('/api/import/excel-customers', {
      method: 'POST',
      body: { url, update_existing: updateExisting },
    }),
  excelFile: async (file: File, updateExisting: boolean) => {
    const fd = new FormData()
    fd.append('file', file)
    const token = getToken()
    const resp = await fetch(`${API_BASE}/api/import/customers/excel?update_existing=${updateExisting}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: fd,
    })
    if (!resp.ok) {
      const data = await resp.json().catch(() => null)
      throw new Error(typeof data?.detail === 'string' ? data.detail : `Import failed (${resp.status})`)
    }
    return resp.json() as Promise<ImportResult>
  },
}

export const diagramApi = {
  generate: (payload: DiagramGeneratePayload) =>
    api<Diagram>('/api/diagrams/generate', { method: 'POST', body: payload }),
  save: (payload: DiagramSavePayload) =>
    api<Diagram>('/api/diagrams/save', { method: 'POST', body: payload }),
  update: (id: number, payload: DiagramUpdatePayload) =>
    api<Diagram>(`/api/diagrams/${id}`, { method: 'PUT', body: payload }),
  list: (customerId?: number) =>
    api<Diagram[]>(customerId ? `/api/diagrams?customer_id=${customerId}` : '/api/diagrams'),
  get: (id: number) => api<Diagram>(`/api/diagrams/${id}`),
  remove: (id: number) => api<void>(`/api/diagrams/${id}`, { method: 'DELETE' }),
}

export const aiApi = {
  generate: (payload: AiGeneratePayload) =>
    api<AiResult>('/api/ai/generate', { method: 'POST', body: payload }),
}

export const outlookApi = {
  status: () => api<OutlookStatus>('/api/outlook/status'),
  authUrl: () => api<{ url: string }>('/api/outlook/auth/url'),
  disconnect: () => api<void>('/api/outlook/disconnect', { method: 'POST' }),
  suggest: (payload: { attendees: string[]; duration_min: number; count: number }) =>
    api<{ slots: { label: string; start_at: string; end_at: string; is_free: boolean }[]; configured: boolean }>(
      '/api/outlook/suggest',
      { method: 'POST', body: payload },
    ),
}

export const meetingApi = {
  invites: () => api<MeetingInvite[]>('/api/meetings/invites'),
  createInvite: (payload: MeetingInviteCreate) =>
    api<MeetingInvite>('/api/meetings/invites', { method: 'POST', body: payload }),
  getInvite: (id: number) => api<MeetingInvite>(`/api/meetings/invites/${id}`),
  deleteInvite: (id: number) => api<void>(`/api/meetings/invites/${id}`, { method: 'DELETE' }),
  availabilityList: () => api<MeetingAvailability[]>('/api/meetings/availability'),
  createAvailability: (payload: MeetingAvailabilityCreate) =>
    api<MeetingAvailability>('/api/meetings/availability', { method: 'POST', body: payload }),
  getAvailability: (id: number) => api<MeetingAvailability>(`/api/meetings/availability/${id}`),
}

export const assistoneApi = {
  status: () => api<AssistOneStatus>('/api/assistone/status'),
  listMeetings: (status?: string) => api<AssistOneMeetingRow[]>(`/api/assistone/meetings${status ? `?status=${encodeURIComponent(status)}` : ''}`),
  meetings: (customerId: number) =>
    api<{ customer_id: number; meetings: AssistOneMeeting[] }>(`/api/customers/${customerId}/assistone/meetings`),
  approved: (customerId: number, meetingId: string) =>
    api<{ meeting_id: string; version_id: string; version: number; summary_text: string; action_items: Array<{ id: string; title: string; details: string | null; owner_email: string | null; due_at: string | null; idempotency_key: string; approval_status: string }> }>(`/api/customers/${customerId}/assistone/meetings/${meetingId}/approved`),
  tasks: (customerId: number) => api<CrmTask[]>(`/api/customers/${customerId}/tasks`),
  createTask: (customerId: number, payload: { title: string; description?: string | null; owner_email?: string | null; due_at?: string | null }) =>
    api<CrmTask>(`/api/customers/${customerId}/tasks`, { method: 'POST', body: payload }),
  createTaskFromAction: (customerId: number, payload: { source_meeting_id: string; summary_version_id: string; crm_customer_id: number; summary_text?: string | null; action_items: Array<{ idempotency_key: string; title: string; description?: string | null; owner_email?: string | null; due_at?: string | null }> }) =>
    api<{ crm_customer_id: number; summary_recorded: boolean; results: Record<string, { task_id: number | null; created: boolean }> }>(`/api/customers/${customerId}/assistone/tasks`, { method: 'POST', body: payload }),
  linkMeeting: (meetingId: string, crmCustomerId: number) =>
    api<{ meeting_id: string; crm_customer_id: number; match_method: string }>(`/api/assistone/meetings/${meetingId}/crm-link`, { method: 'POST', body: { crm_customer_id: crmCustomerId } }),
  connect: () => api<{ user_ref_id: string; crm_user_id: number; consent_status: string }>('/api/assistone/connect', { method: 'POST', body: {} }),
}

export const publicMeetingApi = {
  getAvailability: (token: string) =>
    api<MeetingAvailability>(`/api/public/meetings/availability/${token}`),
  select: (token: string, option: 1 | 2 | 3) =>
    api<MeetingAvailability>(`/api/public/meetings/availability/${token}/select`, {
      method: 'POST',
      body: { option },
    }),
  form: (token: string, payload: AvailabilityFormSubmit) =>
    api<MeetingAvailability>(`/api/public/meetings/availability/${token}/form`, {
      method: 'POST',
      body: payload,
    }),
}

export const passwordApi = {
  list: () => api<PasswordEntry[]>('/api/passwords'),
  summary: () => api<PasswordVaultSummary>('/api/passwords/summary'),
  users: () => api<PasswordVaultUser[]>('/api/passwords/users'),
  audit: (entryId?: number) =>
    api<PasswordAudit[]>(`/api/passwords/audit${entryId ? `?entry_id=${entryId}` : ''}`),
  generate: (options: { length: number; upper: boolean; lower: boolean; digits: boolean; symbols: boolean }) =>
    api<{ password: string }>(
      `/api/passwords/generate?length=${options.length}&upper=${options.upper}&lower=${options.lower}&digits=${options.digits}&symbols=${options.symbols}`,
    ),
  generateTotpSecret: () => api<{ secret: string }>('/api/passwords/totp-secret'),
  logCopy: (id: number) =>
    api<void>(`/api/passwords/${id}/audit?action=copied`, { method: 'POST', body: {} }),
  get: (id: number) => api<PasswordEntry>(`/api/passwords/${id}`),
  reveal: (id: number) => api<{ password: string; totp_secret: string | null }>(`/api/passwords/${id}/reveal`, { method: 'POST', body: {} }),
  totp: (id: number) => api<{ code: string; seconds_remaining: number }>(`/api/passwords/${id}/totp`),
  shares: (id: number) => api<PasswordShare[]>(`/api/passwords/${id}/shares`),
  updateShares: (id: number, shares: Array<{ user_id: number; permission: 'view' | 'edit' }>) =>
    api<PasswordShare[]>(`/api/passwords/${id}/shares`, { method: 'PUT', body: { shares } }),
  create: (payload: PasswordEntryPayload) =>
    api<PasswordEntry>('/api/passwords', { method: 'POST', body: payload }),
  update: (id: number, payload: PasswordEntryPayload) =>
    api<PasswordEntry>(`/api/passwords/${id}`, { method: 'PUT', body: payload }),
  remove: (id: number) => api<void>(`/api/passwords/${id}`, { method: 'DELETE' }),
  export: () => api<PasswordVaultExport>('/api/passwords/export'),
  import: (payload: PasswordVaultExport | { entries: unknown[] }) =>
    api<PasswordImportResult>('/api/passwords/import', { method: 'POST', body: payload }),
}

export const configApi = {
  // Lookup: deal statuses
  statuses: () => api<ConfigLookup[]>('/api/config/statuses'),
  createStatus: (payload: { name: string; color: string }) =>
    api<ConfigLookup>('/api/config/statuses', { method: 'POST', body: payload }),
  updateStatus: (id: number, payload: { name: string; color: string }) =>
    api<ConfigLookup>(`/api/config/statuses/${id}`, { method: 'PUT', body: payload }),
  deleteStatus: (id: number) => api<void>(`/api/config/statuses/${id}`, { method: 'DELETE' }),

  // Lookup: segments
  segments: () => api<SegmentConfig[]>('/api/config/segments'),
  createSegment: (payload: Partial<SegmentConfig>) => api<SegmentConfig>('/api/config/segments', { method: 'POST', body: payload }),
  updateSegment: (id: number, payload: Partial<SegmentConfig>) => api<SegmentConfig>(`/api/config/segments/${id}`, { method: 'PUT', body: payload }),
  deleteSegment: (id: number) => api<void>(`/api/config/segments/${id}`, { method: 'DELETE' }),

  // Lookup: cloud operators
  cloudOperators: () => api<ConfigLookup[]>('/api/config/cloud-operators'),
  createCloudOperator: (payload: { name: string }) => api<ConfigLookup>('/api/config/cloud-operators', { method: 'POST', body: payload }),
  updateCloudOperator: (id: number, payload: { name: string }) => api<ConfigLookup>(`/api/config/cloud-operators/${id}`, { method: 'PUT', body: payload }),
  deleteCloudOperator: (id: number) => api<void>(`/api/config/cloud-operators/${id}`, { method: 'DELETE' }),

  // Lookup: update tags
  updateTags: () => api<ConfigLookup[]>('/api/config/update-tags'),
  createUpdateTag: (payload: { name: string; color: string }) => api<ConfigLookup>('/api/config/update-tags', { method: 'POST', body: payload }),
  updateUpdateTag: (id: number, payload: { name: string; color: string }) => api<ConfigLookup>(`/api/config/update-tags/${id}`, { method: 'PUT', body: payload }),
  deleteUpdateTag: (id: number) => api<void>(`/api/config/update-tags/${id}`, { method: 'DELETE' }),

  // Teams
  teams: () => api<TeamsConfig>('/api/config/teams'),
  updateTeams: (payload: Partial<TeamsConfig>) => api<TeamsConfig>('/api/config/teams', { method: 'PUT', body: payload }),

  // Storage
  storage: () => api<StorageConfig>('/api/config/storage'),
  updateStorage: (payload: Partial<StorageConfig>) => api<StorageConfig>('/api/config/storage', { method: 'PUT', body: payload }),

  // Application URL
  appUrl: () => api<AppUrlConfig>('/api/config/app-url'),
  updateAppUrl: (payload: Partial<AppUrlConfig>) => api<AppUrlConfig>('/api/config/app-url', { method: 'PUT', body: payload }),

  // AI
  ai: () => api<AIConfig>('/api/config/ai'),
  updateAi: (payload: Partial<AIConfig> & { api_key?: string }) => api<AIConfig>('/api/config/ai', { method: 'PUT', body: payload }),

  // Meeting availability
  meetingAvailability: () => api<MeetingAvailabilityConfig>('/api/config/meeting-availability'),
  updateMeetingAvailability: (payload: Partial<MeetingAvailabilityConfig>) =>
    api<MeetingAvailabilityConfig>('/api/config/meeting-availability', { method: 'PUT', body: payload }),

  // Outlook / Teams
  outlook: () => api<OutlookConfig>('/api/config/outlook'),
  updateOutlook: (payload: Partial<OutlookConfig> & { client_secret?: string }) =>
    api<OutlookConfig>('/api/config/outlook', { method: 'PUT', body: payload }),

  // DocuSign
  docusign: () => api<DocusignConfig>('/api/config/docusign'),
  updateDocusign: (payload: Partial<DocusignConfig> & { private_key?: string }) => api<DocusignConfig>('/api/config/docusign', { method: 'PUT', body: payload }),

  // Restart
  restart: () => api<{ status: string; started_at: string }>('/api/config/restart', { method: 'POST', body: {} }),
}

export * from './manageServices'
