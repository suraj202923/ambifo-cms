from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AnswerStatus = Literal["Answered", "Partial", "Unknown", "N/A"]
AssessmentStatus = Literal["draft", "in_progress", "completed", "approved"]

QUESTION_STATUSES = ["Answered", "Partial", "Unknown", "N/A"]


class DiscoveryQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_id: int
    subsection_id: int | None = None
    number: int
    classification: str
    label: str
    question_text: str
    options: list[str] = []
    display_order: int


class DiscoverySubsectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    section_id: int
    code: str
    title: str
    display_order: int
    questions: list[DiscoveryQuestionOut] = []


class DiscoverySectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    code: str
    title: str
    display_order: int
    subsections: list[DiscoverySubsectionOut] = []
    questions: list[DiscoveryQuestionOut] = []


class DiscoveryScoringCriterionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    weight: float
    scoring_guidance: str | None = None
    display_order: int


class DiscoveryReadinessAreaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    display_order: int


class DiscoveryDocumentRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_code: str
    group_title: str
    name: str
    display_order: int


class DiscoveryChecklistTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    activity: str
    purpose: str | None = None
    default_status: str
    display_order: int


class DiscoveryResponsibilityAreaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    service_area: str
    display_order: int


class DiscoveryRedFlagTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    red_flag: str
    risk_followup: str | None = None
    display_order: int


class DiscoveryDeliverableTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    deliverable: str
    description: str | None = None
    display_order: int


class DiscoverySignoffChecklistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    display_order: int


class DiscoveryAppendixAOut(BaseModel):
    fields: list[dict[str, str]] = []


class DiscoveryAppendixBOut(BaseModel):
    criteria: list[DiscoveryScoringCriterionOut] = []
    formula: dict[str, Any] = {}
    readiness_areas: list[DiscoveryReadinessAreaOut] = []
    readiness_interpretation: list[str] = []


class DiscoveryAppendicesOut(BaseModel):
    appendix_a: DiscoveryAppendixAOut
    appendix_b: DiscoveryAppendixBOut
    appendix_c: list[DiscoveryDocumentRequestOut] = []
    appendix_d: list[DiscoveryChecklistTemplateOut] = []
    appendix_d_guidelines: list[str] = []
    appendix_e: list[DiscoveryResponsibilityAreaOut] = []
    appendix_e_note: str | None = None
    appendix_f: list[DiscoveryRedFlagTemplateOut] = []
    appendix_g: list[DiscoveryDeliverableTemplateOut] = []


class DiscoverySignoffStructureOut(BaseModel):
    customer_confirmation: list[str] = []
    ambifo_confirmation: list[str] = []
    checklist: list[DiscoverySignoffChecklistOut] = []
    document_status: list[str] = []
    important_note: str | None = None


class DiscoveryTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    title: str
    version: str
    description: str | None = None
    status: str
    discovery_guidelines: list[str] = []
    readiness_scale: list[str] = []
    sections: list[DiscoverySectionOut] = []
    appendices: DiscoveryAppendicesOut
    signoff: DiscoverySignoffStructureOut


class DiscoveryAssessmentCreate(BaseModel):
    customer_id: int
    title: str = Field(min_length=1)
    owner: str | None = None
    start_date: date | None = None
    target_date: date | None = None
    notes: str | None = None


class DiscoveryAssessmentUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1)
    status: AssessmentStatus | None = None
    owner: str | None = None
    start_date: date | None = None
    target_date: date | None = None
    notes: str | None = None


class DiscoveryAssessmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int
    customer_name: str | None = None
    template_id: int
    title: str
    status: str
    owner: str | None = None
    start_date: date | None = None
    target_date: date | None = None
    notes: str | None = None
    last_saved_at: str | None = None
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime


class DiscoveryAnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    question_id: int
    status: str | None = None
    answer: str | None = None
    source: str | None = None
    evidence_attachment: str | None = None
    remarks: str | None = None
    validation_owner: str | None = None
    last_updated: str | None = None


class DiscoveryAnswerUpdate(BaseModel):
    status: AnswerStatus | None = None
    answer: str | None = None
    source: str | None = None
    evidence_attachment: str | None = None
    remarks: str | None = None
    validation_owner: str | None = None
    last_updated: str | None = None


class DiscoveryAnswerBulkItem(DiscoveryAnswerUpdate):
    question_id: int


class DiscoveryAnswerBulk(BaseModel):
    answers: list[DiscoveryAnswerBulkItem]


class DiscoveryWorkloadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    workload_id: str | None = None
    application_name: str | None = None
    business_owner: str | None = None
    technical_owner: str | None = None
    business_criticality: str | None = None
    business_function: str | None = None
    technology_stack: str | None = None
    operating_system: str | None = None
    database_name: str | None = None
    hosting_location: str | None = None
    cpu: str | None = None
    memory: str | None = None
    storage: str | None = None
    user_count: str | None = None
    data_volume: str | None = None
    growth_rate: str | None = None
    dependencies: str | None = None
    network_requirements: str | None = None
    compliance_scope: str | None = None
    rto: str | None = None
    rpo: str | None = None
    licensing: str | None = None
    migration_strategy: str | None = None
    migration_wave: str | None = None
    target_environment: str | None = None
    remarks: str | None = None
    weighted_score: float = 0


