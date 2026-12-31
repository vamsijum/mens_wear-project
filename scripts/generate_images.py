"""Generate product & category images as flat-vector SVG illustrations.

Each product gets a garment illustration chosen from its name/category
(t-shirt, shirt, jeans, dress, jacket, hoodie, kurti, etc.) rendered in the
product's own colourway. Run:  python scripts/generate_images.py
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL", "sqlite:///stylesphere.db")

from app import create_app
from extensions import db
from app.models import Product, Category, ProductImage
from config import Config

# ---------- colour helpers ----------
COLOR_MAP = {
    "black": "#1c1c1e", "white": "#f4f1ec", "navy": "#1f2a44", "blue": "#3a5f8a",
    "light blue": "#9db8d2", "red": "#a52a2a", "maroon": "#5e1f1f", "green": "#2e5d34",
    "grey": "#6b6b6b", "gray": "#6b6b6b", "brown": "#5d4030", "beige": "#d8c3a0",
    "olive": "#5c5c3a", "teal": "#2f6f6a", "yellow": "#d9a520", "orange": "#c96a1b",
    "charcoal": "#33373b", "light wash": "#7f97ad", "floral": "#b565a7", "blue white": "#3a5f8a",
    "navy white": "#1f2a44", "red white": "#a52a2a", "green orange": "#2e5d34",
}
PALETTES = [
    ("#1a1a1c", "#3a352c"), ("#232f3d", "#4a5a68"), ("#2e1f1f", "#54402f"),
    ("#1f2a26", "#3c5248"), ("#2b2135", "#4d3f5c"), ("#33291d", "#5a4630"),
]


def shade(hex_color, factor):
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    f = lambda v: max(0, min(255, int(v * factor)))
    return f"#{f(r):02x}{f(g):02x}{f(b):02x}"


def pick_color(name, fallback):
    n = name.strip().lower()
    for key in sorted(COLOR_MAP, key=len, reverse=True):
        if key in n:
            return COLOR_MAP[key]
    return fallback


def garment_svg(gtype, main, dark, light, label, bg1="#1a1a1c", bg2="#3a352c"):
    """Return inner SVG markup for a garment centred in an 800x1000 canvas."""
    L = label.upper()[:14]

    def svg_wrap(inner, bg1, bg2):
        return f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000" viewBox="0 0 800 1000">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{bg1}"/><stop offset="1" stop-color="{bg2}"/></linearGradient></defs>
<rect width="800" height="1000" fill="url(#bg)"/>
<ellipse cx="400" cy="640" rx="260" ry="26" fill="#000000" opacity=".18"/>
{inner}
<text x="400" y="880" text-anchor="middle" font-family="Georgia,serif" font-size="30" fill="#ffffff" opacity=".8" letter-spacing="10">{L}</text>
<text x="400" y="920" text-anchor="middle" font-family="Arial" font-size="18" fill="#ffffff" opacity=".45" letter-spacing="8">STYLESPHERE</text>
</svg>"""

    if gtype == "tee":
        inner = f"""
<path d="M300 220 L370 188 Q400 180 430 188 L500 220 L556 268 L508 342 L472 316 L472 600 L328 600 L328 316 L292 342 L244 268 Z" fill="{main}"/>
<path d="M370 188 Q400 226 430 188" fill="none" stroke="{dark}" stroke-width="16" stroke-linecap="round"/>
<path d="M300 220 L340 240 M500 220 L460 240" stroke="{dark}" stroke-width="6" opacity=".4"/>
<rect x="368" y="330" width="64" height="90" rx="8" fill="{light}" opacity=".85"/>
<text x="400" y="388" text-anchor="middle" font-family="Arial" font-size="26" fill="{dark}">SS</text>"""

    elif gtype == "polo":
        inner = f"""
<path d="M300 220 L370 188 Q400 180 430 188 L500 220 L556 268 L508 342 L472 316 L472 600 L328 600 L328 316 L292 342 L244 268 Z" fill="{main}"/>
<path d="M372 186 L400 236 L428 186 L414 176 L400 206 L386 176 Z" fill="{dark}"/>
<rect x="392" y="250" width="16" height="60" fill="{dark}"/>
<circle cx="400" cy="270" r="5" fill="{light}"/><circle cx="400" cy="295" r="5" fill="{light}"/>
<path d="M300 220 L340 240 M500 220 L460 240" stroke="{dark}" stroke-width="6" opacity=".4"/>"""

    elif gtype == "shirt":
        inner = f"""
<path d="M310 225 L378 192 Q400 185 422 192 L490 225 L538 268 L502 340 L470 318 L470 600 L330 600 L330 318 L298 340 L262 268 Z" fill="{main}"/>
<path d="M378 192 L400 250 L422 192 L412 184 L400 212 L388 184 Z" fill="{dark}"/>
<line x1="400" y1="255" x2="400" y2="600" stroke="{dark}" stroke-width="5"/>
<circle cx="400" cy="300" r="6" fill="{light}"/><circle cx="400" cy="340" r="6" fill="{light}"/><circle cx="400" cy="380" r="6" fill="{light}"/>
<circle cx="400" cy="420" r="6" fill="{light}"/><circle cx="400" cy="460" r="6" fill="{light}"/><circle cx="400" cy="500" r="6" fill="{light}"/>
<path d="M330 318 L330 600 M470 318 L470 600" stroke="{dark}" stroke-width="4" opacity=".3"/>"""

    elif gtype == "hoodie":
        inner = f"""
<path d="M300 235 L370 200 Q400 192 430 200 L500 235 L552 280 L506 350 L472 326 L472 600 L328 600 L328 326 L294 350 L248 280 Z" fill="{main}"/>
<path d="M345 195 Q400 140 455 195 Q400 225 345 195 Z" fill="{dark}"/>
<rect x="355" y="250" width="90" height="80" rx="10" fill="{dark}" opacity=".35"/>
<line x1="385" y1="225" x2="380" y2="285" stroke="{light}" stroke-width="6" stroke-linecap="round"/>
<line x1="415" y1="225" x2="420" y2="285" stroke="{light}" stroke-width="6" stroke-linecap="round"/>
<path d="M370 200 Q400 235 430 200" fill="none" stroke="{dark}" stroke-width="14" stroke-linecap="round"/>"""

    elif gtype == "jacket":
        inner = f"""
<path d="M315 235 L260 260 L238 500 L288 505 L310 350 Z" fill="{dark}"/>
<path d="M485 235 L540 260 L562 500 L512 505 L490 350 Z" fill="{dark}"/>
<path d="M315 235 L485 235 L510 600 L455 600 L448 380 L400 360 L352 380 L345 600 L290 600 Z" fill="{main}"/>
<path d="M352 235 L400 300 L448 235 L438 222 L400 268 L362 222 Z" fill="{dark}"/>
<line x1="400" y1="300" x2="400" y2="600" stroke="{dark}" stroke-width="6"/>
<rect x="392" y="380" width="16" height="60" rx="4" fill="{light}"/>"""

    elif gtype == "blazer":
        inner = f"""
<path d="M320 235 L268 262 L248 500 L296 505 L315 355 Z" fill="{main}"/>
<path d="M480 235 L532 262 L552 500 L504 505 L485 355 Z" fill="{main}"/>
<path d="M320 235 L480 235 L502 600 L452 600 L446 390 L400 370 L354 390 L348 600 L298 600 Z" fill="{main}"/>
<path d="M360 235 L400 330 L440 235 L426 218 L400 285 L374 218 Z" fill="{dark}"/>
<path d="M400 330 L400 600" stroke="{dark}" stroke-width="4" opacity=".5"/>
<circle cx="400" cy="420" r="7" fill="{light}"/><circle cx="400" cy="470" r="7" fill="{light}"/>"""

    elif gtype == "jeans":
        inner = f"""
<rect x="305" y="225" width="190" height="60" rx="8" fill="{dark}"/>
<path d="M305 285 L395 285 L390 745 L318 745 Z" fill="{main}"/>
<path d="M405 285 L495 285 L482 745 L410 745 Z" fill="{main}"/>
<path d="M395 285 L405 285 L400 430 L400 430 Z" fill="{dark}" opacity=".25"/>
<line x1="400" y1="285" x2="400" y2="340" stroke="{dark}" stroke-width="5"/>
<path d="M330 320 Q355 350 385 330 M415 330 Q445 350 470 320" fill="none" stroke="{dark}" stroke-width="6" opacity=".4"/>
<line x1="345" y1="450" x2="345" y2="720" stroke="{light}" stroke-width="5" opacity=".35"/>
<line x1="455" y1="450" x2="455" y2="720" stroke="{light}" stroke-width="5" opacity=".35"/>"""

    elif gtype == "jeggings":
        inner = f"""
<rect x="310" y="225" width="180" height="55" rx="8" fill="{dark}"/>
<path d="M310 280 L395 280 L392 700 L338 700 Z" fill="{main}"/>
<path d="M405 280 L490 280 L462 700 L408 700 Z" fill="{main}"/>
<line x1="400" y1="280" x2="400" y2="330" stroke="{dark}" stroke-width="5"/>
<line x1="350" y1="400" x2="350" y2="680" stroke="{light}" stroke-width="4" opacity=".4"/>
<line x1="450" y1="400" x2="450" y2="680" stroke="{light}" stroke-width="4" opacity=".4"/>"""

    elif gtype == "trousers":
        inner = f"""
<rect x="305" y="225" width="190" height="58" rx="8" fill="{dark}"/>
<path d="M305 283 L395 283 L388 740 L320 740 Z" fill="{main}"/>
<path d="M405 283 L495 283 L480 740 L412 740 Z" fill="{main}"/>
<line x1="400" y1="283" x2="400" y2="335" stroke="{dark}" stroke-width="5"/>
<path d="M330 320 Q355 345 382 320 M418 320 Q445 345 470 320" fill="none" stroke="{dark}" stroke-width="5" opacity=".35"/>
<line x1="348" y1="430" x2="348" y2="715" stroke="{light}" stroke-width="5" opacity=".3"/>
<line x1="452" y1="430" x2="452" y2="715" stroke="{light}" stroke-width="5" opacity=".3"/>"""

    elif gtype == "overalls":
        inner = f"""
<path d="M350 225 L400 260 L450 225 L455 250 L345 250 Z" fill="{dark}"/>
<line x1="365" y1="240" x2="360" y2="285" stroke="{dark}" stroke-width="10"/>
<line x1="435" y1="240" x2="440" y2="285" stroke="{dark}" stroke-width="10"/>
<rect x="335" y="285" width="130" height="130" rx="10" fill="{main}"/>
<rect x="380" y="315" width="40" height="55" rx="6" fill="{dark}"/>
<path d="M305 415 L395 415 L390 745 L318 745 Z" fill="{main}"/>
<path d="M405 415 L495 415 L482 745 L410 745 Z" fill="{main}"/>
<line x1="348" y1="460" x2="348" y2="720" stroke="{light}" stroke-width="4" opacity=".4"/>
<line x1="452" y1="460" x2="452" y2="720" stroke="{light}" stroke-width="4" opacity=".4"/>"""

    elif gtype == "dress":
        inner = f"""
<path d="M345 210 L385 210 L375 270 L425 270 L415 210 L455 210 L485 280 L462 320 L455 640 L345 640 L338 320 L315 280 Z" fill="{main}"/>
<path d="M345 210 Q365 230 385 210 M415 210 Q435 230 455 210" fill="none" stroke="{dark}" stroke-width="10"/>
<path d="M338 320 Q400 360 462 320" fill="none" stroke="{dark}" stroke-width="8" opacity=".5"/>
<path d="M360 400 L440 400 M350 480 L450 480 M345 560 L455 560" stroke="{light}" stroke-width="5" opacity=".35"/>
<circle cx="400" cy="350" r="10" fill="{light}"/>"""

    elif gtype == "skirt":
        inner = f"""
<rect x="315" y="215" width="170" height="55" rx="8" fill="{dark}"/>
<path d="M325 270 L475 270 L535 660 L265 660 Z" fill="{main}"/>
<path d="M360 270 L340 660 M400 270 L400 660 M440 270 L460 660" stroke="{dark}" stroke-width="6" opacity=".35"/>
<rect x="315" y="640" width="170" height="24" fill="{dark}"/>"""

    elif gtype == "kurti":
        inner = f"""
<path d="M350 220 L450 220 L470 300 L448 330 L445 660 Q400 690 355 660 L352 330 L330 300 Z" fill="{main}"/>
<path d="M350 220 Q400 260 450 220 L450 245 Q400 285 350 245 Z" fill="{dark}"/>
<path d="M350 220 L315 245 L325 370 L352 350 Z" fill="{main}"/>
<path d="M450 220 L485 245 L475 370 L448 350 Z" fill="{main}"/>
<line x1="400" y1="300" x2="400" y2="660" stroke="{dark}" stroke-width="5" opacity=".4"/>
<circle cx="400" cy="400" r="8" fill="{light}"/><circle cx="400" cy="470" r="8" fill="{light}"/>"""

    elif gtype == "scarf":
        inner = f"""
<path d="M270 380 Q400 290 530 380 L512 470 Q400 395 288 470 Z" fill="{main}"/>
<path d="M288 470 Q400 395 512 470 L505 510 Q400 440 295 510 Z" fill="{dark}"/>
<line x1="300" y1="505" x2="295" y2="580" stroke="{main}" stroke-width="14" stroke-linecap="round"/>
<line x1="330" y1="508" x2="328" y2="590" stroke="{main}" stroke-width="14" stroke-linecap="round"/>
<line x1="360" y1="510" x2="360" y2="600" stroke="{main}" stroke-width="14" stroke-linecap="round"/>
<line x1="500" y1="505" x2="505" y2="580" stroke="{main}" stroke-width="14" stroke-linecap="round"/>
<line x1="470" y1="508" x2="472" y2="590" stroke="{main}" stroke-width="14" stroke-linecap="round"/>
<line x1="440" y1="510" x2="440" y2="600" stroke="{main}" stroke-width="14" stroke-linecap="round"/>"""

    elif gtype == "belt":
        inner = f"""
<rect x="240" y="390" width="320" height="95" rx="14" fill="{main}"/>
<rect x="240" y="390" width="320" height="20" rx="10" fill="{dark}" opacity=".4"/>
<rect x="370" y="400" width="60" height="75" rx="8" fill="none" stroke="{light}" stroke-width="10"/>
<rect x="560" y="415" width="30" height="45" rx="6" fill="{light}"/>
<circle cx="290" cy="437" r="8" fill="{light}"/><circle cx="340" cy="437" r="8" fill="{light}"/>
<circle cx="450" cy="437" r="8" fill="{light}"/><circle cx="500" cy="437" r="8" fill="{light}"/>"""

    elif gtype == "cap":
        inner = f"""
<path d="M280 430 Q280 300 400 300 Q520 300 520 430 Z" fill="{main}"/>
<path d="M400 300 Q520 300 520 430 L480 430 Q490 340 400 340 Q310 340 320 430 Z" fill="{dark}" opacity=".5"/>
<path d="M255 430 Q400 400 545 430 L560 470 Q400 445 240 470 Z" fill="{dark}"/>
<circle cx="400" cy="305" r="14" fill="{dark}"/>"""

    else:  # generic / hanger
        inner = f"""
<path d="M400 280 Q400 240 445 235" fill="none" stroke="{dark}" stroke-width="10" stroke-linecap="round"/>
<path d="M300 300 L500 300 L530 560 L455 560 L450 380 L350 380 L345 560 L270 560 Z" fill="{main}"/>
<path d="M300 300 Q400 360 500 300" fill="none" stroke="{dark}" stroke-width="8" opacity=".4"/>"""

    return svg_wrap(inner, bg1, bg2)


