"""discovery questionnaire tables

Revision ID: 003_discovery
Revises: 002_manage_services
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "003_discovery"
down_revision: Union[str, None] = "002_manage_services"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

DISCOVERY_TABLES = [
    "discovery_signoff_checklist_items",
    "discovery_signoff_checklist",
    "discovery_signoffs",
    "discovery_deliverable_items",
    "discovery_deliverable_templates",
    "discovery_red_flag_items",
    "discovery_red_flag_templates",
    "discovery_responsibility_answers",
    "discovery_responsibility_areas",
    "discovery_checklist_items",
    "discovery_checklist_templates",
    "discovery_document_statuses",
    "discovery_document_requests",
    "discovery_readiness_scores",
    "discovery_readiness_areas",
    "discovery_workload_scores",
    "discovery_scoring_criteria",
    "discovery_workloads",
    "discovery_answers",
    "discovery_assessments",
    "discovery_questions",
    "discovery_subsections",
    "discovery_sections",
    "discovery_templates",
]


def _existing_tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def _timestamp_columns() -> list[sa.Column]:
    return [
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            onupdate=sa.func.now(),
            nullable=False,
        ),
    ]


def upgrade() -> None:
    existing = _existing_tables()
    if "discovery_templates" not in existing:
        op.create_table(
            "discovery_templates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(80)(), nullable=False),
            sa.Column("title", sa.String(255)(), nullable=False),
            sa.Column("version", sa.String(30)(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(60)(), nullable=False),
            sa.Column("discovery_guidelines_json", sa.Text(), nullable=True),
            sa.Column("readiness_scale_json", sa.Text(), nullable=True),
            sa.Column("formula_json", sa.Text(), nullable=True),
            sa.UniqueConstraint('code', name="uq_code"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_templates_code", "discovery_templates", ["code"])
    if "discovery_sections" not in existing:
        op.create_table(
            "discovery_sections",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("code", sa.String(20)(), nullable=False),
            sa.Column("title", sa.String(255)(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            sa.UniqueConstraint('template_id', 'code', name="uq_template_id_code"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_sections_template_id", "discovery_sections", ["template_id"])
    if "discovery_subsections" not in existing:
        op.create_table(
            "discovery_subsections",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "section_id",
                sa.Integer(),
                sa.ForeignKey("discovery_sections.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("code", sa.String(20)(), nullable=False),
            sa.Column("title", sa.String(255)(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            sa.UniqueConstraint('section_id', 'code', name="uq_section_id_code"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_subsections_section_id", "discovery_subsections", ["section_id"])
    if "discovery_questions" not in existing:
        op.create_table(
            "discovery_questions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "section_id",
                sa.Integer(),
                sa.ForeignKey("discovery_sections.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "subsection_id",
                sa.Integer(),
                sa.ForeignKey("discovery_subsections.id SET", ondelete="NULL"),
                nullable=True,
            ),
            sa.Column("number", sa.Integer(), nullable=False),
            sa.Column("classification", sa.String(20)(), nullable=False),
            sa.Column("label", sa.String(20)(), nullable=False),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options_json", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False),
            sa.UniqueConstraint('section_id', 'number', name="uq_section_id_number"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_questions_section_id", "discovery_questions", ["section_id"])
        op.create_index("ix_discovery_questions_subsection_id", "discovery_questions", ["subsection_id"])
        op.create_index("ix_discovery_questions_classification", "discovery_questions", ["classification"])
    if "discovery_assessments" not in existing:
        op.create_table(
            "discovery_assessments",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "customer_id",
                sa.Integer(),
                sa.ForeignKey("customers.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id NO", ondelete="ACTION"),
                nullable=False,
            ),
            sa.Column("title", sa.String(255)(), nullable=False),
            sa.Column("status", sa.String(40)(), nullable=False),
            sa.Column("owner", sa.String(120)(), nullable=True),
            sa.Column("start_date", sa.Date(), nullable=True),
            sa.Column("target_date", sa.Date(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("last_saved_at", sa.String(40)(), nullable=True),
            sa.Column("created_by", sa.String(120)(), nullable=True),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_assessments_customer_id", "discovery_assessments", ["customer_id"])
        op.create_index("ix_discovery_assessments_template_id", "discovery_assessments", ["template_id"])
        op.create_index("ix_discovery_assessments_status", "discovery_assessments", ["status"])
    if "discovery_answers" not in existing:
        op.create_table(
            "discovery_answers",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "question_id",
                sa.Integer(),
                sa.ForeignKey("discovery_questions.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(20)(), nullable=True),
            sa.Column("answer", sa.Text(), nullable=True),
            sa.Column("source", sa.String(255)(), nullable=True),
            sa.Column("evidence_attachment", sa.Text(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.Column("validation_owner", sa.String(120)(), nullable=True),
            sa.Column("last_updated", sa.String(40)(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'question_id', name="uq_assessment_id_question_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_answers_assessment_id", "discovery_answers", ["assessment_id"])
        op.create_index("ix_discovery_answers_question_id", "discovery_answers", ["question_id"])
    if "discovery_workloads" not in existing:
        op.create_table(
            "discovery_workloads",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("workload_id", sa.String(80)(), nullable=True),
            sa.Column("application_name", sa.String(255)(), nullable=True),
            sa.Column("business_owner", sa.String(120)(), nullable=True),
            sa.Column("technical_owner", sa.String(120)(), nullable=True),
            sa.Column("business_criticality", sa.String(60)(), nullable=True),
            sa.Column("business_function", sa.Text(), nullable=True),
            sa.Column("technology_stack", sa.Text(), nullable=True),
            sa.Column("operating_system", sa.String(120)(), nullable=True),
            sa.Column("database_name", sa.String(120)(), nullable=True),
            sa.Column("hosting_location", sa.String(160)(), nullable=True),
            sa.Column("cpu", sa.String(120)(), nullable=True),
            sa.Column("memory", sa.String(120)(), nullable=True),
            sa.Column("storage", sa.String(120)(), nullable=True),
            sa.Column("user_count", sa.String(120)(), nullable=True),
            sa.Column("data_volume", sa.String(120)(), nullable=True),
            sa.Column("growth_rate", sa.String(120)(), nullable=True),
            sa.Column("dependencies", sa.Text(), nullable=True),
            sa.Column("network_requirements", sa.Text(), nullable=True),
            sa.Column("compliance_scope", sa.Text(), nullable=True),
            sa.Column("rto", sa.String(120)(), nullable=True),
            sa.Column("rpo", sa.String(120)(), nullable=True),
            sa.Column("licensing", sa.Text(), nullable=True),
            sa.Column("migration_strategy", sa.String(120)(), nullable=True),
            sa.Column("migration_wave", sa.String(120)(), nullable=True),
            sa.Column("target_environment", sa.String(160)(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_workloads_assessment_id", "discovery_workloads", ["assessment_id"])
    if "discovery_scoring_criteria" not in existing:
        op.create_table(
            "discovery_scoring_criteria",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("code", sa.String(40)(), nullable=False),
            sa.Column("name", sa.String(200)(), nullable=False),
            sa.Column("weight", sa.Float(), nullable=False),
            sa.Column("scoring_guidance", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_scoring_criteria_template_id", "discovery_scoring_criteria", ["template_id"])
    if "discovery_workload_scores" not in existing:
        op.create_table(
            "discovery_workload_scores",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "workload_id",
                sa.Integer(),
                sa.ForeignKey("discovery_workloads.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "criterion_id",
                sa.Integer(),
                sa.ForeignKey("discovery_scoring_criteria.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('workload_id', 'criterion_id', name="uq_workload_id_criterion_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_workload_scores_workload_id", "discovery_workload_scores", ["workload_id"])
        op.create_index("ix_discovery_workload_scores_criterion_id", "discovery_workload_scores", ["criterion_id"])
    if "discovery_readiness_areas" not in existing:
        op.create_table(
            "discovery_readiness_areas",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("name", sa.String(200)(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_readiness_areas_template_id", "discovery_readiness_areas", ["template_id"])
    if "discovery_readiness_scores" not in existing:
        op.create_table(
            "discovery_readiness_scores",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "area_id",
                sa.Integer(),
                sa.ForeignKey("discovery_readiness_areas.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'area_id', name="uq_assessment_id_area_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_readiness_scores_assessment_id", "discovery_readiness_scores", ["assessment_id"])
        op.create_index("ix_discovery_readiness_scores_area_id", "discovery_readiness_scores", ["area_id"])
    if "discovery_document_requests" not in existing:
        op.create_table(
            "discovery_document_requests",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("group_code", sa.String(20)(), nullable=False),
            sa.Column("group_title", sa.String(200)(), nullable=False),
            sa.Column("name", sa.Text(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_document_requests_template_id", "discovery_document_requests", ["template_id"])
        op.create_index("ix_discovery_document_requests_group_code", "discovery_document_requests", ["group_code"])
    if "discovery_document_statuses" not in existing:
        op.create_table(
            "discovery_document_statuses",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "request_id",
                sa.Integer(),
                sa.ForeignKey("discovery_document_requests.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(40)(), nullable=True),
            sa.Column("evidence", sa.Text(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'request_id', name="uq_assessment_id_request_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_document_statuses_assessment_id", "discovery_document_statuses", ["assessment_id"])
        op.create_index("ix_discovery_document_statuses_request_id", "discovery_document_statuses", ["request_id"])
    if "discovery_checklist_templates" not in existing:
        op.create_table(
            "discovery_checklist_templates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("activity", sa.String(200)(), nullable=False),
            sa.Column("purpose", sa.Text(), nullable=True),
            sa.Column("default_status", sa.String(40)(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_checklist_templates_template_id", "discovery_checklist_templates", ["template_id"])
    if "discovery_checklist_items" not in existing:
        op.create_table(
            "discovery_checklist_items",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_checklist_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(40)(), nullable=True),
            sa.Column("evidence", sa.Text(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'template_id', name="uq_assessment_id_template_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_checklist_items_assessment_id", "discovery_checklist_items", ["assessment_id"])
        op.create_index("ix_discovery_checklist_items_template_id", "discovery_checklist_items", ["template_id"])
    if "discovery_responsibility_areas" not in existing:
        op.create_table(
            "discovery_responsibility_areas",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("service_area", sa.String(200)(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_responsibility_areas_template_id", "discovery_responsibility_areas", ["template_id"])
    if "discovery_responsibility_answers" not in existing:
        op.create_table(
            "discovery_responsibility_answers",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "area_id",
                sa.Integer(),
                sa.ForeignKey("discovery_responsibility_areas.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("customer", sa.Boolean(), nullable=True),
            sa.Column("ambifo", sa.Boolean(), nullable=True),
            sa.Column("shared", sa.Boolean(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'area_id', name="uq_assessment_id_area_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_responsibility_answers_assessment_id", "discovery_responsibility_answers", ["assessment_id"])
        op.create_index("ix_discovery_responsibility_answers_area_id", "discovery_responsibility_answers", ["area_id"])
    if "discovery_red_flag_templates" not in existing:
        op.create_table(
            "discovery_red_flag_templates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("red_flag", sa.Text(), nullable=False),
            sa.Column("risk_followup", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_red_flag_templates_template_id", "discovery_red_flag_templates", ["template_id"])
    if "discovery_red_flag_items" not in existing:
        op.create_table(
            "discovery_red_flag_items",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_red_flag_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(40)(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'template_id', name="uq_assessment_id_template_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_red_flag_items_assessment_id", "discovery_red_flag_items", ["assessment_id"])
        op.create_index("ix_discovery_red_flag_items_template_id", "discovery_red_flag_items", ["template_id"])
    if "discovery_deliverable_templates" not in existing:
        op.create_table(
            "discovery_deliverable_templates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("deliverable", sa.String(255)(), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_deliverable_templates_template_id", "discovery_deliverable_templates", ["template_id"])
    if "discovery_deliverable_items" not in existing:
        op.create_table(
            "discovery_deliverable_items",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_deliverable_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("status", sa.String(40)(), nullable=True),
            sa.Column("evidence", sa.Text(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'template_id', name="uq_assessment_id_template_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_deliverable_items_assessment_id", "discovery_deliverable_items", ["assessment_id"])
        op.create_index("ix_discovery_deliverable_items_template_id", "discovery_deliverable_items", ["template_id"])
    if "discovery_signoffs" not in existing:
        op.create_table(
            "discovery_signoffs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("customer_name", sa.String(160)(), nullable=True),
            sa.Column("authorized_representative", sa.String(160)(), nullable=True),
            sa.Column("designation", sa.String(120)(), nullable=True),
            sa.Column("customer_date", sa.String(40)(), nullable=True),
            sa.Column("customer_signature", sa.Text(), nullable=True),
            sa.Column("engagement_owner", sa.String(160)(), nullable=True),
            sa.Column("technical_reviewer", sa.String(160)(), nullable=True),
            sa.Column("ambifo_date", sa.String(40)(), nullable=True),
            sa.Column("ambifo_signature", sa.Text(), nullable=True),
            sa.Column("document_status", sa.String(60)(), nullable=True),
            sa.Column("important_note", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', name="uq_assessment_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_signoffs_assessment_id", "discovery_signoffs", ["assessment_id"])
    if "discovery_signoff_checklist" not in existing:
        op.create_table(
            "discovery_signoff_checklist",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_templates.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("label", sa.Text(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_signoff_checklist_template_id", "discovery_signoff_checklist", ["template_id"])
    if "discovery_signoff_checklist_items" not in existing:
        op.create_table(
            "discovery_signoff_checklist_items",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("discovery_assessments.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "template_id",
                sa.Integer(),
                sa.ForeignKey("discovery_signoff_checklist.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("checked", sa.Boolean(), nullable=True),
            sa.Column("remarks", sa.Text(), nullable=True),
            sa.UniqueConstraint('assessment_id', 'template_id', name="uq_assessment_id_template_id"),
            *_timestamp_columns(),
        )
        op.create_index("ix_discovery_signoff_checklist_items_assessment_id", "discovery_signoff_checklist_items", ["assessment_id"])
        op.create_index("ix_discovery_signoff_checklist_items_template_id", "discovery_signoff_checklist_items", ["template_id"])


def downgrade() -> None:
    existing = _existing_tables()
    for table in DISCOVERY_TABLES:
        if table in existing:
            op.drop_table(table)
