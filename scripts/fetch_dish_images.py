"""Download one real photo per dish type into frontend/public/dishes/<slug>.jpg.

    python scripts/fetch_dish_images.py            # needs internet access
    python scripts/fetch_dish_images.py --force    # re-download everything

Source: Wikimedia Commons (free licences, no API key). Authors and licences are written to
frontend/public/dishes/credits.json: keep it and show attribution where a licence requires it.
Search results can be imperfect, so look through the folder and replace any photo you dislike
with your own <slug>.jpg (the app uses whatever file is there). Dishes without a file keep the
built-in artwork.
"""
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "frontend/public/dishes"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "TwiggyGenieHackathon/1.0 (dish image fetcher)"}

# Better search words for names that are ambiguous or regional.
QUERY = {
    "Veg Thali (Coastal)": "veg thali", "Hyderabadi Chicken Biryani": "hyderabadi chicken biryani",
    "Paneer Tikka Salad": "paneer tikka", "Fruit Custard": "fruit custard dessert", "Peanut Chikki": "chikki",
    "Chocolate Brownie": "chocolate brownie", "Chicken Kathi Roll": "kathi roll", "Veg Hakka Noodles": "hakka noodles",
    "Veg Manchurian": "gobi manchurian", "Chilli Paneer": "chilli paneer", "Schezwan Fried Rice": "schezwan fried rice",
    "Kung Pao Chicken": "kung pao chicken", "Millet Khichdi": "khichdi", "Quinoa Salad": "quinoa salad",
    "Sprouts Chaat": "sprouts chaat", "Rava Upma": "upma", "Medu Vada": "medu vada", "Idli Sambar": "idli sambar",
    "Mysore Masala Dosa": "mysore masala dosa", "Crab Masala": "crab masala", "Prawn Curry": "prawn curry",
    "Fish Fry": "fish fry indian", "Dabeli": "dabeli", "Dal Makhani": "dal makhani", "Jeera Rice": "jeera rice",
    "Egg Biryani": "egg biryani", "Veg Dum Biryani": "vegetable biryani", "Paneer Biryani": "paneer biryani",
}


def base_names() -> list[str]:
    dishes = json.loads((ROOT / "dataset/dishes.json").read_text())
    return sorted({re.sub(r"\s*\((Regular|Large|Special|Combo)\)\s*$", "", d["name"], flags=re.I) for d in dishes})


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def get(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
                return r.read()
        except Exception:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")


def search(query: str) -> dict | None:
    params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6, "gsrlimit": 12,
              "gsrsearch": f"{query} food filetype:bitmap", "prop": "imageinfo", "iiprop": "url|mime|size|extmetadata",
              "iiurlwidth": 640}
    pages = json.loads(get(f"{API}?{urllib.parse.urlencode(params)}")).get("query", {}).get("pages", {})
    for page in sorted(pages.values(), key=lambda p: p.get("index", 0)):
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") == "image/jpeg" and info.get("width", 0) >= 500 and info.get("thumburl"):
            meta = info.get("extmetadata", {})
            clean = lambda k: re.sub(r"<[^>]+>", "", meta.get(k, {}).get("value", ""))
            return {"url": info["thumburl"], "source": info.get("descriptionurl"), "author": clean("Artist"),
                    "license": clean("LicenseShortName"), "title": page["title"]}
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    force = parser.parse_args().force
    OUT.mkdir(parents=True, exist_ok=True)
    credits_path = OUT / "credits.json"
    credits = json.loads(credits_path.read_text()) if credits_path.exists() else {}
    missing = []
    for name in base_names():
        target = OUT / f"{slug(name)}.jpg"
        if target.exists() and not force:
            continue
        found = search(QUERY.get(name, name)) or search(name.split()[-1])
        if not found:
            missing.append(name)
            print("no photo found:", name)
            continue
        target.write_bytes(get(found["url"]))
        credits[slug(name)] = found
        print("saved", target.name, "<-", found["title"])
        time.sleep(0.5)
    credits_path.write_text(json.dumps(credits, indent=2, ensure_ascii=False))
    print(f"\nDone. {len(base_names()) - len(missing)} of {len(base_names())} dish types have photos.")
    if missing:
        print("Add your own <slug>.jpg for:", ", ".join(missing))


if __name__ == "__main__":
    main()
