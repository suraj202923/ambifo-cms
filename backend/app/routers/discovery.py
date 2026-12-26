import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user, require_admin
from ..models.crm import Customer
from ..models.manage_services import ServiceAuditLog
from ..models.discovery import (
    DiscoveryAnswer,
    DiscoveryAssessment,
    DiscoveryChecklistItem,
    DiscoveryChecklistTemplate,
    DiscoveryDeliverableItem,
    DiscoveryDeliverableTemplate,
    DiscoveryDocumentRequest,
    DiscoveryDocumentStatus,
    DiscoveryQuestion,
    DiscoveryReadinessArea,
    DiscoveryReadinessScore,
    DiscoveryRedFlagItem,
    DiscoveryRedFlagTemplate,
    DiscoveryResponsibilityAnswer,
    DiscoveryResponsibilityArea,
    DiscoveryScoringCriterion,
    DiscoverySection,
    DiscoverySignoff,
    DiscoverySignoffChecklist,
    DiscoverySignoffChecklistItem,
    DiscoveryTemplate,
    DiscoveryWorkload,
    DiscoveryWorkloadScore,
)
from ..models.user import User
from ..schemas.discovery import (
    DiscoveryAnswerBulk,
    DiscoveryAnswerOut,
    DiscoveryAnswerUpdate,
    DiscoveryAppendicesOut,
    DiscoveryAppendixAOut,
    DiscoveryAppendixBOut,
    DiscoveryAssessmentCreate,
    DiscoveryAssessmentDetail,
    DiscoveryAssessmentOut,
    DiscoveryAssessmentUpdate,
    DiscoveryChecklistItemOut,
    DiscoveryChecklistItemUpdate,
    DiscoveryDeliverableItemOut,
    DiscoveryDeliverableItemUpdate,
    DiscoveryDocumentStatusOut,
    DiscoveryDocumentStatusUpdate,
    DiscoveryProgressOut,
    DiscoveryQuestionOut,
    DiscoveryReadinessScoreOut,
    DiscoveryRedFlagItemOut,
    DiscoveryRedFlagItemUpdate,
    DiscoveryResponsibilityAnswerOut,
    DiscoveryResponsibilityAnswerUpdate,
    DiscoveryScoreUpdate,
    DiscoverySectionOut,
    DiscoverySectionProgress,
    DiscoverySignoffChecklistItemOut,
    DiscoverySignoffChecklistItemUpdate,
    DiscoverySignoffOut,
    DiscoverySignoffStructureOut,
    DiscoverySignoffUpdate,
    DiscoveryTemplateOut,
    DiscoveryWorkloadCreate,
    DiscoveryWorkloadOut,
    DiscoveryWorkloadScoreOut,
    DiscoveryWorkloadUpdate,
)

router = APIRouter(prefix="/api/discovery", tags=["discovery"])

ANSWER_FIELDS = [
    "status",
    "answer",
    "source",
    "evidence_attachment",
    "remarks",
    "validation_owner",
    "last_updated",
]

WORKLOAD_FIELDS = [
    "workload_id",
    "application_name",
    "business_owner",
    "technical_owner",
    "business_criticality",
    "business_function",
    "technology_stack",
    "operating_system",
    "database_name",
    "hosting_location",
    "cpu",
    "memory",
    "storage",
    "user_count",
    "data_volume",
    "growth_rate",
    "dependencies",
    "network_requirements",
    "compliance_scope",
    "rto",
    "rpo",
    "licensing",
    "migration_strategy",
    "migration_wave",
    "target_environment",
    "remarks",
]

ASSESSMENT_FIELDS = [
    "title",
    "status",
    "owner",
    "start_date",
    "target_date",
    "notes",
]

SIGNOFF_FIELDS = [
    "customer_name",
    "authorized_representative",
    "designation",
    "customer_date",
    "customer_signature",
    "engagement_owner",
    "technical_reviewer",
    "ambifo_date",
    "ambifo_signature",
    "document_status",
    "important_note",
]

