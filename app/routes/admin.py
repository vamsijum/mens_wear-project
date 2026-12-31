import io
import csv
import os
import uuid
from datetime import datetime, timedelta
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, send_file, jsonify)
from flask_login import login_required, current_user
from sqlalchemy import func, or_
from extensions import db
from app.models import (User, Customer, Product, Category, ProductImage,
                        ProductVariant, Inventory, Order, OrderItem,
                        Payment, Cart, Wishlist, Review, StockTransaction)
from app.utils import admin_required, unique_slug, save_upload, image_url, adjust_stock
from config import Config

bp = Blueprint("admin", __name__, url_prefix="/admin")

ORDER_STATUSES = ["Pending", "Confirmed", "Processing", "Shipped", "Delivered", "Cancelled"]


# ---------------- Dashboard ----------------

@bp.route("/")
@bp.route("/dashboard")
@admin_required
def dashboard():
    total_products = Product.query.count()
    total_customers = Customer.query.count()
    total_orders = Order.query.count()
    total_revenue = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
        Order.status != "Cancelled").scalar()
    pending_orders = Order.query.filter_by(status="Pending").count()
    low_stock = Product.query.filter(Product.stock <= Config.LOW_STOCK_THRESHOLD,
                                     Product.status == "active").order_by(Product.stock).limit(8).all()

    now = datetime.utcnow()
    monthly = []
    for i in range(11, -1, -1):
        m = now.month - i
        y = now.year
        while m <= 0:
            m += 12
            y -= 1
        start = datetime(y, m, 1)
        end = datetime(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
        rev = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
            Order.created_at >= start, Order.created_at < end,
            Order.status != "Cancelled").scalar()
        monthly.append({"label": start.strftime("%b %y"), "revenue": float(rev)})

    weekly = []
    for i in range(6, -1, -1):
        d = (now - timedelta(days=i)).date()
        start = datetime.combine(d, datetime.min.time())
        end = start + timedelta(days=1)
        rev = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
            Order.created_at >= start, Order.created_at < end,
            Order.status != "Cancelled").scalar()
        cnt = Order.query.filter(Order.created_at >= start, Order.created_at < end,
                                 Order.status != "Cancelled").count()
        weekly.append({"label": d.strftime("%a"), "revenue": float(rev), "orders": cnt})

    best = db.session.query(OrderItem.product_name, func.sum(OrderItem.quantity).label("qty"),
                            func.sum(OrderItem.quantity * OrderItem.price).label("rev")) \
        .join(Order).filter(Order.status != "Cancelled") \
        .group_by(OrderItem.product_name).order_by(func.sum(OrderItem.quantity).desc()).limit(5).all()

    recent = Order.query.order_by(Order.created_at.desc()).limit(8).all()
    return render_template("admin/dashboard.html",
                           total_products=total_products, total_customers=total_customers,
                           total_orders=total_orders, total_revenue=float(total_revenue),
                           pending_orders=pending_orders, low_stock=low_stock,
                           monthly=monthly, weekly=weekly, best=best, recent=recent)


# ---------------- Analytics ----------------

@bp.route("/analytics")
@admin_required
def analytics():
    now = datetime.utcnow()

    def revenue_between(start, end):
        return float(db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
            Order.created_at >= start, Order.created_at < end,
            Order.status != "Cancelled").scalar() or 0)

    daily = []
    for i in range(29, -1, -1):
        d = (now - timedelta(days=i)).date()
        s = datetime.combine(d, datetime.min.time())
        e = s + timedelta(days=1)
        daily.append({"label": d.strftime("%d %b"), "revenue": revenue_between(s, e)})

    weekly = []
    for i in range(11, -1, -1):
        s = datetime.combine((now - timedelta(weeks=i)).date() - timedelta(days=(now - timedelta(weeks=i)).weekday()), datetime.min.time())
        e = s + timedelta(weeks=1)
        weekly.append({"label": s.strftime("%d %b"), "revenue": revenue_between(s, e)})

    monthly = []
    for i in range(11, -1, -1):
        m = now.month - i
        y = now.year
        while m <= 0:
            m += 12
            y -= 1
        s = datetime(y, m, 1)
        e = datetime(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
        monthly.append({"label": s.strftime("%b %y"), "revenue": revenue_between(s, e)})

    cat_sales = db.session.query(Category.name, func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0).label("rev")) \
        .join(Product, Product.category_id == Category.id) \
        .join(OrderItem, OrderItem.product_id == Product.id) \
        .join(Order, Order.id == OrderItem.order_id) \
        .filter(Order.status != "Cancelled") \
        .group_by(Category.name).order_by(func.sum(OrderItem.quantity * OrderItem.price).desc()).all()

    best_products = db.session.query(OrderItem.product_name,
                                     func.sum(OrderItem.quantity).label("qty"),
                                     func.sum(OrderItem.quantity * OrderItem.price).label("rev")) \
        .join(Order).filter(Order.status != "Cancelled") \
        .group_by(OrderItem.product_name).order_by(func.sum(OrderItem.quantity).desc()).limit(10).all()

    cust_stats = db.session.query(func.count(func.distinct(Order.customer_id)).label("buyers"),
                                  func.coalesce(func.sum(Order.total), 0).label("rev"),
                                  func.coalesce(func.avg(Order.total), 0).label("aov")) \
        .filter(Order.status != "Cancelled").first()

    top_customers = db.session.query(Customer.full_name, func.count(Order.id).label("orders"),
                                     func.sum(Order.total).label("spent")) \
        .join(Order).filter(Order.status != "Cancelled") \
        .group_by(Customer.id).order_by(func.sum(Order.total).desc()).limit(5).all()

    return render_template("admin/analytics.html", daily=daily, weekly=weekly, monthly=monthly,
                           cat_sales=cat_sales, best_products=best_products,
                           buyers=cust_stats.buyers or 0, total_rev=float(cust_stats.rev or 0),
                           aov=float(cust_stats.aov or 0), top_customers=top_customers)


