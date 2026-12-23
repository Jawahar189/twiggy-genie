from collections.abc import Callable
from typing import NamedTuple

from pydantic import BaseModel

from .. import schemas as s
from ..models import Cart, Order
from ..services import commerce as c
from ..services import confirmation, simulator


class Tool(NamedTuple):
    description: str
    inputs: type[BaseModel]
    output: type[BaseModel]
    handler: Callable


def search(u, f):
    restaurants, matches = c.search(u, f)
    return {"restaurants": restaurants, "matches": matches[:40]}


TOOLS = {
    "search_restaurants": Tool(
        "Search open local restaurants and eligible dishes. Price and ETA in minutes apply per dish.",
        s.Filters,
        s.Search,
        search,
    ),
    "get_menu": Tool(
        "Eligible dishes for one restaurant.",
        s.MenuRequest,
        s.Menu,
        lambda u, f: {"dishes": c.search(u, f)[1]},
    ),
    "add_to_cart": Tool(
        "Add quantity or set an absolute quantity. Set zero to remove. Use replace_dish_id to swap.",
        s.Change,
        Cart,
        c.change,
    ),
    "view_cart": Tool(
        "Current items and total in INR.", s.Empty, Cart, lambda u, f: c.view(u)
    ),
    "preview_order": Tool(
        "Show this preview to the customer. ID expires in five minutes.",
        s.Empty,
        s.Preview,
        lambda u, f: confirmation.preview(u, c.view(u)),
    ),
    "place_order": Tool(
        "Call only after consent. For extra confirmation ask again and submit the new ID.",
        s.Confirm,
        s.Placed,
        lambda u, f: confirmation.place(u, c.view(u), f.confirmation_id),
    ),
    "track_order": Tool(
        "Get order status by ID or latest.",
        s.Lookup,
        Order,
        lambda u, f: simulator.track(u, f.order_id),
    ),
    "cancel_order": Tool(
        "Cancel before preparation.",
        s.Lookup,
        Order,
        lambda u, f: simulator.track(u, f.order_id, True),
    ),
}


def run(u, name, args=None):
    tool = TOOLS[name]
    result = tool.handler(u, tool.inputs.model_validate(args or {}))
    return tool.output.model_validate(result).model_dump(exclude_none=True)