APPENDIX_A_FIELDS = [
    {"field": "Workload ID", "description": "Unique identifier"},
    {"field": "Application Name", "description": "Application or workload name"},
    {"field": "Business Owner", "description": "Responsible business stakeholder"},
    {"field": "Technical Owner", "description": "Responsible technical stakeholder"},
    {"field": "Business Criticality", "description": "Tier 0, Tier 1, Tier 2, Tier 3"},
    {"field": "Business Function", "description": "Purpose of the workload"},
    {"field": "Technology Stack", "description": "Programming languages and frameworks"},
    {"field": "Operating System", "description": "OS and version"},
    {"field": "Database", "description": "Database engine and version"},
    {"field": "Hosting Location", "description": "On-premises, AWS, other cloud"},
    {"field": "CPU", "description": "Current CPU allocation"},
    {"field": "Memory", "description": "Current memory allocation"},
    {"field": "Storage", "description": "Current storage requirement"},
    {"field": "User Count", "description": "Number of users"},
    {"field": "Data Volume", "description": "Current data size"},
    {"field": "Growth Rate", "description": "Expected data growth"},
    {"field": "Dependencies", "description": "Application and infrastructure dependencies"},
    {"field": "Network Requirements", "description": "Connectivity and bandwidth"},
    {"field": "Compliance Scope", "description": "Applicable compliance requirements"},
    {"field": "RTO", "description": "Recovery Time Objective"},
    {"field": "RPO", "description": "Recovery Point Objective"},
    {"field": "Licensing", "description": "License type and restrictions"},
    {
        "field": "Migration Strategy",
        "description": "Rehost, Replatform, Refactor, Repurchase, Retain, Retire",
    },
    {"field": "Migration Wave", "description": "Planned migration group"},
    {"field": "Target Environment", "description": "Proposed cloud environment"},
    {"field": "Remarks", "description": "Additional observations"},
]

SIGNOFF_CUSTOMER_LABELS = [
    "Customer Name:",
    "Authorized Representative:",
    "Designation:",
    "Date:",
    "Signature:",
]

SIGNOFF_AMBIFO_LABELS = [
    "Engagement Owner:",
    "Technical Reviewer:",
    "Date:",
    "Signature:",
]

DOCUMENT_STATUS_OPTIONS = ["Draft", "Under Review", "Approved"]


def _get(db: Session, model, row_id: int, label: str):
    row = db.get(model, row_id)
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return row


def _apply(row, payload, fields: list[str]) -> None:
    for field in fields:
        if field in payload.model_fields_set:
            setattr(row, field, getattr(payload, field))


def _load_json(value: str | None, fallback):
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _active_template(db: Session) -> DiscoveryTemplate:
    template = (
        db.query(DiscoveryTemplate)
        .filter(DiscoveryTemplate.code == "CLOUD_CUSTOMER_REQUIREMENT_GATHERING")
        .first()
    )
    if not template:
        raise HTTPException(status_code=503, detail="Discovery template is not initialized")
    return template


def _assessment(db: Session, assessment_id: int) -> DiscoveryAssessment:
    assessment = (
        db.query(DiscoveryAssessment)
        .options(
            selectinload(DiscoveryAssessment.answers),
            selectinload(DiscoveryAssessment.workloads).selectinload(DiscoveryWorkload.scores),
            selectinload(DiscoveryAssessment.readiness_scores),
            selectinload(DiscoveryAssessment.document_statuses),
            selectinload(DiscoveryAssessment.checklist_items),
            selectinload(DiscoveryAssessment.responsibility_answers),
            selectinload(DiscoveryAssessment.red_flag_items),
            selectinload(DiscoveryAssessment.deliverable_items),
            selectinload(DiscoveryAssessment.signoff),
            selectinload(DiscoveryAssessment.signoff_checklist_items),
            selectinload(DiscoveryAssessment.customer),
        )
        .filter(DiscoveryAssessment.id == assessment_id)
        .first()
    )
    if not assessment:
        raise HTTPException(status_code=404, detail="Discovery assessment not found")
    return assessment


def _save_stamp() -> str:
    return datetime.utcnow().isoformat(timespec="seconds")


def _log_audit(
    db: Session,
    user: User,
    entity_type: str,
    entity_id: int,
    action: str,
    summary: str | None = None,
) -> None:
    db.add(
        ServiceAuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changed_by=user.username,
            changes_summary=summary,
        )
    )


