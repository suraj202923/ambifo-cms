import { api } from './client'

export type ManageStatus = 'active' | 'inactive'
export type ConfigurationType = 'boolean' | 'coverage' | 'frequency' | 'conditional' | 'sla' | 'custom'

export interface Paged<T> {
  items: T[]
  total: number
  limit: number
  offset: number
}

export interface ServiceCategory {
  id: number
  name: string
  code: string
  description: string | null
  display_order: number
  status: ManageStatus
  created_at: string
  updated_at: string
}

export interface ServiceCategoryCreate {
  name: string
  code: string
  description?: string | null
  display_order?: number
  status?: ManageStatus
}

export type ServiceCategoryUpdate = Partial<ServiceCategoryCreate>

export interface AllowedValue {
  id: number
  value: string
  label: string | null
  sort_order: number
}

export interface AllowedValueCreate {
  value: string
  label?: string | null
  sort_order?: number
}

export type AllowedValueUpdate = Partial<AllowedValueCreate>

export interface ManagedService {
  id: number
  category_id: number
  code: string
  name: string
  description: string | null
  service_type: string
  configuration_type: ConfigurationType
  coverage: string | null
  frequency: string | null
  default_value_text: string | null
  default_value_number: number | null
  unit: string | null
  status: ManageStatus
  sort_order: number
  category_name: string | null
  allowed_value_values: string[]
  created_at: string
  updated_at: string
}

export interface ManagedServiceCreate {
  category_id: number
  code: string
  name: string
  description?: string | null
  service_type?: string
  configuration_type?: ConfigurationType
  coverage?: string | null
  frequency?: string | null
  default_value_text?: string | null
  default_value_number?: number | null
  unit?: string | null
  status?: ManageStatus
  sort_order?: number
  allowed_values?: string[]
}

export type ManagedServiceUpdate = Partial<ManagedServiceCreate>

export interface ServicePlan {
  id: number
  plan_key: string
  name: string
  description: string | null
  version: number
  is_current: boolean
  price_amount: number
  price_period: string
  currency: string
  status: ManageStatus
  feature_count: number
  created_at: string
  updated_at: string
}

export interface ServicePlanCreate {
  plan_key: string
  name: string
  description?: string | null
  price_amount?: number
  price_period?: string
  currency?: string
  status?: ManageStatus
}

export type ServicePlanUpdate = Partial<ServicePlanCreate>

export interface PlanVersionCreate {
  description?: string | null
  price_amount?: number | null
  price_period?: string | null
  currency?: string | null
  copy_features?: boolean
}

export interface PlanFeature {
  id: number
  plan_id: number
  service_id: number
  service_code: string | null
  service_name: string | null
  category_name: string | null
  configuration_type: ConfigurationType | null
  value_text: string | null
  value_number: number | null
  value_boolean: boolean | null
  coverage: string | null
  frequency: string | null
  response_minutes: number | null
  resolution_minutes: number | null
  sla_percent: number | null
  notes: string | null
  allowed_value_label: string | null
  display_value: string | null
  updated_at: string
}

export interface PlanFeatureInput {
  value_text?: string | null
  value_number?: number | null
  value_boolean?: boolean | null
  allowed_value?: string | null
  coverage?: string | null
  frequency?: string | null
  response_minutes?: number | null
  resolution_minutes?: number | null
  sla_percent?: number | null
  notes?: string | null
}

export interface ComparisonValue {
  plan_key: string
  plan_name: string
  value: string | null
  feature_id: number | null
}

export interface ComparisonRow {
  service_id: number
  service_code: string
  service_name: string
  configuration_type: ConfigurationType
  values: ComparisonValue[]
}

export interface ComparisonGroup {
  category_id: number
  category_name: string
  display_order: number
  rows: ComparisonRow[]
}

export interface Comparison {
  plans: ServicePlan[]
  groups: ComparisonGroup[]
}

export interface ServiceAuditLog {
  id: number
  entity_type: string
  entity_id: number
  action: string
  changed_by: string | null
  changes_summary: string | null
  created_at: string
}

export type SlaScope = 'general_incident' | 'package_incident' | 'change_request'

export interface SlaProfile {
  id: number
  code: string
  name: string
  scope: SlaScope
  description: string | null
  status: ManageStatus
  is_active: boolean
  rules_count: number
  created_at: string
  updated_at: string
}

export interface SlaProfileCreate {
  code: string
  name: string
  scope: SlaScope
  description?: string | null
  status?: ManageStatus
}

export type SlaProfileUpdate = Partial<SlaProfileCreate>

