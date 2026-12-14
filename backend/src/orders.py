import hmac
import os
import re
import secrets
import time

from common import MENU, parse_body, respond, table

PHONE_RE = re.compile(r"^[6-9]\d{9}$")  # Indian mobile number
STATUSES = ["received", "preparing", "out_for_delivery", "delivered", "cancelled"]
MAX_QTY = 10


def _validate(body: dict) -> tuple[dict | None, str | None]:
    name = str(body.get("name", "")).strip()
    phone = re.sub(r"\D", "", str(body.get("phone", "")))[-10:]
    address = str(body.get("address", "")).strip()
    items = body.get("items")

    if not (2 <= len(name) <= 60):
        return None, "name is required"
    if not PHONE_RE.match(phone):
        return None, "a valid 10-digit mobile number is required"
    if not (5 <= len(address) <= 300):
        return None, "delivery address is required"
    if not isinstance(items, list) or not items:
        return None, "order must contain at least one item"

    lines = []
    for it in items:
        if not isinstance(it, dict):
            return None, "invalid item"
        item_id, qty = it.get("id"), it.get("quantity")
        if item_id not in MENU:
            return None, f"unknown item: {item_id}"
        if not isinstance(qty, int) or not (1 <= qty <= MAX_QTY):
            return None, f"quantity must be 1-{MAX_QTY}"
        menu_item = MENU[item_id]
        lines.append({"id": item_id, "name": menu_item["name"], "price": menu_item["price"], "quantity": qty})

    return {"name": name, "phone": phone, "address": address, "lines": lines}, None


def create(event, context):
    """POST /orders - prices always come from the server-side menu, never from the client."""
    order, error = _validate(parse_body(event))
    if error:
        return respond(400, {"error": error})

    subtotal = sum(line["price"] * line["quantity"] for line in order["lines"])
    delivery = 0 if subtotal >= 500 else 40
    now = int(time.time())
    item = {
        "orderId": secrets.token_hex(4).upper(),  # short code the customer can read out
        "status": "received",
        "customer": {"name": order["name"], "phone": order["phone"], "address": order["address"]},
        "lines": order["lines"],
        "subtotal": subtotal,
        "deliveryFee": delivery,
        "total": subtotal + delivery,
        "createdAt": now,
        "updatedAt": now,
        "expiresAt": now + 90 * 24 * 3600,  # DynamoDB TTL deletes old orders after 90 days
    }
    table().put_item(Item=item, ConditionExpression="attribute_not_exists(orderId)")
    return respond(201, item)


def get(event, context):
    """GET /orders/{orderId} - track an order. Hides the address and most of the phone number."""
    order_id = (event.get("pathParameters") or {}).get("orderId", "").upper()
    res = table().get_item(Key={"orderId": order_id})
    item = res.get("Item")
    if not item:
        return respond(404, {"error": "order not found"})
    customer = item["customer"]
    item["customer"] = {"name": customer["name"], "phone": "******" + customer["phone"][-4:]}
    return respond(200, item)


def update_status(event, context):
    """PATCH /orders/{orderId}/status - kitchen staff only (x-admin-key header)."""
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    expected = os.environ.get("ADMIN_KEY", "")
    if not expected or not hmac.compare_digest(headers.get("x-admin-key", ""), expected):
        return respond(401, {"error": "unauthorized"})

    status = parse_body(event).get("status")
    if status not in STATUSES:
        return respond(400, {"error": f"status must be one of {STATUSES}"})

    order_id = (event.get("pathParameters") or {}).get("orderId", "").upper()
    try:
        res = table().update_item(
            Key={"orderId": order_id},
            UpdateExpression="SET #s = :s, updatedAt = :t",
            ConditionExpression="attribute_exists(orderId)",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":s": status, ":t": int(time.time())},
            ReturnValues="ALL_NEW",
        )
    except table().meta.client.exceptions.ConditionalCheckFailedException:
        return respond(404, {"error": "order not found"})
    return respond(200, {"orderId": order_id, "status": res["Attributes"]["status"]})
