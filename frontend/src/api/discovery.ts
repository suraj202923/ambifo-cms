import { api } from './client'

export type DiscoveryAnswerStatus = 'Answered' | 'Partial' | 'Unknown' | 'N/A'
export type DiscoveryAssessmentStatus = 'draft' | 'in_progress' | 'completed' | 'approved'

export interface DiscoveryQuestion {
  id: number
  section_id: number
  subsection_id: number | null
  number: number
  classification: string
  label: string
  question_text: string
  options: string[]
  display_order: number
}

export interface DiscoverySubsection {
  id: number
  section_id: number
  code: string
  title: string
  display_order: number
  questions: DiscoveryQuestion[]
}

export interface DiscoverySection {
  id: number
  template_id: number
  code: string
  title: string
  display_order: number
  subsections: DiscoverySubsection[]
  questions: DiscoveryQuestion[]
}

export interface DiscoveryScoringCriterion {
  id: number
  code: string
  name: string
  weight: number
  scoring_guidance: string | null
  display_order: number
}

export interface DiscoveryReadinessArea {
  id: number
  name: string
  display_order: number
}

export interface DiscoveryDocumentRequest {
  id: number
  group_code: string
  group_title: string
  name: string
  display_order: number
}

export interface DiscoveryChecklistTemplate {
  id: number
  activity: string
  purpose: string | null
  default_status: string
  display_order: number
}

export interface DiscoveryResponsibilityArea {
  id: number
  service_area: string
  display_order: number
}

export interface DiscoveryRedFlagTemplate {
  id: number
  red_flag: string
  risk_followup: string | null
  display_order: number
}

export interface DiscoveryDeliverableTemplate {
  id: number
  deliverable: string
  description: string | null
  display_order: number
}

export interface DiscoverySignoffChecklist {
  id: number
  label: string
  display_order: number
}

export interface DiscoveryTemplate {
  id: number
  code: string
  title: string
  version: string
  description: string | null
  status: string
  discovery_guidelines: string[]
  readiness_scale: string[]
  sections: DiscoverySection[]
  appendices: {
    appendix_a: { fields: { field: string; description: string }[] }
    appendix_b: {
      criteria: DiscoveryScoringCriterion[]
      formula: { name?: string; expression?: string; max_score?: number; notes?: string[]; important_note?: string }
      readiness_areas: DiscoveryReadinessArea[]
      readiness_interpretation: string[]
    }
    appendix_c: DiscoveryDocumentRequest[]
    appendix_d: DiscoveryChecklistTemplate[]
    appendix_d_guidelines: string[]
    appendix_e: DiscoveryResponsibilityArea[]
    appendix_e_note: string | null
    appendix_f: DiscoveryRedFlagTemplate[]
    appendix_g: DiscoveryDeliverableTemplate[]
  }
  signoff: {
    customer_confirmation: string[]
    ambifo_confirmation: string[]
    checklist: DiscoverySignoffChecklist[]
    document_status: string[]
    important_note: string | null
  }
}

export interface DiscoveryAssessment {
  id: number
  customer_id: number
  customer_name: string | null
  template_id: number
  title: string
  status: DiscoveryAssessmentStatus | string
  owner: string | null
  start_date: string | null
  target_date: string | null
  notes: string | null
  last_saved_at: string | null
  created_by: string | null
  created_at: string
  updated_at: string
}

export interface DiscoveryAnswer {
  id: number
  assessment_id: number
  question_id: number
  status: DiscoveryAnswerStatus | null
  answer: string | null
  source: string | null
  evidence_attachment: string | null
  remarks: string | null
  validation_owner: string | null
  last_updated: string | null
}

export interface DiscoveryWorkloadScore {
  id: number
  workload_id: number
  criterion_id: number
  criterion_name: string | null
  weight: number | null
  score: number
  remarks: string | null
}

export interface DiscoveryWorkload {
  id: number
  assessment_id: number
  workload_id: string | null
  application_name: string | null
  business_owner: string | null
  technical_owner: string | null
  business_criticality: string | null
  business_function: string | null
  technology_stack: string | null
  operating_system: string | null
  database_name: string | null
  hosting_location: string | null
  cpu: string | null
  memory: string | null
  storage: string | null
  user_count: string | null
  data_volume: string | null
  growth_rate: string | null
  dependencies: string | null
  network_requirements: string | null
  compliance_scope: string | null
  rto: string | null
  rpo: string | null
  licensing: string | null
  migration_strategy: string | null
  migration_wave: string | null
  target_environment: string | null
  remarks: string | null
  scores: DiscoveryWorkloadScore[]
  weighted_score: number
}

