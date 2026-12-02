"""Recipe Box API — BE104 Security Project.

Flask and SQLite recipe management API featuring:
- Password-hashed user registration
- JWT authentication with token expiration
- Public and private recipe access
- Owner-restricted recipe creation, updates, and deletion
- Input validation and parameterized SQL queries
"""

from functools import wraps
import sqlite3
import os
import tempfile
from dotenv import load_dotenv
import jwt
from datetime import datetime, timedelta, timezone

from flask import Flask, current_app, g, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash

from config import Config, DevelopmentConfig, TestingConfig, ProductionConfig
from .db import get_db, close_db, init_db


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}






def recipe_to_dict(row):
    return {
        "id": row["id"],
        "title": row["title"],
        "ingredients": row["ingredients"],
        "instructions": row["instructions"],
        "is_public": bool(row["is_public"]),
    }

def current_identity():
    auth = request.headers.get("Authorization", "")
    secret = current_app.config.get("JWT_SECRET_KEY")

    if not secret or not auth.startswith("Bearer "):
        return None

    token = auth[7:].strip()

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]}
        )

        user_id = int(claims["sub"])

        if user_id <= 0:
            return None

        user = get_db().execute(
            "SELECT id, role FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        if not user:
            return None

        return {"id": user["id"], "role": user["role"]}

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        identity = current_identity()

        if identity is None:
            return jsonify({"error": "log in first"}), 401

        # Attach identity to the request context.
        g.identity = identity

        return fn(*args, **kwargs)

    return wrapper


def owner_or_admin_required(fn):
    @login_required
    @wraps(fn)
    def wrapper(recipe_id, *args, **kwargs):
        identity = g.identity

        recipe = get_db().execute(
            "SELECT owner_id FROM recipes WHERE id = ?",
            (recipe_id,)
        ).fetchone()

        if recipe is None:
            return jsonify({"error": "recipe not found"}), 404

        if identity["id"] != recipe["owner_id"] and identity["role"] != "admin":
            return jsonify({
                "error": "forbidden: you do not own this recipe"
            }), 403

        return fn(recipe_id, *args, **kwargs)

    return wrapper


def current_user_id():
    auth = request.headers.get("Authorization", "")
    secret = current_app.config.get("JWT_SECRET_KEY")

    if not secret or not auth.startswith("Bearer "):
        return None

    token = auth[7:].strip()

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]}
        )

        user_id = int(claims["sub"])

        if user_id <= 0:
            return None

        user = get_db().execute(
            "SELECT id FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        return user_id if user else None

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None


def create_app(config_name):
    load_dotenv()

    # Required configuration: no fallback values.
    for key in ("JWT_SECRET_KEY", "DATABASE_PATH"):
        value = os.environ.get(key)
        if not value or not value.strip():
            raise RuntimeError(f"{key} is required")
    app = Flask(__name__)

    config_class = config_by_name.get(config_name, Config)
    app.config.from_object(config_class)

    if app.config["TESTING"]:
        temp_dir = tempfile.mkdtemp(prefix="recipe-box-test-")
        app.config["DATABASE_PATH"] = os.path.join(
            temp_dir, "recipes.db"
        )

    if not app.config.get("DATABASE_PATH"):
        raise RuntimeError("DATABASE_PATH is not configured for this environment")

    debug_value = os.environ.get("FLASK_DEBUG")
    if debug_value is not None:
        app.config["DEBUG"] = debug_value.strip().lower() in ("true", "1")

    app.config["JWT_SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY")

    # Ensure database tables exist at startup.
    init_db(app)

    # Register application blueprints.
    from app.routes.auth import auth_bp
    from app.routes.recipes import recipes_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(recipes_bp)

    app.teardown_appcontext(close_db)



    @app.get("/")
    def hello():
        return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})






    return app

