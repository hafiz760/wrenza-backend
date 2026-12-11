from fastapi import APIRouter

from app.core.deps import DbSession
from app.services import settings_service
from app.schemas.common import CamelModel

router = APIRouter(prefix="/settings", tags=["Settings"])


class BankTransferOut(CamelModel):
    """The account customers deposit into, and where to send the receipt."""

    bank_name: str | None
    account_title: str
    account_number: str | None
    iban: str | None
    branch: str | None
    qr_url: str | None
    instructions: str | None
    proof_whatsapp: str | None
    proof_email: str | None


class PublicSettingsOut(CamelModel):
    """What pricing displays and the site gate need.

    Deliberately narrow — the admin schema also carries store name, contact
    email and the low-stock threshold, none of which are the storefront's
    business. `maintenance_mode` earns its place here: the storefront's own
    root layout reads it on every request to decide whether to show the
    coming-soon page, replacing what used to be a build-time env var that
    needed a rebuild to flip. `safepay_enabled` is the same idea for
    checkout — the admin's kill switch for online payments, read before
    offering "pay online" alongside Cash on Delivery.
    """

    currency: str
    tax_rate: float
    shipping_cost: float
    free_shipping_threshold: float
    maintenance_mode: bool
    safepay_enabled: bool
    # None while bank deposit is switched off, so the account is not published.
    bank_transfer: BankTransferOut | None
    instagram_enabled: bool


@router.get("", response_model=PublicSettingsOut)
async def get_public_settings(db: DbSession):
    s = await settings_service.get_or_create(db)
    return PublicSettingsOut(
        currency=s.currency,
        tax_rate=float(s.tax_rate),
        shipping_cost=float(s.shipping_cost),
        free_shipping_threshold=float(s.free_shipping_threshold),
        maintenance_mode=s.maintenance_mode,
        safepay_enabled=s.safepay_enabled,
        bank_transfer=(
            BankTransferOut(**settings_service.bank_details(s))
            if s.bank_transfer_enabled
            else None
        ),
        instagram_enabled=s.instagram_enabled,
    )
