================================================================
                    STYLESPHERE
   Smart Clothing Brand Management System
================================================================

A complete fashion e-commerce platform with a customer storefront
and a powerful admin dashboard.

Technology Stack
----------------
  Backend    : Python, Flask Framework
  Database   : MySQL (SQLAlchemy ORM)  [SQLite supported for demo]
  Frontend   : HTML5, CSS3, JavaScript, Bootstrap 5
  Charts     : Chart.js
  Auth       : Flask-Login + Werkzeug password hashing
  Forms      : Flask-WTF

User Roles
----------
  ADMIN
    - Secure login and full dashboard access
    - Manage products, categories and inventory
    - Manage customers and orders
    - View sales, revenue and business analytics
    - Generate downloadable CSV reports

  CUSTOMER
    - Register / login, manage profile and password
    - Browse, search and filter products
    - Product details, reviews and ratings
    - Wishlist, shopping cart and checkout
    - Place orders, track order status
    - View purchase history and download invoices

================================================================
FEATURES
================================================================

CUSTOMER WEBSITE
  - Professional homepage with hero banner
  - Featured collections, new arrivals, trending,
    best sellers and category tiles
  - Product search + filters (category, price range,
    size, sort) with pagination
  - Product detail pages: image gallery, size/colour
    selection, specifications, reviews
  - Wishlist and persistent shopping cart
  - Checkout (Cash on Delivery / card demo gateway)
  - Order tracking, printable invoice (PDF via browser)
    and CSV invoice download
  - Contact, About and profile pages

ADMIN DASHBOARD
  - KPI cards: total products, customers, orders,
    revenue, pending orders, low-stock alerts
  - Interactive Chart.js visuals:
      * Monthly revenue chart
      * Weekly sales chart
      * Daily / weekly / monthly analytics
      * Category-wise sales
      * Best-selling products
      * Top customers, average order value
  - Product CRUD with image uploads, variants,
    sizes, colours, pricing and visibility flags
  - Category management
  - Inventory tracking with low-stock thresholds
    and complete stock-transaction history
  - Order management: status workflow
      Pending -> Confirmed -> Processing -> Shipped
      -> Delivered  (or Cancelled)
  - Stock auto-restores on cancellation and
    re-deducts on reactivation
  - Customer management with search and
    account blocking
  - Downloadable CSV reports (orders, products,
    revenue)

================================================================
DATABASE TABLES (15)
================================================================
  users, admins, customers, products, categories,
  product_images, product_variants, inventory,
  orders, order_items, cart, wishlist, payments,
  reviews, stock_transactions

  Full MySQL schema reference: schema.sql

================================================================
PROJECT STRUCTURE
================================================================
  run.py                  Application entry point
  config.py               Configuration (DB, uploads, secret)
  extensions.py           SQLAlchemy + LoginManager setup
  init_db.py              Database creation + seed data
  schema.sql              MySQL schema reference
  requirements.txt        Python dependencies
  .env / .env.example     Environment configuration

  app/
    models.py             All 15 database models
    utils.py              Auth decorators, uploads, stock logic
    routes/
      auth.py             Login / register / logout
      shop.py             Storefront pages
      cart.py             Cart, wishlist, checkout, invoices
      admin.py            Admin panel & analytics
    templates/            Jinja2 templates (store, admin, auth)
    static/               CSS, JS, uploaded product images

  scripts/
    smoke_test.py         Automated route/flow test
    generate_images.py    Generated product/category artwork
    fetch_photos.py       Downloaded real clothing photos

================================================================
SETUP INSTRUCTIONS
================================================================

1. INSTALL DEPENDENCIES
   --------------------
   pip install -r requirements.txt


2. CONFIGURE DATABASE
   ------------------
   MySQL (recommended for final submission):
     a) Install MySQL Server (or XAMPP).
     b) Copy .env.example to .env and set:
          DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, DB_NAME
     c) Remove or comment the DATABASE_URL line in .env.

   SQLite (quick demo, no MySQL needed):
     The included .env already contains:
          DATABASE_URL=sqlite:///stylesphere.db
     The app runs immediately. SQLAlchemy creates the
     schema automatically; switch to MySQL anytime by
     changing .env and re-running init_db.py.


3. INITIALIZE DATABASE
   -------------------
   python init_db.py

   This creates all tables and seeds:
     - Admin account   : admin@stylesphere.com / Admin@123
     - Demo customer   : customer@demo.com / Customer@123
     - 9 categories and 18 sample products with images
       (real photography + generated artwork)

   Override admin credentials with env vars:
     ADMIN_EMAIL, ADMIN_PASSWORD


4. RUN THE APPLICATION
   -------------------
   python run.py

   Storefront : http://localhost:5000
   Admin panel: http://localhost:5000/admin
               (log in with the admin account above)


================================================================
ADDING YOUR OWN IMAGES
================================================================

  Admin panel -> Products -> Add/Edit Product:
    - Main Image        : primary photo on cards/pages
    - Additional Images : gallery on product page
    - Category image    : via Categories -> Add/Edit

  Accepted formats : png, jpg, jpeg, webp, gif (max 8 MB)
  Tip: square or 3:4 portrait photos look best.

================================================================
VERIFICATION
================================================================

  python scripts\smoke_test.py

  Walks through every major route plus a complete
  purchase -> stock decrement -> invoice -> cancel ->
  stock restore cycle. Prints PASS/FAIL per step.
  (All checks pass.)

================================================================
SECURITY
================================================================
  - Passwords hashed with Werkzeug generate_password_hash
  - Role-based access control (admin_required /
    customer_required decorators)
  - Parameterized queries via SQLAlchemy ORM (no raw SQL)
  - Upload validation: extension whitelist + random names
  - Flask-Login session auth; admin routes return 403
    for non-admin users

================================================================
DEMO ACCOUNTS
================================================================
  Admin    : admin@stylesphere.com   / Admin@123
  Customer : customer@demo.com       / Customer@123

================================================================
