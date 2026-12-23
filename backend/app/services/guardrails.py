ALIASES = {
    "peanut": ["peanut", "groundnut", "moongphali"],
    "tree_nut": ["tree nut", "cashew", "almond", "walnut", "pistachio"],
    "egg": ["egg"],
    "dairy": ["dairy", "milk", "paneer", "cheese", "butter", "ghee"],
    "soy": ["soy", "soya", "soybean", "tofu"],
    "shellfish": ["shellfish", "shrimp", "prawn", "crab", "lobster"],
    "gluten": ["gluten", "wheat"],
}


def normalize(words):
    result = set()
    for word in words:
        key = word.lower().strip().replace("_", " ").replace("-", " ").removesuffix("s")
        if key == "nut":
            result.update(["tree_nut", "peanut"])
        else:
            result.add(next((k for k, v in ALIASES.items() if key in v), key))
    return sorted(result)


def safe(d, diet, allergens):
    if diet == "jain" and not d["jain_friendly"]:
        return False
    if (
        diet != "nonveg"
        and d["veg_type"] != "veg"
        and not (diet == "eggetarian" and d["veg_type"] == "egg")
    ):
        return False
    return not any(
        k not in ALIASES
        or k in d["allergens"]
        or any(a in d["name"].lower() for a in ALIASES[k])
        for k in allergens
    )
