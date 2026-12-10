from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class BundleOffer(Base, UUIDMixin, TimestampMixin):
    """A "buy N, save X%" rule applied to ordinary cart lines.

    Not a product: every wallet in the cart stays its own order line (own
    variation, stock and snapshot). The offer only decides the discount.

    tiers: [{"quantity": 2, "percentage": 10}, {"quantity": 3, "percentage": 20}]
    The highest tier whose quantity is <= the number of eligible units applies
    to all eligible units.

    Scope: empty category_ids and product_ids means every product is eligible.
    Otherwise a product is eligible if it matches either list.
    """

    __tablename__ = "bundle_offers"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tiers: Mapped[list] = mapped_column(JSON, default=list)
    category_ids: Mapped[list] = mapped_column(JSON, default=list)
    product_ids: Mapped[list] = mapped_column(JSON, default=list)
    starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ends_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    meta_title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    meta_description: Mapped[str | None] = mapped_column(String(500), nullable=True)
