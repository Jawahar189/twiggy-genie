from uuid import uuid4

from ..database import now


def invalidate(u):
    u["pending"] = u["chatId"] = None


def preview(u, cart):
    if not cart["items"]:
        raise ValueError("Cart is empty")
    extra = cart["over_budget"] or cart["total"] > 2000
    u["pending"] = p = {"id": str(uuid4()), "expires": now() + 300000, "extra": extra}
    return dict(
        cart,
        confirmation_id=p["id"],
        expires_at=p["expires"],
        requires_extra_confirmation=extra,
    )


def place(u, cart, confirmation_id):
    p = u.get("pending")
    if not p or p["id"] != confirmation_id or p["expires"] <= now():
        raise ValueError("Invalid or expired confirmation. Preview again.")
    if p["extra"]:
        p.update(id=str(uuid4()), extra=False)
        return {
            "total": cart["total"],
            "confirmation_id": p["id"],
            "requires_extra_confirmation": True,
        }
    order = dict(cart, order_id=str(uuid4()), created_at=now(), status="PLACED")
    u["orders"].insert(0, order)
    u["cart"] = []
    invalidate(u)
    return order
