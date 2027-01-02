from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from .config import settings
from .database import Base, SessionLocal, engine, ensure_column
from .rate_limit import limiter
from .routers import (
    admin,
    ai,
    assistone_integration,
    auth,
    billing,
    billing_v1,
    config,
    customers,
    dashboard,
    diagrams,
    discovery,
    documents,
    email,
    gathering,
    imports,
    leads,
    manage_services,
    meetings,
    outlook,
    password_vault,
    service_operations,
    web_leads,
)
from .schemas.dashboard import DashboardOut  # noqa: F401  (register response models)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Serialize startup across worker processes with a Postgres advisory lock.
    # Without this, multi-worker uvicorn (see deploy/nginx) can race create_all,
    # ALTER TABLE and seeding on a fresh database (duplicate-key / DDL errors).
    lock_conn = engine.connect()
    try:
        lock_conn.execute(text("SELECT pg_advisory_lock(746201)"))
    except Exception:  # noqa: BLE001  (non-Postgres DB or not reachable yet)
        lock_conn.close()
        lock_conn = None
    try:
        Base.metadata.create_all(bind=engine)
        ensure_column("password_vault_entries", "tag", "VARCHAR(120)")
        ensure_column("password_vault_entries", "updated_by", "VARCHAR(120)")
        ensure_column("password_vault_entries", "totp_secret_encrypted", "TEXT")
        ensure_column("password_vault_entries", "password_updated_at", "TIMESTAMP WITH TIME ZONE")
        ensure_column("password_vault_entries", "rotation_days", "INTEGER DEFAULT 90 NOT NULL")
        ensure_column("meeting_invites", "outlook_event_id", "VARCHAR(255)")
        ensure_column("meeting_invites", "outlook_event_url", "TEXT")
        ensure_column("meeting_invites", "delivery", "VARCHAR(30) DEFAULT 'engine' NOT NULL")
        ensure_column("meeting_availability_requests", "outlook_free_busy_json", "TEXT")
        ensure_column("meeting_availability_requests", "delivery", "VARCHAR(30) DEFAULT 'engine' NOT NULL")
        ensure_column("customer_diagrams", "aws_calculator_link", "VARCHAR(500)")
        ensure_column("customers", "designation", "VARCHAR(120)")
        ensure_column("customers", "sr_no", "INTEGER")
        ensure_column("customers", "distributor", "VARCHAR(160)")
        ensure_column("customers", "account_manager_name", "VARCHAR(160)")
        ensure_column("customers", "account_manager_email", "VARCHAR(255)")
        ensure_column("customers", "manage_services", "BOOLEAN DEFAULT FALSE")
        ensure_column("email_bulk_csv_executions", "scheduled_at", "TIMESTAMP WITH TIME ZONE")
        ensure_column("email_logs", "replied_at", "TIMESTAMP WITH TIME ZONE")
        ensure_column("email_logs", "lead_id", "INTEGER")
        ensure_column("leads", "raw_payload", "TEXT")
        added_doc_type = ensure_column(
            "customer_documents", "doc_type", "VARCHAR(30) DEFAULT 'opportunity' NOT NULL"
        )
        billing_columns = {
            "trading_name": "VARCHAR(255)",
            "registration_number": "VARCHAR(120)",
            "website": "VARCHAR(500)",
            "industry": "VARCHAR(120)",
            "billing_contact_name": "VARCHAR(160)",
            "billing_cc_emails": "TEXT",
            "account_manager_name": "VARCHAR(160)",
            "account_manager_email": "VARCHAR(255)",
            "status": "VARCHAR(30) DEFAULT 'active' NOT NULL",
            "onboarded_at": "DATE",
            "payment_method": "VARCHAR(40) DEFAULT 'bank_transfer' NOT NULL",
            "po_number": "VARCHAR(120)",
            "billing_cycle": "VARCHAR(30) DEFAULT 'monthly' NOT NULL",
            "tax_rate": "FLOAT DEFAULT 0 NOT NULL",
            "credit_limit": "FLOAT DEFAULT 0 NOT NULL",
            "invoice_prefix": "VARCHAR(40)",
            "invoice_delivery": "VARCHAR(30) DEFAULT 'email' NOT NULL",
            "invoice_notes": "TEXT",
            "contract_reference": "VARCHAR(160)",
            "contract_start_date": "DATE",
            "contract_end_date": "DATE",
            "gst_treatment": "VARCHAR(80)",
            "place_of_supply": "VARCHAR(120)",
            "pan": "VARCHAR(20)",
            "tax_preference": "VARCHAR(80)",
        }
        added_billing_columns = False
        for column, ddl in billing_columns.items():
            added_billing_columns = ensure_column("billing_customers", column, ddl) or added_billing_columns

        invoice_columns = {
            "currency_code": "VARCHAR(10) DEFAULT 'INR' NOT NULL",
            "exchange_rate": "NUMERIC(18,8) DEFAULT 1 NOT NULL",
            "tax_type": "VARCHAR(30) DEFAULT 'intra_state' NOT NULL",
            "place_of_supply": "VARCHAR(120)",
            "gst_treatment": "VARCHAR(60)",
            "is_tax_inclusive": "BOOLEAN DEFAULT FALSE NOT NULL",
            "discount_total": "NUMERIC(18,2) DEFAULT 0 NOT NULL",
            "finalized_at": "TIMESTAMP WITH TIME ZONE",
            "sent_at": "TIMESTAMP WITH TIME ZONE",
            "voided_at": "TIMESTAMP WITH TIME ZONE",
            "void_reason": "TEXT",
        }
        for column, ddl in invoice_columns.items():
            ensure_column("invoices", column, ddl)
        db = SessionLocal()
        try:
            if added_doc_type:
                backfill_document_types(db)
            if added_billing_columns:
                backfill_billing_onboarding(db)
            seed_lookups(db)
            from .services.manage_services_seed import seed_manage_services
            seed_manage_services(db)
            from .services.discovery_seed import seed_discovery_template
            seed_discovery_template(db)
            from .routers.email import seed_default_templates
            seed_default_templates(db)
            from .security import ensure_default_admin
            ensure_default_admin(db)
            from .services.email_worker import normalize_pending
            normalize_pending(db)
            from .services.numbering import backfill_sr_no
            backfill_sr_no(db)
        finally:
            db.close()
    finally:
        if lock_conn is not None:
            try:
                lock_conn.execute(text("SELECT pg_advisory_unlock(746201)"))
            finally:
                lock_conn.close()
    yield


