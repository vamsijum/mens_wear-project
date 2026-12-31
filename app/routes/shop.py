import io
import csv
from datetime import datetime
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, send_file, jsonify)
from flask_login import login_required, current_user
from sqlalchemy import func, or_
from extensions import db
from app.models import (Product, Category, Review, Order, OrderItem,
                        Wishlist, Customer)
from app.utils import customer_required

bp = Blueprint("shop", __name__, url_prefix="")


@bp.route("/")
def home():
    featured = Product.query.filter_by(status="active", is_featured=True).limit(8).all()
    new_arrivals = Product.query.filter_by(status="active", is_new=True).order_by(Product.created_at.desc()).limit(8).all()
    trending = Product.query.filter_by(status="active", is_trending=True).limit(8).all()
    bestsellers = Product.query.filter_by(status="active", is_bestseller=True).limit(8).all()
    categories = Category.query.all()
    return render_template("shop/home.html", featured=featured, new_arrivals=new_arrivals,
                           trending=trending, bestsellers=bestsellers, categories=categories)


@bp.route("/shop")
def shop():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", "", type=int)
    min_price = request.args.get("min_price", type=float)
    max_price = request.args.get("max_price", type=float)
    sort = request.args.get("sort", "newest")
    size = request.args.get("size", "").strip()
    page = request.args.get("page", 1, type=int)

    query = Product.query.filter_by(status="active")
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Product.name.ilike(like), Product.description.ilike(like),
                                 Product.brand.ilike(like)))
    if cat:
        query = query.filter_by(category_id=cat)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)
    if size:
        query = query.filter(Product.sizes.ilike(f"%{size}%"))

    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort == "popular":
        query = query.order_by(Product.stock.desc())
    else:
        query = query.order_by(Product.created_at.desc())

    products = query.paginate(page=page, per_page=12, error_out=False)
    categories = Category.query.order_by(Category.name).all()
    return render_template("shop/shop.html", products=products, categories=categories,
                           q=q, cat=cat, min_price=min_price, max_price=max_price,
                           sort=sort, size=size)


@bp.route("/product/<slug>")
def product_detail(slug):
    product = Product.query.filter_by(slug=slug).first_or_404()
    if product.status != "active" and not (current_user.is_authenticated and current_user.role == "admin"):
        abort(404)
    related = Product.query.filter(Product.category_id == product.category_id,
                                   Product.id != product.id, Product.status == "active").limit(4).all()
    reviews = Review.query.filter_by(product_id=product.id).order_by(Review.created_at.desc()).all()
    in_wishlist = False
    if current_user.is_authenticated and getattr(current_user, "customer", None):
        in_wishlist = Wishlist.query.filter_by(customer_id=current_user.customer.id,
                                               product_id=product.id).first() is not None
    gallery = ([product.image] if product.image else []) + [i.filename for i in product.images.all()]
    main_img = product.image or (product.images.first().filename if product.images.first() else None)
    return render_template("shop/product_detail.html", product=product, related=related,
                           reviews=reviews, in_wishlist=in_wishlist,
                           gallery=gallery, main_img=main_img)


@bp.route("/product/<int:product_id>/review", methods=["POST"])
@customer_required
def add_review(product_id):
    product = Product.query.get_or_404(product_id)
    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip()
    if rating is None or not (1 <= rating <= 5):
        flash("Please select a rating between 1 and 5.", "danger")
    elif Review.query.filter_by(product_id=product.id, customer_id=current_user.customer.id).first():
        flash("You have already reviewed this product.", "warning")
    else:
        db.session.add(Review(product_id=product.id, customer_id=current_user.customer.id,
                              rating=rating, comment=comment))
        db.session.commit()
        flash("Thanks for your review!", "success")
    return redirect(url_for("shop.product_detail", slug=product.slug))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if current_user.role != "customer":
        return redirect(url_for("admin.dashboard"))
    customer = current_user.customer
    if request.method == "POST":
        action = request.form.get("action")
        if action == "profile":
            customer.full_name = request.form.get("full_name", "").strip() or customer.full_name
            customer.phone = request.form.get("phone", "").strip()
            customer.address = request.form.get("address", "").strip()
            customer.city = request.form.get("city", "").strip()
            db.session.commit()
            flash("Profile updated.", "success")
        elif action == "password":
            if current_user.check_password(request.form.get("current_password", "")):
                new_pw = request.form.get("new_password", "")
                if len(new_pw) >= 6:
                    current_user.set_password(new_pw)
                    db.session.commit()
                    flash("Password updated.", "success")
                else:
                    flash("New password must be at least 6 characters.", "danger")
            else:
                flash("Current password is incorrect.", "danger")
        return redirect(url_for("shop.profile"))
    orders = Order.query.filter_by(customer_id=customer.id).order_by(Order.created_at.desc()).all() if customer else []
    return render_template("shop/profile.html", customer=customer, orders=orders)


@bp.route("/orders")
@login_required
def my_orders():
    if current_user.role != "customer" or not current_user.customer:
        abort(403)
    orders = Order.query.filter_by(customer_id=current_user.customer.id).order_by(Order.created_at.desc()).all()
    return render_template("shop/orders.html", orders=orders)


@bp.route("/orders/<order_number>")
@login_required
def order_detail(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    if order.customer.user_id != current_user.id and current_user.role != "admin":
        abort(403)
    return render_template("shop/order_detail.html", order=order)


@bp.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()
        if name and email and message:
            flash("Thank you! Your message has been received. We'll get back to you soon.", "success")
            return redirect(url_for("shop.contact"))
        flash("Please fill in all fields.", "danger")
    return render_template("shop/contact.html")


@bp.route("/api/stats")
def api_stats():
    return jsonify({
        "products": Product.query.filter_by(status="active").count(),
        "customers": Customer.query.count(),
    })


@bp.route("/about")
def about():
    return render_template("shop/about.html")
