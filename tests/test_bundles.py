import pytest
import pytest_asyncio

ADDRESS = {
    "email": "buyer@example.com",
    "phone": "03001234567",
    "firstName": "Buyer",
    "lastName": "One",
    "street": "1 Test St",
    "city": "Lahore",
    "state": "Punjab",
    "postalCode": "54000",
}
TIERS = [{"quantity": 2, "percentage": 10}, {"quantity": 3, "percentage": 20}]


async def _wallet(client, admin_headers, name, price=1000, stock=10):
    r = await client.post(
        "/api/v1/admin/products",
        headers=admin_headers,
        json={"name": name, "description": "Wallet.", "price": price, "stock": stock},
    )
    return r.json()["id"]


async def _offer(client, admin_headers, **over):
    body = {"title": "12.12 Bundle", "tiers": TIERS, **over}
    r = await client.post("/api/v1/admin/bundles", headers=admin_headers, json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _items(*pids, qty=1):
    return [{"productId": p, "quantity": qty} for p in pids]


@pytest_asyncio.fixture
async def three(client, admin_headers):
    return [await _wallet(client, admin_headers, f"Wallet {i}") for i in range(3)]


@pytest.mark.asyncio
async def test_quote_applies_highest_tier(client, admin_headers, three):
    await _offer(client, admin_headers)
    one = await client.post("/api/v1/checkout/quote", json={"items": _items(three[0])})
    assert one.json()["discount"] == 0
    assert one.json()["bundle"]["nextTierQuantity"] == 2

    two = await client.post("/api/v1/checkout/quote", json={"items": _items(*three[:2])})
    assert two.json()["bundle"]["percentage"] == 10
    assert two.json()["discount"] == 200

    tri = await client.post("/api/v1/checkout/quote", json={"items": _items(*three)})
    body = tri.json()
    assert body["bundle"]["percentage"] == 20
    assert body["discount"] == 600
    assert body["subtotal"] == 3000
    assert body["total"] == body["subtotal"] + body["shipping"] + body["tax"] - 600


@pytest.mark.asyncio
async def test_same_product_twice_counts_as_quantity(client, admin_headers, three):
    await _offer(client, admin_headers)
    r = await client.post(
        "/api/v1/checkout/quote",
        json={"items": _items(three[0]) + _items(three[0]) + _items(three[1])},
    )
    body = r.json()
    assert len(body["lines"]) == 2
    assert body["bundle"]["percentage"] == 20


@pytest.mark.asyncio
async def test_scope_limits_eligibility(client, admin_headers, three):
    await _offer(client, admin_headers, productIds=three[:2])
    r = await client.post("/api/v1/checkout/quote", json={"items": _items(*three)})
    # only two wallets are eligible, so the 2-tier applies on those two
    assert r.json()["bundle"]["percentage"] == 10
    assert r.json()["discount"] == 200


@pytest.mark.asyncio
async def test_inactive_and_expired_offers_do_not_apply(client, admin_headers, three):
    await _offer(client, admin_headers, isActive=False)
    await _offer(client, admin_headers, title="Old", endsAt="2020-01-01T00:00:00Z")
    r = await client.post("/api/v1/checkout/quote", json={"items": _items(*three)})
    assert r.json()["bundle"] is None
    assert r.json()["discount"] == 0


@pytest.mark.asyncio
async def test_checkout_charges_the_quote_and_records_bundle(client, admin_headers, three):
    await _offer(client, admin_headers)
    quote = (await client.post("/api/v1/checkout/quote", json={"items": _items(*three)})).json()
    r = await client.post("/api/v1/checkout", json={**ADDRESS, "items": _items(*three)})
    assert r.status_code in (200, 201), r.text
    order = r.json()
    assert order["discount"] == quote["discount"] == 600
    assert order["total"] == quote["total"]


@pytest.mark.asyncio
async def test_bigger_saving_wins_and_code_not_consumed_when_bundle_wins(
    client, admin_headers, three
):
    await _offer(client, admin_headers)  # 20% on three = 600
    await client.post(
        "/api/v1/admin/discounts",
        headers=admin_headers,
        json={"code": "TEN", "percentage": 10, "maxUses": 5},
    )
    r = await client.post(
        "/api/v1/checkout",
        json={**ADDRESS, "items": _items(*three), "discountCode": "TEN"},
    )
    assert r.json()["discount"] == 600
    codes = (await client.get("/api/v1/admin/discounts", headers=admin_headers)).json()
    assert [c["currentUses"] for c in codes if c["code"] == "TEN"] == [0]


@pytest.mark.asyncio
async def test_code_wins_when_larger_and_is_consumed(client, admin_headers, three):
    await _offer(client, admin_headers, tiers=[{"quantity": 2, "percentage": 5}])
    await client.post(
        "/api/v1/admin/discounts",
        headers=admin_headers,
        json={"code": "HALF", "percentage": 50, "maxUses": 5},
    )
    r = await client.post(
        "/api/v1/checkout",
        json={**ADDRESS, "items": _items(*three[:2]), "discountCode": "HALF"},
    )
    assert r.json()["discount"] == 1000
    codes = (await client.get("/api/v1/admin/discounts", headers=admin_headers)).json()
    assert [c["currentUses"] for c in codes if c["code"] == "HALF"] == [1]


@pytest.mark.asyncio
async def test_public_reads_hide_inactive_and_omit_is_active(client, admin_headers):
    live = await _offer(client, admin_headers, title="Live Deal")
    await _offer(client, admin_headers, title="Hidden Deal", isActive=False)
    listing = (await client.get("/api/v1/bundles")).json()
    assert [o["title"] for o in listing] == ["Live Deal"]
    assert "isActive" not in listing[0]
    assert (await client.get(f"/api/v1/bundles/{live['slug']}")).status_code == 200
    assert (await client.get("/api/v1/bundles/hidden-deal")).status_code == 404


@pytest.mark.asyncio
async def test_tier_validation(client, admin_headers):
    bad = await client.post(
        "/api/v1/admin/bundles",
        headers=admin_headers,
        json={
            "title": "Bad",
            "tiers": [{"quantity": 2, "percentage": 20}, {"quantity": 3, "percentage": 10}],
        },
    )
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_bundle_admin_requires_auth(client):
    assert (await client.get("/api/v1/admin/bundles")).status_code in (401, 403)
