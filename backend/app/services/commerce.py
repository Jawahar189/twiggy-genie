import math

from ..database import catalogue
from ..models import CENTERS
from .confirmation import invalidate
from .guardrails import normalize, safe

restaurants = {}
dishes = {}
menus = {}
dish_names = set()


def load():
    restaurants.clear()
    dishes.clear()
    dish_names.clear()
    restaurants.update(catalogue("restaurants"))
    dishes.update(catalogue("dishes"))
    menus.clear()
    for d in dishes.values():
        menus.setdefault(d["restaurant_id"], []).append(d)
        dish_names.add(d["name"].split(" (")[0].lower())


def travel(p, r):
    lat, lng = (p["lat"], p["lng"]) if p.get("lat") is not None else CENTERS[p["city"]]
    km = 111.195 * math.hypot(
        lat - r["lat"], (lng - r["lng"]) * math.cos(math.radians((lat + r["lat"]) / 2))
    )
    return math.ceil(km * 3)


def search(u, f):
    p = u["profile"]
    blocked = normalize(p["allergens"] + f.exclude_allergens)
    cuisine = (f.cuisine or "").lower()
    query = (f.query or "").lower()
    results = []
    matches = []
    for r in restaurants.values():
        if (
            not r["is_open"]
            or r["city"] != p["city"]
            or (f.restaurant_id and f.restaurant_id != r["id"])
        ):
            continue
        if r["rating"] < f.min_rating or cuisine not in r["cuisine"].lower():
            continue
        minutes = travel(p, r)
        group = []
        for d in menus[r["id"]]:
            eta = d["prep_minutes"] + minutes
            if f.max_eta is not None and eta > f.max_eta:
                continue
            if f.max_price is not None and d["price"] > f.max_price:
                continue
            if not f.min_spice <= d["spice_level"] <= f.max_spice:
                continue
            if query and query not in (d["name"] + " " + r["name"]).lower():
                continue
            if f.veg and d["veg_type"] != "veg":
                continue
            if safe(d, p["diet"], blocked) and (not f.diet or safe(d, f.diet, [])):
                group.append(dict(d, eta_minutes=eta))
        if group:
            results.append(
                dict(
                    r,
                    min_price=min(d["price"] for d in group),
                    eta_minutes=min(d["eta_minutes"] for d in group),
                )
            )
            matches.extend(group)
    matches.sort(key=lambda d: (-d["rating"], d["eta_minutes"]))
    return results, matches


def lookup(p, dish_id):
    d = dishes.get(dish_id)
    r = restaurants.get(d["restaurant_id"]) if d else None
    if not r or not r["is_open"] or r["city"] != p["city"]:
        raise ValueError("Unknown dish, closed restaurant or outside delivery city")
    if not safe(d, p["diet"], normalize(p["allergens"])):
        raise ValueError("Blocked by diet or allergens")
    return dict(d, eta_minutes=d["prep_minutes"] + travel(p, r))


def view(u):
    p = u["profile"]
    items = [dict(lookup(p, x["dish_id"]), quantity=x["quantity"]) for x in u["cart"]]
    total = sum(d["price"] * d["quantity"] for d in items)
    return {
        "items": items,
        "total": total,
        "eta_minutes": max((x["eta_minutes"] for x in items), default=0),
        "over_budget": total > p["budget"],
    }


def change(u, f):
    lookup(u["profile"], f.dish_id)
    lines = {x["dish_id"]: x["quantity"] for x in u["cart"]}
    if f.replace_dish_id is not None and lines.pop(f.replace_dish_id, None) is None:
        raise ValueError("Missing swap item")
    old = lines.pop(f.dish_id, 0)
    qty = f.quantity + (0 if f.set else old)
    if qty > 100:
        raise ValueError("Quantity limit exceeded")
    if qty:
        lines[f.dish_id] = qty
    if len({dishes[k]["restaurant_id"] for k in lines}) > 1:
        raise ValueError("Choose dishes from one restaurant")
    u["cart"] = [{"dish_id": k, "quantity": v} for k, v in lines.items()]
    invalidate(u)
    return view(u)
