"""Deterministic reading of a message: constraints, food words and conversational commands.

Both planners use this. Constraint extraction is what keeps allergies and budgets enforced even if
a language model forgets them. Handles English and common Hinglish.
"""
import re
from dataclasses import dataclass, field

from backend.app.services import safety

NUMBERS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
           "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "ek": 1, "do": 2,
           "teen": 3, "char": 4, "paanch": 5}
ORDINALS = {"first": 1, "1st": 1, "pehla": 1, "pehle": 1, "second": 2, "2nd": 2, "doosra": 2, "dusra": 2,
            "third": 3, "3rd": 3, "teesra": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5}
# Foods people ask for that no menu in this catalogue carries.
NOT_SOLD = ("pizza", "burger", "pasta", "sushi", "momos", "momo", "sandwich", "tacos", "shawarma",
            "ice cream", "coffee", "cake", "samosa", "biscuit")
CATEGORY_WORDS = {
    "dessert": r"dessert|sweets?\b|meetha|mithai", "chinese": r"chinese", "south_indian": r"south indian",
    "snack": r"snacks?\b|chaat\b|street food", "light": r"\blight\b|healthy|halka",
    "meal": r"lunch|dinner|meal|khana|breakfast",
}

_N = r"(\d{1,2}|" + "|".join(NUMBERS) + r")"
AFFIRM = re.compile(
    r"^\s*(yes|yeah|yep|yup|haan|haa|ha ji|ji haan|confirm(ed)?|go ahead|place( the| my| this)? order|"
    r"place it|do it|order kar do)"
    r"([\s,!.]+(yes|please|pls|confirm(ed)?( (it|the order|my order))?|go ahead|place( the| my| this)? order|"
    r"place it|do it|kar do|karo|ji))*[\s!.]*$", re.I)
SOFT_YES = re.compile(r"^\s*(ok(ay)?|sure|fine|alright|theek hai|thik hai)[\s!.]*$", re.I)
DENY = re.compile(r"^\s*(no|nope|nah|nahi|not now|wait|stop|don'?t|cancel( it| that)?|mat karo)\b", re.I)


@dataclass
class Parsed:
    text: str
    diet: str | None = None
    allergens: list[str] = field(default_factory=list)
    budget: int | None = None
    max_eta: int | None = None
    quantity: int | None = None
    ordinal: int | None = None
    min_spice: int | None = None
    category: str | None = None
    dish_words: list[str] = field(default_factory=list)
    not_sold: str | None = None
    restaurant_name: str | None = None
    cuisine: str | None = None

    @property
    def has_food_request(self) -> bool:
        return bool(self.category or self.dish_words or self.not_sold or self.restaurant_name
                    or self.cuisine or self.min_spice or self.budget or self.diet or self.allergens
                    or self.max_eta)


def _number(token: str) -> int:
    return int(token) if token.isdigit() else NUMBERS[token]


