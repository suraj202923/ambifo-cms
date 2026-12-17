from sqlalchemy.orm import Session

from ..models.manage_services import (
    ChangeSlaRule,
    ManagedService,
    PlanServiceFeature,
    ServiceAllowedValue,
    ServiceCategory,
    ServicePlan,
    SlaProfile,
    SlaRule,
)

AGREED_DUE_DATE = "Based on agreed due date"

CATEGORIES = [
    ("Alert Management", "ALERT", 1),
    ("Incident Management", "INCIDENT", 2),
    ("Service Request Management", "SERVICE_REQUEST", 3),
    ("Governance", "GOVERNANCE", 4),
    ("Security Management", "SECURITY", 5),
    ("Cost Management", "COST", 6),
    ("DevOps Management", "DEVOPS", 7),
    ("Database Management", "DATABASE", 8),
    ("Application Management", "APPLICATION", 9),
]

ALLOWED_VALUES = {
    "boolean": ["Yes", "No"],
    "coverage": ["9x5", "12x5", "24x7"],
    "frequency": [
        "Daily",
        "Weekly",
        "Monthly",
        "Quarterly",
        "Bi-Annual",
        "Half Yearly",
        "Yearly",
    ],
    "conditional": [
        "Based on Need",
        "Request Basis",
        "Support",
        "Strategy & Support",
        "Yes",
        "No",
    ],
    "sla": ["95%", "98%"],
    "custom": ["Basis Due Date"],
}

PLANS = [
    (
        "basic",
        "Basic",
        "Essential managed service coverage for production AWS environments.",
    ),
    (
        "advanced",
        "Advanced",
        "Expanded governance, security and operational cadence for growing AWS estates.",
    ),
    (
        "premium",
        "Premium",
        "Comprehensive coverage with proactive optimization and strategy support.",
    ),
]


def svc(
    category: str,
    number: int,
    name: str,
    config_type: str,
    basic: str,
    advanced: str,
    premium: str,
    **extra: str,
) -> dict:
    return {
        "category": category,
        "code": f"{category}-{number:03d}",
        "name": name,
        "configuration_type": config_type,
        "values": {"basic": basic, "advanced": advanced, "premium": premium},
        **extra,
    }


