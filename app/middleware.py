from functools import wraps

from flask import current_app, g, jsonify, request

from .extensions import db
from .models import User, Recipe
from .services.auth import verify_access_token


def current_identity():
    auth = request.headers.get("Authorization", "")
    secret = current_app.config.get("JWT_SECRET_KEY")

    if not secret or not auth.startswith("Bearer "):
        return None

    token = auth[7:].strip()

    user_id = verify_access_token(token, secret)

    if user_id is None:
        return None

    user = db.session.get(User, user_id)

    if not user:
        return None

    return {
        "id": user.id,
        "role": user.role
    }


def current_user_id():
    identity = current_identity()

    return identity["id"] if identity else None


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        identity = current_identity()

        if identity is None:
            return jsonify({"error": "log in first"}), 401

        g.identity = identity

        return fn(*args, **kwargs)

    return wrapper


def owner_or_admin_required(fn):
    @login_required
    @wraps(fn)
    def wrapper(recipe_id, *args, **kwargs):
        identity = g.identity

        recipe = db.session.get(Recipe, recipe_id)

        if recipe is None:
            return jsonify({
                "error": "recipe not found"
            }), 404

        if (
            identity["id"] != recipe.owner_id
            and identity["role"] != "admin"
        ):
            return jsonify({
                "error": "forbidden: you do not own this recipe"
            }), 403

        return fn(recipe_id, *args, **kwargs)

    return wrapper
