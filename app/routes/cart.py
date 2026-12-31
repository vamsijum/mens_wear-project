import csv
import io
import random
import string
from datetime import datetime
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, abort, send_file)
from flask_login import login_required, current_user
from extensions import db
from app.models import (Product, Cart, Wishlist, Order, OrderItem, Payment)
from app.utils import customer_required, adjust_stock

bp = Blueprint("cart", __name__, url_prefix="")

SHIPPING_FEE = 99.0
FREE_SHIPPING_ABOVE = 1999.0
TAX_RATE = 0.05


@bp.route("/cart")
@login_required
def view_cart():
    if not current_user.customer:
        return redirect(url_for("shop.profile"))
    items = Cart.query.filter_by(customer_id=current_user.customer.id).all()
    subtotal = sum(i.quantity * i.product.effective_price for i in items if i.product)
    shipping = 0 if subtotal >= FREE_SHIPPING_ABOVE or subtotal == 0 else SHIPPING_FEE
    tax = round(subtotal * TAX_RATE, 2)
    total = subtotal + shipping + tax
    return render_template("cart/cart.html", items=items, subtotal=subtotal,
                           shipping=shipping, tax=tax, total=total)


@bp.route("/cart/add/<int:product_id>", methods=["POST"])
@customer_required
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    qty = max(1, request.form.get("quantity", 1, type=int))
    size = request.form.get("size", "").strip() or None
    colour = request.form.get("colour", "").strip() or None

    if product.status != "active":
        flash("This product is currently unavailable.", "warning")
    elif product.stock <= 0:
        flash("Sorry, this product is out of stock.", "warning")
    elif qty > product.stock:
        flash(f"Only {product.stock} unit(s) available.", "warning")
    else:
        item = Cart.query.filter_by(customer_id=current_user.customer.id,
                                    product_id=product.id, size=size, colour=colour).first()
        if item:
            if item.quantity + qty > product.stock:
                flash("Requested quantity exceeds available stock.", "warning")
            else:
                item.quantity += qty
        else:
            db.session.add(Cart(customer_id=current_user.customer.id, product_id=product.id,
                                quantity=qty, size=size, colour=colour))
        db.session.commit()
        flash(f"'{product.name}' added to cart.", "success")
    return redirect(request.referrer or url_for("shop.shop"))


@bp.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def update_cart(item_id):
    item = Cart.query.get_or_404(item_id)
    if item.customer_id != current_user.customer.id:
        abort(403)
    qty = request.form.get("quantity", 1, type=int)
    if qty <= 0:
        db.session.delete(item)
    elif qty > item.product.stock:
        flash(f"Only {item.product.stock} unit(s) available.", "warning")
        qty = item.product.stock
        item.quantity = qty
    else:
        item.quantity = qty
    db.session.commit()
    return redirect(url_for("cart.view_cart"))


@bp.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def remove_cart(item_id):
    item = Cart.query.get_or_404(item_id)
    if item.customer_id != current_user.customer.id:
        abort(403)
    db.session.delete(item)
    db.session.commit()
    flash("Item removed from cart.", "info")
    return redirect(url_for("cart.view_cart"))


@bp.route("/wishlist")
@login_required
def view_wishlist():
    if not current_user.customer:
        return redirect(url_for("shop.profile"))
    items = Wishlist.query.filter_by(customer_id=current_user.customer.id).order_by(Wishlist.created_at.desc()).all()
    return render_template("cart/wishlist.html", items=items)


@bp.route("/wishlist/toggle/<int:product_id>", methods=["POST"])
@customer_required
def toggle_wishlist(product_id):
    product = Product.query.get_or_404(product_id)
    existing = Wishlist.query.filter_by(customer_id=current_user.customer.id,
                                        product_id=product.id).first()
    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash("Removed from wishlist.", "info")
    else:
        db.session.add(Wishlist(customer_id=current_user.customer.id, product_id=product.id))
        db.session.commit()
        flash("Added to wishlist.", "success")
    return redirect(request.referrer or url_for("cart.view_wishlist"))


@bp.route("/wishlist/remove/<int:item_id>", methods=["POST"])
@login_required
def remove_wishlist(item_id):
    item = Wishlist.query.get_or_404(item_id)
    if item.customer_id != current_user.customer.id:
        abort(403)
    db.session.delete(item)
    db.session.commit()
    return redirect(url_for("cart.view_wishlist"))