def backfill_document_types(db) -> None:
    from .models.documents import CustomerDocument

    changed = False
    docs = db.query(CustomerDocument).filter(CustomerDocument.doc_type == "opportunity").all()
    for doc in docs:
        description = (doc.description or "").lower()
        if "bill" in description or "mrr" in description:
            doc.doc_type = "billing"
        elif "architecture" in description or "diagram" in description:
            doc.doc_type = "manage_services"
        else:
            continue
        changed = True
    if changed:
        db.commit()


def backfill_billing_onboarding(db) -> None:
    from .models.billing import BillingCustomer

    changed = False
    for profile in db.query(BillingCustomer).all():
        customer = profile.customer
        if not customer:
            continue
        values = {
            "billing_contact_name": customer.customer_name,
            "billing_email": customer.email,
            "billing_phone": customer.phone,
            "city": customer.city,
            "account_manager_name": customer.account_manager_name,
            "account_manager_email": customer.account_manager_email,
            "website": customer.main_page_address,
        }
        for field, value in values.items():
            if getattr(profile, field):
                continue
            if not value:
                continue
            setattr(profile, field, value)
            changed = True
        if profile.address_line1 == customer.main_page_address and customer.main_page_address:
            profile.address_line1 = None
            changed = True
    if changed:
        db.commit()


