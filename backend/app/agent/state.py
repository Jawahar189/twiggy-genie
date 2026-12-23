import re

from ..services.commerce import dishes
from ..services.guardrails import normalize


def parse(text):
    s = text.strip().lower().rstrip(".?!")
    for src, dst in [("biryanis", "biryani"), ("teekha", "spicy"), ("do plate", "two")]:
        s = s.replace(src, dst)
    match = re.search(r"(?:^|order |for |make it |add |get me )(\d+)\b(?!\s*min)", s)
    qty = 2 if re.search(r"\btwo\b", s) else int(match[1]) if match else 1
    return s, qty


def constraints(s, previous, old):
    f = dict(previous or {})
    amount = re.search(r"(?:under|below|within|budget|up to)\s*₹?\s*(\d+)", s)
    time = re.search(r"(\d+)\s*min", s)
    if amount:
        f["cap"] = int(amount[1])
    if time:
        f["max_eta"] = int(time[1])
    if "jain" in s:
        f["diet"] = "jain"
    elif re.search(r"\bveg(etarian)?\b", s) and not re.search("non[- ]?veg", s):
        f["veg"] = True
    avoid = [
        a or b
        for a, b in re.findall(
            r"(?:no |without |allergic to |avoid )([\w-]+(?: nuts?)?)|(\w+)[ -]free", s
        )
    ]
    f["exclude_allergens"] = normalize(f.get("exclude_allergens", []) + avoid)
    if re.search("less spicy|mild|not spicy", s):
        f.pop("min_spice", None)
        f["max_spice"] = old["spice_level"] - 1 if old else 2
    elif "spicy" in s:
        f.pop("max_spice", None)
        f["min_spice"] = 4
    return f


def target(s):
    cuisine = re.search(
        "south indian|north indian|chinese|dessert|healthy|street food|seafood", s
    )
    restaurant = re.search(r"from ([\w ]+ \d+)", s)
    names = {d["name"].split(" (")[0].lower() for d in dishes.values()}
    exact = max((name for name in names if name in s), key=len, default=None)
    generic = re.search(
        r"\b(chicken biryani|paneer biryani|biryani|paneer|dosa|idli|chicken|pizza|rice|noodles|salad|prawn|mutton|burger|dal|fish|egg)\b",
        s,
    )
    query = restaurant[1] if restaurant else exact or (generic[0] if generic else None)
    return query, cuisine[0] if cuisine else None