def _upsert_answer(
    db: Session,
    assessment_id: int,
    question_id: int,
    payload: DiscoveryAnswerUpdate,
) -> DiscoveryAnswer:
    _get(db, DiscoveryQuestion, question_id, "Discovery question")
    answer = (
        db.query(DiscoveryAnswer)
        .filter(
            DiscoveryAnswer.assessment_id == assessment_id,
            DiscoveryAnswer.question_id == question_id,
        )
        .first()
    )
    if not answer:
        answer = DiscoveryAnswer(
            assessment_id=assessment_id,
            question_id=question_id,
            **payload.model_dump(exclude={"question_id"}),
        )
        db.add(answer)
    else:
        _apply(answer, payload, ANSWER_FIELDS)
    if "last_updated" not in payload.model_fields_set:
        answer.last_updated = _save_stamp()
    return answer


def _upsert_workload_score(
    db: Session,
    workload: DiscoveryWorkload,
    criterion_id: int,
    payload: DiscoveryScoreUpdate,
) -> DiscoveryWorkloadScore:
    _get(db, DiscoveryScoringCriterion, criterion_id, "Scoring criterion")
    score = (
        db.query(DiscoveryWorkloadScore)
        .filter(
            DiscoveryWorkloadScore.workload_id == workload.id,
            DiscoveryWorkloadScore.criterion_id == criterion_id,
        )
        .first()
    )
    if not score:
        score = DiscoveryWorkloadScore(
            workload_id=workload.id,
            criterion_id=criterion_id,
            score=payload.score,
            remarks=payload.remarks,
        )
        db.add(score)
    else:
        score.score = payload.score
        score.remarks = payload.remarks
    return score


