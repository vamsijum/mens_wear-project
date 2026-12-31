"""Initialize the StyleSphere database.

MySQL (default):
    python init_db.py

SQLite (quick local smoke test):
    set DATABASE_URL=sqlite:///stylesphere.db   (Windows)
    export DATABASE_URL=sqlite:///stylesphere.db (Linux/Mac)
    python init_db.py --sqlite

Admin account defaults: admin@stylesphere.com / Admin@123
Override with env vars ADMIN_EMAIL / ADMIN_PASSWORD.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pymysql
from sqlalchemy import create_engine, text
from config import Config
from extensions import db
from app import create_app
from app.models import (User, Customer, Admin, Category, Product, Inventory,
                        StockTransaction, ProductImage)
from app.utils import unique_slug

ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@stylesphere.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@123")

CATEGORIES = [
    ("Men", "Men's clothing — shirts, t-shirts, jeans and more"),
    ("Women", "Women's ethnic and western wear"),
    ("Kids", "Comfortable clothing for kids"),
    ("Shirts", "Formal and casual shirts"),
    ("T-Shirts", "Everyday cotton tees"),
    ("Jeans", "Denim jeans for everyone"),
    ("Dresses", "Elegant dresses for women"),
    ("Jackets", "Jackets, blazers and outerwear"),
    ("Accessories", "Belts, caps, wallets and more"),
]

# (name, category, brand, price, discount, sizes, colours, stock, flags...)
PRODUCTS = [
    ("Classic Oxford Shirt", "Shirts", "StyleSphere", 1499, 1199, "S,M,L,XL,XXL", "White,Light Blue,Black", 25, dict(is_featured=True, is_bestseller=True)),
    ("Essential Cotton Tee", "T-Shirts", "StyleSphere", 599, 499, "S,M,L,XL,XXL", "Black,White,Navy,Grey", 60, dict(is_featured=True, is_new=True)),
    ("Slim Fit Denim Jeans", "Jeans", "DenimCo", 1999, 1599, "28,30,32,34,36", "Blue,Black,Light Wash", 30, dict(is_bestseller=True)),
    ("Floral Summer Dress", "Dresses", "StyleSphere", 1799, 1399, "S,M,L,XL", "Red,Blue,Yellow", 18, dict(is_featured=True, is_new=True)),
    ("Leather Biker Jacket", "Jackets", "RiderCo", 4999, 3999, "S,M,L,XL", "Black,Brown", 12, dict(is_trending=True)),
    ("Kids Dino T-Shirt", "Kids", "StyleSphere", 449, None, "2-3Y,4-5Y,6-7Y,8-9Y", "Green,Orange", 40, dict(is_new=True)),
    ("Men's Formal Blazer", "Jackets", "StyleSphere", 3499, 2799, "S,M,L,XL,XXL", "Navy,Charcoal", 15, dict(is_featured=True)),
    ("Women's Kurti Set", "Women", "StyleSphere", 1299, 999, "S,M,L,XL", "Maroon,Teal,Beige", 22, dict(is_trending=True)),
    ("Oversized Hoodie", "T-Shirts", "UrbanCo", 1299, None, "S,M,L,XL,XXL", "Grey,Black,Navy", 35, dict(is_bestseller=True)),
    ("Chino Trousers", "Men", "StyleSphere", 1499, 1199, "28,30,32,34,36", "Beige,Olive,Navy", 20, dict()),
    ("Pleated Midi Skirt", "Women", "StyleSphere", 999, 799, "S,M,L", "Black,White,Floral", 16, dict(is_new=True)),
    ("Kids Denim Overalls", "Kids", "StyleSphere", 799, None, "2-3Y,4-5Y,6-7Y", "Blue", 25, dict()),
    ("Graphic Print Tee", "T-Shirts", "UrbanCo", 699, 549, "S,M,L,XL", "White,Black", 45, dict(is_trending=True)),
    ("Wool Blend Scarf", "Accessories", "StyleSphere", 699, None, "One Size", "Grey,Beige,Black", 30, dict()),
    ("Leather Belt", "Accessories", "StyleSphere", 899, 699, "S,M,L,XL", "Brown,Black", 28, dict()),
    ("Party Wear Shirt", "Shirts", "StyleSphere", 1899, 1499, "S,M,L,XL", "Black,Maroon", 14, dict(is_featured=True)),
    ("Striped Polo T-Shirt", "T-Shirts", "StyleSphere", 799, None, "S,M,L,XL,XXL", "Navy White,Red White", 32, dict(is_new=True)),
    ("Stretchable Jeggings", "Women", "StyleSphere", 899, 699, "XS,S,M,L,XL", "Black,Navy,Olive", 24, dict(is_bestseller=True)),
]


def ensure_database():
    """Create the MySQL database if it does not exist."""
    if os.environ.get("DATABASE_URL", "").startswith("sqlite"):
        return
    conn = pymysql.connect(host=Config.DB_HOST, port=int(Config.DB_PORT),
                           user=Config.DB_USER, password=Config.DB_PASSWORD)
    with conn.cursor() as cur:
        cur.execute(f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.close()
    print(f"Database '{Config.DB_NAME}' ready.")


def make_svg(path, title, c1, c2):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="1000" viewBox="0 0 800 1000">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{c1}"/><stop offset="1" stop-color="{c2}"/></linearGradient></defs>
<rect width="800" height="1000" fill="url(#g)"/>
<circle cx="400" cy="430" r="150" fill="none" stroke="#ffffff" stroke-width="2" opacity=".5"/>
<text x="400" y="470" text-anchor="middle" font-family="Georgia,serif" font-size="64" fill="#ffffff" opacity=".85">{title[:2].upper()}</text>
<text x="400" y="880" text-anchor="middle" font-family="Arial" font-size="24" fill="#ffffff" opacity=".6" letter-spacing="6">STYLESPHERE</text>
</svg>"""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


