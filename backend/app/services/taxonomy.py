"""Dish categories derived from dish names (the dataset has no category field)."""
import re

CATEGORIES = {
    "dessert": r"gulab jamun|rasmalai|brownie|custard|chikki",
    "chinese": r"noodles|manchurian|chilli paneer|schezwan|kung pao|fried rice",
    "south_indian": r"dosa|idli|vada\b|medu|upma|lemon rice",
    "biryani": r"biryani",
    "snack": r"pani puri|bhel|dabeli|vada pav|pav bhaji|chaat|kathi roll|medu vada",
    "light": r"salad|idli|khichdi|sprouts|upma|custard",
    "curry": r"curry|masala(?! dosa)|makhani|rogan josh|chettinad|butter chicken",
    "rice": r"rice|biryani|khichdi",
    "meal": r"thali|biryani|rice|dosa|idli|upma|khichdi|bhature|paratha|curry|makhani|masala|paneer|"
            r"chicken|rogan|noodles|manchurian|salad|sprouts|bowl|fish|kathi|pav bhaji",
}


def matches(category: str, dish_name: str) -> bool:
    pattern = CATEGORIES.get(category)
    if not pattern:
        return False
    if category == "meal" and re.search(CATEGORIES["dessert"], dish_name, re.I):
        return False
    return bool(re.search(pattern, dish_name, re.I))


def base_name(dish_name: str) -> str:
    """'Masala Dosa (Large)' -> 'masala dosa'."""
    return re.sub(r"\s*\((Regular|Large|Special|Combo)\)\s*$", "", dish_name, flags=re.I).lower()
