from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import EmailStr, Field, SecretStr, field_validator

from app.core.deps import AdminUser, DbSession
from app.db.models.settings import StoreSettings
from app.schemas.common import CamelModel
from app.services import settings_service

router = APIRouter(prefix="/settings", tags=["Admin - Settings"])


class StoreSettingsOut(CamelModel):
    store_name: str
    contact_email: str
    currency: str
    tax_rate: float
    shipping_cost: float
    free_shipping_threshold: float
    auto_fulfill_orders: bool
    low_stock_threshold: int
    maintenance_mode: bool
    safepay_enabled: bool
    bank_transfer_enabled: bool
    bank_name: str | None
    bank_account_title: str | None
    bank_account_number: str | None
    bank_iban: str | None
    bank_branch: str | None
    bank_qr_url: str | None
    bank_instructions: str | None
    bank_proof_whatsapp: str | None
    bank_proof_email: str | None
    instagram_enabled: bool
    instagram_business_id: str | None
    instagram_token_configured: bool
    instagram_token_refreshed_at: str | None


class StoreSettingsUpdate(CamelModel):
    store_name: Annotated[str, Field(min_length=1, max_length=255)] | None = None
    contact_email: EmailStr | None = None
    currency: Annotated[str, Field(min_length=1, max_length=10)] | None = None
    tax_rate: Annotated[float, Field(ge=0, le=100)] | None = None
    shipping_cost: Annotated[float, Field(ge=0)] | None = None
    free_shipping_threshold: Annotated[float, Field(ge=0)] | None = None
    auto_fulfill_orders: bool | None = None
    low_stock_threshold: Annotated[int, Field(ge=0)] | None = None
    maintenance_mode: bool | None = None
    safepay_enabled: bool | None = None
    bank_transfer_enabled: bool | None = None
    bank_name: Annotated[str, Field(max_length=100)] | None = None
    bank_account_title: Annotated[str, Field(max_length=150)] | None = None
    bank_account_number: Annotated[str, Field(max_length=50)] | None = None
    bank_iban: Annotated[str, Field(max_length=50)] | None = None
    bank_branch: Annotated[str, Field(max_length=150)] | None = None
    bank_qr_url: Annotated[str, Field(max_length=500, pattern=r"^(https://.*)?$")] | None = None
    bank_instructions: Annotated[str, Field(max_length=1000)] | None = None
    # International format without "+", as wa.me links require.
    bank_proof_whatsapp: Annotated[str, Field(pattern=r"^([1-9][0-9]{7,18})?$")] | None = None
    bank_proof_email: EmailStr | None = None
    instagram_enabled: bool | None = None
    instagram_business_id: Annotated[str, Field(max_length=255)] | None = None
    instagram_access_token: Annotated[SecretStr, Field(max_length=500)] | None = None

    @field_validator(
        "bank_name",
        "bank_account_title",
        "bank_account_number",
        "bank_iban",
        "bank_branch",
        "bank_qr_url",
        "bank_instructions",
        "bank_proof_whatsapp",
        "bank_proof_email",
        mode="before",
    )
    @classmethod
    def blank_means_empty(cls, v):
        """A cleared form field arrives as "" and is stored as NULL."""
        if isinstance(v, str):
            return v.strip() or None
        return v


def _to_out(s: StoreSettings) -> StoreSettingsOut:
    return StoreSettingsOut(
        store_name=s.store_name,
        contact_email=s.contact_email,
        currency=s.currency,
        tax_rate=float(s.tax_rate),
        shipping_cost=float(s.shipping_cost),
        free_shipping_threshold=float(s.free_shipping_threshold),
        auto_fulfill_orders=s.auto_fulfill_orders,
        low_stock_threshold=s.low_stock_threshold,
        maintenance_mode=s.maintenance_mode,
        safepay_enabled=s.safepay_enabled,
        bank_transfer_enabled=s.bank_transfer_enabled,
        bank_name=s.bank_name,
        bank_account_title=s.bank_account_title,
        bank_account_number=s.bank_account_number,
        bank_iban=s.bank_iban,
        bank_branch=s.bank_branch,
        bank_qr_url=s.bank_qr_url,
        bank_instructions=s.bank_instructions,
        bank_proof_whatsapp=s.bank_proof_whatsapp,
        bank_proof_email=s.bank_proof_email,
        instagram_enabled=s.instagram_enabled,
        instagram_business_id=s.instagram_business_id,
        instagram_token_configured=bool(s.instagram_access_token),
        instagram_token_refreshed_at=(
            s.instagram_token_refreshed_at.isoformat()
            if s.instagram_token_refreshed_at
            else None
        ),
    )


@router.get("", response_model=StoreSettingsOut)
async def get_settings(db: DbSession, admin: AdminUser):
    return _to_out(await settings_service.get_or_create(db))


@router.put("", response_model=StoreSettingsOut)
async def update_settings(
    data: StoreSettingsUpdate, admin: AdminUser, db: DbSession
):
    settings = await settings_service.get_or_create(db)

    values = data.model_dump(exclude_unset=True)
    token = values.pop("instagram_access_token", None)
    if token is not None:
        settings.instagram_access_token = token.get_secret_value()
        settings.instagram_token_refreshed_at = None

    for key, value in values.items():
        setattr(settings, key, value)

    if settings.instagram_enabled and (
        not settings.instagram_business_id or not settings.instagram_access_token
    ):
        raise HTTPException(
            status_code=422,
            detail="Instagram requires both a Business ID and access token before it can be enabled.",
        )

    if settings.bank_transfer_enabled and (
        not settings.bank_account_title
        or not (settings.bank_account_number or settings.bank_iban)
    ):
        raise HTTPException(
            status_code=422,
            detail="Bank deposit needs an account title and an account number or IBAN before it can be enabled.",
        )

    await db.commit()
    await db.refresh(settings)
    return _to_out(settings)
