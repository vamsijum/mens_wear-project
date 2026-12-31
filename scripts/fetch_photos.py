"""Fetch real clothing photos (Openverse/Flickr, CC-licensed) and assign them
to products & categories based on garment type. Run: python scripts/fetch_photos.py
"""
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL", "sqlite:///stylesphere.db")

from app import create_app
from extensions import db
from app.models import Product, Category, ProductImage
from config import Config
from scripts.generate_images import choose_type  # reuse garment classifier

QUERIES = {
    "tee": "t-shirt clothing product",
    "polo": "polo shirt clothing",
    "shirt": "men dress shirt fashion",
    "hoodie": "hoodie clothing fashion",
    "jacket": "leather jacket fashion",
    "blazer": "men blazer suit fashion",
    "jeans": "blue jeans denim",
    "jeggings": "jeggings leggings fashion",
    "trousers": "men trousers pants fashion",
    "overalls": "denim overalls clothing",
    "dress": "women dress fashion",
    "skirt": "women pleated skirt fashion",
    "kurti": "indian kurti ethnic wear",
    "scarf": "fashion scarf clothing",
    "belt": "leather belt accessory",
    "cap": "baseball cap headwear",
    "generic": "clothing fashion",
}

CAT_QUERIES = {
    "Men": "men clothing fashion", "Women": "women clothing fashion",
    "Kids": "kids clothing fashion", "Shirts": "dress shirt men",
    "T-Shirts": "t-shirt clothing", "Jeans": "jeans denim",
    "Dresses": "women dress", "Jackets": "jacket clothing",
    "Accessories": "fashion accessories clothing",
}

UA = {"User-Agent": "StyleSphere/1.0 (educational project)"}
_pool = {}
_pool_idx = {}


def search(query, n=12):
    key = query
    if key in _pool:
        return _pool[key]
    url = ("https://api.openverse.org/v1/images/?q=" +
           urllib.parse.quote(query) + f"&page_size={n}&license_type=all")
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        _pool[key] = [x["url"] for x in data.get("results", []) if x.get("url")]
    except Exception as e:
        print("  search failed:", query, e)
        _pool[key] = []
    time.sleep(0.4)
    return _pool[key]


def download(url, dest):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r, open(dest, "wb") as f:
            f.write(r.read())
        return os.path.getsize(dest) > 5000
    except Exception as e:
        print("  download failed:", url[:80], e)
        return False


def next_image(gtype, dest_noext):
    """Download next unused image for garment type; returns filename or None."""
    urls = search(QUERIES.get(gtype, QUERIES["generic"]))
    i = _pool_idx.get(gtype, 0)
    tried = 0
    while tried < len(urls):
        url = urls[i % len(urls)]
        _pool_idx[gtype] = i + 1
        tried += 1
        ext = ".jpg"
        if ".png" in url.lower():
            ext = ".png"
        elif ".webp" in url.lower():
            ext = ".webp"
        dest = dest_noext + ext
        if download(url, dest):
            return os.path.basename(dest)
        i += 1
    return None


def main():
    app = create_app()
    with app.app_context():
        # Products
        for p in Product.query.all():
            gtype = choose_type(p)
            dest = os.path.join(Config.UPLOAD_FOLDER, f"photo_{p.slug}")
            fname = next_image(gtype, dest)
            if not fname:
                print("  no image for", p.name)
                continue
            # remove old generated svg gallery images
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
            print("product:", p.name, "->", fname)

        # Categories
        cat_dir = os.path.join(Config.UPLOAD_FOLDER, "categories")
        os.makedirs(cat_dir, exist_ok=True)
        for c in Category.query.all():
            q = CAT_QUERIES.get(c.name, "clothing fashion")
            urls = search(q)
            fname = None
            for url in urls[:6]:
                ext = ".jpg"
                if ".png" in url.lower():
                    ext = ".png"
                dest = os.path.join(cat_dir, f"cat_{c.slug}{ext}")
                if download(url, dest):
                    fname = f"cat_{c.slug}{ext}"
                    break
            if fname:
                c.image = fname
                print("category:", c.name, "->", fname)

        db.session.commit()
        print("Done — photos assigned.")


if __name__ == "__main__":
    main()
