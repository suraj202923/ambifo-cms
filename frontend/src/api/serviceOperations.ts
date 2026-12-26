import { api } from './client'
import type { Paged } from './manageServices'

export type IncidentStatus = 'open' | 'investigating' | 'waiting_customer' | 'resolved' | 'closed'
export type ChangeStatus =
  | 'draft' | 'pending_approval' | 'approved' | 'scheduled'
  | 'in_progress' | 'completed' | 'rejected' | 'cancelled'
export type ApprovalStatus = 'pending' | 'approved' | 'rejected' | 'not_required'
export type RiskLevel = 'low' | 'medium' | 'high'

export interface ServiceIncident {
  id: number
  incident_number: string
  customer_id: number
  customer_name: string | null
  service_id: number | null
  service_name: string | null
  title: string
  description: string | null
  category: string | null
  priority_code: string
  priority_label: string | null
  status: IncidentStatus
  reported_by: string | null
  assigned_to: string | null
  reported_at: string | null
  response_due_at: string | null
  response_at: string | null
  resolution_due_at: string | null
  resolved_at: string | null
  closed_at: string | null
  response_sla_met: boolean | null
  resolution_sla_met: boolean | null
  root_cause: string | null
  resolution_notes: string | null
  sla_profile_code: string | null
  response_target_label: string | null
  resolution_target_label: string | null
  notes: string | null
  created_at: string
  updated_at: string
}

export type ServiceIncidentCreate = Pick<ServiceIncident, 'customer_id' | 'title'> & Partial<ServiceIncident>
export type ServiceIncidentUpdate = Partial<ServiceIncidentCreate>

export interface ServiceChangeRecord {
  id: number
  change_number: string
  customer_id: number
  customer_name: string | null
  service_id: number | null
  service_name: string | null
  title: string
  description: string | null
  change_type: string
  status: ChangeStatus
  risk_level: RiskLevel | null
  requested_by: string | null
  assigned_to: string | null
  approval_body: string | null
  approval_status: ApprovalStatus
  approved_by: string | null
  approved_at: string | null
  requested_at: string | null
  scheduled_at: string | null
  due_at: string | null
  completed_at: string | null
  implementation_plan: string | null
  rollback_plan: string | null
  notes: string | null
  resolution_target_label: string | null
  created_at: string
  updated_at: string
}

export type ServiceChangeCreate = Pick<ServiceChangeRecord, 'customer_id' | 'title'> & Partial<ServiceChangeRecord>
export type ServiceChangeUpdate = Partial<ServiceChangeCreate>

function queryString(params: Record<string, string | number | undefined | null> = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '') continue
    query.set(key, String(value))
  }
  const result = query.toString()
  return result ? `?${result}` : ''
}

export const serviceOperationsApi = {
  incidents: (params: {
    customer_id?: number
    status?: IncidentStatus
    priority_code?: string
    search?: string
    limit?: number
    offset?: number
  } = {}) => api<Paged<ServiceIncident>>(`/api/service-operations/incidents${queryString(params)}`),
  incident: (id: number) => api<ServiceIncident>(`/api/service-operations/incidents/${id}`),
  createIncident: (payload: ServiceIncidentCreate) =>
    api<ServiceIncident>('/api/service-operations/incidents', { method: 'POST', body: payload }),
  updateIncident: (id: number, payload: ServiceIncidentUpdate) =>
    api<ServiceIncident>(`/api/service-operations/incidents/${id}`, { method: 'PATCH', body: payload }),
  deleteIncident: (id: number) =>
    api<void>(`/api/service-operations/incidents/${id}`, { method: 'DELETE' }),

  changes: (params: {
    customer_id?: number
    status?: ChangeStatus
    change_type?: string
    search?: string
    limit?: number
    offset?: number
  } = {}) => api<Paged<ServiceChangeRecord>>(`/api/service-operations/changes${queryString(params)}`),
  change: (id: number) => api<ServiceChangeRecord>(`/api/service-operations/changes/${id}`),
  createChange: (payload: ServiceChangeCreate) =>
    api<ServiceChangeRecord>('/api/service-operations/changes', { method: 'POST', body: payload }),
  updateChange: (id: number, payload: ServiceChangeUpdate) =>
    api<ServiceChangeRecord>(`/api/service-operations/changes/${id}`, { method: 'PATCH', body: payload }),
  deleteChange: (id: number) =>
    api<void>(`/api/service-operations/changes/${id}`, { method: 'DELETE' }),
}
