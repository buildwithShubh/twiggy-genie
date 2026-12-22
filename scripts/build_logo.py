"""Generate the Twiggy Genie brand files (SVG with outlined text, and PNG exports).

    python scripts/build_logo.py

Needs: pip install fonttools brotli playwright, and `npm install` in frontend/ (for the font files).
Output goes to frontend/public/brand/.
"""
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONTS = ROOT / "frontend/node_modules/@fontsource"
OUT = ROOT / "frontend/public/brand"
NAVY, GOLD, WHITE, MUTED_LIGHT, MUTED_DARK = "#0a1630", "#b8945a", "#ffffff", "#6e7587", "#aab3c8"


def mark(ring: str, body: str, spark: str) -> str:
    """A serving cloche with a genie sparkle above it, inside a ring. 64x64 box."""
    return (f'<circle cx="32" cy="32" r="30" fill="none" stroke="{ring}" stroke-width="2"/>'
            f'<path d="M17 42A15 15 0 0 1 47 42Z" fill="{body}"/>'
            f'<rect x="13" y="45" width="38" height="3.2" rx="1.6" fill="{body}"/>'
            f'<path d="M32 8.5L34.1 13.9L39.5 16L34.1 18.1L32 23.5L29.9 18.1L24.5 16L29.9 13.9Z" fill="{spark}"/>')


def outline(text: str, font_path: Path, size: float, x: float, y: float, fill: str, tracking: float = 0) -> tuple[str, float]:
    font = TTFont(font_path)
    cmap, glyphs, scale = font.getBestCmap(), font.getGlyphSet(), size / font["head"].unitsPerEm
    paths, cursor = [], x
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(glyphs, lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, cursor, y)))
        if pen.getCommands():
            paths.append(pen.getCommands())
        cursor += font["hmtx"][name][0] * scale + tracking
    return f'<path fill="{fill}" d="{"".join(paths)}"/>', cursor - tracking - x


def horizontal(dark: bool) -> str:
    serif = FONTS / "playfair-display/files/playfair-display-latin-600-normal.woff2"
    sans = FONTS / "inter/files/inter-latin-600-normal.woff2"
    word_a, word_b = (WHITE if dark else NAVY), GOLD
    a, wa = outline("Twiggy ", serif, 31, 78, 35, word_a)
    b, wb = outline("Genie", serif, 31, 78 + wa, 35, word_b)
    tag, wt = outline("FOOD, ORDERED BY CONVERSATION", sans, 7.6, 79, 51, MUTED_DARK if dark else MUTED_LIGHT, tracking=1.9)
    width = round(78 + max(wa + wb, wt) + 4)
    m = mark(GOLD, GOLD, WHITE) if dark else mark(NAVY, NAVY, GOLD)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 64" width="{width * 2}" height="128" '
            f'role="img" aria-label="Twiggy Genie">{m}{a}{b}{tag}</svg>')


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    wrap = lambda inner, bg="": (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="512" height="512" '
                                 f'role="img" aria-label="Twiggy Genie">{bg}{inner}</svg>')
    files = {
        "logo-light.svg": horizontal(False),            # for white / ivory backgrounds
        "logo-dark.svg": horizontal(True),              # for navy backgrounds
        "mark-light.svg": wrap(mark(NAVY, NAVY, GOLD)),
        "mark-dark.svg": wrap(mark(GOLD, GOLD, WHITE)),
        # Square app icon / favicon: navy tile, gold mark.
        "favicon.svg": wrap(f'<g transform="translate(6.4 6.4) scale(.8)">{mark(GOLD, GOLD, WHITE)}</g>',
                            f'<rect width="64" height="64" rx="14" fill="{NAVY}"/>'),
    }
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print("wrote", name)

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for name, size in [("logo-light", (1200, None)), ("logo-dark", (1200, None)), ("mark-light", (512, 512)),
                           ("mark-dark", (512, 512)), ("favicon", (512, 512)), ("apple-touch-icon", (180, 180))]:
            src = "favicon" if name == "apple-touch-icon" else name
            svg = (OUT / f"{src}.svg").read_text()
            page = browser.new_page(device_scale_factor=1)
            page.set_content(f'<body style="margin:0;background:transparent">{svg}</body>')
            el = page.locator("svg")
            el.evaluate(f"e => {{ e.setAttribute('width','{size[0]}'); e.setAttribute('height','{size[1] or ''}'); "
                        f"if (!{size[1] or 0}) e.removeAttribute('height'); }}")
            box = el.bounding_box()
            page.set_viewport_size({"width": int(box["width"]), "height": int(box["height"])})
            page.screenshot(path=str(OUT / f"{name}.png"), omit_background=True, clip={"x": 0, "y": 0, "width": box["width"], "height": box["height"]})
            print("wrote", name + ".png")
        browser.close()


if __name__ == "__main__":
    main()
