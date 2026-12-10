"""Bundle offers: admin CRUD, public reads, and the pricing rule.

The rule is pure and works on plain line dicts, so checkout and the quote
endpoint share exactly one implementation of "how much does this cart save".
"""

from datetime import datetime, timezone
from decimal import ROUND_HALF_UP, Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.bundle import BundleOffer
from app.schemas.bundle import (
    BundleOfferCreate,
    BundleOfferOut,
    BundleOfferPublic,
    BundleOfferUpdate,
    BundleTier,
)
from app.utils.slug import generate_slug

_CENT = Decimal("0.01")


def _aware(value: datetime | None) -> datetime | None:
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def is_live(offer: BundleOffer, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    if not offer.is_active:
        return False
    starts, ends = _aware(offer.starts_at), _aware(offer.ends_at)
    if starts and starts > now:
        return False
    if ends and ends < now:
        return False
    return True


def _is_eligible(offer: BundleOffer, line: dict) -> bool:
    categories = [str(c) for c in (offer.category_ids or [])]
    products = [str(p) for p in (offer.product_ids or [])]
    if not categories and not products:
        return True
    return (
        str(line["product_id"]) in products
        or (line.get("category_id") is not None and str(line["category_id"]) in categories)
    )


def _tiers(offer: BundleOffer) -> list[dict]:
    return sorted(offer.tiers or [], key=lambda t: t["quantity"])


def evaluate(offer: BundleOffer, lines: list[dict]) -> dict | None:
    """What this offer does for a cart.

    Returns None when the cart is below the smallest tier. Otherwise the
    highest tier reached applies to every eligible unit. `next_tier_*` is what
    the UI uses for "add 1 more to save 20%".
    """
    eligible = [l for l in lines if _is_eligible(offer, l)]
    count = sum(l["quantity"] for l in eligible)
    tiers = _tiers(offer)
    reached = [t for t in tiers if t["quantity"] <= count]
    upcoming = [t for t in tiers if t["quantity"] > count]
    nxt = upcoming[0] if upcoming else None

    if not reached:
        if not count:
            return None
        return {
            "offer": offer,
            "percentage": 0,
            "eligible_quantity": count,
            "savings": Decimal("0"),
            "next_tier_quantity": nxt["quantity"] if nxt else None,
            "next_tier_percentage": nxt["percentage"] if nxt else None,
        }

    tier = reached[-1]
    base = sum(Decimal(str(l["unit_price"])) * l["quantity"] for l in eligible)
    savings = (base * tier["percentage"] / 100).quantize(_CENT, ROUND_HALF_UP)
    return {
        "offer": offer,
        "percentage": tier["percentage"],
        "eligible_quantity": count,
        "savings": savings,
        "next_tier_quantity": nxt["quantity"] if nxt else None,
        "next_tier_percentage": nxt["percentage"] if nxt else None,
    }


async def best_for_cart(db: AsyncSession, lines: list[dict]) -> dict | None:
    """The live offer that saves the most on this cart, or None."""
    result = await db.execute(select(BundleOffer).where(BundleOffer.is_active.is_(True)))
    best = None
    for offer in result.scalars().all():
        if not is_live(offer):
            continue
        hit = evaluate(offer, lines)
        if hit is None:
            continue
        if best is None or (hit["savings"], hit["percentage"]) > (
            best["savings"],
            best["percentage"],
        ):
            best = hit
    return best


def snapshot(hit: dict) -> dict:
    offer = hit["offer"]
    return {
        "offerId": str(offer.id),
        "slug": offer.slug,
        "title": offer.title,
        "percentage": hit["percentage"],
        "eligibleQuantity": hit["eligible_quantity"],
        "savings": float(hit["savings"]),
    }


# --- Reads and admin CRUD ---


def _fields(offer: BundleOffer) -> dict:
    return dict(
        id=str(offer.id),
        slug=offer.slug,
        title=offer.title,
        description=offer.description,
        image_url=offer.image_url,
        tiers=[BundleTier(**t) for t in _tiers(offer)],
        category_ids=[str(c) for c in (offer.category_ids or [])],
        product_ids=[str(p) for p in (offer.product_ids or [])],
        starts_at=offer.starts_at,
        ends_at=offer.ends_at,
        meta_title=offer.meta_title,
        meta_description=offer.meta_description,
    )


def to_public(offer: BundleOffer) -> BundleOfferPublic:
    return BundleOfferPublic(**_fields(offer))


def to_admin(offer: BundleOffer) -> BundleOfferOut:
    return BundleOfferOut(**_fields(offer), is_active=offer.is_active)


async def list_public(db: AsyncSession) -> list[BundleOfferPublic]:
    result = await db.execute(
        select(BundleOffer)
        .where(BundleOffer.is_active.is_(True))
        .order_by(BundleOffer.created_at.desc())
    )
    return [to_public(o) for o in result.scalars().all() if is_live(o)]


async def get_public(db: AsyncSession, slug: str) -> BundleOfferPublic:
    offer = await db.scalar(select(BundleOffer).where(BundleOffer.slug == slug))
    # Inactive, scheduled and expired offers are 404, like inactive collections.
    if not offer or not is_live(offer):
        raise HTTPException(status_code=404, detail="Bundle not found")
    return to_public(offer)


async def list_admin(db: AsyncSession) -> list[BundleOfferOut]:
    result = await db.execute(select(BundleOffer).order_by(BundleOffer.created_at.desc()))
    return [to_admin(o) for o in result.scalars().all()]


async def _unique_slug(db: AsyncSession, wanted: str, ignore_id: str | None = None) -> str:
    slug, n = wanted, 2
    while True:
        existing = await db.scalar(select(BundleOffer).where(BundleOffer.slug == slug))
        if not existing or (ignore_id and str(existing.id) == str(ignore_id)):
            return slug
        slug, n = f"{wanted}-{n}", n + 1


async def create(db: AsyncSession, data: BundleOfferCreate) -> BundleOfferOut:
    fields = data.model_dump(exclude={"slug", "tiers"})
    offer = BundleOffer(
        **fields,
        slug=await _unique_slug(db, data.slug or generate_slug(data.title)),
        tiers=[t.model_dump() for t in data.tiers],
    )
    db.add(offer)
    await db.commit()
    await db.refresh(offer)
    return to_admin(offer)


async def update(db: AsyncSession, offer_id: str, data: BundleOfferUpdate) -> BundleOfferOut:
    offer = await db.scalar(select(BundleOffer).where(BundleOffer.id == offer_id))
    if not offer:
        raise HTTPException(status_code=404, detail="Bundle not found")
    changes = data.model_dump(exclude_unset=True)
    if "tiers" in changes and data.tiers is not None:
        changes["tiers"] = [t.model_dump() for t in data.tiers]
    if "slug" in changes and changes["slug"]:
        changes["slug"] = await _unique_slug(db, changes["slug"], ignore_id=offer_id)
    for key, value in changes.items():
        if value is None and key in ("title", "tiers", "category_ids", "product_ids", "slug"):
            continue
        setattr(offer, key, value)
    await db.commit()
    await db.refresh(offer)
    return to_admin(offer)


async def delete(db: AsyncSession, offer_id: str) -> None:
    offer = await db.scalar(select(BundleOffer).where(BundleOffer.id == offer_id))
    if not offer:
        raise HTTPException(status_code=404, detail="Bundle not found")
    await db.delete(offer)
    await db.commit()