export interface SlaRule {
  id: number
  profile_id: number
  plan_id: number | null
  plan_name: string | null
  priority_code: string
  priority_label: string | null
  response_value: string | null
  response_unit: string | null
  resolution_value: string | null
  resolution_unit: string | null
  display_response: string | null
  display_resolution: string | null
  sort_order: number
  created_at: string
  updated_at: string
}

export interface SlaRuleCreate {
  plan_id?: number | null
  priority_code: string
  priority_label?: string | null
  response_value?: string | null
  response_unit?: string | null
  resolution_value?: string | null
  resolution_unit?: string | null
  sort_order?: number
}

export type SlaRuleUpdate = Partial<SlaRuleCreate>

export interface ChangeSlaRule {
  id: number
  profile_id: number
  change_type: string
  approval_body: string | null
  resolution_value: string | null
  resolution_unit: string | null
  display_resolution: string | null
  sort_order: number
  created_at: string
  updated_at: string
}

export interface ChangeSlaRuleCreate {
  change_type: string
  approval_body?: string | null
  resolution_value?: string | null
  resolution_unit?: string | null
  sort_order?: number
}

export type ChangeSlaRuleUpdate = Partial<ChangeSlaRuleCreate>

type QueryParam = string | number | boolean | null | undefined

function queryString(params: Record<string, QueryParam> = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    query.set(key, String(value))
  }
  const result = query.toString()
  return result ? `?${result}` : ''
}

