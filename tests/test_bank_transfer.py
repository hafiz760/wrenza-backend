"""Bank deposit: the customer transfers the money themselves and sends a
receipt; an admin then marks the order paid. The account details and the on/off
switch live in store settings."""

import pytest

from app.tasks import email_tasks

DETAILS = {
    "bankName": "Meezan Bank",
    "bankAccountTitle": "Test Account Holder",
    "bankAccountNumber": "01234567890123",
    "bankIban": "PK00TEST0000001234567890",
    "bankBranch": "Main Branch, Lahore",
    "bankQrUrl": "https://ik.imagekit.io/test/qr.jpg",
    "bankProofWhatsapp": "923001234567",
    "bankProofEmail": "orders@example.com",
}


async def _product(client, admin_headers, stock=10):
    r = await client.post(
        "/api/v1/admin/products",
        headers=admin_headers,
        json={"name": "Wallet", "description": "A wallet.", "price": 1000, "stock": stock},
    )
    return r.json()["id"]


def _payload(product_id):
    return {
        "items": [{"productId": product_id, "quantity": 1}],
        "email": "buyer@example.com",
        "phone": "03001234567",
        "firstName": "Buyer",
        "lastName": "One",
        "street": "1 Test St",
        "city": "Lahore",
        "state": "Punjab",
        "postalCode": "54000",
    }


async def _settings(client, admin_headers, **values):
    return await client.put("/api/v1/admin/settings", headers=admin_headers, json=values)


async def _enable(client, admin_headers):
    r = await _settings(client, admin_headers, bankTransferEnabled=True, **DETAILS)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_off_by_default_and_checkout_refused(client, admin_headers):
    pid = await _product(client, admin_headers)
    public = (await client.get("/api/v1/settings")).json()
    assert public["bankTransfer"] is None

    r = await client.post("/api/v1/checkout/bank-transfer", json=_payload(pid))
    assert r.status_code == 403, r.text


@pytest.mark.asyncio
async def test_cannot_enable_without_account_details(client, admin_headers):
    r = await _settings(client, admin_headers, bankTransferEnabled=True)
    assert r.status_code == 422, r.text


@pytest.mark.asyncio
async def test_details_are_public_only_while_enabled(client, admin_headers):
    await _enable(client, admin_headers)
    bank = (await client.get("/api/v1/settings")).json()["bankTransfer"]
    assert bank["accountTitle"] == DETAILS["bankAccountTitle"]
    assert bank["iban"] == DETAILS["bankIban"]
    assert bank["proofWhatsapp"] == DETAILS["bankProofWhatsapp"]

    await _settings(client, admin_headers, bankTransferEnabled=False)
    assert (await client.get("/api/v1/settings")).json()["bankTransfer"] is None


@pytest.mark.asyncio
async def test_optional_fields_can_be_cleared(client, admin_headers):
    await _enable(client, admin_headers)
    r = await _settings(client, admin_headers, bankQrUrl=None)
    assert r.status_code == 200, r.text
    assert (await client.get("/api/v1/settings")).json()["bankTransfer"]["qrUrl"] is None


@pytest.mark.asyncio
async def test_order_is_unpaid_until_admin_marks_it_paid(client, admin_headers):
    await _enable(client, admin_headers)
    pid = await _product(client, admin_headers)

    r = await client.post("/api/v1/checkout/bank-transfer", json=_payload(pid))
    assert r.status_code == 200, r.text
    order = r.json()
    assert order["paymentMethod"] == "Bank Transfer"
    assert order["paymentStatus"] == "unpaid"

    url = f"/api/v1/admin/orders/{order['id']}/payment"
    paid = await client.put(url, headers=admin_headers, json={"paymentStatus": "paid"})
    assert paid.status_code == 200, paid.text
    assert paid.json()["paymentStatus"] == "paid"

    undone = await client.put(url, headers=admin_headers, json={"paymentStatus": "unpaid"})
    assert undone.json()["paymentStatus"] == "unpaid"


@pytest.mark.asyncio
async def test_payment_status_is_admin_only_and_bank_transfer_only(client, admin_headers):
    pid = await _product(client, admin_headers)
    cod = (await client.post("/api/v1/checkout", json=_payload(pid))).json()
    url = f"/api/v1/admin/orders/{cod['id']}/payment"

    anonymous = await client.put(url, json={"paymentStatus": "paid"})
    assert anonymous.status_code in (401, 403)

    r = await client.put(url, headers=admin_headers, json={"paymentStatus": "paid"})
    assert r.status_code == 400, r.text


def _render_confirmation(payment_method, bank):
    context = {
        "order_number": "WRZ-1",
        "customer_name": "Buyer",
        "email": "buyer@example.com",
        "phone": "0300",
        "notes": None,
        "items": [],
        "subtotal": 1000.0,
        "discount": 0.0,
        "shipping": 0.0,
        "total": 1000.0,
        "address": {},
        "payment_method": payment_method,
        "bank": bank,
    }
    html, text = email_tasks.render(
        "order_confirmation", subject="s", preheader="p", **context
    )
    return html


def test_confirmation_email_shows_bank_details_instead_of_cod():
    bank = {
        "bank_name": "Meezan Bank",
        "account_title": "Test Account Holder",
        "account_number": "01234567890123",
        "iban": "PK00TEST0000001234567890",
        "branch": None,
        "proof_whatsapp": "923001234567",
        "proof_email": "orders@example.com",
    }
    html = _render_confirmation("Bank Transfer", bank)
    assert "PK00TEST0000001234567890" in html
    assert "orders@example.com" in html
    assert "Cash on delivery" not in html

    assert "Cash on delivery" in _render_confirmation("Cash on Delivery", None)
