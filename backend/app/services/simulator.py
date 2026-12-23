from ..database import now

STAGES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def track(u, order_id=None, cancel=False):
    order = next(
        (o for o in u["orders"] if order_id is None or o["order_id"] == order_id), None
    )
    if not order:
        raise ValueError("Order not found")
    if order["status"] != "CANCELLED":
        order["status"] = STAGES[max(0, min(4, (now() - order["created_at"]) // 30000))]
    if cancel:
        if order["status"] not in STAGES[:2]:
            raise ValueError("Cancellation window closed")
        order["status"] = "CANCELLED"
    return order