@bp.route("/analytics/export")
@admin_required
def export_report():
    kind = request.args.get("type", "orders")
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "orders":
        w.writerow(["Order Number", "Customer", "Date", "Status", "Payment", "Total"])
        for o in Order.query.order_by(Order.created_at.desc()).all():
            w.writerow([o.order_number, o.customer.full_name, o.created_at.strftime("%Y-%m-%d %H:%M"),
                        o.status, o.payment_status, float(o.total)])
        fname = "orders_report.csv"
    elif kind == "products":
        w.writerow(["Product", "Category", "Brand", "Price", "Discount", "Stock", "Status", "Sold"])
        for p in Product.query.all():
            sold = db.session.query(func.coalesce(func.sum(OrderItem.quantity), 0)) \
                .filter(OrderItem.product_id == p.id).scalar()
            w.writerow([p.name, p.category.name, p.brand, float(p.price),
                        float(p.discount_price or 0), p.stock, p.status, sold])
        fname = "products_report.csv"
    else:  # revenue
        w.writerow(["Month", "Revenue"])
        now = datetime.utcnow()
        for i in range(11, -1, -1):
            m = now.month - i
            y = now.year
            while m <= 0:
                m += 12
                y -= 1
            s = datetime(y, m, 1)
            e = datetime(y + (1 if m == 12 else 0), 1 if m == 12 else m + 1, 1)
            rev = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
                Order.created_at >= s, Order.created_at < e,
                Order.status != "Cancelled").scalar()
            w.writerow([s.strftime("%b %Y"), float(rev)])
        fname = "revenue_report.csv"
    return send_file(io.BytesIO(buf.getvalue().encode("utf-8-sig")), mimetype="text/csv",
                     as_attachment=True, download_name=fname)


# ---------------- Products ----------------

@bp.route("/products")
@admin_required
def products():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", "", type=int)
    status = request.args.get("status", "")
    query = Product.query
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if cat:
        query = query.filter_by(category_id=cat)
    if status:
        query = query.filter_by(status=status)
    products = query.order_by(Product.created_at.desc()).all()
    categories = Category.query.order_by(Category.name).all()
    return render_template("admin/products.html", products=products, categories=categories,
                           q=q, cat=cat, status=status)


@bp.route("/products/add", methods=["GET", "POST"])
@admin_required
def product_add():
    categories = Category.query.order_by(Category.name).all()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Product name is required.", "danger")
            return render_template("admin/product_form.html", product=None, categories=categories)
        price = request.form.get("price", type=float) or 0
        discount = request.form.get("discount_price", type=float)
        stock = max(0, request.form.get("stock", 0, type=int))
        product = Product(
            name=name, slug=unique_slug(Product, name),
            description=request.form.get("description", "").strip(),
            category_id=request.form.get("category_id", type=int),
            brand=request.form.get("brand", "StyleSphere").strip() or "StyleSphere",
            price=price, discount_price=discount or None,
            sizes=request.form.get("sizes", "").strip(),
            colours=request.form.get("colours", "").strip(),
            stock=stock, status=request.form.get("status", "active"),
            is_featured=bool(request.form.get("is_featured")),
            is_new=bool(request.form.get("is_new")),
            is_trending=bool(request.form.get("is_trending")),
            is_bestseller=bool(request.form.get("is_bestseller")),
        )
        db.session.add(product)
        db.session.flush()

        image_file = request.files.get("image")
        fname = save_upload(image_file)
        if fname:
            product.image = fname
            db.session.add(ProductImage(product_id=product.id, filename=fname))

        for extra in request.files.getlist("images"):
            fname2 = save_upload(extra)
            if fname2:
                db.session.add(ProductImage(product_id=product.id, filename=fname2))

        # optional variants (size|colour lines)
        for line in request.form.get("variants", "").splitlines():
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 2 and parts[0] and parts[1]:
                db.session.add(ProductVariant(product_id=product.id, size=parts[0],
                                               colour=parts[1],
                                               sku=parts[2] if len(parts) > 2 else None))

        db.session.add(Inventory(product_id=product.id, quantity=stock,
                                 low_stock_threshold=Config.LOW_STOCK_THRESHOLD))
        db.session.add(StockTransaction(product_id=product.id, change=stock,
                                       reason="restock", note="Initial stock"))
        db.session.commit()
        flash(f"Product '{name}' added.", "success")
        return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=None, categories=categories)


