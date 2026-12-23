def summary(cart):
    lines = ", ".join(
        f"{d['quantity']} × {d['name']} (₹{d['price']} each)" for d in cart["items"]
    )
    warning = (
        "Above budget or ₹2,000. Two approvals required. "
        if cart["requires_extra_confirmation"]
        else ""
    )
    return f"{lines} • ₹{cart['total']} • {cart['eta_minutes']} min. {warning}Reply yes to confirm."


def unavailable(city):
    return f"No safe open match in {city} for those constraints. Would you like a different dish?"
