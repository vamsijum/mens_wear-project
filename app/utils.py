import os
import re
import uuid
from functools import wraps
from flask import abort, flash, redirect, url_for, request
from flask_login import current_user
from werkzeug.utils import secure_filename
from config import Config
from extensions import db
from app.models import Inventory, StockTransaction, Product


def slugify(text):
    text = re.sub(r"[^\w\s-]", "", text.lower()).strip()
    return re.sub(r"[-\s]+", "-", text) or "item"


def unique_slug(model, name, exclude_id=None):
    base = slugify(name)
    slug = base
    i = 1
    while True:
        q = model.query.filter_by(slug=slug)
        if exclude_id:
            q = q.filter(model.id != exclude_id)
        if not q.first():
            return slug
        i += 1
        slug = f"{base}-{i}"


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            abort(403)
        return f(*args, **kwargs)
    return decorated


def customer_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login", next=request.path))
        if not getattr(current_user, "customer", None):
            flash("Please complete your customer profile.", "warning")
            return redirect(url_for("shop.profile"))
        return f(*args, **kwargs)
    return decorated


ALLOWED = Config.ALLOWED_EXTENSIONS


def save_upload(file, subfolder=""):
    if not file or not file.filename:
        return None
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in ALLOWED:
        flash("Invalid image type. Allowed: png, jpg, jpeg, webp, gif.", "danger")
        return None
    folder = os.path.join(Config.UPLOAD_FOLDER, subfolder)
    os.makedirs(folder, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    file.save(os.path.join(folder, secure_filename(filename)))
    return filename


def image_url(filename, subfolder=""):
    if not filename:
        return url_for("static", filename="img/placeholder.svg")
    path = f"uploads/products/{subfolder + '/' if subfolder else ''}{filename}"
    return url_for("static", filename=path)


def adjust_stock(product, change, reason, reference=None, note=None):
    """change: negative = stock out, positive = stock in. Keeps product.stock, inventory and log in sync."""
    product.stock = max(0, product.stock + change)
    inv = product.inventory
    if inv is None:
        inv = Inventory(product_id=product.id, quantity=product.stock,
                        low_stock_threshold=Config.LOW_STOCK_THRESHOLD)
        db.session.add(inv)
    else:
        inv.quantity = product.stock
    db.session.add(StockTransaction(product_id=product.id, change=change,
                                   reason=reason, reference=reference, note=note))
