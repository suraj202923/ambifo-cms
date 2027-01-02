export interface User {
  id: number
  username: string
  email: string
  full_name: string | null
  is_admin: boolean
  is_active: boolean
  created_at: string
}

export interface AdminUserCreate {
  username: string
  email: string
  password: string
  full_name?: string | null
  is_admin?: boolean
}

export interface AdminUserUpdate {
  email?: string | null
  full_name?: string | null
  is_active?: boolean
  is_admin?: boolean
  new_password?: string | null
}

export interface Customer {
  id: number
  account_name: string | null
  customer_name: string
  designation: string | null
  email: string
  alternate_emails: string | null
  phone: string | null
  cloud: string | null
  main_page_address: string | null
  billing: string | null
  city: string | null
  distributor: string | null
  account_manager_name: string | null
  account_manager_email: string | null
  manage_services: boolean
  aws_id: string | null
  aws_calculator_link: string | null
  opportunity_id: string | null
  segment: string | null
  deal_status: string | null
  comment: string | null
  next_action_planned: string | null
  assign_to_user_id: number | null
  sr_no: number | null
  created_at: string
  updated_at: string
}

export type CustomerCreate = Omit<
  Customer,
  'id' | 'sr_no' | 'created_at' | 'updated_at'
>

export type CustomerUpdate = Partial<CustomerCreate>

export interface CustomerStats {
  total: number
  open: number
  won: number
  lost: number
  segments: number
  clouds: number
}

export interface History {
  id: number
  customer_id: number
  changed_by: string | null
  action: string
  tag_name: string | null
  changes_summary: string
  remark: string | null
  created_at: string
}

export interface Financial {
  id: number
  customer_id: number
  expected_mrr: number | null
  expected_arr: number | null
  expected_credit_customer: number | null
  expected_credit_ambifo: number | null
  actual_mrr: number | null
  actual_arr: number | null
  actual_credit_customer: number | null
  actual_credit_ambifo: number | null
  credits_requested: number | null
  credits_gets: number | null
  phases_to_distribute: number | null
}

export interface Lead {
  id: number
  lead_name: string | null
  email: string | null
  phone: string | null
  company: string | null
  city: string | null
  source: string | null
  tags: string | null
  notes: string | null
  is_active: boolean
  lead_status: string
  last_emailed_at: string | null
  last_email_status: string | null
  converted_at: string | null
  converted_customer_id: number | null
  source_log_id: number | null
  source_log_subject: string | null
  source_log_sent_at: string | null
  raw_payload: string | null
  created_at: string
  updated_at: string
}

export type LeadCreate = Pick<
  Lead,
  'lead_name' | 'email' | 'phone' | 'company' | 'city' | 'source' | 'tags' | 'notes'
> & { lead_status?: string }

export type LeadUpdate = Partial<LeadCreate> & { is_active?: boolean }

export interface LeadStats {
  total: number
  new: number
  contacted: number
  qualified: number
  converted: number
  lost: number
}

export interface DashboardData {
  kpis: {
    total_customers: number
    total_leads: number
    open_opportunities: number
    total_mrr: number
    total_arr: number
    customers_added_30d: number
  }
  by_status: { name: string; color: string; count: number }[]
  by_segment: { name: string; count: number }[]
  by_assignee: { name: string; count: number }[]
  recent_history: {
    id: number
    customer_id: number
    changed_by: string | null
    action: string
    tag_name: string | null
    changes_summary: string
    created_at: string | null
  }[]
  opportunities_by_month: { month: string; count: number }[]
}

export interface Lookups {
  statuses: { id: number; name: string; color: string }[]
  segments: { id: number; name: string }[]
  cloud_operators: { id: number; name: string }[]
  update_tags: { id: number; name: string; color: string }[]
  users: { id: number; username: string }[]
}

// ------------------------------------------------------------------ Email
export interface EmailTemplate {
  id: number
  name: string
  subject_template: string
  body_template: string
  is_active: boolean
  is_system?: boolean
  usage_count?: number
  created_at: string
}