def seed():
    # Admin
    if not User.query.filter_by(email=ADMIN_EMAIL).first():
        admin_user = User(email=ADMIN_EMAIL, role="admin")
        admin_user.set_password(ADMIN_PASSWORD)
        db.session.add(admin_user)
        db.session.flush()
        db.session.add(Admin(user_id=admin_user.id, full_name="Store Admin"))
        print(f"Admin created: {ADMIN_EMAIL} / {ADMIN_PASSWORD}")

    # Categories
    cat_map = {}
    for name, desc in CATEGORIES:
        cat = Category.query.filter_by(name=name).first()
        if not cat:
            cat = Category(name=name, slug=unique_slug(Category, name), description=desc)
            db.session.add(cat)
            db.session.flush()
        cat_map[name] = cat.id

    # Sample customer
    if not User.query.filter_by(email="customer@demo.com").first():
        cu = User(email="customer@demo.com", role="customer")
        cu.set_password("Customer@123")
        db.session.add(cu)
        db.session.flush()
        db.session.add(Customer(user_id=cu.id, full_name="Demo Customer",
                                phone="9876543210", address="12 MG Road", city="Mumbai"))
        print("Demo customer: customer@demo.com / Customer@123")

    # Products
    palette = [("#1c1c1e", "#4a3f33"), ("#2b3a4a", "#b08d57"), ("#3d2b2b", "#6b4f3a"),
               ("#243447", "#5b7a8c"), ("#33261f", "#8c6a4f")]
    upload_dir = os.path.join(Config.UPLOAD_FOLDER)
    for idx, (name, cat_name, brand, price, disc, sizes, colours, stock, flags) in enumerate(PRODUCTS):
        if Product.query.filter_by(name=name).first():
            continue
        p = Product(name=name, slug=unique_slug(Product, name), description=f"{name} — premium quality from {brand}.",
                    category_id=cat_map[cat_name], brand=brand, price=price,
                    discount_price=disc, sizes=sizes, colours=colours, stock=stock,
                    status="active", **flags)
        db.session.add(p)
        db.session.flush()
        fname = f"seed_{idx+1}.svg"
        c1, c2 = palette[idx % len(palette)]
        make_svg(os.path.join(upload_dir, fname), name, c1, c2)
        p.image = fname
        db.session.add(ProductImage(product_id=p.id, filename=fname))
        db.session.add(Inventory(product_id=p.id, quantity=stock,
                                 low_stock_threshold=Config.LOW_STOCK_THRESHOLD))
        db.session.add(StockTransaction(product_id=p.id, change=stock,
                                       reason="restock", note="Seed data"))

    # Mark some as new/trending already via flags. Commit.
    db.session.commit()
    print(f"Seeded {len(PRODUCTS)} products, {len(CATEGORIES)} categories.")


def main():
    if "--sqlite" in sys.argv or os.environ.get("DATABASE_URL", "").startswith("sqlite"):
        print("Using DATABASE_URL:", Config.SQLALCHEMY_DATABASE_URI)
    else:
        ensure_database()
    app = create_app()
    with app.app_context():
        db.create_all()
        seed()
    print("Done! Run: python run.py")


if __name__ == "__main__":
    main()
