from pydantic import BaseModel, EmailStr, Field


class ContactUsIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=100)
    company: str | None = Field(default=None, max_length=160)
    city: str | None = Field(default=None, max_length=120)
    subject: str | None = Field(default=None, max_length=200)
    message: str = Field(min_length=2, max_length=10000)


class NewsletterIn(BaseModel):
    email: EmailStr
    name: str | None = Field(default=None, max_length=160)
    interests: str | None = Field(default=None, max_length=500)
    consent: bool = False


class CareerIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=100)
    city: str | None = Field(default=None, max_length=120)
    position: str | None = Field(default=None, max_length=160)
    department: str | None = Field(default=None, max_length=160)
    experience_years: int | None = Field(default=None, ge=0, le=80)
    current_company: str | None = Field(default=None, max_length=160)
    linkedin_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)
    cover_letter: str | None = Field(default=None, max_length=20000)
    message: str | None = Field(default=None, max_length=10000)
    consent: bool | None = None


class WebLeadResponse(BaseModel):
    ok: bool = True
    message: str
    lead_id: int
    created: bool
    source: str = "website"
    form: str
