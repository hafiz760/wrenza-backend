from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.settings import StoreSettings


async def get_or_create(db: AsyncSession) -> StoreSettings:
    """Settings are a single row, created lazily on first access.

    Shared by the admin router, the public settings endpoint, and order
    calculation — all three need the same row, and only one of them should
    own the "create it if missing" logic.
    """
    settings = await db.scalar(select(StoreSettings).limit(1))
    is_new = settings is None
    if is_new:
        settings = StoreSettings()
        db.add(settings)

    if is_new:
        await db.commit()
        await db.refresh(settings)
    return settings


def bank_details(s: StoreSettings) -> dict:
    """The bank deposit account, shared by the storefront and the order email."""
    return {
        "bank_name": s.bank_name,
        "account_title": s.bank_account_title,
        "account_number": s.bank_account_number,
        "iban": s.bank_iban,
        "branch": s.bank_branch,
        "qr_url": s.bank_qr_url,
        "instructions": s.bank_instructions,
        "proof_whatsapp": s.bank_proof_whatsapp,
        "proof_email": s.bank_proof_email,
    }
