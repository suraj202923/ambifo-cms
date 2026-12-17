import json
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base
from .mixins import IDMixin, TimestampMixin


class DiscoveryTemplate(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_templates"

    code: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    version: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(60), nullable=False, default="Draft")
    discovery_guidelines_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    readiness_scale_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    formula_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    sections: Mapped[list["DiscoverySection"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    scoring_criteria: Mapped[list["DiscoveryScoringCriterion"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    readiness_areas: Mapped[list["DiscoveryReadinessArea"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    document_requests: Mapped[list["DiscoveryDocumentRequest"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    checklist_templates: Mapped[list["DiscoveryChecklistTemplate"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    responsibility_areas: Mapped[list["DiscoveryResponsibilityArea"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    red_flag_templates: Mapped[list["DiscoveryRedFlagTemplate"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    deliverable_templates: Mapped[list["DiscoveryDeliverableTemplate"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )
    signoff_checklist: Mapped[list["DiscoverySignoffChecklist"]] = relationship(
        back_populates="template", cascade="all, delete-orphan"
    )

    @property
    def discovery_guidelines(self) -> list[str]:
        return _load_list(self.discovery_guidelines_json)

    @property
    def readiness_scale(self) -> list[str]:
        return _load_list(self.readiness_scale_json)

    @property
    def formula(self) -> dict:
        return _load_dict(self.formula_json)


class DiscoverySection(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_sections"
    __table_args__ = (UniqueConstraint("template_id", "code", name="uq_discovery_section_code"),)

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="sections")
    subsections: Mapped[list["DiscoverySubsection"]] = relationship(
        back_populates="section", cascade="all, delete-orphan"
    )
    questions: Mapped[list["DiscoveryQuestion"]] = relationship(
        back_populates="section", cascade="all, delete-orphan"
    )


class DiscoverySubsection(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_subsections"
    __table_args__ = (UniqueConstraint("section_id", "code", name="uq_discovery_subsection_code"),)

    section_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_sections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    section: Mapped["DiscoverySection"] = relationship(back_populates="subsections")
    questions: Mapped[list["DiscoveryQuestion"]] = relationship(back_populates="subsection")


class DiscoveryQuestion(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_questions"
    __table_args__ = (UniqueConstraint("section_id", "number", name="uq_discovery_question_number"),)

    section_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_sections.id", ondelete="CASCADE"), index=True, nullable=False
    )
    subsection_id: Mapped[int | None] = mapped_column(
        ForeignKey("discovery_subsections.id", ondelete="SET NULL"), index=True, nullable=True
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    classification: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(20), nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    section: Mapped["DiscoverySection"] = relationship(back_populates="questions")
    subsection: Mapped["DiscoverySubsection | None"] = relationship(back_populates="questions")

    @property
    def options(self) -> list[str]:
        return _load_list(self.options_json)


class DiscoveryAssessment(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_assessments"

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("customers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False, default="draft", index=True)
    owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_saved_at: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)

    customer: Mapped["Customer"] = relationship()
    answers: Mapped[list["DiscoveryAnswer"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    workloads: Mapped[list["DiscoveryWorkload"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    readiness_scores: Mapped[list["DiscoveryReadinessScore"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    document_statuses: Mapped[list["DiscoveryDocumentStatus"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    checklist_items: Mapped[list["DiscoveryChecklistItem"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    responsibility_answers: Mapped[list["DiscoveryResponsibilityAnswer"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    red_flag_items: Mapped[list["DiscoveryRedFlagItem"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    deliverable_items: Mapped[list["DiscoveryDeliverableItem"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )
    signoff: Mapped["DiscoverySignoff | None"] = relationship(
        back_populates="assessment", cascade="all, delete-orphan", uselist=False
    )
    signoff_checklist_items: Mapped[list["DiscoverySignoffChecklistItem"]] = relationship(
        back_populates="assessment", cascade="all, delete-orphan"
    )

    @property
    def customer_name(self) -> str | None:
        return self.customer.customer_name if self.customer else None


class DiscoveryAnswer(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_answers"
    __table_args__ = (
        UniqueConstraint("assessment_id", "question_id", name="uq_discovery_answer"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evidence_attachment: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    validation_owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    last_updated: Mapped[str | None] = mapped_column(String(40), nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="answers")
    question: Mapped["DiscoveryQuestion"] = relationship()


class DiscoveryWorkload(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_workloads"

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    workload_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    application_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    business_owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    technical_owner: Mapped[str | None] = mapped_column(String(120), nullable=True)
    business_criticality: Mapped[str | None] = mapped_column(String(60), nullable=True)
    business_function: Mapped[str | None] = mapped_column(Text, nullable=True)
    technology_stack: Mapped[str | None] = mapped_column(Text, nullable=True)
    operating_system: Mapped[str | None] = mapped_column(String(120), nullable=True)
    database_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    hosting_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    cpu: Mapped[str | None] = mapped_column(String(120), nullable=True)
    memory: Mapped[str | None] = mapped_column(String(120), nullable=True)
    storage: Mapped[str | None] = mapped_column(String(120), nullable=True)
    user_count: Mapped[str | None] = mapped_column(String(120), nullable=True)
    data_volume: Mapped[str | None] = mapped_column(String(120), nullable=True)
    growth_rate: Mapped[str | None] = mapped_column(String(120), nullable=True)
    dependencies: Mapped[str | None] = mapped_column(Text, nullable=True)
    network_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    compliance_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    rto: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rpo: Mapped[str | None] = mapped_column(String(120), nullable=True)
    licensing: Mapped[str | None] = mapped_column(Text, nullable=True)
    migration_strategy: Mapped[str | None] = mapped_column(String(120), nullable=True)
    migration_wave: Mapped[str | None] = mapped_column(String(120), nullable=True)
    target_environment: Mapped[str | None] = mapped_column(String(160), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="workloads")
    scores: Mapped[list["DiscoveryWorkloadScore"]] = relationship(
        back_populates="workload", cascade="all, delete-orphan"
    )

    @property
    def weighted_score(self) -> float:
        return round(
            sum(score.score * score.criterion.weight for score in self.scores), 2
        )


class DiscoveryScoringCriterion(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_scoring_criteria"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    weight: Mapped[float] = mapped_column(Float, nullable=False)
    scoring_guidance: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="scoring_criteria")


class DiscoveryWorkloadScore(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_workload_scores"
    __table_args__ = (
        UniqueConstraint("workload_id", "criterion_id", name="uq_discovery_workload_score"),
    )

    workload_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_workloads.id", ondelete="CASCADE"), index=True, nullable=False
    )
    criterion_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_scoring_criteria.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    workload: Mapped["DiscoveryWorkload"] = relationship(back_populates="scores")
    criterion: Mapped["DiscoveryScoringCriterion"] = relationship()


class DiscoveryReadinessArea(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_readiness_areas"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="readiness_areas")


class DiscoveryReadinessScore(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_readiness_scores"
    __table_args__ = (
        UniqueConstraint("assessment_id", "area_id", name="uq_discovery_readiness_score"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    area_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_readiness_areas.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="readiness_scores")
    area: Mapped["DiscoveryReadinessArea"] = relationship()


class DiscoveryDocumentRequest(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_document_requests"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    group_code: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    group_title: Mapped[str] = mapped_column(String(200), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="document_requests")


class DiscoveryDocumentStatus(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_document_statuses"
    __table_args__ = (
        UniqueConstraint("assessment_id", "request_id", name="uq_discovery_document_status"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    request_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_document_requests.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="document_statuses")
    request: Mapped["DiscoveryDocumentRequest"] = relationship()


class DiscoveryChecklistTemplate(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_checklist_templates"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    activity: Mapped[str] = mapped_column(String(200), nullable=False)
    purpose: Mapped[str | None] = mapped_column(Text, nullable=True)
    default_status: Mapped[str] = mapped_column(String(40), nullable=False, default="Pending")
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="checklist_templates")


class DiscoveryChecklistItem(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_checklist_items"
    __table_args__ = (
        UniqueConstraint("assessment_id", "template_id", name="uq_discovery_checklist_item"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_checklist_templates.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="checklist_items")
    template: Mapped["DiscoveryChecklistTemplate"] = relationship()


class DiscoveryResponsibilityArea(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_responsibility_areas"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    service_area: Mapped[str] = mapped_column(String(200), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="responsibility_areas")


class DiscoveryResponsibilityAnswer(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_responsibility_answers"
    __table_args__ = (
        UniqueConstraint("assessment_id", "area_id", name="uq_discovery_responsibility_answer"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    area_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_responsibility_areas.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    customer: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    ambifo: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    shared: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="responsibility_answers")
    area: Mapped["DiscoveryResponsibilityArea"] = relationship()


class DiscoveryRedFlagTemplate(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_red_flag_templates"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    red_flag: Mapped[str] = mapped_column(Text, nullable=False)
    risk_followup: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="red_flag_templates")


class DiscoveryRedFlagItem(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_red_flag_items"
    __table_args__ = (
        UniqueConstraint("assessment_id", "template_id", name="uq_discovery_red_flag_item"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_red_flag_templates.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="red_flag_items")
    template: Mapped["DiscoveryRedFlagTemplate"] = relationship()


class DiscoveryDeliverableTemplate(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_deliverable_templates"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    deliverable: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="deliverable_templates")


class DiscoveryDeliverableItem(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_deliverable_items"
    __table_args__ = (
        UniqueConstraint("assessment_id", "template_id", name="uq_discovery_deliverable_item"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_deliverable_templates.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="deliverable_items")
    template: Mapped["DiscoveryDeliverableTemplate"] = relationship()


class DiscoverySignoff(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_signoffs"

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
        index=True,
        unique=True,
        nullable=False,
    )
    customer_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    authorized_representative: Mapped[str | None] = mapped_column(String(160), nullable=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    customer_signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    engagement_owner: Mapped[str | None] = mapped_column(String(160), nullable=True)
    technical_reviewer: Mapped[str | None] = mapped_column(String(160), nullable=True)
    ambifo_date: Mapped[str | None] = mapped_column(String(40), nullable=True)
    ambifo_signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_status: Mapped[str | None] = mapped_column(String(60), nullable=True)
    important_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(back_populates="signoff")


class DiscoverySignoffChecklist(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_signoff_checklist"

    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_templates.id", ondelete="CASCADE"), index=True, nullable=False
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    template: Mapped["DiscoveryTemplate"] = relationship(back_populates="signoff_checklist")


class DiscoverySignoffChecklistItem(IDMixin, TimestampMixin, Base):
    __tablename__ = "discovery_signoff_checklist_items"
    __table_args__ = (
        UniqueConstraint("assessment_id", "template_id", name="uq_discovery_signoff_checklist"),
    )

    assessment_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    template_id: Mapped[int] = mapped_column(
        ForeignKey("discovery_signoff_checklist.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    checked: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    assessment: Mapped["DiscoveryAssessment"] = relationship(
        back_populates="signoff_checklist_items"
    )
    template: Mapped["DiscoverySignoffChecklist"] = relationship()


if TYPE_CHECKING:
    from .crm import Customer


def _load_list(value: str | None) -> list:
    if not value:
        return []
    try:
        loaded = json.loads(value)
    except (TypeError, ValueError):
        return []
    return loaded if isinstance(loaded, list) else []


def _load_dict(value: str | None) -> dict:
    if not value:
        return {}
    try:
        loaded = json.loads(value)
    except (TypeError, ValueError):
        return {}
    return loaded if isinstance(loaded, dict) else {}