def cart_summary(customer_id):
    items = Cart.query.filter_by(customer_id=customer_id).all()
    subtotal = sum(i.quantity * i.product.effective_price for i in items if i.product)
    shipping = 0 if subtotal >= FREE_SHIPPING_ABOVE or subtotal == 0 else SHIPPING_FEE
    tax = round(subtotal * TAX_RATE, 2)
    return items, subtotal, shipping, tax, subtotal + shipping + tax


@bp.route("/checkout", methods=["GET", "POST"])
@customer_required
def checkout():
    customer = current_user.customer
    items, subtotal, shipping, tax, total = cart_summary(customer.id)
    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("shop.shop"))

    # Validate stock before showing/placing order
    out_of_stock = [i.product.name for i in items if i.product.stock < i.quantity]
    if out_of_stock:
        flash(f"Insufficient stock for: {', '.join(out_of_stock)}. Please update your cart.", "danger")

    if request.method == "POST":
        if out_of_stock:
            return redirect(url_for("cart.view_cart"))
        payment_method = request.form.get("payment_method", "COD")
        name = request.form.get("shipping_name", "").strip() or customer.full_name
        phone = request.form.get("shipping_phone", "").strip() or customer.phone or ""
        address = request.form.get("shipping_address", "").strip() or customer.address or ""
        city = request.form.get("shipping_city", "").strip() or customer.city or ""
        if not address:
            flash("Please provide a shipping address.", "danger")
            return render_template("cart/checkout.html", items=items, subtotal=subtotal,
                                   shipping=shipping, tax=tax, total=total, customer=customer)

        order_number = "SS-" + datetime.utcnow().strftime("%Y%m%d") + "-" + "".join(
            random.choices(string.ascii_uppercase + string.digits, k=5))
        order = Order(order_number=order_number, customer_id=customer.id, status="Pending",
                      payment_method=payment_method,
                      payment_status="Paid" if payment_method == "Card" else "Pending",
                      subtotal=subtotal, shipping=shipping, tax=tax, discount=0, total=total,
                      shipping_name=name, shipping_phone=phone, shipping_address=address,
                      shipping_city=city)
        db.session.add(order)
        db.session.flush()

        for item in items:
            p = item.product
            db.session.add(OrderItem(order_id=order.id, product_id=p.id, product_name=p.name,
                                     price=p.effective_price, quantity=item.quantity,
                                     size=item.size or "", colour=item.colour or "",
                                     image=p.image or ""))
            adjust_stock(p, -item.quantity, "sale", order_number,
                         note=f"Order {order_number}")
            db.session.delete(item)

        db.session.add(Payment(order_id=order.id, method=payment_method, amount=total,
                               status="Paid" if payment_method == "Card" else "Pending",
                               transaction_ref=("TXN" + uuid_hex()) if payment_method == "Card" else None))
        db.session.commit()
        flash(f"Order {order_number} placed successfully!", "success")
        return redirect(url_for("shop.order_detail", order_number=order_number))

    return render_template("cart/checkout.html", items=items, subtotal=subtotal,
                           shipping=shipping, tax=tax, total=total, customer=customer)


def uuid_hex():
    import uuid
    return uuid.uuid4().hex[:12].upper()


@bp.route("/orders/<order_number>/invoice")
@login_required
def invoice(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    if order.customer.user_id != current_user.id and current_user.role != "admin":
        abort(403)
    return render_template("shop/invoice.html", order=order)


@bp.route("/orders/<order_number>/invoice.csv")
@login_required
def invoice_csv(order_number):
    order = Order.query.filter_by(order_number=order_number).first_or_404()
    if order.customer.user_id != current_user.id and current_user.role != "admin":
        abort(403)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["StyleSphere Invoice"])
    w.writerow(["Order", order.order_number, "Date", order.created_at.strftime("%d %b %Y")])
    w.writerow(["Customer", order.customer.full_name, "Phone", order.shipping_phone or ""])
    w.writerow(["Ship To", order.shipping_address, order.shipping_city])
    w.writerow([])
    w.writerow(["Product", "Size", "Colour", "Qty", "Unit Price", "Amount"])
    for it in order.items:
        w.writerow([it.product_name, it.size, it.colour, it.quantity, float(it.price),
                    float(it.price) * it.quantity])
    w.writerow([])
    w.writerow(["Subtotal", "", "", "", "", float(order.subtotal)])
    w.writerow(["Shipping", "", "", "", "", float(order.shipping)])
    w.writerow(["Tax (5%)", "", "", "", "", float(order.tax)])
    w.writerow(["Total", "", "", "", "", float(order.total)])
    data = buf.getvalue()
    return send_file(io.BytesIO(data.encode("utf-8-sig")), mimetype="text/csv",
                     as_attachment=True, download_name=f"invoice_{order.order_number}.csv")
