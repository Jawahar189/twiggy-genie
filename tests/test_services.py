import os
import unittest

os.environ["DB_PATH"] = ":memory:"
from backend.app.database import seed
from backend.app.mcp.tools import run
from backend.app.services import commerce


class Commerce(unittest.TestCase):
    def test_guardrails_expiry_and_simulation(self):
        seed()
        commerce.load()
        u = {
            "profile": {
                "city": "Bengaluru",
                "diet": "veg",
                "budget": 500,
                "allergens": [],
            },
            "orders": [],
            "cart": [],
        }

        def add(d):
            return run(u, "add_to_cart", {"dish_id": d["id"]})

        dishes = commerce.dishes.values()

        def restaurant(d):
            return commerce.restaurants[d["restaurant_id"]]

        with self.assertRaisesRegex(ValueError, "diet"):
            add(
                next(
                    d
                    for d in dishes
                    if d["restaurant_id"] == "R001" and d["veg_type"] == "nonveg"
                )
            )
        with self.assertRaisesRegex(ValueError, "closed"):
            add(next(d for d in dishes if not restaurant(d)["is_open"]))
        u["profile"]["allergens"] = ["peanuts"]
        with self.assertRaisesRegex(ValueError, "allergens"):
            add(
                next(
                    d
                    for d in dishes
                    if "peanut" in d["allergens"]
                    and restaurant(d)["is_open"]
                    and restaurant(d)["city"] == "Bengaluru"
                )
            )
        self.assertNotIn("description", str(run(u, "search_restaurants")))
        add(commerce.dishes["D0001"])

        def preview():
            return {"confirmation_id": run(u, "preview_order")["confirmation_id"]}

        args = preview()
        u["pending"]["expires"] = 0
        with self.assertRaisesRegex(ValueError, "expired"):
            run(u, "place_order", args)
        run(u, "place_order", preview())
        for status in ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]:
            u["orders"][0]["created_at"] -= 30000
            self.assertEqual(run(u, "track_order")["status"], status)
