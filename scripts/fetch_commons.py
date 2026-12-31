"""Fetch remaining product photos from Wikimedia Commons and assign
category images from already-downloaded product photos."""
import json
import os
import shutil
import sys
import urllib.request
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL", "sqlite:///stylesphere.db")

from app import create_app
from extensions import db
from app.models import Product, Category, ProductImage
from config import Config

UA = {"User-Agent": "StyleSphere/1.0 (educational project; contact: local)"}
API = "https://commons.wikimedia.org/w/api.php"

SEARCHES = {
    "Pleated Midi Skirt": ["pleated skirt women", "women skirt fashion"],
    "Kids Denim Overalls": ["denim overalls", "kids overalls clothing"],
    "Wool Blend Scarf": ["wool scarf", "fashion scarf"],
    "Leather Belt": ["leather belt", "belt accessory"],
    "Striped Polo T-Shirt": ["polo shirt men", "polo shirt clothing"],
    "Stretchable Jeggings": ["jeggings", "women leggings fashion"],
}

# category -> source product photo to reuse
CAT_SOURCE = {
    "Men": "photo_mens-formal-blazer.jpg",
    "Women": "photo_floral-summer-dress.jpg",
    "Kids": "photo_kids-dino-t-shirt.jpg",
    "Shirts": "photo_classic-oxford-shirt.jpg",
    "T-Shirts": "photo_essential-cotton-tee.jpg",
    "Jeans": "photo_slim-fit-denim-jeans.jpg",
    "Dresses": "photo_floral-summer-dress.jpg",
    "Jackets": "photo_leather-biker-jacket.jpg",
    "Accessories": "photo_leather-belt.jpg",
}


def commons_search(terms):
    for q in terms:
        params = {
            "action": "query", "generator": "search", "gsrsearch": q,
            "gsrnamespace": "6", "gsrlimit": "12", "prop": "imageinfo",
            "iiprop": "url|size|mime", "format": "json",
        }
        url = API + "?" + urllib.parse.urlencode(params)
        try:
            req = urllib.request.Request(url, headers=UA)
            data = json.loads(urllib.request.urlopen(req, timeout=25).read())
            pages = (data.get("query") or {}).get("pages", {})
            cands = []
            for pg in pages.values():
                for ii in pg.get("imageinfo", []):
                    u = ii.get("url", "").split("?")[0]
                    if ii.get("mime") in ("image/jpeg", "image/png") and ii.get("width", 0) >= 500:
                        cands.append(u)
            if cands:
                return cands
        except Exception as e:
            print("  api fail", q, e)
    return []


def download(url, dest):
    try:
        req = urllib.request.Request(url, headers=UA)
        data = urllib.request.urlopen(req, timeout=40).read()
        if len(data) < 8000:
            return False
        with open(dest, "wb") as f:
            f.write(data)
        return True
    except Exception as e:
        print("  dl fail", url[:70], e)
        return False


def main():
    app = create_app()
    with app.app_context():
        for p in Product.query.all():
            if p.image and p.image.startswith("photo_"):
                continue
            terms = SEARCHES.get(p.name)
            if not terms:
                continue
            got = None
            for u in commons_search(terms):
                ext = ".png" if u.lower().endswith(".png") else ".jpg"
                dest = os.path.join(Config.UPLOAD_FOLDER, f"photo_{p.slug}{ext}")
                if download(u, dest):
                    got = f"photo_{p.slug}{ext}"
                    break
            if got:
                for img in p.images.all():
                    old = os.path.join(Config.UPLOAD_FOLDER, img.filename)
                    if os.path.exists(old):
                        try:
                            os.remove(old)
                        except OSError:
                            pass
                    db.session.delete(img)
                p.image = got
                db.session.add(ProductImage(product_id=p.id, filename=got))
                print("OK", p.name, "->", got)
            else:
                print("MISS", p.name)

        # categories: copy a relevant downloaded product photo
        cat_dir = os.path.join(Config.UPLOAD_FOLDER, "categories")
        os.makedirs(cat_dir, exist_ok=True)
        for c in Category.query.all():
            src_name = CAT_SOURCE.get(c.name)
            if not src_name:
                continue
            src = os.path.join(Config.UPLOAD_FOLDER, src_name)
            if not os.path.exists(src):
                print("  missing src for", c.name, src_name)
                continue
            ext = os.path.splitext(src_name)[1]
            dest = os.path.join(cat_dir, f"cat_{c.slug}{ext}")
            shutil.copyfile(src, dest)
            c.image = f"cat_{c.slug}{ext}"
            print("cat:", c.name, "->", f"cat_{c.slug}{ext}")

        db.session.commit()
        print("Done.")


if __name__ == "__main__":
    main()
