# StyleSphere — Smart Clothing Brand Management System

A complete fashion e-commerce platform with a customer storefront and an admin
dashboard, built with **Flask + SQLAlchemy + MySQL + Bootstrap 5 + Chart.js**.

## Features

**Storefront (customers)**
- Registration / login, profile & password management
- Homepage with hero banner, categories, featured / new / trending / best-seller collections
- Product catalog with search, category, price-range, size and sort filters + pagination
- Product detail pages with image gallery, size/colour selection, reviews & ratings
- Wishlist, persistent cart, checkout (COD / card demo), order tracking
- Printable invoice (PDF via browser) and CSV invoice download

**Admin dashboard**
- KPI cards: products, customers, orders, revenue, pending orders, low-stock alerts
- Chart.js dashboards: monthly revenue, weekly sales, daily/weekly/monthly analytics
- Category-wise sales, best-selling products, top customers, avg order value
- Downloadable CSV reports (orders, products, revenue)
- Full product & category CRUD with image uploads, variants, visibility flags
- Inventory management with low-stock thresholds and full stock-transaction history
- Order management with status workflow (Pending → Confirmed → Processing → Shipped → Delivered / Cancelled)
- Automatic stock restoration on cancellation / re-deduction on reactivation
- Customer management with search and account blocking

## Project Structure

```
├── run.py                  # Application entry point
├── config.py               # Configuration (DB, uploads, secret)
├── extensions.py           # SQLAlchemy + LoginManager
├── init_db.py              # DB creation + seed data
├── schema.sql              # MySQL schema reference
├── requirements.txt
├── app/
│   ├── models.py           # All 15 database models
│   ├── utils.py            # Auth decorators, uploads, stock adjustments
│   ├── routes/
│   │   ├── auth.py         # Login / register / logout
│   │   ├── shop.py         # Storefront pages
│   │   ├── cart.py         # Cart, wishlist, checkout, invoices
│   │   └── admin.py        # Admin panel & analytics
│   ├── templates/          # Jinja2 templates (store, admin, auth)
│   └── static/             # CSS, JS, uploaded product images
└── scripts/smoke_test.py   # Automated route/flow test
```

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure the database

**MySQL (recommended):**
1. Install MySQL Server (or XAMPP).
2. Copy `.env.example` to `.env` and set `DB_USER`, `DB_PASSWORD`, etc.
3. Remove/comment the `DATABASE_URL` line in `.env`.

**SQLite (quick demo without MySQL):**
The included `.env` already sets `DATABASE_URL=sqlite:///stylesphere.db`,
so the app runs immediately. The full MySQL schema is in `schema.sql` and is
created automatically by SQLAlchemy when you switch.

### 3. Initialize the database

```bash
python init_db.py
```

This creates all tables and seeds:
- **Admin:** `admin@stylesphere.com` / `Admin@123`
- **Demo customer:** `customer@demo.com` / `Customer@123`
- 9 categories and 18 sample products with generated images

(Override admin credentials with `ADMIN_EMAIL` / `ADMIN_PASSWORD` env vars.)

### 4. Run

```bash
python run.py
```

- Storefront: http://localhost:5000
- Admin panel: http://localhost:5000/admin (log in with the admin account)

## Verification

```bash
python scripts\smoke_test.py
```

Runs through every major route plus a complete purchase → invoice → cancel
cycle and prints PASS/FAIL per step.

## Security notes

- Passwords hashed with Werkzeug `generate_password_hash`
- Role-based access control (`admin_required` / `customer_required` decorators)
- Parameterized queries via SQLAlchemy ORM (no raw SQL)
- Upload validation: extension whitelist + random filenames
- Session-based auth via Flask-Login; admin routes return 403 for non-admins
