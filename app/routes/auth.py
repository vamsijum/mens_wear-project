import re
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from app.models import User, Customer

bp = Blueprint("auth", __name__, url_prefix="")


def valid_email(email):
    return re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email) is not None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard") if current_user.role == "admin" else url_for("shop.home"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password) and user.is_active:
            login_user(user)
            flash(f"Welcome back, {user.email}!", "success")
            if user.role == "admin":
                return redirect(url_for("admin.dashboard"))
            return redirect(request.args.get("next") or url_for("shop.home"))
        flash("Invalid email or password.", "danger")
    return render_template("auth/login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("shop.home"))
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")

        if not full_name or len(full_name) < 2:
            flash("Please enter your full name.", "danger")
        elif not valid_email(email):
            flash("Please enter a valid email address.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            user = User(email=email, role="customer")
            user.set_password(password)
            db.session.add(user)
            db.session.flush()
            db.session.add(Customer(user_id=user.id, full_name=full_name, phone=phone))
            db.session.commit()
            login_user(user)
            flash("Account created successfully! Happy shopping.", "success")
            return redirect(url_for("shop.home"))
    return render_template("auth/register.html")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("shop.home"))
