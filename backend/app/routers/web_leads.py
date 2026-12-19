from datetime import datetime, timezone
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models.user import User
from ..rate_limit import limiter
from ..schemas.web_leads import CareerIn, ContactUsIn, NewsletterIn, WebLeadResponse
from ..services.web_lead_sync import (
    MAX_RESUME_BYTES,
    RESUME_DIR,
    RESUME_TYPES,
    store_resume,
    upsert_web_lead,
)

public_router = APIRouter(prefix="/api/public/web-leads", tags=["public-web-leads"])
router = APIRouter(prefix="/api/web-leads", tags=["web-leads"])


def _metadata(request: Request) -> dict[str, str | None]:
    forwarded = request.headers.get("x-forwarded-for")
    return {
        "ip": forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else None),
        "user_agent": request.headers.get("user-agent"),
        "referer": request.headers.get("referer"),
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }


def _response(
    response: Response,
    result: tuple[int, bool],
    message: str,
    form: str,
) -> WebLeadResponse:
    lead_id, created = result
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return WebLeadResponse(
        message=message,
        lead_id=lead_id,
        created=created,
        source="website",
        form=form,
    )


@public_router.post("/contact", response_model=WebLeadResponse)
@limiter.limit("10/minute")
def contact_us(
    payload: ContactUsIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    data = payload.model_dump(mode="json", exclude_none=True)
    result = upsert_web_lead(
        db,
        form="contact",
        payload=data,
        metadata=_metadata(request),
        standard={
            "lead_name": payload.name,
            "phone": payload.phone,
            "company": payload.company,
            "city": payload.city,
        },
        tags=[payload.subject] if payload.subject else [],
        notes=payload.message,
    )
    return _response(response, (result[0].id, result[1]), "Contact request received", "contact")


@public_router.post("/newsletter", response_model=WebLeadResponse)
@limiter.limit("10/minute")
def newsletter(
    payload: NewsletterIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    data = payload.model_dump(mode="json", exclude_none=True)
    result = upsert_web_lead(
        db,
        form="newsletter",
        payload=data,
        metadata=_metadata(request),
        standard={"lead_name": payload.name},
        tags=[payload.interests] if payload.interests else [],
        notes="Newsletter subscription",
    )
    return _response(
        response,
        (result[0].id, result[1]),
        "Newsletter subscription received",
        "newsletter",
    )


@public_router.post("/career", response_model=WebLeadResponse)
@limiter.limit("10/minute")
async def career(
    request: Request,
    response: Response,
    full_name: str = Form(...),
    email: str = Form(...),
    phone: str | None = Form(None),
    city: str | None = Form(None),
    position: str | None = Form(None),
    department: str | None = Form(None),
    experience_years: int | None = Form(None),
    current_company: str | None = Form(None),
    linkedin_url: str | None = Form(None),
    portfolio_url: str | None = Form(None),
    cover_letter: str | None = Form(None),
    message: str | None = Form(None),
    consent: bool | None = Form(None),
    resume: UploadFile | None = File(None),
    db: Session = Depends(get_db),
):
    try:
        payload = CareerIn(
            full_name=full_name,
            email=email,
            phone=phone,
            city=city,
            position=position,
            department=department,
            experience_years=experience_years,
            current_company=current_company,
            linkedin_url=linkedin_url,
            portfolio_url=portfolio_url,
            cover_letter=cover_letter,
            message=message,
            consent=consent,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=exc.errors()[0]["msg"] if exc.errors() else "Invalid career form data",
        ) from exc

    if resume is not None and resume.size is not None and resume.size > MAX_RESUME_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Resume file must be 5 MB or smaller",
        )

    resume_meta = await store_resume(resume)
    data = payload.model_dump(mode="json", exclude_none=True)
    if resume_meta:
        data["resume"] = resume_meta

    notes_parts = [value for value in (payload.cover_letter, payload.message) if value]
    result = upsert_web_lead(
        db,
        form="career",
        payload=data,
        metadata=_metadata(request),
        standard={
            "lead_name": payload.full_name,
            "phone": payload.phone,
            "city": payload.city,
            "company": payload.current_company,
        },
        tags=[value for value in (payload.position, payload.department) if value],
        notes="\n\n".join(notes_parts) or None,
    )
    return _response(
        response,
        (result[0].id, result[1]),
        "Career application received",
        "career",
    )


@router.get("/resumes/{filename}")
def download_resume(
    filename: str,
    _user: User = Depends(get_current_user),
):
    safe_name = Path(filename).name
    suffix = Path(safe_name).suffix.lower()
    if safe_name != filename or suffix not in RESUME_TYPES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    path = RESUME_DIR / safe_name
    if not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")
    return FileResponse(path, media_type=RESUME_TYPES[suffix], filename=safe_name)
