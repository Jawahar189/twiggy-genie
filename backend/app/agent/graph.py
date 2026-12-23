import re

from ..mcp.tools import run
from .prompts import summary, unavailable
from .state import constraints, parse, target


def chat(u, text, events):
    def call(tool, **args):
        events.append({"tool": tool, "args": {} if tool == "place_order" else args})
        return run(u, tool, args)

    def preview():
        result = call("preview_order")
        u["chatId"] = result["confirmation_id"]
        return summary(result)

    s, qty = parse(text)
    current = u.pop("chatId", None)
    if s in ("yes", "haan", "yes please", "yes confirm"):
        if not current:
            return "No active preview. Would you like to review your cart?"
        result = call("place_order", confirmation_id=current)
        if result["requires_extra_confirmation"]:
            u["chatId"] = result["confirmation_id"]
            return f"Please confirm again for ₹{result['total']}. Reply yes to place the order."
        u["filters"] = None
        return f"Placed • {result['order_id']} • ₹{result['total']}"
    if s in ("no", "stop", "nahi"):
        u["pending"] = None
        return "Stopped. Your cart is unchanged."
    if s.startswith(("track", "status", "cancel")):
        return call("cancel_order" if s.startswith("cancel") else "track_order")[
            "status"
        ]
    cart = call("view_cart")
    items = cart["items"]
    last = items[-1] if items else None
    if s.startswith(("clear", "empty")):
        for d in items:
            call("add_to_cart", dish_id=d["id"], set=True, quantity=0)
        u["filters"] = None
        return "Cart cleared."
    if s.startswith(("cart", "checkout", "preview", "review", "show cart")):
        return preview()
    if "usual" in s or "order again" in s:
        order = next((o for o in u["orders"] if o["status"] != "CANCELLED"), None)
        if not order or last:
            return "I need a past order and an empty cart. What would you like?"
        for d in order["items"]:
            call("add_to_cart", dish_id=d["id"], quantity=d["quantity"])
        return preview()
    if not 1 <= qty <= 100:
        return "How many portions would you like, between 1 and 100?"
    if re.search(r"make it (two|\d+|one)|^remove", s):
        if not last:
            return "Which dish should I change?"
        if s.startswith("remove"):
            qty = 0
        cap = (u.get("filters") or {}).get("cap")
        if (
            cap is not None
            and cart["total"] + last["price"] * (qty - last["quantity"]) > cap
        ):
            return "That would exceed your stated total. What budget should I use?"
        changed = call("add_to_cart", dish_id=last["id"], set=True, quantity=qty)
        return preview() if changed["items"] else "Cart cleared."
    old = None
    if re.search("swap|replace|less spicy|milder", s):
        if not last:
            return "Which dish should I replace?"
        old = next((x for x in items if x["name"].split()[0].lower() in s), last)
        qty = old["quantity"]
    f = constraints(s, u.get("filters"), old)
    query, cuisine = target(s)
    if old and re.search("less spicy|milder", s):
        query = None
    if not (
        query
        or cuisine
        or old
        or re.search(
            "under|below|within|minutes|spicy|mild|lunch|dinner|breakfast|jain|vegetarian|recommend",
            s,
        )
    ):
        u["filters"] = f
        return "What dish or cuisine would you like?"
    filters = f.copy()
    cap = filters.pop("cap", None)
    remaining = [x for x in items if x is not old]
    if remaining:
        filters["restaurant_id"] = remaining[0]["restaurant_id"]
    if cap is None and qty == 1 and not old:
        cap = u["profile"]["budget"]
    if cap is not None:
        filters["max_price"] = max(
            0, (cap - sum(x["price"] * x["quantity"] for x in remaining)) / qty
        )
    matches = call("search_restaurants", query=query, cuisine=cuisine, **filters)[
        "matches"
    ]
    choice = next((d for d in matches if not old or d["id"] != old["id"]), None)
    if not choice:
        return unavailable(u["profile"]["city"])
    call(
        "add_to_cart",
        dish_id=choice["id"],
        quantity=qty,
        replace_dish_id=old["id"] if old else None,
    )
    u["filters"] = f
    return preview()
