from datetime import datetime
from typing import Annotated

from pydantic import Field, field_validator

from app.schemas.common import CamelModel


class BundleTier(CamelModel):
    quantity: Annotated[int, Field(ge=2, le=20)]
    percentage: Annotated[int, Field(ge=1, le=90)]


def _check_tiers(tiers: list[BundleTier]) -> list[BundleTier]:
    if not tiers:
        raise ValueError("At least one tier is required")
    quantities = [t.quantity for t in tiers]
    if len(set(quantities)) != len(quantities):
        raise ValueError("Each tier needs a different quantity")
    ordered = sorted(tiers, key=lambda t: t.quantity)
    for a, b in zip(ordered, ordered[1:]):
        if b.percentage <= a.percentage:
            raise ValueError("A larger bundle must save more than a smaller one")
    return ordered


class BundleOfferCreate(CamelModel):
    title: Annotated[str, Field(min_length=1, max_length=255)]
    slug: Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[a-z0-9-]+$")] | None = None
    description: str | None = None
    image_url: Annotated[str, Field(max_length=500)] | None = None
    tiers: list[BundleTier]
    category_ids: list[str] = []
    product_ids: list[str] = []
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_active: bool = True
    meta_title: Annotated[str, Field(max_length=255)] | None = None
    meta_description: Annotated[str, Field(max_length=500)] | None = None

    @field_validator("tiers")
    @classmethod
    def _tiers(cls, v):
        return _check_tiers(v)


class BundleOfferUpdate(CamelModel):
    title: Annotated[str, Field(min_length=1, max_length=255)] | None = None
    slug: Annotated[str, Field(min_length=1, max_length=120, pattern=r"^[a-z0-9-]+$")] | None = None
    description: str | None = None
    image_url: Annotated[str, Field(max_length=500)] | None = None
    tiers: list[BundleTier] | None = None
    category_ids: list[str] | None = None
    product_ids: list[str] | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    is_active: bool | None = None
    meta_title: Annotated[str, Field(max_length=255)] | None = None
    meta_description: Annotated[str, Field(max_length=500)] | None = None

    @field_validator("tiers")
    @classmethod
    def _tiers(cls, v):
        return None if v is None else _check_tiers(v)


class BundleOfferPublic(CamelModel):
    id: str
    slug: str
    title: str
    description: str | None = None
    image_url: str | None = None
    tiers: list[BundleTier]
    category_ids: list[str]
    product_ids: list[str]
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    meta_title: str | None = None
    meta_description: str | None = None


class BundleOfferOut(BundleOfferPublic):
    """Admin view. Public payloads omit isActive: everything public is active."""

    is_active: bool


class QuoteItem(CamelModel):
    product_id: Annotated[str, Field(min_length=1, max_length=36)]
    quantity: Annotated[int, Field(ge=1)]
    variation_id: Annotated[str, Field(min_length=1, max_length=36)] | None = None


class QuoteRequest(CamelModel):
    items: Annotated[list[QuoteItem], Field(min_length=1)]
    discount_code: Annotated[str, Field(min_length=1, max_length=50)] | None = None


class QuoteLine(CamelModel):
    product_id: str
    variation_id: str | None = None
    quantity: int
    unit_price: float
    line_total: float


class QuoteBundle(CamelModel):
    offer_id: str
    slug: str
    title: str
    percentage: int
    eligible_quantity: int
    savings: float
    next_tier_quantity: int | None = None
    next_tier_percentage: int | None = None


class QuoteOut(CamelModel):
    lines: list[QuoteLine]
    subtotal: float
    bundle: QuoteBundle | None = None
    discount_code: str | None = None
    discount: float
    shipping: float
    tax: float
    total: float
