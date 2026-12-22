"""Recipe Box API — BE104 Security Project.

Flask and SQLite recipe management API featuring:
- Password-hashed user registration
- JWT authentication with token expiration
- Public and private recipe access
- Owner-restricted recipe creation, updates, and deletion
- Input validation and parameterized SQL queries
"""

import os
import tempfile
from pathlib import Path
from sqlalchemy.engine import URL
from dotenv import load_dotenv

from flask import Flask, jsonify

from config import Config, DevelopmentConfig, TestingConfig, ProductionConfig
from .extensions import db, migrate, cache, limiter
from .models import User, Recipe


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

from .middleware import (
    current_identity,
    current_user_id,
    login_required,
    owner_or_admin_required
)


def create_app(
    config_name,
    *,
    enable_rate_limits=None
):
    load_dotenv()

    # Required configuration: no fallback values.
    for key in ("JWT_SECRET_KEY", "DATABASE_PATH"):
        value = os.environ.get(key)
        if not value or not value.strip():
            raise RuntimeError(f"{key} is required")

        if key == "JWT_SECRET_KEY":
            if len(value.encode("utf-8")) < 32:
                raise RuntimeError(
                    "JWT_SECRET_KEY must be at least 32 bytes"
                )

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

    # Configure SQLAlchemy using the selected database.
    app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
        "sqlite",
        database=str(
            Path(app.config["DATABASE_PATH"]).resolve()
        )
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    # Process-local cache for public recipe listings.
    app.config["CACHE_TYPE"] = "SimpleCache"
    app.config["CACHE_DEFAULT_TIMEOUT"] = 60
    app.config["CACHE_THRESHOLD"] = 500

    cache.init_app(app)

    # Enable rate limiting outside ordinary regression tests.
    if enable_rate_limits is None:
        enable_rate_limits = not app.config["TESTING"]

    app.config["RATELIMIT_ENABLED"] = enable_rate_limits
    app.config["RATELIMIT_HEADERS_ENABLED"] = True

    limiter.init_app(app)

    @app.errorhandler(429)
    def rate_limit_exceeded(error):
        response = error.get_response()
        response.set_data(app.json.dumps({
            "error": "rate limit exceeded",
            "message": "Too many requests. Try again later."
        }))
        response.content_type = "application/json"
        return response

    migrate.init_app(
        app,
        db,
        render_as_batch=True,
        compare_type=True,
        compare_server_default=True
    )

    # Preserve automatic setup for isolated tests.
    if app.config["TESTING"]:
        with app.app_context():
            db.create_all()

    # Register application blueprints.
    from app.routes.auth import auth_bp
    from app.routes.recipes import recipes_bp
    from app.routes.favorites import favorites_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(recipes_bp)
    app.register_blueprint(favorites_bp)




    @app.get("/")
    def hello():
        return jsonify({"message": "Recipe Box API", "recipes": "/recipes"})






    return app