def seed_lookups(db) -> None:
    from .models.crm import (
        OpportunityCloudOperator,
        OpportunitySegment,
        OpportunityStatus,
        OpportunityUpdateTag,
    )

    if db.query(OpportunityStatus).count() == 0:
        defaults = [
            ("New", "#3b82f6"),
            ("Qualified", "#8b5cf6"),
            ("Proposal", "#f59e0b"),
            ("Negotiation", "#06b6d4"),
            ("Won", "#10b981"),
            ("Lost", "#ef4444"),
        ]
        for name, color in defaults:
            db.add(OpportunityStatus(name=name, color=color))

    if db.query(OpportunitySegment).count() == 0:
        for name in ["Enterprise", "SMB", "Mid-Market", "Startup"]:
            db.add(OpportunitySegment(name=name, credit_basis_mrr=True))

    if db.query(OpportunityCloudOperator).count() == 0:
        for name in ["AWS", "Azure", "GCP", "Private Cloud", "Hybrid"]:
            db.add(OpportunityCloudOperator(name=name))

    if db.query(OpportunityUpdateTag).count() == 0:
        for name, color in [
            ("update", "#3b82f6"),
            ("important", "#ef4444"),
            ("note", "#6b7280"),
            ("meeting", "#10b981"),
        ]:
            db.add(OpportunityUpdateTag(name=name, color=color))

    db.commit()


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    async def validation_exception_handler(request, exc: RequestValidationError):
        status_code = 400 if request.url.path.startswith("/api/public/web-leads") else 422
        errors = [
            {key: value for key, value in error.items() if key != "input"}
            for error in exc.errors()
        ]
        return JSONResponse(status_code=status_code, content={"detail": errors})

    app.add_exception_handler(RequestValidationError, validation_exception_handler)

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(admin.router)
    app.include_router(config.router)
    app.include_router(customers.router)
    app.include_router(discovery.router)
    app.include_router(leads.router)
    app.include_router(web_leads.public_router)
    app.include_router(web_leads.router)
    app.include_router(billing.router)
    app.include_router(billing_v1.router)
    app.include_router(manage_services.router)
    app.include_router(service_operations.router)
    app.include_router(dashboard.router)
    app.include_router(imports.router)
    app.include_router(email.router)
    app.include_router(email.public_router)
    app.include_router(documents.router)
    app.include_router(diagrams.router)
    app.include_router(ai.router)
    app.include_router(meetings.router)
    app.include_router(meetings.public_router)
    app.include_router(outlook.router)
    app.include_router(outlook.public_router)
    app.include_router(password_vault.router)
    app.include_router(gathering.router)
    app.include_router(gathering.public_router)
    app.include_router(assistone_integration.router)

    @app.middleware("http")
    async def restrict_public_cors(request: Request, call_next):
        origin = (request.headers.get("origin") or "").rstrip("/")
        path = request.url.path
        is_public_api = path.startswith("/api/public/")
        public_allowed = settings.public_cors_origin_list

        if origin and request.method.upper() == "OPTIONS":
            if is_public_api:
                if origin in public_allowed:
                    response = JSONResponse({"detail": "OK"}, status_code=200)
                    response.headers["Access-Control-Allow-Origin"] = origin
                    response.headers["Vary"] = "Origin"
                    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
                    response.headers["Access-Control-Allow-Headers"] = request.headers.get(
                        "access-control-request-headers", "content-type, authorization"
                    )
                    response.headers["Access-Control-Max-Age"] = "600"
                    return response
                return JSONResponse({"detail": "CORS origin not allowed"}, status_code=403)
            # Non-public OPTIONS: let CORSMiddleware handle for configured CRM origins.

        response = await call_next(request)
        if origin and is_public_api:
            # Public API: only ambifo.com (PUBLIC_CORS_ORIGINS). Strip any CORS headers
            # added by CORSMiddleware so localhost/other origins are not allowed.
            if origin in public_allowed:
                response.headers["Access-Control-Allow-Origin"] = origin
                response.headers["Vary"] = "Origin"
            else:
                for h in (
                    "access-control-allow-origin",
                    "access-control-allow-credentials",
                    "access-control-allow-methods",
                    "access-control-allow-headers",
                ):
                    if h in response.headers:
                        del response.headers[h]
        return response

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/engine/health")
    def engine_health():
        from .services.engine_client import engine_client
        return {"engine_ok": engine_client.health()}

    return app


app = create_app()