export interface DiscoveryReadinessScore {
  id: number
  assessment_id: number
  area_id: number
  area_name: string | null
  score: number
  remarks: string | null
}

export interface DiscoveryDocumentStatus {
  id: number
  assessment_id: number
  request_id: number
  group_code: string | null
  group_title: string | null
  name: string | null
  status: string | null
  evidence: string | null
  remarks: string | null
}

export interface DiscoveryChecklistItem {
  id: number
  assessment_id: number
  template_id: number
  activity: string | null
  purpose: string | null
  status: string | null
  evidence: string | null
  remarks: string | null
}

export interface DiscoveryResponsibilityAnswer {
  id: number
  assessment_id: number
  area_id: number
  service_area: string | null
  customer: boolean
  ambifo: boolean
  shared: boolean
  remarks: string | null
}

export interface DiscoveryRedFlagItem {
  id: number
  assessment_id: number
  template_id: number | null
  red_flag: string
  risk_followup: string | null
  status: string | null
  remarks: string | null
}

export interface DiscoveryDeliverableItem {
  id: number
  assessment_id: number
  template_id: number | null
  deliverable: string
  description: string | null
  status: string | null
  evidence: string | null
  remarks: string | null
}

export interface DiscoverySignoffChecklistItem {
  id: number
  assessment_id: number
  checklist_id: number
  label: string | null
  checked: boolean
}

export interface DiscoverySignoff {
  id: number
  assessment_id: number
  customer_name: string | null
  authorized_representative: string | null
  designation: string | null
  customer_date: string | null
  customer_signature: string | null
  engagement_owner: string | null
  technical_reviewer: string | null
  ambifo_date: string | null
  ambifo_signature: string | null
  document_status: string | null
  important_note: string | null
  checklist_items: DiscoverySignoffChecklistItem[]
}

export interface DiscoveryAssessmentDetail extends DiscoveryAssessment {
  answers: DiscoveryAnswer[]
  workloads: DiscoveryWorkload[]
  readiness_scores: DiscoveryReadinessScore[]
  document_statuses: DiscoveryDocumentStatus[]
  checklist_items: DiscoveryChecklistItem[]
  responsibility_answers: DiscoveryResponsibilityAnswer[]
  red_flag_items: DiscoveryRedFlagItem[]
  deliverable_items: DiscoveryDeliverableItem[]
  signoff: DiscoverySignoff | null
}

export interface DiscoverySectionProgress {
  section_id: number
  section_code: string
  section_title: string
  total: number
  answered: number
  partial: number
  unknown: number
  na: number
}

export interface DiscoveryProgress {
  total: number
  answered: number
  partial: number
  unknown: number
  na: number
  completion_percent: number
  sections: DiscoverySectionProgress[]
}

export interface DiscoveryAssessmentCreate {
  customer_id: number
  title: string
  owner?: string | null
  start_date?: string | null
  target_date?: string | null
  notes?: string | null
}

export type DiscoveryAssessmentUpdate = Partial<DiscoveryAssessmentCreate> & {
  status?: DiscoveryAssessmentStatus
}

export type DiscoveryAnswerUpdate = Partial<Omit<DiscoveryAnswer, 'id' | 'assessment_id' | 'question_id'>>
export type DiscoveryWorkloadPayload = Partial<Omit<DiscoveryWorkload, 'id' | 'assessment_id' | 'scores' | 'weighted_score'>>

type QueryParam = string | number | boolean | null | undefined
function qs(params: Record<string, QueryParam> = {}) {
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue
    q.set(k, String(v))
  }
  const s = q.toString()
  return s ? `?${s}` : ''
}