SERVICES = [
    svc("ALERT", 1, "Service Coverage", "coverage", "24x7", "24x7", "24x7", coverage="24x7"),
    svc("ALERT", 2, "Production Resources", "boolean", "Yes", "Yes", "Yes"),
    svc("ALERT", 3, "Non-Production Resources", "boolean", "No", "No", "Yes"),
    svc("ALERT", 4, "URL Monitoring", "boolean", "Yes", "Yes", "Yes"),
    svc("ALERT", 5, "Alert Tuning", "boolean", "Yes", "Yes", "Yes"),
    svc("ALERT", 6, "Service Monitoring", "conditional", "No", "No", "Request Basis"),
    svc(
        "INCIDENT", 1, "Service Coverage", "coverage", "24x7", "24x7", "24x7", coverage="24x7"
    ),
    svc("INCIDENT", 2, "SLA Compliance", "sla", "95%", "95%", "98%"),
    svc(
        "SERVICE_REQUEST",
        1,
        "Service Coverage",
        "coverage",
        "12x5",
        "12x5",
        "12x5",
        coverage="12x5",
    ),
    svc(
        "SERVICE_REQUEST",
        2,
        "SLA Resolution",
        "custom",
        "Basis Due Date",
        "Basis Due Date",
        "Basis Due Date",
    ),
    svc("GOVERNANCE", 1, "Service Coverage", "coverage", "9x5", "9x5", "9x5", coverage="9x5"),
    svc("GOVERNANCE", 2, "Backup Management", "boolean", "Yes", "Yes", "Yes"),
    svc("GOVERNANCE", 3, "DR", "conditional", "Based on Need", "Based on Need", "Based on Need"),
    svc("GOVERNANCE", 4, "Infra Performance Report", "frequency", "Monthly", "Monthly", "Monthly"),
    svc(
        "GOVERNANCE",
        5,
        "Best Practices Audit Report",
        "frequency",
        "Quarterly",
        "Quarterly",
        "Monthly",
    ),
    svc("GOVERNANCE", 6, "Service Review", "frequency", "Quarterly", "Monthly", "Monthly"),
    svc("GOVERNANCE", 7, "Inventory Report", "frequency", "Monthly", "Monthly", "Monthly"),
    svc(
        "GOVERNANCE",
        8,
        "Steering Committee Review",
        "frequency",
        "Half Yearly",
        "Quarterly",
        "Quarterly",
    ),
    svc("GOVERNANCE", 9, "Quarterly CSAT Survey", "boolean", "Yes", "Yes", "Yes"),
    svc("SECURITY", 1, "SSO", "boolean", "Yes", "Yes", "Yes"),
    svc("SECURITY", 2, "Patch Management", "frequency", "Quarterly", "Quarterly", "Monthly"),
    svc("SECURITY", 3, "OS Upgrade", "conditional", "No", "No", "Request Basis"),
    svc(
        "SECURITY",
        4,
        "Well-Architected Review",
        "conditional",
        "Based on Need",
        "Bi-Annual",
        "Bi-Annual",
    ),
    svc("SECURITY", 5, "AV Management", "conditional", "Based on Need", "Based on Need", "Based on Need"),
    svc("SECURITY", 6, "SIEM Monitoring", "conditional", "Based on Need", "Based on Need", "Based on Need"),
    svc("SECURITY", 7, "VAPT / SOC", "conditional", "Based on Need", "Based on Need", "Based on Need"),
    svc(
        "SECURITY",
        8,
        "Firewall Management",
        "conditional",
        "Based on Need",
        "Based on Need",
        "Based on Need",
    ),
    svc("COST", 1, "Cost Spend Report", "frequency", "Quarterly", "Monthly", "Monthly"),
    svc(
        "COST",
        2,
        "Resource Right-Sizing Report",
        "frequency",
        "Quarterly",
        "Quarterly",
        "Quarterly",
    ),
    svc("COST", 3, "Cost Optimization Report", "frequency", "Quarterly", "Quarterly", "Quarterly"),
    svc("DEVOPS", 1, "Service Coverage", "coverage", "9x5", "9x5", "9x5", coverage="9x5"),
    svc(
        "DEVOPS",
        2,
        "CI/CD Support",
        "conditional",
        "Support",
        "Support",
        "Strategy & Support",
    ),
    svc(
        "DEVOPS",
        3,
        "Monitoring & Alerting",
        "conditional",
        "Support",
        "Support",
        "Strategy & Support",
    ),
    svc(
        "DEVOPS",
        4,
        "Build Batch / Trigger Processes",
        "conditional",
        "Support",
        "Support",
        "Strategy & Support",
    ),
    svc("DEVOPS", 5, "Code Pipeline", "conditional", "Support", "Support", "Strategy & Support"),
    svc(
        "DEVOPS",
        6,
        "Code Commit",
        "conditional",
        "Based on Need",
        "Support",
        "Strategy & Support",
    ),
    svc(
        "DEVOPS",
        7,
        "Automation",
        "conditional",
        "Based on Need",
        "Support",
        "Strategy & Support",
    ),
    svc("DATABASE", 1, "Monitoring", "coverage", "24x7", "24x7", "24x7", coverage="24x7"),
    svc("DATABASE", 2, "Database Incidents", "boolean", "Yes", "Yes", "Yes"),
    svc(
        "DATABASE",
        3,
        "Database Administration",
        "conditional",
        "Based on Need",
        "Support",
        "Support",
    ),
    svc("DATABASE", 4, "Database Archiving", "boolean", "Yes", "Yes", "Yes"),
    svc("DATABASE", 5, "Database Tuning", "frequency", "Quarterly", "Monthly", "Monthly"),
    svc("DATABASE", 6, "Security Audit", "frequency", "Quarterly", "Quarterly", "Monthly"),
    svc("DATABASE", 7, "Database Report", "boolean", "Yes", "Yes", "Yes"),
    svc("DATABASE", 8, "Database Backup", "boolean", "Yes", "Yes", "Yes"),
    svc(
        "DATABASE",
        9,
        "Database Maintenance",
        "conditional",
        "Based on Need",
        "Yes",
        "Yes",
    ),
    svc("APPLICATION", 1, "Middleware", "conditional", "Based on Need", "Based on Need", "Based on Need"),
    svc(
        "APPLICATION",
        2,
        "Application Optimization",
        "conditional",
        "Based on Need",
        "Based on Need",
        "Based on Need",
    ),
    svc(
        "APPLICATION",
        3,
        "Application Performance Management (APM)",
        "conditional",
        "Based on Need",
        "Based on Need",
        "Based on Need",
    ),
]


SLA_PROFILES = [
    ("GENERAL_INCIDENT", "General Incident SLA", "general_incident", "Incident priorities across all packages."),
    ("PACKAGE_INCIDENT", "Package-wise Incident SLA", "package_incident", "Plan-scoped incident response and resolution targets."),
    ("CHANGE_REQUEST", "Change Request SLA", "change_request", "Approval and resolution targets for changes."),
]

SLA_PRIORITIES = [
    ("P1", "Critical"),
    ("P2", "High"),
    ("P3", "Medium"),
    ("P4", "Low"),
]

CHANGE_RULES = [
    ("Standard", "Account / Sales Manager", "days"),
    ("Minor", "Rapyder Project Delivery team", "days"),
    ("Major", "Client & Account/Sales Manager", "days"),
    ("Emergency", "Rapyder Project Delivery team", "hours"),
]


