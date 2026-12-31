import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "stylesphere-dev-secret-change-me")

    # MySQL connection – set these env vars or edit .env
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = os.environ.get("DB_PORT", "3306")
    DB_NAME = os.environ.get("DB_NAME", "stylesphere")

    # SQLite is the default so the app runs anywhere (Render free tier, etc.)
    # with zero config. Set DATABASE_URL for SQLite/MySQL, or set DB_HOST etc.
    # for a MySQL connection.
    _db_url = os.environ.get("DATABASE_URL")
    _db_host = os.environ.get("DB_HOST")
    if _db_url:
        SQLALCHEMY_DATABASE_URI = _db_url
    elif _db_host:
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
            "?charset=utf8mb4"
        )
    else:
        SQLALCHEMY_DATABASE_URI = "sqlite:///stylesphere.db"

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "uploads", "products")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024

    LOW_STOCK_THRESHOLD = 5