export const manageServicesApi = {
  categories: (params: { search?: string; status?: ManageStatus; limit?: number; offset?: number } = {}) =>
    api<Paged<ServiceCategory>>(`/api/manage-services/categories${queryString(params)}`),
  category: (id: number) => api<ServiceCategory>(`/api/manage-services/categories/${id}`),
  createCategory: (payload: ServiceCategoryCreate) =>
    api<ServiceCategory>('/api/manage-services/categories', { method: 'POST', body: payload }),
  updateCategory: (id: number, payload: ServiceCategoryUpdate) =>
    api<ServiceCategory>(`/api/manage-services/categories/${id}`, { method: 'PUT', body: payload }),
  deleteCategory: (id: number) => api<void>(`/api/manage-services/categories/${id}`, { method: 'DELETE' }),
  setCategoryStatus: (id: number, status: ManageStatus) =>
    api<ServiceCategory>(`/api/manage-services/categories/${id}/status`, {
      method: 'PATCH',
      body: { status },
    }),

  services: (params: {
    category_id?: number
    search?: string
    configuration_type?: ConfigurationType
    status?: ManageStatus
    limit?: number
    offset?: number
  } = {}) => api<Paged<ManagedService>>(`/api/manage-services/services${queryString(params)}`),
  service: (id: number) => api<ManagedService>(`/api/manage-services/services/${id}`),
  createService: (payload: ManagedServiceCreate) =>
    api<ManagedService>('/api/manage-services/services', { method: 'POST', body: payload }),
  updateService: (id: number, payload: ManagedServiceUpdate) =>
    api<ManagedService>(`/api/manage-services/services/${id}`, { method: 'PUT', body: payload }),
  deleteService: (id: number) => api<void>(`/api/manage-services/services/${id}`, { method: 'DELETE' }),
  setServiceStatus: (id: number, status: ManageStatus) =>
    api<ManagedService>(`/api/manage-services/services/${id}/status`, {
      method: 'PATCH',
      body: { status },
    }),
  values: (serviceId: number) =>
    api<Paged<AllowedValue>>(`/api/manage-services/services/${serviceId}/values`),
  createValue: (serviceId: number, payload: AllowedValueCreate) =>
    api<AllowedValue>(`/api/manage-services/services/${serviceId}/values`, {
      method: 'POST',
      body: payload,
    }),
  updateValue: (serviceId: number, valueId: number, payload: AllowedValueUpdate) =>
    api<AllowedValue>(`/api/manage-services/services/${serviceId}/values/${valueId}`, {
      method: 'PUT',
      body: payload,
    }),
  deleteValue: (serviceId: number, valueId: number) =>
    api<void>(`/api/manage-services/services/${serviceId}/values/${valueId}`, { method: 'DELETE' }),

  plans: (params: {
    search?: string
    status?: ManageStatus
    current_only?: boolean
    limit?: number
    offset?: number
  } = {}) => api<Paged<ServicePlan>>(`/api/manage-services/plans${queryString(params)}`),
  plan: (id: number) => api<ServicePlan>(`/api/manage-services/plans/${id}`),
  createPlan: (payload: ServicePlanCreate) =>
    api<ServicePlan>('/api/manage-services/plans', { method: 'POST', body: payload }),
  updatePlan: (id: number, payload: ServicePlanUpdate) =>
    api<ServicePlan>(`/api/manage-services/plans/${id}`, { method: 'PUT', body: payload }),
  deletePlan: (id: number) => api<void>(`/api/manage-services/plans/${id}`, { method: 'DELETE' }),
  setPlanStatus: (id: number, status: ManageStatus) =>
    api<ServicePlan>(`/api/manage-services/plans/${id}/status`, { method: 'PATCH', body: { status } }),
  planVersions: (id: number) =>
    api<Paged<ServicePlan>>(`/api/manage-services/plans/${id}/versions`),
  createPlanVersion: (id: number, payload: PlanVersionCreate) =>
    api<ServicePlan>(`/api/manage-services/plans/${id}/versions`, {
      method: 'POST',
      body: payload,
    }),
  planFeatures: (id: number) =>
    api<Paged<PlanFeature>>(`/api/manage-services/plans/${id}/features`),
  savePlanFeature: (planId: number, serviceId: number, payload: PlanFeatureInput) =>
    api<PlanFeature>(`/api/manage-services/plans/${planId}/features/${serviceId}`, {
      method: 'PUT',
      body: payload,
    }),
  bulkSavePlanFeatures: (planId: number, features: Array<PlanFeatureInput & { service_id: number }>) =>
    api<Paged<PlanFeature>>(`/api/manage-services/plans/${planId}/features/bulk`, {
      method: 'POST',
      body: { features },
    }),

  comparison: (params: { category_id?: number; search?: string; expand?: boolean } = {}) =>
    api<Comparison>(`/api/manage-services/comparison${queryString(params)}`),
  audit: (params: { entity_type?: string; entity_id?: number; limit?: number; offset?: number } = {}) =>
    api<Paged<ServiceAuditLog>>(`/api/manage-services/audit${queryString(params)}`),

  slaProfiles: (params: { search?: string; scope?: SlaScope; status?: ManageStatus; limit?: number; offset?: number } = {}) =>
    api<Paged<SlaProfile>>(`/api/manage-services/sla-profiles${queryString(params)}`),
  slaProfile: (id: number) => api<SlaProfile>(`/api/manage-services/sla-profiles/${id}`),
  createSlaProfile: (payload: SlaProfileCreate) =>
    api<SlaProfile>('/api/manage-services/sla-profiles', { method: 'POST', body: payload }),
  updateSlaProfile: (id: number, payload: SlaProfileUpdate) =>
    api<SlaProfile>(`/api/manage-services/sla-profiles/${id}`, { method: 'PUT', body: payload }),
  deleteSlaProfile: (id: number) => api<void>(`/api/manage-services/sla-profiles/${id}`, { method: 'DELETE' }),
  setSlaProfileStatus: (id: number, status: ManageStatus) =>
    api<SlaProfile>(`/api/manage-services/sla-profiles/${id}/status`, { method: 'PATCH', body: { status } }),

  slaRules: (profileId: number) =>
    api<Paged<SlaRule>>(`/api/manage-services/sla-profiles/${profileId}/rules`),
  createSlaRule: (profileId: number, payload: SlaRuleCreate) =>
    api<SlaRule>(`/api/manage-services/sla-profiles/${profileId}/rules`, { method: 'POST', body: payload }),
  updateSlaRule: (profileId: number, ruleId: number, payload: SlaRuleUpdate) =>
    api<SlaRule>(`/api/manage-services/sla-profiles/${profileId}/rules/${ruleId}`, {
      method: 'PUT',
      body: payload,
    }),
  deleteSlaRule: (profileId: number, ruleId: number) =>
    api<void>(`/api/manage-services/sla-profiles/${profileId}/rules/${ruleId}`, { method: 'DELETE' }),

  changeSlaRules: (profileId: number) =>
    api<Paged<ChangeSlaRule>>(`/api/manage-services/sla-profiles/${profileId}/change-rules`),
  createChangeSlaRule: (profileId: number, payload: ChangeSlaRuleCreate) =>
    api<ChangeSlaRule>(`/api/manage-services/sla-profiles/${profileId}/change-rules`, {
      method: 'POST',
      body: payload,
    }),
  updateChangeSlaRule: (profileId: number, ruleId: number, payload: ChangeSlaRuleUpdate) =>
    api<ChangeSlaRule>(`/api/manage-services/sla-profiles/${profileId}/change-rules/${ruleId}`, {
      method: 'PUT',
      body: payload,
    }),
  deleteChangeSlaRule: (profileId: number, ruleId: number) =>
    api<void>(`/api/manage-services/sla-profiles/${profileId}/change-rules/${ruleId}`, {
      method: 'DELETE',
    }),
}