export interface EmailLog {
  id: number
  customer_id: number | null
  template_id: number | null
  recipient_email: string | null
  email_type: string
  subject: string
  body: string
  status: string
  queue_status: string
  error_message: string | null
  retry_count: number
  replied_at: string | null
  lead_id: number | null
  created_at: string
}

export interface EmailLogStats {
  total: number
  sent: number
  dev_mode: number
  failed: number
  queued: number
  processing: number
  replied: number
}

export interface EmailCsvResult {
  execution_id: number
  total_rows: number
  valid_rows: number
  invalid_rows: number
  unsubscribed_rows: number
  queued: number
  scheduled_at: string | null
  errors: string[]
}

export interface EmailCsvExecution {
  id: number
  template_id: number | null
  uploaded_filename: string
  total_rows: number
  unsubscribed_rows: number
  invalid_rows: number
  sent_rows: number
  failed_rows: number
  pending: number | null
  scheduled_at: string | null
  created_at: string
}

export interface EmailSendPayload {
  email_type?: string
  recipient_email: string
  template_id?: number | null
  subject?: string | null
  body?: string | null
  context?: Record<string, string>
  customer_id?: number | null
  cc_emails?: string[] | null
}

export type BulkEmailMode =
  | 'all_customers'
  | 'all_leads'
  | 'customers_by_status'
  | 'customers_by_segment'
  | 'select_customers'
  | 'manual_emails'

export interface EmailBulkPayload {
  email_type?: string
  template_id?: number | null
  subject?: string | null
  body?: string | null
  mode: BulkEmailMode
  filter_value?: string | null
  customer_ids?: number[]
  manual_emails?: string[]
  context?: Record<string, string>
}

export interface EmailBulkResult {
  mode: string
  attempted: number
  queued: number
  failed: number
  errors: string[]
}

export interface RenderedEmail {
  subject: string
  body: string
}

export interface EmailTestTemplatePayload {
  to_email: string
  template_id: number
  customer_id?: number | null
  context?: Record<string, string>
}

export interface EmailTestResult {
  ok: boolean
  status: string
  error: string | null
}

export interface EmailSettings {
  smtp_host: string
  smtp_port: number
  smtp_username: string
  smtp_use_tls: boolean
  smtp_mail_from: string
  smtp_password_set: boolean
  app_base_url: string
}

export type EmailSettingsUpdate = Partial<{
  smtp_host: string | null
  smtp_port: number
  smtp_username: string | null
  smtp_password: string | null
  smtp_use_tls: boolean
  smtp_mail_from: string | null
  app_base_url: string | null
}>

// ------------------------------------------------------------------ Documents / SOW
export interface SowSectionIn {
  title: string
  body: string
}

export interface Sow {
  id: number
  customer_id: number
  sow_title: string | null
  version: string
  status: string
  content_html: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}

export const DOCUMENT_TYPES = ['opportunity', 'billing', 'manage_services'] as const

export type DocumentType = typeof DOCUMENT_TYPES[number]

export const documentTypeLabels: Record<DocumentType, string> = {
  opportunity: 'Opportunity',
  billing: 'Billing document',
  manage_services: 'Manage services document',
}

export const documentTypeShortLabels: Record<DocumentType, string> = {
  opportunity: 'Opportunity',
  billing: 'Billing',
  manage_services: 'Manage services',
}

export interface CustomerDocument {
  id: number
  customer_id: number
  original_filename: string
  storage_backend: string
  blob_url: string | null
  file_size_bytes: number | null
  mime_type: string | null
  description: string | null
  doc_type: DocumentType
  uploaded_by: string | null
  created_at: string
}

