from datetime import datetime
from typing import Annotated, Literal

from pydantic import EmailStr, Field, field_validator

from app.schemas.common import CamelModel
from app.schemas.user import AddressOut


# ── Checkout (guest + authenticated) ────────────────────────────


class CheckoutItemCreate(CamelModel):
    product_id: Annotated[str, Field(min_length=1, max_length=36)]
    quantity: Annotated[int, Field(ge=1)]
    variation_id: Annotated[str, Field(min_length=1, max_length=36)] | None = Field(
        default=None,
        description="Required for variable products; omit for simple products.",
    )

    @field_validator("quantity")
    @classmethod
    def quantity_must_be_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("Quantity must be at least 1")
        return v


class CheckoutRequest(CamelModel):
    """Matches the frontend checkout form exactly.
    Works for both guest and logged-in users."""

    items: Annotated[list[CheckoutItemCreate], Field(min_length=1)]
    email: EmailStr
    phone: Annotated[
        str, Field(min_length=7, max_length=20, pattern=r"^[0-9+()\-\s]+$")
    ]
    first_name: Annotated[str, Field(min_length=1, max_length=100)]
    last_name: Annotated[str, Field(min_length=1, max_length=100)]
    street: Annotated[str, Field(min_length=1, max_length=255)]
    city: Annotated[str, Field(min_length=1, max_length=100)]
    state: Annotated[str, Field(min_length=1, max_length=100)]
    postal_code: Annotated[str, Field(min_length=1, max_length=20)]
    discount_code: Annotated[str, Field(min_length=1, max_length=50)] | None = None
    notes: Annotated[str, Field(min_length=1, max_length=2000)] | None = None


# ── Legacy authenticated order (kept for backwards compat) ──────


class OrderItemCreate(CamelModel):
    product_id: Annotated[str, Field(min_length=1, max_length=36)]
    quantity: Annotated[int, Field(ge=1)]
    variation_id: Annotated[str, Field(min_length=1, max_length=36)] | None = Field(
        default=None,
        description="Required for variable products; omit for simple products.",
    )

    @field_validator("quantity")
    @classmethod
    def order_quantity_must_be_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("Quantity must be at least 1")
        return v


class OrderCreate(CamelModel):
    items: Annotated[list[OrderItemCreate], Field(min_length=1)]
    address_id: str | None = None
    shipping_address: "AddressInline | None" = None
    discount_code: Annotated[str, Field(min_length=1, max_length=50)] | None = None
    phone: (
        Annotated[str, Field(min_length=7, max_length=20, pattern=r"^[0-9+()\-\s]+$")]
        | None
    ) = None
    notes: Annotated[str, Field(min_length=1, max_length=2000)] | None = None


class AddressInline(CamelModel):
    label: Annotated[str, Field(min_length=1, max_length=50)]
    street: Annotated[str, Field(min_length=1, max_length=255)]
    city: Annotated[str, Field(min_length=1, max_length=100)]
    state: Annotated[str, Field(min_length=1, max_length=100)]
    postal_code: Annotated[str, Field(min_length=1, max_length=20)]
    country: Annotated[str, Field(min_length=1, max_length=100)] = "Pakistan"


# ── Output schemas ──────────────────────────────────────────────


class OrderItemOut(CamelModel):
    product: dict
    quantity: int


class OrderStatusLogEntry(CamelModel):
    """One logged transition, for the detail page's timeline.

    `changed_by` is a display name rather than a user id: the timeline reads
    naturally without the dashboard needing a second lookup, and the actor
    still makes sense after the admin account itself is later deleted.
    """

    from_status: str | None = None
    to_status: str
    changed_at: datetime
    changed_by: str | None = None


class OrderOut(CamelModel):
    id: str
    order_number: str
    # Who placed it — set for guest checkout, and mirrored for account orders
    customer_name: str | None = None
    email: str | None = None
    phone: str | None = None
    notes: str | None = None
    items: list[OrderItemOut] = Field(default_factory=list)
    status: str
    subtotal: float
    shipping: float
    tax: float
    discount: float
    total: float
    shipping_address: dict
    payment_method: str
    payment_status: str
    tracking_number: str | None = None
    created_at: datetime
    updated_at: datetime
    # Only populated on the single-order admin detail fetch — a listing would
    # otherwise pay for a history query on every row it never displays.
    status_history: list[OrderStatusLogEntry] = Field(default_factory=list)


class OrderStatusUpdate(CamelModel):
    status: Annotated[str, Field(min_length=1, max_length=20)]
    tracking_number: Annotated[str, Field(min_length=1, max_length=100)] | None = None


class PaymentStatusUpdate(CamelModel):
    """Set by an admin after checking a bank deposit receipt."""

    payment_status: Literal["paid", "unpaid"]


class SafepayInitiateOut(CamelModel):
    """What the storefront needs to send the customer on to Safepay."""

    order_id: str
    order_number: str
    checkout_url: str


# Rebuild for forward ref
OrderCreate.model_rebuild()
