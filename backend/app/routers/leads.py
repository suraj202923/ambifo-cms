import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models.crm import Customer, Lead
from ..models.email import EmailLog
from ..models.user import User
from ..schemas.crm import CustomerOut, LeadCreate, LeadOut, LeadUpdate
from ..services.numbering import assign_sr_no

router = APIRouter(prefix="/api/leads", tags=["leads"])


def _attach_source_logs(db: Session, leads: list[Lead]) -> list[LeadOut]:
    """Attach the originating email log (if any) to each serialized lead."""
    ids = [lead.id for lead in leads]
    latest: dict[int, EmailLog] = {}
    if ids:
        logs = (
            db.query(EmailLog)
            .filter(EmailLog.lead_id.in_(ids))
            .order_by(EmailLog.created_at.desc())
            .all()
        )
        for log in logs:
            if log.lead_id is not None and log.lead_id not in latest:
                latest[log.lead_id] = log
    out: list[LeadOut] = []
    for lead in leads:
        item = LeadOut.model_validate(lead)
        log = latest.get(lead.id)
        if log is not None:
            item.source_log_id = log.id
            item.source_log_subject = log.subject
            item.source_log_sent_at = log.created_at
        out.append(item)
    return out


@router.get("", response_model=list[LeadOut])
def list_leads(
    search: str | None = Query(default=None),
    lead_status: str | None = Query(default=None),
    source: str | None = Query(default=None),
    limit: int = Query(default=200, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Lead).filter(Lead.is_active.is_(True))
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Lead.lead_name.ilike(like),
                Lead.email.ilike(like),
                Lead.company.ilike(like),
                Lead.phone.ilike(like),
                Lead.source.ilike(like),
            )
        )
    if lead_status:
        q = q.filter(Lead.lead_status == lead_status)
    if source:
        q = q.filter(Lead.source.ilike(f"%{source}%"))
    q = q.order_by(Lead.created_at.desc()).limit(limit).offset(offset)
    return _attach_source_logs(db, q.all())


@router.post("", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if payload.email:
        exists = db.query(Lead).filter(Lead.email == payload.email).first()
        if exists:
            raise HTTPException(status_code=409, detail="Lead with this email already exists")
    lead = Lead(**payload.model_dump(exclude_unset=True))
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/stats")
def leads_stats(
    search: str | None = Query(default=None),
    source: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Lead).filter(Lead.is_active.is_(True))
    if search:
        like = f"%{search}%"
        q = q.filter(
            or_(
                Lead.lead_name.ilike(like),
                Lead.email.ilike(like),
                Lead.company.ilike(like),
                Lead.phone.ilike(like),
                Lead.source.ilike(like),
            )
        )
    if source:
        q = q.filter(Lead.source.ilike(f"%{source}%"))
    total = q.count()
    grouped = dict(
        q.with_entities(Lead.lead_status, func.count()).group_by(Lead.lead_status).all()
    )
    return {
        "total": total,
        "new": grouped.get("new", 0),
        "contacted": grouped.get("contacted", 0),
        "qualified": grouped.get("qualified", 0),
        "converted": grouped.get("converted", 0),
        "lost": grouped.get("lost", 0),
    }


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return _attach_source_logs(db, [lead])[0]


@router.put("/{lead_id}", response_model=LeadOut)
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    return _attach_source_logs(db, [lead])[0]


@router.delete("/{lead_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    lead.is_active = False
    db.commit()


@router.post("/{lead_id}/convert", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def convert_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    """Convert a qualified lead into a customer opportunity."""
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    if lead.converted_customer_id is not None:
        raise HTTPException(status_code=409, detail="Lead is already converted to an opportunity")
    if lead.lead_status != "qualified":
        raise HTTPException(
            status_code=400,
            detail="Lead must be qualified before converting to an opportunity",
        )

    email = lead.email or f"lead{lead.id}.{uuid.uuid4().hex[:6]}@noreply.example"
    if db.query(Customer).filter(Customer.email == email).first():
        email = f"lead{lead.id}.{uuid.uuid4().hex[:6]}@noreply.example"

    customer = Customer(
        customer_name=lead.lead_name or lead.company or f"Lead {lead.id}",
        account_name=lead.company,
        email=email,
        phone=lead.phone,
        city=lead.city,
        comment=lead.notes,
        deal_status="Qualified",
        opportunity_id=f"OPP-{lead.id}",
    )
    assign_sr_no(db, customer)
    db.add(customer)
    db.flush()
    lead.converted_customer_id = customer.id
    lead.converted_at = datetime.now(timezone.utc)
    lead.lead_status = "converted"
    db.commit()
    db.refresh(customer)

    return customer