def _get_or_create(db: Session, model, lookup: dict, defaults: dict):
    row = db.query(model).filter_by(**lookup).first()
    if row:
        return row, False
    row = model(**lookup, **defaults)
    db.add(row)
    db.flush()
    return row, True


def seed_manage_services(db: Session) -> None:
    categories: dict[str, ServiceCategory] = {}
    for name, code, order in CATEGORIES:
        category, _ = _get_or_create(
            db,
            ServiceCategory,
            {"code": code},
            {
                "name": name,
                "display_order": order,
                "status": "active",
                "description": f"AWS managed services for {name.lower()}.",
            },
        )
        categories[code] = category

    services: dict[str, ManagedService] = {}
    for order, item in enumerate(SERVICES, start=1):
        config_type = item["configuration_type"]
        service, created = _get_or_create(
            db,
            ManagedService,
            {"code": item["code"]},
            {
                "category_id": categories[item["category"]].id,
                "name": item["name"],
                "configuration_type": config_type,
                "service_type": "managed",
                "coverage": item.get("coverage"),
                "default_value_text": item["values"]["basic"],
                "status": "active",
                "sort_order": order,
            },
        )
        services[item["code"]] = service
        if created:
            for index, value in enumerate(ALLOWED_VALUES.get(config_type, [])):
                db.add(
                    ServiceAllowedValue(
                        service_id=service.id, value=value, label=value, sort_order=index
                    )
                )

    plans: dict[str, ServicePlan] = {}
    for key, name, description in PLANS:
        plan, _ = _get_or_create(
            db,
            ServicePlan,
            {"plan_key": key},
            {
                "name": name,
                "description": description,
                "version": 1,
                "is_current": True,
                "status": "active",
                "price_amount": 0,
                "price_period": "monthly",
                "currency": "USD",
            },
        )
        plans[key] = plan

    db.flush()

    allowed_by_service = {
        service.id: {value.value: value.id for value in service.allowed_values}
        for service in services.values()
    }

    for item in SERVICES:
        service = services[item["code"]]
        for plan_key, plan in plans.items():
            value = item["values"][plan_key]
            existing = (
                db.query(PlanServiceFeature)
                .filter(
                    PlanServiceFeature.plan_id == plan.id,
                    PlanServiceFeature.service_id == service.id,
                )
                .first()
            )
            if existing:
                continue
            sla_percent = None
            if value.endswith("%"):
                try:
                    sla_percent = float(value[:-1])
                except ValueError:
                    sla_percent = None
            allowed_value_id = allowed_by_service.get(service.id, {}).get(value)
            db.add(
                PlanServiceFeature(
                    plan_id=plan.id,
                    service_id=service.id,
                    value_text=value,
                    value_number=sla_percent,
                    value_boolean=True if value == "Yes" else False if value == "No" else None,
                    allowed_value_id=allowed_value_id,
                    coverage=value if item["configuration_type"] == "coverage" else None,
                    frequency=value if item["configuration_type"] == "frequency" else None,
                    sla_percent=sla_percent,
                )
            )

    sla_profiles: dict[str, SlaProfile] = {}
    for code, name, scope, description in SLA_PROFILES:
        profile, _ = _get_or_create(
            db,
            SlaProfile,
            {"code": code},
            {
                "name": name,
                "scope": scope,
                "description": description,
                "status": "active",
            },
        )
        sla_profiles[scope] = profile

    for index, (priority_code, priority_label) in enumerate(SLA_PRIORITIES):
        resolution_value = AGREED_DUE_DATE if priority_code == "P4" else None
        resolution_unit = "text" if priority_code == "P4" else "minutes"
        _get_or_create(
            db,
            SlaRule,
            {
                "profile_id": sla_profiles["general_incident"].id,
                "plan_id": None,
                "priority_code": priority_code,
            },
            {
                "priority_label": priority_label,
                "response_unit": "minutes",
                "resolution_value": resolution_value,
                "resolution_unit": resolution_unit,
                "sort_order": index,
            },
        )
        for plan_key, plan in plans.items():
            _get_or_create(
                db,
                SlaRule,
                {
                    "profile_id": sla_profiles["package_incident"].id,
                    "plan_id": plan.id,
                    "priority_code": priority_code,
                },
                {
                    "priority_label": f"{plan_key.title()} {priority_label}",
                    "response_unit": "minutes",
                    "resolution_value": resolution_value,
                    "resolution_unit": resolution_unit,
                    "sort_order": index,
                },
            )

    for index, (change_type, approval_body, resolution_unit) in enumerate(CHANGE_RULES):
        _get_or_create(
            db,
            ChangeSlaRule,
            {
                "profile_id": sla_profiles["change_request"].id,
                "change_type": change_type,
            },
            {
                "approval_body": approval_body,
                "resolution_unit": resolution_unit,
                "sort_order": index,
            },
        )

    db.commit()