class DiscoveryWorkloadCreate(BaseModel):
    workload_id: str | None = None
    application_name: str | None = None
    business_owner: str | None = None
    technical_owner: str | None = None
    business_criticality: str | None = None
    business_function: str | None = None
    technology_stack: str | None = None
    operating_system: str | None = None
    database_name: str | None = None
    hosting_location: str | None = None
    cpu: str | None = None
    memory: str | None = None
    storage: str | None = None
    user_count: str | None = None
    data_volume: str | None = None
    growth_rate: str | None = None
    dependencies: str | None = None
    network_requirements: str | None = None
    compliance_scope: str | None = None
    rto: str | None = None
    rpo: str | None = None
    licensing: str | None = None
    migration_strategy: str | None = None
    migration_wave: str | None = None
    target_environment: str | None = None
    remarks: str | None = None


class DiscoveryWorkloadUpdate(BaseModel):
    workload_id: str | None = None
    application_name: str | None = None
    business_owner: str | None = None
    technical_owner: str | None = None
    business_criticality: str | None = None
    business_function: str | None = None
    technology_stack: str | None = None
    operating_system: str | None = None
    database_name: str | None = None
    hosting_location: str | None = None
    cpu: str | None = None
    memory: str | None = None
    storage: str | None = None
    user_count: str | None = None
    data_volume: str | None = None
    growth_rate: str | None = None
    dependencies: str | None = None
    network_requirements: str | None = None
    compliance_scope: str | None = None
    rto: str | None = None
    rpo: str | None = None
    licensing: str | None = None
    migration_strategy: str | None = None
    migration_wave: str | None = None
    target_environment: str | None = None
    remarks: str | None = None


class DiscoveryWorkloadScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workload_id: int
    criterion_id: int
    score: int
    remarks: str | None = None


class DiscoveryScoreUpdate(BaseModel):
    score: int = Field(ge=1, le=5)
    remarks: str | None = None


class DiscoveryReadinessScoreOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    area_id: int
    score: int
    remarks: str | None = None


class DiscoveryDocumentStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    request_id: int
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoveryDocumentStatusUpdate(BaseModel):
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoveryChecklistItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    template_id: int
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoveryChecklistItemUpdate(BaseModel):
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoveryResponsibilityAnswerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    area_id: int
    customer: bool | None = None
    ambifo: bool | None = None
    shared: bool | None = None
    remarks: str | None = None


class DiscoveryResponsibilityAnswerUpdate(BaseModel):
    customer: bool | None = None
    ambifo: bool | None = None
    shared: bool | None = None
    remarks: str | None = None


class DiscoveryRedFlagItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    template_id: int
    status: str | None = None
    notes: str | None = None


class DiscoveryRedFlagItemUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None


class DiscoveryDeliverableItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    template_id: int
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoveryDeliverableItemUpdate(BaseModel):
    status: str | None = None
    evidence: str | None = None
    remarks: str | None = None


class DiscoverySignoffOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    customer_name: str | None = None
    authorized_representative: str | None = None
    designation: str | None = None
    customer_date: str | None = None
    customer_signature: str | None = None
    engagement_owner: str | None = None
    technical_reviewer: str | None = None
    ambifo_date: str | None = None
    ambifo_signature: str | None = None
    document_status: str | None = None
    important_note: str | None = None


class DiscoverySignoffUpdate(BaseModel):
    customer_name: str | None = None
    authorized_representative: str | None = None
    designation: str | None = None
    customer_date: str | None = None
    customer_signature: str | None = None
    engagement_owner: str | None = None
    technical_reviewer: str | None = None
    ambifo_date: str | None = None
    ambifo_signature: str | None = None
    document_status: str | None = None
    important_note: str | None = None


class DiscoverySignoffChecklistItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    assessment_id: int
    template_id: int
    checked: bool | None = None
    remarks: str | None = None


class DiscoverySignoffChecklistItemUpdate(BaseModel):
    checked: bool | None = None
    remarks: str | None = None


class DiscoverySectionProgress(BaseModel):
    section_id: int
    section_code: str
    section_title: str
    total: int
    answered: int
    partial: int
    unknown: int
    na: int


class DiscoveryProgressOut(BaseModel):
    total: int
    answered: int
    partial: int
    unknown: int
    na: int
    completion_percent: float
    sections: list[DiscoverySectionProgress] = []


class DiscoveryAssessmentDetail(DiscoveryAssessmentOut):
    answers: list[DiscoveryAnswerOut] = []
    workloads: list[DiscoveryWorkloadOut] = []
    workload_scores: list[DiscoveryWorkloadScoreOut] = []
    readiness_scores: list[DiscoveryReadinessScoreOut] = []
    documents: list[DiscoveryDocumentStatusOut] = []
    checklist: list[DiscoveryChecklistItemOut] = []
    responsibilities: list[DiscoveryResponsibilityAnswerOut] = []
    red_flags: list[DiscoveryRedFlagItemOut] = []
    deliverables: list[DiscoveryDeliverableItemOut] = []
    signoff: DiscoverySignoffOut | None = None
    signoff_checklist: list[DiscoverySignoffChecklistItemOut] = []
