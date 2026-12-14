import json
import os
from decimal import Decimal
from pathlib import Path

import boto3

MENU = {item["id"]: item for item in json.loads((Path(__file__).parent / "menu.json").read_text())}

_table = None


def table():
    """Create the DynamoDB table client once per Lambda container (reused across invocations)."""
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["ORDERS_TABLE"])
    return _table


def _default(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    raise TypeError


def respond(status: int, body) -> dict:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=_default),
    }


def parse_body(event) -> dict:
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return {}
    return body if isinstance(body, dict) else {}
