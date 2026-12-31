"""Smoke test: exercises main routes + a full purchase flow."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DATABASE_URL", "sqlite:///stylesphere.db")

from app import create_app
from extensions import db
from app.models import Product, Order

app = create_app()
app.app_context().push()
c = app.test_client()

def check(label, resp, expect=(200,)):
    ok = resp.status_code in expect
    print(("PASS" if ok else "FAIL"), resp.status_code, label)
    if not ok:
        print(resp.get_data(as_text=True)[:500])
    return ok

# Public pages
for r in ["/", "/shop", "/shop?category=2&sort=price_asc", "/shop?q=jeans",
          "/product/essential-cotton-tee", "/login", "/register", "/contact", "/about"]:
    check(r, c.get(r))

# Admin login
r = c.post("/login", data={"email": "admin@stylesphere.com", "password": "Admin@123"}, follow_redirects=False)
check("admin login redirect", r, (302,))
for r_ in ["/admin/", "/admin/dashboard", "/admin/products", "/admin/products/add",
           "/admin/categories", "/admin/orders", "/admin/inventory", "/admin/customers", "/admin/analytics",
           "/admin/analytics/export?type=orders", "/admin/analytics/export?type=revenue"]:
    check(r_, c.get(r_))

# Admin create product
r = c.post("/admin/products/add", data={
    "name": "Test Cap", "brand": "StyleSphere", "category_id": "9", "price": "499",
    "discount_price": "", "stock": "10", "sizes": "One Size", "colours": "Black",
    "status": "active", "description": "test"}, follow_redirects=False)
check("admin add product", r, (302,))

# Logout admin, login customer
c.get("/logout")
r = c.post("/login", data={"email": "customer@demo.com", "password": "Customer@123"}, follow_redirects=False)
check("customer login", r, (302,))

prod = Product.query.filter_by(name="Classic Oxford Shirt").first()
check("product detail", c.get(f"/product/{prod.slug}"))

check("add to cart", c.post(f"/cart/add/{prod.id}", data={"quantity": 2, "size": "M", "colour": "Black"}, follow_redirects=False), (302,))
check("cart", c.get("/cart"))
check("wishlist toggle", c.post(f"/wishlist/toggle/{prod.id}", follow_redirects=False), (302,))
check("wishlist", c.get("/wishlist"))
check("checkout GET", c.get("/checkout"))

with app.app_context():
    before = Product.query.get(prod.id).stock

r = c.post("/checkout", data={"shipping_name": "Demo Customer", "shipping_phone": "999",
                              "shipping_address": "12 MG Road", "shipping_city": "Mumbai",
                              "payment_method": "COD"}, follow_redirects=False)
check("place order", r, (302,))

with app.app_context():
    after = Product.query.get(prod.id).stock
    order = Order.query.order_by(Order.id.desc()).first()
    print("stock before/after:", before, after, "| order:", order.order_number if order else None, order.status if order else "")

check("my orders", c.get("/orders"))
if order:
    check("order detail", c.get(f"/orders/{order.order_number}"))
    check("invoice", c.get(f"/orders/{order.order_number}/invoice"))
    check("invoice csv", c.get(f"/orders/{order.order_number}/invoice.csv"))

# review
check("add review", c.post(f"/product/{prod.id}/review", data={"rating": 5, "comment": "Great!"}, follow_redirects=False), (302,))
check("profile", c.get("/profile"))
check("profile update", c.post("/profile", data={"action": "profile", "full_name": "Demo Customer", "phone": "1", "address": "x", "city": "y"}, follow_redirects=False), (302,))

# Admin sees order
c.get("/logout")
c.post("/login", data={"email": "admin@stylesphere.com", "password": "Admin@123"})
if order:
    check("admin order detail", c.get(f"/admin/orders/{order.order_number}"))
    check("cancel order", c.post(f"/admin/orders/{order.order_number}/status", data={"status": "Cancelled"}, follow_redirects=False), (302,))
    with app.app_context():
        print("stock after cancel:", Product.query.get(prod.id).stock)
check("404", c.get("/nonexistent"), (404,))
check("admin forbidden for anon?", app.test_client().get("/admin/"), (302, 403))
print("DONE")
