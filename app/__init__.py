from flask import Flask, render_template
from config import Config
from extensions import db, login_manager
from app.models import User


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)
    login_manager.init_app(app)

    with app.app_context():
        db.create_all()

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    from app.routes import auth, shop, cart, admin
    app.register_blueprint(auth.bp)
    app.register_blueprint(shop.bp)
    app.register_blueprint(cart.bp)
    app.register_blueprint(admin.bp)

    @app.context_processor
    def inject_globals():
        from datetime import datetime
        from app.models import Category, Cart, Wishlist
        from flask_login import current_user
        cats = Category.query.order_by(Category.name).all()
        cart_count = 0
        wishlist_count = 0
        wish_ids = set()
        if current_user.is_authenticated and current_user.customer:
            cid = current_user.customer.id
            cart_count = db.session.query(db.func.coalesce(db.func.sum(Cart.quantity), 0)).filter_by(
                customer_id=cid).scalar() or 0
            wl = Wishlist.query.filter_by(customer_id=cid).all()
            wishlist_count = len(wl)
            wish_ids = {w.product_id for w in wl}
        return dict(categories=cats, cart_count=cart_count, wishlist_count=wishlist_count,
                    wish_ids=wish_ids, now=datetime.utcnow())

    @app.template_filter("money")
    def money(value):
        try:
            return f"₹{float(value):,.2f}"
        except (TypeError, ValueError):
            return value

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    return app