export const discoveryApi = {
  template: () => api<DiscoveryTemplate>('/api/discovery/template'),
  assessments: (params: { limit?: number; offset?: number } = {}) =>
    api<DiscoveryAssessment[]>(`/api/discovery/assessments${qs(params)}`),
  createAssessment: (payload: DiscoveryAssessmentCreate) =>
    api<DiscoveryAssessment>('/api/discovery/assessments', { method: 'POST', body: payload }),
  assessment: (id: number) => api<DiscoveryAssessmentDetail>(`/api/discovery/assessments/${id}`),
  updateAssessment: (id: number, payload: DiscoveryAssessmentUpdate) =>
    api<DiscoveryAssessment>(`/api/discovery/assessments/${id}`, { method: 'PATCH', body: payload }),
  deleteAssessment: (id: number) => api<void>(`/api/discovery/assessments/${id}`, { method: 'DELETE' }),
  progress: (id: number) => api<DiscoveryProgress>(`/api/discovery/assessments/${id}/progress`),

  saveAnswer: (assessmentId: number, questionId: number, payload: DiscoveryAnswerUpdate) =>
    api<DiscoveryAnswer>(`/api/discovery/assessments/${assessmentId}/answers/${questionId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveAnswersBulk: (assessmentId: number, answers: Array<DiscoveryAnswerUpdate & { question_id: number }>) =>
    api<DiscoveryAnswer[]>(`/api/discovery/assessments/${assessmentId}/answers/bulk`, {
      method: 'POST',
      body: { answers },
    }),

  createWorkload: (assessmentId: number, payload: DiscoveryWorkloadPayload) =>
    api<DiscoveryWorkload>(`/api/discovery/assessments/${assessmentId}/workloads`, {
      method: 'POST',
      body: payload,
    }),
  updateWorkload: (assessmentId: number, workloadId: number, payload: DiscoveryWorkloadPayload) =>
    api<DiscoveryWorkload>(`/api/discovery/assessments/${assessmentId}/workloads/${workloadId}`, {
      method: 'PUT',
      body: payload,
    }),
  deleteWorkload: (assessmentId: number, workloadId: number) =>
    api<void>(`/api/discovery/assessments/${assessmentId}/workloads/${workloadId}`, { method: 'DELETE' }),
  saveWorkloadScore: (assessmentId: number, workloadId: number, criterionId: number, payload: { score: number; remarks?: string | null }) =>
    api<DiscoveryWorkloadScore>(`/api/discovery/assessments/${assessmentId}/workloads/${workloadId}/scores/${criterionId}`, {
      method: 'PUT',
      body: payload,
    }),

  saveReadiness: (assessmentId: number, areaId: number, payload: { score: number; remarks?: string | null }) =>
    api<DiscoveryReadinessScore>(`/api/discovery/assessments/${assessmentId}/readiness/${areaId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveDocumentStatus: (assessmentId: number, requestId: number, payload: { status?: string | null; evidence?: string | null; remarks?: string | null }) =>
    api<DiscoveryDocumentStatus>(`/api/discovery/assessments/${assessmentId}/documents/${requestId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveChecklistItem: (assessmentId: number, templateId: number, payload: { status?: string | null; evidence?: string | null; remarks?: string | null }) =>
    api<DiscoveryChecklistItem>(`/api/discovery/assessments/${assessmentId}/checklist/${templateId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveResponsibility: (assessmentId: number, areaId: number, payload: { customer?: boolean; ambifo?: boolean; shared?: boolean; remarks?: string | null }) =>
    api<DiscoveryResponsibilityAnswer>(`/api/discovery/assessments/${assessmentId}/responsibility/${areaId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveRedFlag: (assessmentId: number, itemId: number, payload: { red_flag?: string; risk_followup?: string | null; status?: string | null; remarks?: string | null }) =>
    api<DiscoveryRedFlagItem>(`/api/discovery/assessments/${assessmentId}/red-flags/${itemId}`, {
      method: 'PUT',
      body: payload,
    }),
  createRedFlag: (assessmentId: number, payload: { red_flag: string; risk_followup?: string | null; status?: string | null; remarks?: string | null }) =>
    api<DiscoveryRedFlagItem>(`/api/discovery/assessments/${assessmentId}/red-flags`, {
      method: 'POST',
      body: payload,
    }),
  saveDeliverable: (assessmentId: number, itemId: number, payload: { deliverable?: string; description?: string | null; status?: string | null; evidence?: string | null; remarks?: string | null }) =>
    api<DiscoveryDeliverableItem>(`/api/discovery/assessments/${assessmentId}/deliverables/${itemId}`, {
      method: 'PUT',
      body: payload,
    }),
  saveSignoff: (assessmentId: number, payload: Partial<Omit<DiscoverySignoff, 'id' | 'assessment_id' | 'checklist_items'>>) =>
    api<DiscoverySignoff>(`/api/discovery/assessments/${assessmentId}/signoff`, { method: 'PUT', body: payload }),
  saveSignoffChecklist: (assessmentId: number, checklistId: number, checked: boolean) =>
    api<DiscoverySignoffChecklistItem>(`/api/discovery/assessments/${assessmentId}/signoff/checklist/${checklistId}`, {
      method: 'PUT',
      body: { checked },
    }),
}