@bp.route("/products/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def product_edit(product_id):
    product = Product.query.get_or_404(product_id)
    categories = Category.query.order_by(Category.name).all()
    if request.method == "POST":
        old_stock = product.stock
        product.name = request.form.get("name", "").strip() or product.name
        product.slug = unique_slug(Product, product.name, exclude_id=product.id)
        product.description = request.form.get("description", "").strip()
        product.category_id = request.form.get("category_id", type=int) or product.category_id
        product.brand = request.form.get("brand", "").strip() or product.brand
        product.price = request.form.get("price", type=float) or product.price
        product.discount_price = request.form.get("discount_price", type=float)
        product.sizes = request.form.get("sizes", "").strip()
        product.colours = request.form.get("colours", "").strip()
        product.status = request.form.get("status", "active")
        product.is_featured = bool(request.form.get("is_featured"))
        product.is_new = bool(request.form.get("is_new"))
        product.is_trending = bool(request.form.get("is_trending"))
        product.is_bestseller = bool(request.form.get("is_bestseller"))

        image_file = request.files.get("image")
        if image_file and image_file.filename:
            fname = save_upload(image_file)
            if fname:
                product.image = fname
                db.session.add(ProductImage(product_id=product.id, filename=fname))

        new_stock = request.form.get("stock", type=int)
        if new_stock is not None and new_stock != old_stock:
            diff = new_stock - old_stock
            adjust_stock(product, diff, "manual", note="Stock adjusted via edit")

        db.session.commit()
        flash("Product updated.", "success")
        return redirect(url_for("admin.products"))
    return render_template("admin/product_form.html", product=product, categories=categories)


@bp.route("/products/delete/<int:product_id>", methods=["POST"])
@admin_required
def product_delete(product_id):
    product = Product.query.get_or_404(product_id)
    if OrderItem.query.filter_by(product_id=product.id).first():
        product.status = "inactive"
        db.session.commit()
        flash("Product has order history — it was deactivated instead of deleted.", "warning")
    else:
        db.session.delete(product)
        db.session.commit()
        flash("Product deleted.", "success")
    return redirect(url_for("admin.products"))


@bp.route("/products/<int:product_id>/images/delete/<int:image_id>", methods=["POST"])
@admin_required
def product_image_delete(product_id, image_id):
    img = ProductImage.query.get_or_404(image_id)
    if img.product_id != product_id:
        abort(403)
    try:
        os.remove(os.path.join(Config.UPLOAD_FOLDER, img.filename))
    except OSError:
        pass
    db.session.delete(img)
    db.session.commit()
    return redirect(url_for("admin.product_edit", product_id=product_id))


# ---------------- Categories ----------------

@bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if name:
            if Category.query.filter_by(name=name).first():
                flash("Category already exists.", "warning")
            else:
                slug = unique_slug(Category, name)
                cat = Category(name=name, slug=slug,
                               description=request.form.get("description", "").strip())
                img = request.files.get("image")
                fname = save_upload(img, "categories")
                if fname:
                    cat.image = fname
                db.session.add(cat)
                db.session.commit()
                flash(f"Category '{name}' created.", "success")
        return redirect(url_for("admin.categories"))
    cats = Category.query.order_by(Category.name).all()
    return render_template("admin/categories.html", categories=cats)


@bp.route("/categories/edit/<int:cat_id>", methods=["POST"])
@admin_required
def category_edit(cat_id):
    cat = Category.query.get_or_404(cat_id)
    cat.name = request.form.get("name", "").strip() or cat.name
    cat.slug = unique_slug(Category, cat.name, exclude_id=cat.id)
    cat.description = request.form.get("description", "").strip()
    img = request.files.get("image")
    if img and img.filename:
        fname = save_upload(img, "categories")
        if fname:
            cat.image = fname
    db.session.commit()
    flash("Category updated.", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/delete/<int:cat_id>", methods=["POST"])
@admin_required
def category_delete(cat_id):
    cat = Category.query.get_or_404(cat_id)
    if cat.products.count():
        flash("Cannot delete a category that has products.", "danger")
    else:
        db.session.delete(cat)
        db.session.commit()
        flash("Category deleted.", "success")
    return redirect(url_for("admin.categories"))


# ---------------- Inventory ----------------

@bp.route("/inventory")
@admin_required
def inventory():
    q = request.args.get("q", "").strip()
    low_only = request.args.get("low", "") == "1"
    query = db.session.query(Product, Inventory).outerjoin(
        Inventory, Inventory.product_id == Product.id)
    if q:
        query = query.filter(Product.name.ilike(f"%{q}%"))
    if low_only:
        query = query.filter(or_(Product.stock <= Config.LOW_STOCK_THRESHOLD,
                                 Inventory.quantity <= Config.LOW_STOCK_THRESHOLD))
    rows = query.order_by(Product.name).all()
    products = []
    for p, inv in rows:
        products.append({"product": p, "inv": inv,
                         "low": p.stock <= Config.LOW_STOCK_THRESHOLD})
    transactions = StockTransaction.query.order_by(StockTransaction.created_at.desc()).limit(30).all()
    return render_template("admin/inventory.html", products=products,
                           transactions=transactions, q=q, low_only=low_only)


@bp.route("/inventory/adjust/<int:product_id>", methods=["POST"])
@admin_required
def inventory_adjust(product_id):
    product = Product.query.get_or_404(product_id)
    qty = request.form.get("quantity", type=int)
    note = request.form.get("note", "").strip()
    if qty is None or qty < 0:
        flash("Invalid quantity.", "danger")
    else:
        diff = qty - product.stock
        if diff != 0:
            adjust_stock(product, diff, "manual", note=note or "Manual adjustment")
            db.session.commit()
            flash(f"Stock for '{product.name}' set to {qty}.", "success")
    return redirect(url_for("admin.inventory", q=request.form.get("q", "")))


# ---------------- Orders ----------------

@bp.route("/orders")
@admin_required
def orders():
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()
    query = Order.query
    if status:
        query = query.filter_by(status=status)
    if q:
        query = query.filter(or_(Order.order_number.ilike(f"%{q}%"),
                                 Order.shipping_name.ilike(f"%{q}%")))
    orders = query.order_by(Order.created_at.desc()).all()
    return render_template("admin/orders.html", orders=orders, statuses=ORDER_STATUSES,
                           status=status, q=q)


@bp.route("/orders/<order_number>")
@admin_required
def order_detail(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    return render_template("admin/order_detail.html", order=order, statuses=ORDER_STATUSES)


@bp.route("/orders/<order_number>/status", methods=["POST"])
@admin_required
def order_status(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    new_status = request.form.get("status")
    if new_status not in ORDER_STATUSES:
        flash("Invalid status.", "danger")
        return redirect(url_for("admin.order_detail", order_number=order_number))
    old = order.status
    order.status = new_status

    if old != "Cancelled" and new_status == "Cancelled":
        for item in order.items:
            p = Product.query.get(item.product_id)
            if p:
                adjust_stock(p, item.quantity, "cancel", order_number,
                             note=f"Order {order_number} cancelled — stock restored")
        order.payment_status = "Refunded" if order.payment_status == "Paid" else order.payment_status
    elif old == "Cancelled" and new_status != "Cancelled":
        for item in order.items:
            p = Product.query.get(item.product_id)
            if p:
                adjust_stock(p, -item.quantity, "restock", order_number,
                             note=f"Order {order_number} reactivated — stock deducted")
    db.session.commit()
    flash(f"Order {order_number} marked as {new_status}.", "success")
    return redirect(url_for("admin.order_detail", order_number=order_number))


# ---------------- Customers ----------------

@bp.route("/customers")
@admin_required
def customers():
    q = request.args.get("q", "").strip()
    query = Customer.query
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Customer.full_name.ilike(like), Customer.user.has(User.email.ilike(like))))
    customers = query.order_by(Customer.created_at.desc()).all()
    return render_template("admin/customers.html", customers=customers, q=q)


@bp.route("/customers/<int:customer_id>/toggle", methods=["POST"])
@admin_required
def customer_toggle(customer_id):
    customer = Customer.query.get_or_404(customer_id)
    customer.user.is_active = not customer.user.is_active
    db.session.commit()
    flash(f"Account for {customer.full_name} {'activated' if customer.user.is_active else 'deactivated'}.", "info")
    return redirect(url_for("admin.customers"))