def _singular(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _allergens(text: str) -> list[str]:
    found: list[str] = []
    stop = {"and", "or", "also", "the", "to", "any", "food", "please", "under", "in"}
    # "allergic to X" / "X allergy": unknown words are kept, so verification fails closed.
    for m in re.finditer(r"(?:allergic to|allergy to|allergies?:)\s+([a-z_\- ]+?(?:(?:,| and | & | or )\s*[a-z_\- ]+?)*)(?=[.;!?]|$| under| in | but| so |\d)", text):
        for part in re.split(r",| and | & | or ", m.group(1)):
            words = [w for w in part.split() if w not in stop]
            if words:
                phrase = " ".join(words[:2])
                known = safety.normalize_allergens([phrase])
                found += known if set(known) <= set(safety.KNOWN_ALLERGENS) else safety.normalize_allergens([words[0]])
    for m in re.finditer(r"\b((?:tree[ -])?[a-z]+) allergy\b", text):
        word = m.group(1)
        if word not in ("an", "a", "my", "food", "have", "no"):
            found += safety.normalize_allergens([word])
    # "no X", "without X", "X-free", "X nahi": only recognised allergens ("no onion" is not one).
    names = sorted({*safety.ALIASES, *safety.KNOWN_ALLERGENS}, key=len, reverse=True)
    name = "(" + "|".join(re.escape(n).replace("_", "[ _]") for n in names if n != "paneer") + ")"
    for pattern in (rf"\b(?:no|without|avoid|skip|zero)\s+{name}\b(?:\s*(?:,|and|or|&)\s*{name}\b)?",
                    rf"\b{name}[ -]free\b", rf"\b{name}\s+(?:nahi|mat|bina)\b", rf"\bbina\s+{name}\b"):
        for m in re.finditer(pattern, text):
            found += safety.normalize_allergens([g for g in m.groups() if g])
    return list(dict.fromkeys(found))


def parse(message: str, vocabulary: set[str], restaurant_names: list[str]) -> Parsed:
    text = " ".join(message.lower().replace("’", "'").replace(",000", "000").split())
    p = Parsed(text=text)

    if re.search(r"\bnon[ -]?veg", text):
        p.diet = None
    elif re.search(r"\bjain\b", text):
        p.diet = "jain"
    elif re.search(r"\b(vegetarian|vegan|shakahari)\b|\bveg\b", text):
        p.diet = "veg"
    p.allergens = _allergens(text)
    if re.search(r"\bvegan\b", text):
        p.allergens = list(dict.fromkeys([*p.allergens, "dairy", "egg"]))

    if m := re.search(r"(\d{1,3})\s*(?:min|mins|minute|minutes)\b", text):
        p.max_eta = int(m.group(1))
    money = r"(?:₹|rs\.?|inr|rupees?)?\s*(\d{2,6})\b(?!\s*(?:min|mins|minutes))"
    m = (re.search(rf"(?:under|below|within|less than|up ?to|max(?:imum)?(?: of)?|budget(?: of| is)?)\s*{money}", text)
         or re.search(r"(?:₹|rs\.?\s*)?(\d{2,6})\s*(?:rs|rupees?|rupaye)?\s*(?:ke andar|se kam|tak|max|budget)\b", text))
    if m:
        p.budget = int(m.group(1))

    if m := re.search(rf"\b(?:the )?({'|'.join(ORDINALS)})\b", text):
        p.ordinal = ORDINALS[m.group(1)]
    elif m := re.search(r"\b(?:option|number|no\.|#)\s*(\d)\b", text) or re.search(r"^(?:add )?#?([1-9])$", text):
        p.ordinal = int(m.group(1))

    singular = [_singular(w) for w in re.findall(r"[a-z]+", text)]
    negated = set()
    for m in re.finditer(r"\b(?:no|without|allergic to|bina)\s+([a-z]+)", text):
        negated.add(_singular(m.group(1)))
    skip = {"veg", "regular", "large", "special", "combo", "free", "coastal"}
    p.dish_words = list(dict.fromkeys(
        w for w in singular if w in vocabulary and w not in skip and w not in negated))
    for food in NOT_SOLD:
        if re.search(rf"\b{food}s?\b", text):
            p.not_sold = food
            break

    q = None
    if m := re.search(rf"\b(?:for|serves?)\s+{_N}(?:\s+(?:people|persons?|of us))?\b(?!\s*(?:min|rs|rupees))", text):
        q = _number(m.group(1))
    elif m := re.search(rf"\b(?:make (?:it|that|them)|quantity(?: to)?|x)\s*{_N}\b", text):
        q = _number(m.group(1))
    elif p.dish_words:
        word = "|".join(p.dish_words)
        if m := re.search(rf"\b{_N}\s+(?:x\s+)?(?:plates?\s+(?:of\s+)?)?(?:[a-z]+\s+){{0,2}}?(?:{word})s?\b", text):
            token = m.group(1)
            if not (token == "do" and re.search(r"\b(can|please|do you)\b", text)):
                q = _number(token)
    if q and re.search(rf"\b{_N}\s*(?:people|persons)\b", text) is None and p.ordinal and re.search(r"\bone\b", text):
        q = None if q == 1 else q
    p.quantity = q

    for category, pattern in CATEGORY_WORDS.items():
        if re.search(pattern, text):
            p.category = category
            break
    if re.search(r"\b(spicy|spicier|teekha|tikha|chatpata)\b", text) and not re.search(
            r"\b(not|less|no|kam)\s+(?:too\s+)?(spicy|teekha|tikha)", text):
        p.min_spice = 3
    if m := re.search(r"\bfrom\s+(.+?\s\d{1,3})\b", text):
        p.restaurant_name = m.group(1).strip()
    else:
        p.restaurant_name = next((n for n in restaurant_names if re.search(rf"\b{re.escape(n.lower())}\b", text)), None)
    if p.restaurant_name:  # words in a restaurant's name are not a dish request
        p.dish_words = [w for w in p.dish_words if w not in p.restaurant_name.lower().split()]
    return p