// ------------------------------------------------------------------ Diagrams
export interface Diagram {
  id: number
  customer_id: number
  diagram_name: string
  macro_key: string
  diagram_content: string
  aws_calculator_link: string | null
  is_active: boolean
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface DiagramGeneratePayload {
  customer_id: number
  diagram_name: string
  macro_key?: string
  title?: string | null
  entities?: string[]
  ai_generated?: string | null
  aws_calculator_link?: string | null
}

export interface DiagramSavePayload {
  customer_id: number
  diagram_name: string
  macro_key?: string
  diagram_content: string
  aws_calculator_link?: string | null
}

export interface DiagramUpdatePayload {
  diagram_name?: string
  diagram_content?: string
  aws_calculator_link?: string | null
  is_active?: boolean
}

// ------------------------------------------------------------------ Import
export interface ImportResult {
  entity: string
  created: number
  created_ids: number[]
  skipped: number
  updated: number
  errors: string[]
}

// ------------------------------------------------------------------ AI
export interface AiGeneratePayload {
  provider: 'openai' | 'gemini'
  prompt: string
  api_key: string
  model?: string
  max_tokens?: number
}

export interface AiResult {
  content: string
}

// ------------------------------------------------------------------ Meetings
export interface OutlookStatus {
  connected: boolean
  email: string | null
  display_name: string | null
  expires_at: string | null
  scopes: string | null
  configured: boolean
}

export interface OutlookConfig {
  tenant_id: string
  client_id: string
  redirect_uri: string
  enabled: boolean
  client_secret_set: boolean
}

export interface FreeBusySlotOut {
  label: string
  start_at: string
  end_at: string
  is_free: boolean
  busy: string[]
}

export interface MeetingInvite {
  id: number
  customer_id: number
  customer_name: string | null
  recipient_email: string
  subject: string
  meeting_link: string
  agenda: string | null
  required_data: string | null
  scheduled_at: string | null
  outlook_event_id: string | null
  outlook_event_url: string | null
  delivery: string
  created_by: string | null
  created_at: string
}

export interface MeetingInviteCreate {
  customer_id: number
  recipient_email?: string | null
  subject?: string | null
  meeting_link: string
  agenda?: string | null
  required_data?: string | null
  scheduled_at?: string | null
  sync_outlook?: boolean
  teams_meeting?: boolean
  send_via_outlook?: boolean
}

export interface MeetingAvailability {
  id: number
  token: string
  customer_id: number
  customer_name: string | null
  recipient_email: string
  subject: string
  option_1_at: string
  option_2_at: string
  option_3_at: string
  customer_option_1_at: string | null
  customer_option_2_at: string | null
  customer_option_3_at: string | null
  extra_recipients: string | null
  customer_note: string | null
  customer_submitted_at: string | null
  selected_option: number | null
  selected_at: string | null
  expires_at: string | null
  status: string
  outlook_free_busy: FreeBusySlotOut[] | null
  delivery: string
  created_by: string | null
  created_at: string
}

export interface MeetingAvailabilityCreate {
  customer_id: number
  recipient_email?: string | null
  subject?: string | null
  option_1_at: string
  option_2_at: string
  option_3_at: string
  expires_days?: number
  check_outlook?: boolean
  send_via_outlook?: boolean
}

export interface AvailabilityFormSubmit {
  option_1_at: string
  option_2_at: string
  option_3_at: string
extra_recipients?: string | null
  customer_note?: string | null
}

// ------------------------------------------------------------------ Password manager
export type PasswordCategory = 'aws_account' | 'banking_account' | 'contact' | 'other'
export type PasswordPermission = 'view' | 'edit'
export type RotationStatus = 'ok' | 'due_soon' | 'overdue'

export interface PasswordEntry {
  id: number
  owner_id: number
  owner_username: string | null
  created_by: string | null
  updated_by: string | null
  category: PasswordCategory
  title: string
  username: string | null
  website: string | null
  tag: string | null
  notes: string | null
  has_password: boolean
  has_totp: boolean
  password: string | null
  rotation_days: number
  password_updated_at: string | null
  expires_at: string | null
  days_until_expiry: number | null
  rotation_status: RotationStatus
  can_edit: boolean
  is_owner: boolean
  shared_by: string | null
  created_at: string
  updated_at: string
}

export interface PasswordEntryPayload {
  category: PasswordCategory
  title: string
  username?: string | null
  password?: string | null
  website?: string | null
  tag?: string | null
  notes?: string | null
  rotation_days?: number
  totp_secret?: string | null
  clear_totp?: boolean
}

export interface PasswordVaultUser {
  id: number
  username: string
  email: string
  full_name: string | null
  is_admin: boolean
}

export interface PasswordShare {
  user_id: number
  username: string
  email: string
  full_name: string | null
  permission: PasswordPermission
  created_at: string
}

export interface PasswordAudit {
  id: number
  entry_id: number | null
  entry_title: string
  action: string
  actor: string | null
  target: string | null
  detail: string | null
  created_at: string
}

export interface PasswordVaultSummary {
  total: number
  by_category: Record<PasswordCategory, number>
  due_soon: number
  overdue: number
  shared: number
  totp_enabled: number
}

export interface PasswordVaultExport {
  format: string
  version: number
  exported_at: string
  entries: Array<{
    category: PasswordCategory
    title: string
    username: string | null
    password_encrypted: string
    totp_secret_encrypted: string | null
    website: string | null
    tag: string | null
    notes: string | null
    rotation_days: number
  }>
}

export interface PasswordImportResult {
  imported: number
  skipped: number
}

export const PASSWORD_CATEGORIES: PasswordCategory[] = [
  'aws_account',
  'banking_account',
  'contact',
  'other',
]

export const passwordCategoryLabels: Record<PasswordCategory, string> = {
  aws_account: 'AWS Accounts',
  banking_account: 'Banking Accounts',
  contact: 'Contacts',
  other: 'Other / General',
}

export const passwordAuditLabels: Record<string, string> = {
  created: 'Created',
  viewed: 'Viewed',
  revealed: 'Revealed password',
  copied: 'Copied secret',
  updated: 'Updated',
  deleted: 'Deleted',
  shared: 'Shared',
  unshared: 'Access revoked',
  imported: 'Imported',
  exported: 'Exported',
  totp_used: 'Generated 2FA code',
  rotated: 'Rotated password',
}

// ------------------------------------------------------------------ Billing & Services
export type BillingStatus = 'onboarding' | 'active' | 'suspended' | 'archived'
export type PaymentMethod = 'bank_transfer' | 'credit_card' | 'ach' | 'cheque' | 'portal'
export type BillingCycle = 'monthly' | 'quarterly' | 'annual' | 'one_time'
export type InvoiceDelivery = 'email' | 'portal' | 'postal'

export interface BillingCustomer {
  id: number
  customer_id: number
  customer_name: string | null
  customer_email: string | null
  company_name: string | null
  billing_email: string | null
  billing_phone: string | null
  address_line1: string | null
  address_line2: string | null
  city: string | null
  state: string | null
  postal_code: string | null
  country: string | null
  tax_id: string | null
  gst_treatment: string | null
  place_of_supply: string | null
  pan: string | null
  tax_preference: string | null
  trading_name: string | null
  registration_number: string | null
  website: string | null
  industry: string | null
  billing_contact_name: string | null
  billing_cc_emails: string | null
  account_manager_name: string | null
  account_manager_email: string | null
  status: BillingStatus
  onboarded_at: string | null
  payment_terms: string
  currency: string
  payment_method: PaymentMethod
  po_required: boolean
  po_number: string | null
  billing_cycle: BillingCycle
  tax_rate: number
  credit_limit: number
  invoice_prefix: string | null
  invoice_delivery: InvoiceDelivery
  invoice_notes: string | null
  contract_reference: string | null
  contract_start_date: string | null
  contract_end_date: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface BillingCustomerCreate {
  customer_id: number
  company_name?: string | null
  billing_email?: string | null
  billing_phone?: string | null
  address_line1?: string | null
  address_line2?: string | null
  city?: string | null
  state?: string | null
  postal_code?: string | null
  country?: string | null
  tax_id?: string | null
  gst_treatment?: string | null
  place_of_supply?: string | null
  pan?: string | null
  tax_preference?: string | null
  trading_name?: string | null
  registration_number?: string | null
  website?: string | null
  industry?: string | null
  billing_contact_name?: string | null
  billing_cc_emails?: string | null
  account_manager_name?: string | null
  account_manager_email?: string | null
  status?: BillingStatus
  onboarded_at?: string | null
  payment_terms?: string
  currency?: string
  payment_method?: PaymentMethod
  po_required?: boolean
  po_number?: string | null
  billing_cycle?: BillingCycle
  tax_rate?: number
  credit_limit?: number
  invoice_prefix?: string | null
  invoice_delivery?: InvoiceDelivery
  invoice_notes?: string | null
  contract_reference?: string | null
  contract_start_date?: string | null
  contract_end_date?: string | null
  notes?: string | null
}

export type BillingCustomerUpdate = Partial<Omit<BillingCustomerCreate, 'customer_id'>>

export interface Service {
  id: number
  name: string
  description: string | null
  category: string | null
  unit_price: number
  billing_interval: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ServiceCreate {
  name: string
  description?: string | null
  category?: string | null
  unit_price?: number
  billing_interval?: string
  is_active?: boolean
}

export type ServiceUpdate = Partial<ServiceCreate>

export interface Subscription {
  id: number
  billing_customer_id: number
  service_id: number
  service_name: string | null
  billing_customer_name: string | null
  quantity: number
  unit_price: number | null
  status: string
  start_date: string | null
  end_date: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export interface SubscriptionCreate {
  billing_customer_id: number
  service_id: number
  quantity?: number
  unit_price?: number | null
  status?: string
  start_date?: string | null
  end_date?: string | null
  notes?: string | null
}

export type SubscriptionUpdate = Partial<SubscriptionCreate>

export interface Invoice {
  id: number
  number: string
  billing_customer_id: number
  billing_customer_name: string | null
  subscription_id: number | null
  subscription_label: string | null
  issue_date: string | null
  due_date: string | null
  subtotal: number
  tax: number
  total: number
  status: string
  notes: string | null
  created_at: string
  updated_at: string
}

export interface InvoiceCreate {
  number?: string | null
  billing_customer_id: number
  subscription_id?: number | null
  issue_date?: string | null
  due_date?: string | null
  subtotal?: number
  tax?: number
  total?: number | null
  status?: string
  notes?: string | null
}

export type InvoiceUpdate = Partial<InvoiceCreate>

export interface ManagedCustomer {
  id: number
  customer_name: string
  account_name: string | null
  email: string | null
  phone: string | null
  city: string | null
  distributor: string | null
  account_manager_name: string | null
  account_manager_email: string | null
  billing_customer_id: number | null
}

export interface BillingStats {
  billing_customers: number
  services: number
  active_subscriptions: number
  invoices: number
  outstanding_total: number
  paid_total: number
}

export interface AvailableCustomer {
  id: number
  customer_name: string
  email: string
}

// ------------------------------------------------------------------ Configuration
export interface ConfigLookup {
  id: number
  name: string
  color?: string
  is_active?: boolean
}

export interface SegmentConfig extends ConfigLookup {
  credit_percentage: number | null
  credit_on_arr: boolean
  credit_percentage_customer: number | null
  credit_percentage_ambifo: number | null
  credit_basis_mrr: boolean
  credit_basis_arr: boolean
}

export interface TeamsConfig { webhook_url: string; enabled: boolean }
export interface StorageConfig { backend: string; docs_dir: string; max_upload_mb: number; onedrive_folder_link: string }
export interface AppUrlConfig { base_url: string }
export interface AIConfig { provider: string; model: string; api_key_set: boolean; max_tokens: number }
export interface MeetingAvailabilityConfig { default_duration_min: number; default_expiry_days: number }
export interface DocusignConfig {
  integration_key: string
  account_id: string
  base_url: string
  private_key_set: boolean
  enabled: boolean
}

export interface AssistOneActionItem {
  id: string
  title: string
  details: string | null
  owner_email: string | null
  origin: 'explicit' | 'inferred'
  due_at: string | null
  segment_refs: number[]
  approval_status: 'pending' | 'approved' | 'rejected'
}

export interface AssistOneSummary {
  id: string
  meeting_id: string
  transcript_id: string
  version: number
  status: string
  summary_text: string
  decisions: Array<{ text: string; segment_refs: number[]; origin: string }>
  action_items: AssistOneActionItem[]
  model_ref: string | null
  prompt_version: string | null
  approved_at: string | null
}

export interface AssistOneMeeting {
  meeting_id: string
  subject: string | null
  start_at: string | null
  end_at: string | null
  status: string
  approved_summary: AssistOneSummary | null
}

export interface CrmTask {
  id: number
  customer_id: number
  title: string
  description: string | null
  status: string
  owner_user_id: number | null
  due_at: string | null
  source: string
  source_meeting_id: string | null
  source_version_id: string | null
  source_action_item_id: string | null
  idempotency_key: string
  approved_by: string | null
  created_by: number | null
  created_at: string | null
}

export interface AssistOneStatus {
  configured: boolean
  api_url_set: boolean
  signing_key_set: boolean
  user_email: string
}

export interface AssistOneMeetingRow {
  id: string
  subject: string | null
  start_at: string | null
  end_at: string | null
  status: string
  crm_customer_id: number | null
  blocked_code: string | null
  consent_acknowledged: boolean
  transcript_ready: boolean
}

// ------------------------------------------------------------------ Billing foundation (Phase 1)
export interface BillingCompanySettings {
  id: number
  company_name: string
  legal_name: string | null
  trade_name: string | null
  gstin: string | null
  pan: string | null
  email: string | null
  phone: string | null
  website: string | null
  address_line1: string | null
  address_line2: string | null
  city: string | null
  state: string | null
  state_code: string | null
  postal_code: string | null
  country: string | null
  logo_url: string | null
  invoice_prefix: string
  estimate_prefix: string
  credit_note_prefix: string
  debit_note_prefix: string
  payment_prefix: string
  fiscal_year_start_month: number
  default_currency: string
  payment_terms_days: number
  invoice_terms: string | null
  payment_instructions: string | null
  bank_name: string | null
  bank_account_name: string | null
  bank_account_number: string | null
  bank_ifsc: string | null
  bank_swift: string | null
  updated_by: string | null
  created_at: string
  updated_at: string
}

export type BillingCompanySettingsUpdate = Partial<Omit<BillingCompanySettings, 'id' | 'created_at' | 'updated_at' | 'updated_by'>>

export interface BillingCurrency {
  id: number
  code: string
  name: string
  symbol: string | null
  precision: number
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface BillingExchangeRate {
  id: number
  base_currency: string
  quote_currency: string
  rate: string | number
  effective_at: string
  source: string
  created_by: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface BillingAccess {
  user_id: number
  username: string
  is_admin: boolean
  billing_role: 'admin' | 'finance' | 'sales'
}

export type BillingTaxType = 'intra_state' | 'inter_state' | 'export' | 'none'

export interface BillingInvoiceItem {
  id?: number
  invoice_id?: number
  sort_order?: number
  description: string
  hsn_sac?: string | null
  quantity: number
  unit_price: number
  discount_amount?: number
  tax_rate?: number
  tax_amount?: number
  line_total?: number
}

export interface BillingInvoiceTaxLine {
  id: number
  invoice_id: number
  item_id?: number | null
  tax_name: string
  tax_type: string
  rate: number
  taxable_amount: number
  tax_amount: number
}

export interface BillingInvoiceDocument {
  id: number
  number: string | null
  billing_customer_id: number
  billing_customer_name: string | null
  issue_date: string | null
  due_date: string | null
  currency_code: string
  exchange_rate: number
  tax_type: BillingTaxType
  place_of_supply: string | null
  gst_treatment: string | null
  is_tax_inclusive: boolean
  subtotal: number
  discount_total: number
  tax: number
  total: number
  status: string
  notes: string | null
  finalized_at: string | null
  sent_at: string | null
  voided_at: string | null
  void_reason: string | null
  created_at: string
  updated_at: string
  items: BillingInvoiceItem[]
  tax_lines: BillingInvoiceTaxLine[]
}

export interface BillingInvoiceDocumentPayload {
  billing_customer_id: number
  number?: string | null
  issue_date?: string | null
  due_date?: string | null
  currency_code?: string
  exchange_rate?: number
  tax_type?: BillingTaxType
  place_of_supply?: string | null
  gst_treatment?: string | null
  is_tax_inclusive?: boolean
  notes?: string | null
  items: BillingInvoiceItem[]
}

export interface BillingInvoiceSendPayload {
  recipient_email?: string | null
  cc?: string[]
  subject?: string | null
  message?: string | null
  mark_sent?: boolean
}

