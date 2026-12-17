"""manage services configuration tables

Revision ID: 002_manage_services
Revises: 001_initial
Create Date: 2026-12-17
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "002_manage_services"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

MANAGED_TABLES = [
    "change_sla_rules",
    "sla_rules",
    "sla_profiles",
    "plan_service_features",
    "service_allowed_values",
    "service_plans",
    "managed_services",
    "service_categories",
    "service_audit_logs",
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
    if "service_categories" not in existing:
        op.create_table(
            "service_categories",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("name", sa.String(120), nullable=False),
            sa.Column("code", sa.String(80), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.UniqueConstraint("name", name="service_categories_name_key"),
            sa.UniqueConstraint("code", name="service_categories_code_key"),
            *_timestamp_columns(),
        )
        op.create_index("ix_service_categories_name", "service_categories", ["name"])
        op.create_index("ix_service_categories_code", "service_categories", ["code"])

    if "managed_services" not in existing:
        op.create_table(
            "managed_services",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "category_id",
                sa.Integer(),
                sa.ForeignKey("service_categories.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("code", sa.String(80), nullable=False),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column(
                "service_type", sa.String(60), nullable=False, server_default="managed"
            ),
            sa.Column(
                "configuration_type",
                sa.String(30),
                nullable=False,
                server_default="custom",
            ),
            sa.Column("coverage", sa.String(20), nullable=True),
            sa.Column("frequency", sa.String(30), nullable=True),
            sa.Column("default_value_text", sa.String(255), nullable=True),
            sa.Column("default_value_number", sa.Float(), nullable=True),
            sa.Column("unit", sa.String(40), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.Column(
                "sort_order", sa.Integer(), nullable=False, server_default="0"
            ),
            sa.UniqueConstraint("code", name="managed_services_code_key"),
            *_timestamp_columns(),
        )
        op.create_index("ix_managed_services_category_id", "managed_services", ["category_id"])
        op.create_index("ix_managed_services_code", "managed_services", ["code"])
        op.create_index("ix_managed_services_name", "managed_services", ["name"])
        op.create_index(
            "ix_managed_services_configuration_type",
            "managed_services",
            ["configuration_type"],
        )

    if "service_allowed_values" not in existing:
        op.create_table(
            "service_allowed_values",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "service_id",
                sa.Integer(),
                sa.ForeignKey("managed_services.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("value", sa.String(80), nullable=False),
            sa.Column("label", sa.String(120), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.UniqueConstraint(
                "service_id", "value", name="uq_service_allowed_value"
            ),
            *_timestamp_columns(),
        )
        op.create_index(
            "ix_service_allowed_values_service_id", "service_allowed_values", ["service_id"]
        )

    if "service_plans" not in existing:
        op.create_table(
            "service_plans",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("plan_key", sa.String(40), nullable=False),
            sa.Column("name", sa.String(100), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column(
                "is_current", sa.Boolean(), nullable=False, server_default=sa.true()
            ),
            sa.Column("price_amount", sa.Float(), nullable=False, server_default="0"),
            sa.Column(
                "price_period", sa.String(30), nullable=False, server_default="monthly"
            ),
            sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.UniqueConstraint("plan_key", "version", name="uq_plan_key_version"),
            *_timestamp_columns(),
        )
        op.create_index("ix_service_plans_plan_key", "service_plans", ["plan_key"])

    if "plan_service_features" not in existing:
        op.create_table(
            "plan_service_features",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "plan_id",
                sa.Integer(),
                sa.ForeignKey("service_plans.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "service_id",
                sa.Integer(),
                sa.ForeignKey("managed_services.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("value_text", sa.String(255), nullable=True),
            sa.Column("value_number", sa.Float(), nullable=True),
            sa.Column("value_boolean", sa.Boolean(), nullable=True),
            sa.Column(
                "allowed_value_id",
                sa.Integer(),
                sa.ForeignKey("service_allowed_values.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("coverage", sa.String(20), nullable=True),
            sa.Column("frequency", sa.String(30), nullable=True),
            sa.Column("response_minutes", sa.Integer(), nullable=True),
            sa.Column("resolution_minutes", sa.Integer(), nullable=True),
            sa.Column("sla_percent", sa.Float(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.UniqueConstraint("plan_id", "service_id", name="uq_plan_service"),
            *_timestamp_columns(),
        )
        op.create_index("ix_plan_service_features_plan_id", "plan_service_features", ["plan_id"])
        op.create_index(
            "ix_plan_service_features_service_id", "plan_service_features", ["service_id"]
        )

    if "service_audit_logs" not in existing:
        op.create_table(
            "service_audit_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("entity_type", sa.String(60), nullable=False),
            sa.Column("entity_id", sa.Integer(), nullable=False),
            sa.Column("action", sa.String(40), nullable=False),
            sa.Column("changed_by", sa.String(120), nullable=True),
            sa.Column("changes_summary", sa.Text(), nullable=True),
            sa.Column("before_json", sa.Text(), nullable=True),
            sa.Column("after_json", sa.Text(), nullable=True),
            *_timestamp_columns(),
        )
        op.create_index("ix_service_audit_logs_entity_type", "service_audit_logs", ["entity_type"])
        op.create_index("ix_service_audit_logs_entity_id", "service_audit_logs", ["entity_id"])

    if "sla_profiles" not in existing:
        op.create_table(
            "sla_profiles",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("code", sa.String(80), nullable=False),
            sa.Column("name", sa.String(160), nullable=False),
            sa.Column("scope", sa.String(40), nullable=False, server_default="general_incident"),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("status", sa.String(20), nullable=False, server_default="active"),
            sa.UniqueConstraint("code", name="sla_profiles_code_key"),
            *_timestamp_columns(),
        )
        op.create_index("ix_sla_profiles_code", "sla_profiles", ["code"])
        op.create_index("ix_sla_profiles_scope", "sla_profiles", ["scope"])

    if "sla_rules" not in existing:
        op.create_table(
            "sla_rules",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "profile_id",
                sa.Integer(),
                sa.ForeignKey("sla_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "plan_id",
                sa.Integer(),
                sa.ForeignKey("service_plans.id", ondelete="CASCADE"),
                nullable=True,
            ),
            sa.Column("priority_code", sa.String(20), nullable=False),
            sa.Column("priority_label", sa.String(80), nullable=True),
            sa.Column("response_value", sa.String(120), nullable=True),
            sa.Column("response_unit", sa.String(30), nullable=True),
            sa.Column("resolution_value", sa.String(120), nullable=True),
            sa.Column("resolution_unit", sa.String(30), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.UniqueConstraint(
                "profile_id", "plan_id", "priority_code", name="uq_sla_profile_plan_priority"
            ),
            *_timestamp_columns(),
        )
        op.create_index("ix_sla_rules_profile_id", "sla_rules", ["profile_id"])
        op.create_index("ix_sla_rules_plan_id", "sla_rules", ["plan_id"])

    if "change_sla_rules" not in existing:
        op.create_table(
            "change_sla_rules",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column(
                "profile_id",
                sa.Integer(),
                sa.ForeignKey("sla_profiles.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("change_type", sa.String(80), nullable=False),
            sa.Column("approval_body", sa.String(160), nullable=True),
            sa.Column("resolution_value", sa.String(120), nullable=True),
            sa.Column("resolution_unit", sa.String(30), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.UniqueConstraint(
                "profile_id", "change_type", name="uq_change_sla_profile_type"
            ),
            *_timestamp_columns(),
        )
        op.create_index("ix_change_sla_rules_profile_id", "change_sla_rules", ["profile_id"])


def downgrade() -> None:
    existing = _existing_tables()
    for table in MANAGED_TABLES:
        if table in existing:
            op.drop_table(table)
