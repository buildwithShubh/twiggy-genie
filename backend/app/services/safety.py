"""Dietary and allergen rules. Every path that shows or orders food goes through here."""
import re

KNOWN_ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")
DIET_RANK = {"nonveg": 0, "veg": 1, "jain": 2}

ALIASES = {
    "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"], "moongphali": ["peanut"],
    "nut": ["peanut", "tree_nut"], "nuts": ["peanut", "tree_nut"], "tree nut": ["tree_nut"],
    "tree nuts": ["tree_nut"], "tree-nut": ["tree_nut"], "tree-nuts": ["tree_nut"],
    "cashew": ["tree_nut"], "cashews": ["tree_nut"], "almond": ["tree_nut"], "almonds": ["tree_nut"],
    "walnut": ["tree_nut"], "walnuts": ["tree_nut"], "pistachio": ["tree_nut"],
    "milk": ["dairy"], "lactose": ["dairy"], "doodh": ["dairy"], "paneer": ["dairy"],
    "soya": ["soy"], "soybean": ["soy"], "soybeans": ["soy"], "wheat": ["gluten"],
    "eggs": ["egg"], "anda": ["egg"], "seafood": ["shellfish"], "prawn": ["shellfish"],
    "prawns": ["shellfish"], "shrimp": ["shellfish"], "crab": ["shellfish"],
}

# Defence in depth: the dish name can only ADD an allergen to the metadata, never remove one.
NAME_HINTS = {
    "dairy": r"paneer|butter|cheese|cream|curd|ghee|milk|makhani|rasmalai|lassi",
    "shellfish": r"prawn|crab|shrimp|lobster",
    "peanut": r"peanut",
    "egg": r"\begg\b|omelette",
    "soy": r"\bsoy|tofu",
    "tree_nut": r"cashew|almond|pistachio|walnut|badam|kaju",
}


def normalize_allergens(values: list[str] | None) -> list[str]:
    """Map user wording to dataset keys. Unrecognised allergens are kept, so they fail closed."""
    out: list[str] = []
    for raw in values or []:
        key = re.sub(r"\s+", " ", str(raw).strip().lower())
        if not key or key in ("none", "no"):
            continue
        for item in ALIASES.get(key, [key.replace(" ", "_")]):
            if item not in out:
                out.append(item)
    return out


def normalize_diet(diet: str | None, jain: bool = False) -> str:
    if jain:
        return "jain"
    key = (diet or "nonveg").strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    mapping = {"veg": "veg", "vegetarian": "veg", "jain": "jain", "nonveg": "nonveg",
               "nonvegetarian": "nonveg", "any": "nonveg", "": "nonveg"}
    if key not in mapping:
        raise ValueError(f"Unknown diet '{diet}'. Use veg, vegetarian, non-veg or jain.")
    return mapping[key]


def stricter_diet(a: str, b: str | None) -> str:
    return b if b and DIET_RANK[b] > DIET_RANK[a] else a


def dish_allergens(name: str, declared: list[str] | None) -> set[str]:
    found = set(declared or [])
    found |= {key for key, pattern in NAME_HINTS.items() if re.search(pattern, name, re.I)}
    return found


def violations(dish, diet: str, allergens: list[str]) -> list[str]:
    """Return human-readable reasons this dish is unsafe for the given restrictions."""
    reasons: list[str] = []
    if diet in ("veg", "jain") and dish.veg_type != "veg":
        kind = "contains egg" if dish.veg_type == "egg" else "is non-vegetarian"
        reasons.append(f"{dish.name} {kind}, but you eat {'Jain' if diet == 'jain' else 'vegetarian'} food")
    if diet == "jain" and dish.jain_friendly is not True:
        reasons.append(f"{dish.name} is not marked Jain-friendly")
    if allergens:
        untracked = [a for a in allergens if a not in KNOWN_ALLERGENS]
        if untracked:
            reasons.append(f"The menu data does not track {', '.join(untracked)}, so I cannot verify {dish.name} is safe")
        if dish.allergens is None:
            reasons.append(f"{dish.name} has no allergen information, so it cannot be treated as safe")
        hit = sorted(dish_allergens(dish.name, dish.allergens) & set(allergens))
        if hit:
            reasons.append(f"{dish.name} contains {', '.join(a.replace('_', ' ') for a in hit)}, which you are allergic to")
    return reasons