@router.get("/template", response_model=DiscoveryTemplateOut)
def get_template(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    template = _active_template(db)
    sections = (
        db.query(DiscoverySection)
        .options(
            selectinload(DiscoverySection.subsections),
            selectinload(DiscoverySection.questions),
        )
        .filter(DiscoverySection.template_id == template.id)
        .order_by(DiscoverySection.display_order, DiscoverySection.id)
        .all()
    )
    section_out = []
    for section in sections:
        item = DiscoverySectionOut.model_validate(section)
        item.subsections = [
            subsection.model_copy(
                update={
                    "questions": sorted(
                        [
                            DiscoveryQuestionOut.model_validate(question)
                            for question in section.questions
                            if question.subsection_id == subsection.id
                        ],
                        key=lambda question: (question.display_order, question.number),
                    )
                }
            )
            for subsection in item.subsections
        ]
        item.questions = sorted(item.questions, key=lambda question: (question.display_order, question.number))
        section_out.append(item)

    criteria = (
        db.query(DiscoveryScoringCriterion)
        .filter(DiscoveryScoringCriterion.template_id == template.id)
        .order_by(DiscoveryScoringCriterion.display_order, DiscoveryScoringCriterion.id)
        .all()
    )
    readiness_areas = (
        db.query(DiscoveryReadinessArea)
        .filter(DiscoveryReadinessArea.template_id == template.id)
        .order_by(DiscoveryReadinessArea.display_order, DiscoveryReadinessArea.id)
        .all()
    )
    documents = (
        db.query(DiscoveryDocumentRequest)
        .filter(DiscoveryDocumentRequest.template_id == template.id)
        .order_by(DiscoveryDocumentRequest.display_order, DiscoveryDocumentRequest.id)
        .all()
    )
    checklist = (
        db.query(DiscoveryChecklistTemplate)
        .filter(DiscoveryChecklistTemplate.template_id == template.id)
        .order_by(DiscoveryChecklistTemplate.display_order, DiscoveryChecklistTemplate.id)
        .all()
    )
    responsibility_areas = (
        db.query(DiscoveryResponsibilityArea)
        .filter(DiscoveryResponsibilityArea.template_id == template.id)
        .order_by(DiscoveryResponsibilityArea.display_order, DiscoveryResponsibilityArea.id)
        .all()
    )
    red_flags = (
        db.query(DiscoveryRedFlagTemplate)
        .filter(DiscoveryRedFlagTemplate.template_id == template.id)
        .order_by(DiscoveryRedFlagTemplate.display_order, DiscoveryRedFlagTemplate.id)
        .all()
    )
    deliverables = (
        db.query(DiscoveryDeliverableTemplate)
        .filter(DiscoveryDeliverableTemplate.template_id == template.id)
        .order_by(DiscoveryDeliverableTemplate.display_order, DiscoveryDeliverableTemplate.id)
        .all()
    )
    signoff_checklist = (
        db.query(DiscoverySignoffChecklist)
        .filter(DiscoverySignoffChecklist.template_id == template.id)
        .order_by(DiscoverySignoffChecklist.display_order, DiscoverySignoffChecklist.id)
        .all()
    )
    formula = _load_json(template.formula_json, {})
    return {
        "id": template.id,
        "code": template.code,
        "title": template.title,
        "version": template.version,
        "description": template.description,
        "status": template.status,
        "discovery_guidelines": _load_json(template.discovery_guidelines_json, []),
        "readiness_scale": _load_json(template.readiness_scale_json, []),
        "sections": section_out,
        "appendices": DiscoveryAppendicesOut(
            appendix_a=DiscoveryAppendixAOut(fields=APPENDIX_A_FIELDS),
            appendix_b=DiscoveryAppendixBOut(
                criteria=criteria,
                formula=formula,
                readiness_areas=readiness_areas,
                readiness_interpretation=_load_json(template.readiness_scale_json, []),
            ),
            appendix_c=documents,
            appendix_d=checklist,
            appendix_d_guidelines=_load_json(template.discovery_guidelines_json, []),
            appendix_e=responsibility_areas,
            appendix_e_note=(
                "Responsibility must be agreed upon and documented in the applicable "
                "contract or SOW."
            ),
            appendix_f=red_flags,
            appendix_g=deliverables,
        ),
        "signoff": DiscoverySignoffStructureOut(
            customer_confirmation=SIGNOFF_CUSTOMER_LABELS,
            ambifo_confirmation=SIGNOFF_AMBIFO_LABELS,
            checklist=signoff_checklist,
            document_status=DOCUMENT_STATUS_OPTIONS,
            important_note=formula.get("important_note"),
        ),
    }


@router.get("/assessments", response_model=list[DiscoveryAssessmentOut])
def list_assessments(
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    customer_id: int | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    query = db.query(DiscoveryAssessment).options(
        selectinload(DiscoveryAssessment.customer)
    )
    if customer_id is not None:
        query = query.filter(DiscoveryAssessment.customer_id == customer_id)
    assessments = (
        query.order_by(DiscoveryAssessment.created_at.desc(), DiscoveryAssessment.id.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    results = []
    for assessment in assessments:
        item = DiscoveryAssessmentOut.model_validate(assessment)
        item.customer_name = (
            assessment.customer.customer_name if assessment.customer else None
        )
        results.append(item)
    return results


@router.post(
    "/assessments",
    response_model=DiscoveryAssessmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_assessment(
    payload: DiscoveryAssessmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    _get(db, Customer, payload.customer_id, "Customer")
    template = _active_template(db)
    assessment = DiscoveryAssessment(
        customer_id=payload.customer_id,
        template_id=template.id,
        title=payload.title,
        status="draft",
        owner=payload.owner,
        start_date=payload.start_date,
        target_date=payload.target_date,
        notes=payload.notes,
        created_by=user.username,
    )
    db.add(assessment)
    db.flush()
    _log_audit(db, user, "discovery", assessment.id, "create", f"Created discovery assessment: {assessment.title}")
    db.commit()
    db.refresh(assessment)
    return assessment


@router.get("/assessments/{assessment_id}", response_model=DiscoveryAssessmentDetail)
def get_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    assessment = _assessment(db, assessment_id)
    weights = {
        criterion.id: criterion.weight
        for criterion in db.query(DiscoveryScoringCriterion)
        .filter(DiscoveryScoringCriterion.template_id == assessment.template_id)
        .all()
    }
    workloads: list[DiscoveryWorkloadOut] = []
    workload_scores: list[DiscoveryWorkloadScoreOut] = []
    for workload in assessment.workloads:
        workload_out = DiscoveryWorkloadOut.model_validate(workload)
        workload_out.weighted_score = round(
            sum(
                score.score * weights.get(score.criterion_id, 0)
                for score in workload.scores
            ),
            2,
        )
        workloads.append(workload_out)
        workload_scores.extend(
            DiscoveryWorkloadScoreOut.model_validate(score) for score in workload.scores
        )
    base = DiscoveryAssessmentOut.model_validate(assessment)
    base.customer_name = assessment.customer.customer_name if assessment.customer else None
    return DiscoveryAssessmentDetail(
        **base.model_dump(),
        answers=[DiscoveryAnswerOut.model_validate(a) for a in assessment.answers],
        workloads=workloads,
        workload_scores=workload_scores,
        readiness_scores=[
            DiscoveryReadinessScoreOut.model_validate(s) for s in assessment.readiness_scores
        ],
        documents=[
            DiscoveryDocumentStatusOut.model_validate(d) for d in assessment.document_statuses
        ],
        checklist=[
            DiscoveryChecklistItemOut.model_validate(c) for c in assessment.checklist_items
        ],
        responsibilities=[
            DiscoveryResponsibilityAnswerOut.model_validate(r)
            for r in assessment.responsibility_answers
        ],
        red_flags=[
            DiscoveryRedFlagItemOut.model_validate(r) for r in assessment.red_flag_items
        ],
        deliverables=[
            DiscoveryDeliverableItemOut.model_validate(d) for d in assessment.deliverable_items
        ],
        signoff=(
            DiscoverySignoffOut.model_validate(assessment.signoff)
            if assessment.signoff
            else None
        ),
        signoff_checklist=[
            DiscoverySignoffChecklistItemOut.model_validate(s)
            for s in assessment.signoff_checklist_items
        ],
    )


@router.patch("/assessments/{assessment_id}", response_model=DiscoveryAssessmentOut)
def update_assessment(
    assessment_id: int,
    payload: DiscoveryAssessmentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _apply(assessment, payload, ASSESSMENT_FIELDS)
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "update", f"Updated discovery assessment: {assessment.title}")
    db.commit()
    db.refresh(assessment)
    return assessment


@router.delete("/assessments/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assessment(
    assessment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    title = assessment.title
    db.delete(assessment)
    _log_audit(db, user, "discovery", assessment_id, "delete", f"Deleted discovery assessment: {title}")
    db.commit()


@router.get("/assessments/{assessment_id}/progress", response_model=DiscoveryProgressOut)
def get_progress(
    assessment_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    sections = (
        db.query(DiscoverySection)
        .options(selectinload(DiscoverySection.questions))
        .filter(DiscoverySection.template_id == assessment.template_id)
        .order_by(DiscoverySection.display_order, DiscoverySection.id)
        .all()
    )
    answers = {
        answer.question_id: answer
        for answer in db.query(DiscoveryAnswer)
        .filter(DiscoveryAnswer.assessment_id == assessment_id)
        .all()
    }
    counts = {"Answered": 0, "Partial": 0, "Unknown": 0, "N/A": 0}
    section_progress = []
    for section in sections:
        section_counts = {key: 0 for key in counts}
        for question in section.questions:
            answer = answers.get(question.id)
            if answer and answer.status in counts:
                counts[answer.status] += 1
                section_counts[answer.status] += 1
        section_progress.append(
            DiscoverySectionProgress(
                section_id=section.id,
                section_code=section.code,
                section_title=section.title,
                total=len(section.questions),
                answered=section_counts["Answered"],
                partial=section_counts["Partial"],
                unknown=section_counts["Unknown"],
                na=section_counts["N/A"],
            )
        )
    total = sum(item.total for item in section_progress)
    answered = counts["Answered"]
    return DiscoveryProgressOut(
        total=total,
        answered=answered,
        partial=counts["Partial"],
        unknown=counts["Unknown"],
        na=counts["N/A"],
        completion_percent=round(answered / total * 100, 2) if total else 0,
        sections=section_progress,
    )


@router.put(
    "/assessments/{assessment_id}/answers/{question_id}",
    response_model=DiscoveryAnswerUpdate,
)
def save_answer(
    assessment_id: int,
    question_id: int,
    payload: DiscoveryAnswerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    answer = _upsert_answer(db, assessment.id, question_id, payload)
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_answer", f"Question {question_id}")
    db.commit()
    db.refresh(answer)
    return answer


@router.post(
    "/assessments/{assessment_id}/answers/bulk",
    response_model=list[DiscoveryAnswerUpdate],
)
def save_answers_bulk(
    assessment_id: int,
    payload: DiscoveryAnswerBulk,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    answers = [
        _upsert_answer(db, assessment.id, item.question_id, item) for item in payload.answers
    ]
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_answers_bulk", f"{len(answers)} answers")
    db.commit()
    for answer in answers:
        db.refresh(answer)
    return answers


@router.post(
    "/assessments/{assessment_id}/workloads",
    response_model=DiscoveryWorkloadOut,
    status_code=status.HTTP_201_CREATED,
)
def create_workload(
    assessment_id: int,
    payload: DiscoveryWorkloadCreate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    workload = DiscoveryWorkload(assessment_id=assessment.id, **payload.model_dump())
    db.add(workload)
    db.flush()
    _log_audit(db, user, "discovery", assessment_id, "create_workload", f"Workload {workload.id}: {workload.application_name or ''}")
    db.commit()
    db.refresh(workload)
    return workload


@router.put(
    "/assessments/{assessment_id}/workloads/{workload_id}",
    response_model=DiscoveryWorkloadOut,
)
def update_workload(
    assessment_id: int,
    workload_id: int,
    payload: DiscoveryWorkloadUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    workload = _get(db, DiscoveryWorkload, workload_id, "Discovery workload")
    if workload.assessment_id != assessment_id:
        raise HTTPException(status_code=404, detail="Discovery workload not found")
    _apply(workload, payload, WORKLOAD_FIELDS)
    _log_audit(db, user, "discovery", assessment_id, "update_workload", f"Workload {workload_id}")
    db.commit()
    db.refresh(workload)
    return workload


@router.delete(
    "/assessments/{assessment_id}/workloads/{workload_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_workload(
    assessment_id: int,
    workload_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    workload = _get(db, DiscoveryWorkload, workload_id, "Discovery workload")
    if workload.assessment_id != assessment_id:
        raise HTTPException(status_code=404, detail="Discovery workload not found")
    db.delete(workload)
    _log_audit(db, user, "discovery", assessment_id, "delete_workload", f"Workload {workload_id}")
    db.commit()


@router.put(
    "/assessments/{assessment_id}/workloads/{workload_id}/scores/{criterion_id}",
    response_model=DiscoveryWorkloadScoreOut,
)
def save_workload_score(
    assessment_id: int,
    workload_id: int,
    criterion_id: int,
    payload: DiscoveryScoreUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    workload = _get(db, DiscoveryWorkload, workload_id, "Discovery workload")
    if workload.assessment_id != assessment_id:
        raise HTTPException(status_code=404, detail="Discovery workload not found")
    score = _upsert_workload_score(db, workload, criterion_id, payload)
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_workload_score", f"Workload {workload_id}, criterion {criterion_id}")
    db.commit()
    db.refresh(score)
    return score


@router.put(
    "/assessments/{assessment_id}/readiness/{area_id}",
    response_model=DiscoveryReadinessScoreOut,
)
def save_readiness_score(
    assessment_id: int,
    area_id: int,
    payload: DiscoveryScoreUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryReadinessArea, area_id, "Readiness area")
    score = (
        db.query(DiscoveryReadinessScore)
        .filter(
            DiscoveryReadinessScore.assessment_id == assessment_id,
            DiscoveryReadinessScore.area_id == area_id,
        )
        .first()
    )
    if not score:
        score = DiscoveryReadinessScore(
            assessment_id=assessment_id,
            area_id=area_id,
            score=payload.score,
            remarks=payload.remarks,
        )
        db.add(score)
    else:
        score.score = payload.score
        score.remarks = payload.remarks
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_readiness", f"Area {area_id}")
    db.commit()
    db.refresh(score)
    return score


@router.put(
    "/assessments/{assessment_id}/documents/{request_id}",
    response_model=DiscoveryDocumentStatusUpdate,
)
def save_document_status(
    assessment_id: int,
    request_id: int,
    payload: DiscoveryDocumentStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryDocumentRequest, request_id, "Document request")
    row = (
        db.query(DiscoveryDocumentStatus)
        .filter(
            DiscoveryDocumentStatus.assessment_id == assessment_id,
            DiscoveryDocumentStatus.request_id == request_id,
        )
        .first()
    )
    if not row:
        row = DiscoveryDocumentStatus(
            assessment_id=assessment_id,
            request_id=request_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["status", "evidence", "remarks"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_document", f"Request {request_id}")
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/assessments/{assessment_id}/checklist/{template_id}",
    response_model=DiscoveryChecklistItemUpdate,
)
def save_checklist_item(
    assessment_id: int,
    template_id: int,
    payload: DiscoveryChecklistItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryChecklistTemplate, template_id, "Discovery checklist template")
    row = (
        db.query(DiscoveryChecklistItem)
        .filter(
            DiscoveryChecklistItem.assessment_id == assessment_id,
            DiscoveryChecklistItem.template_id == template_id,
        )
        .first()
    )
    if not row:
        row = DiscoveryChecklistItem(
            assessment_id=assessment_id,
            template_id=template_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["status", "evidence", "remarks"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_checklist", f"Checklist {template_id}")
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/assessments/{assessment_id}/responsibilities/{area_id}",
    response_model=DiscoveryResponsibilityAnswerUpdate,
)
def save_responsibility(
    assessment_id: int,
    area_id: int,
    payload: DiscoveryResponsibilityAnswerUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryResponsibilityArea, area_id, "Responsibility area")
    row = (
        db.query(DiscoveryResponsibilityAnswer)
        .filter(
            DiscoveryResponsibilityAnswer.assessment_id == assessment_id,
            DiscoveryResponsibilityAnswer.area_id == area_id,
        )
        .first()
    )
    if not row:
        row = DiscoveryResponsibilityAnswer(
            assessment_id=assessment_id,
            area_id=area_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["customer", "ambifo", "shared", "remarks"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_responsibility", f"Area {area_id}")
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/assessments/{assessment_id}/red-flags/{template_id}",
    response_model=DiscoveryRedFlagItemUpdate,
)
def save_red_flag(
    assessment_id: int,
    template_id: int,
    payload: DiscoveryRedFlagItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryRedFlagTemplate, template_id, "Red flag template")
    row = (
        db.query(DiscoveryRedFlagItem)
        .filter(
            DiscoveryRedFlagItem.assessment_id == assessment_id,
            DiscoveryRedFlagItem.template_id == template_id,
        )
        .first()
    )
    if not row:
        row = DiscoveryRedFlagItem(
            assessment_id=assessment_id,
            template_id=template_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["status", "notes"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_red_flag", f"Red flag {template_id}")
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/assessments/{assessment_id}/deliverables/{template_id}",
    response_model=DiscoveryDeliverableItemUpdate,
)
def save_deliverable(
    assessment_id: int,
    template_id: int,
    payload: DiscoveryDeliverableItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoveryDeliverableTemplate, template_id, "Deliverable template")
    row = (
        db.query(DiscoveryDeliverableItem)
        .filter(
            DiscoveryDeliverableItem.assessment_id == assessment_id,
            DiscoveryDeliverableItem.template_id == template_id,
        )
        .first()
    )
    if not row:
        row = DiscoveryDeliverableItem(
            assessment_id=assessment_id,
            template_id=template_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["status", "evidence", "remarks"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_deliverable", f"Deliverable {template_id}")
    db.commit()
    db.refresh(row)
    return row


@router.put(
    "/assessments/{assessment_id}/signoff",
    response_model=DiscoverySignoffUpdate,
)
def save_signoff(
    assessment_id: int,
    payload: DiscoverySignoffUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    signoff = (
        db.query(DiscoverySignoff)
        .filter(DiscoverySignoff.assessment_id == assessment_id)
        .first()
    )
    if not signoff:
        template = _get(db, DiscoveryTemplate, assessment.template_id, "Template")
        defaults = payload.model_dump()
        defaults.setdefault(
            "important_note", _load_json(template.formula_json, {}).get("important_note")
        )
        signoff = DiscoverySignoff(assessment_id=assessment_id, **defaults)
        db.add(signoff)
    else:
        _apply(signoff, payload, SIGNOFF_FIELDS)
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_signoff", f"Status {signoff.document_status}")
    db.commit()
    db.refresh(signoff)
    return signoff


@router.put(
    "/assessments/{assessment_id}/signoff/checklist/{item_id}",
    response_model=DiscoverySignoffChecklistItemUpdate,
)
def save_signoff_checklist(
    assessment_id: int,
    item_id: int,
    payload: DiscoverySignoffChecklistItemUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin),
):
    assessment = _get(db, DiscoveryAssessment, assessment_id, "Discovery assessment")
    _get(db, DiscoverySignoffChecklist, item_id, "Sign-off checklist item")
    row = (
        db.query(DiscoverySignoffChecklistItem)
        .filter(
            DiscoverySignoffChecklistItem.assessment_id == assessment_id,
            DiscoverySignoffChecklistItem.template_id == item_id,
        )
        .first()
    )
    if not row:
        row = DiscoverySignoffChecklistItem(
            assessment_id=assessment_id,
            template_id=item_id,
            **payload.model_dump(),
        )
        db.add(row)
    else:
        _apply(row, payload, ["checked", "remarks"])
    assessment.last_saved_at = _save_stamp()
    _log_audit(db, user, "discovery", assessment_id, "save_signoff_checklist", f"Item {item_id}")
    db.commit()
    db.refresh(row)
    return row
