import json

import menu
import orders

GOOD = {
    "name": "Anu",
    "phone": "+91 98765 43210",
    "address": "12 MG Road, Kochi",
    "items": [{"id": "appam-stew", "quantity": 2}, {"id": "sulaimani", "quantity": 1}],
}


def call(fn, body=None, path=None, headers=None):
    res = fn({"body": json.dumps(body) if body is not None else None, "pathParameters": path, "headers": headers}, None)
    return res["statusCode"], json.loads(res["body"])


def test_menu_grouped_by_category():
    status, body = call(menu.handler)
    assert status == 200
    assert {"Mains", "Snacks", "Drinks", "Desserts"} <= set(body["categories"])


def test_create_order_uses_server_prices_and_delivery_fee():
    status, order = call(orders.create, {**GOOD, "items": [{"id": "appam-stew", "quantity": 2, "price": 1}]})
    assert status == 201
    assert order["subtotal"] == 360  # client-sent price ignored
    assert order["deliveryFee"] == 40
    assert order["total"] == 400
    assert order["customer"]["phone"] == "9876543210"


def test_free_delivery_over_500():
    _, order = call(orders.create, {**GOOD, "items": [{"id": "fish-moilee", "quantity": 2}]})
    assert order["deliveryFee"] == 0 and order["total"] == 580


def test_validation_errors():
    cases = [
        {**GOOD, "phone": "12345"},
        {**GOOD, "name": ""},
        {**GOOD, "items": []},
        {**GOOD, "items": [{"id": "pizza", "quantity": 1}]},
        {**GOOD, "items": [{"id": "appam-stew", "quantity": 0}]},
        {**GOOD, "items": [{"id": "appam-stew", "quantity": "2"}]},
    ]
    for body in cases:
        assert call(orders.create, body)[0] == 400


def test_track_order_masks_customer_details():
    _, order = call(orders.create, GOOD)
    status, tracked = call(orders.get, path={"orderId": order["orderId"].lower()})
    assert status == 200
    assert tracked["customer"] == {"name": "Anu", "phone": "******3210"}
    assert call(orders.get, path={"orderId": "NOPE1234"})[0] == 404


def test_status_update_requires_admin_key():
    _, order = call(orders.create, GOOD)
    path = {"orderId": order["orderId"]}
    assert call(orders.update_status, {"status": "preparing"}, path, {"X-Admin-Key": "wrong"})[0] == 401
    status, body = call(orders.update_status, {"status": "preparing"}, path, {"X-Admin-Key": "kitchen-secret"})
    assert status == 200 and body["status"] == "preparing"
    assert call(orders.update_status, {"status": "eaten"}, path, {"x-admin-key": "kitchen-secret"})[0] == 400
    assert call(orders.update_status, {"status": "preparing"}, {"orderId": "NOPE"}, {"x-admin-key": "kitchen-secret"})[0] == 404
