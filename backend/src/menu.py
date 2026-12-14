from common import MENU, respond


def handler(event, context):
    """GET /menu - the menu grouped by category."""
    categories: dict[str, list] = {}
    for item in MENU.values():
        categories.setdefault(item["category"], []).append(item)
    return respond(200, {"categories": categories})