def choose_type(p):
    name = p.name.lower()
    rules = [
        ("hoodie", "hoodie"), ("blazer", "blazer"), ("biker", "jacket"),
        ("jacket", "jacket"), ("jeans", "jeans"), ("jeggings", "jeggings"),
        ("trousers", "trousers"), ("chino", "trousers"), ("overalls", "overalls"),
        ("dress", "dress"), ("skirt", "skirt"), ("kurti", "kurti"),
        ("scarf", "scarf"), ("belt", "belt"), ("cap", "cap"),
        ("polo", "polo"), ("t-shirt", "tee"), ("tee", "tee"), ("shirt", "shirt"),
    ]
    for key, gtype in rules:
        if key in name:
            return gtype
    cat = (p.category.name if p.category else "").lower()
    return {"t-shirts": "tee", "shirts": "shirt", "jeans": "jeans", "dresses": "dress",
            "jackets": "jacket", "women": "dress", "kids": "tee", "men": "shirt",
            "accessories": "scarf"}.get(cat, "generic")


def main():
    app = create_app()
    with app.app_context():
        products = Product.query.all()
        for idx, p in enumerate(products):
            gtype = choose_type(p)
            bg1, bg2 = PALETTES[idx % len(PALETTES)]
            cols = [c.strip() for c in (p.colours or "").split(",") if c.strip()]
            main = pick_color(cols[0] if cols else "", shade(bg2, 1.6))
            dark = shade(main, 0.62)
            light = shade(main, 1.35)
            if main.lower() == "#f4f1ec":
                dark, light = "#cfc8bc", "#ffffff"
            fname = f"art_{p.slug}.svg"
            path = os.path.join(Config.UPLOAD_FOLDER, fname)
            with open(path, "w", encoding="utf-8") as f:
                f.write(garment_svg(gtype, main, dark, light, p.name, bg1, bg2))
            # clean old gallery images
            for img in p.images.all():
                old = os.path.join(Config.UPLOAD_FOLDER, img.filename)
                if os.path.exists(old) and img.filename != fname:
                    try:
                        os.remove(old)
                    except OSError:
                        pass
                db.session.delete(img)
            p.image = fname
            db.session.add(ProductImage(product_id=p.id, filename=fname))
            print("product:", p.name, "->", gtype, main)

        cat_types = {"Men": "shirt", "Women": "dress", "Kids": "tee", "Shirts": "shirt",
                     "T-Shirts": "tee", "Jeans": "jeans", "Dresses": "dress",
                     "Jackets": "jacket", "Accessories": "scarf"}
        cat_dir = os.path.join(Config.UPLOAD_FOLDER, "categories")
        os.makedirs(cat_dir, exist_ok=True)
        for c in Category.query.all():
            gtype = cat_types.get(c.name, "generic")
            fname = f"cat_{c.slug}.svg"
            main = pick_color("navy", "#3a5f8a")
            with open(os.path.join(cat_dir, fname), "w", encoding="utf-8") as f:
                f.write(garment_svg(gtype, main, shade(main, 0.62), shade(main, 1.35), c.name,
                                    "#232f3d", "#4a5a68"))
            c.image = fname
            print("category:", c.name, "->", gtype)

        db.session.commit()
        print("Done — images generated.")


if __name__ == "__main__":
    main()
