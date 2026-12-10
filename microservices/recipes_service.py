"""Independent recipes microservice."""

import os
import requests

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import select, or_, update, delete
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError

from microservices.shared import (
    PROJECT_ROOT,
    USERS_SERVICE_URL,
    DOWNSTREAM_TIMEOUT,
    INTERNAL_SERVICE_TOKEN,
    INTERNAL_TOKEN_HEADER,
    get_request_identity,
    internal_service_required
)

db = SQLAlchemy()


class Recipe(db.Model):

    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.Text, nullable=False, unique=True)
    ingredients = db.Column(db.Text, nullable=False)
    instructions = db.Column(db.Text, nullable=False, default="")
    is_public = db.Column(db.Boolean, nullable=False, default=False)
    owner_id = db.Column(db.Integer, nullable=False, index=True)

    __table_args__ = (
        db.CheckConstraint(
            "owner_id > 0",
            name="ck_recipes_valid_owner"
        ),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "ingredients": self.ingredients,
            "instructions": self.instructions,
            "is_public": bool(self.is_public)
        }


class IdentityServiceUnavailable(Exception):
    pass


def current_identity():

    claims = get_request_identity()

    if claims is None:
        return None

    try:
        response = requests.get(
            f"{USERS_SERVICE_URL}/internal/identity",
            headers={
                "Authorization": request.headers.get(
                    "Authorization", ""
                ),
                INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN
            },
            timeout=DOWNSTREAM_TIMEOUT,
            allow_redirects=False
        )

        if response.status_code == 401:
            return None

        if response.status_code != 200:
            raise IdentityServiceUnavailable()

        identity = response.json()

        if (
            not isinstance(identity, dict)
            or identity.get("id") != int(claims["sub"])
            or identity.get("role") not in ("user", "admin")
        ):
            raise IdentityServiceUnavailable()

        return identity

    except (requests.RequestException, ValueError):
        raise IdentityServiceUnavailable()


def visible_recipes(identity):

    statement = select(Recipe)

    if identity is None:
        return statement.where(
            Recipe.is_public.is_(True)
        )

    if identity["role"] == "admin":
        return statement

    return statement.where(
        or_(
            Recipe.is_public.is_(True),
            Recipe.owner_id == identity["id"]
        )
    )


def can_modify(recipe, identity):
    return (
        identity["role"] == "admin"
        or recipe.owner_id == identity["id"]
    )


def validate_recipe(data, partial=False):

    if not isinstance(data, dict):
        return "valid JSON required"

    if "owner_id" in data:
        return "owner_id cannot be supplied"

    for field in ("title", "ingredients", "instructions"):

        if field not in data:
            if not partial and field in ("title", "ingredients"):
                return f"valid {field} required"
            continue

        value = data[field]

        if not isinstance(value, str) or len(value) > 10000:
            return f"valid {field} required"

        if field != "instructions" and not value.strip():
            return f"valid {field} required"

    if (
        "is_public" in data
        and not isinstance(data["is_public"], bool)
    ):
        return "is_public must be a boolean"

    return None


def create_app(database_path=None):

    app = Flask(__name__)

    data_dir = PROJECT_ROOT / "microservices-data"
    data_dir.mkdir(mode=0o700, exist_ok=True)

    if database_path is None:
        database_path = data_dir / "recipes.db"

    app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
        "sqlite",
        database=str(database_path)
    )

    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    db.init_app(app)

    with app.app_context():
        db.create_all()

    os.chmod(database_path, 0o600)

    @app.errorhandler(IdentityServiceUnavailable)
    def identity_unavailable(error):
        return jsonify({
            "error": "identity service unavailable"
        }), 503

    @app.get("/health")
    def health():
        return jsonify({
            "service": "recipes",
            "status": "healthy"
        }), 200

    @app.get("/recipes")
    @internal_service_required
    def list_recipes():

        identity = current_identity()

        recipes = db.session.scalars(
            visible_recipes(identity).order_by(Recipe.id)
        ).all()

        response = jsonify([
            recipe.to_dict() for recipe in recipes
        ])

        response.headers["Cache-Control"] = "no-store"

        return response, 200

    @app.get("/recipes/<int:recipe_id>")
    @internal_service_required
    def get_recipe(recipe_id):

        identity = current_identity()

        recipe = db.session.scalar(
            visible_recipes(identity).where(
                Recipe.id == recipe_id
            )
        )

        if recipe is None:
            return jsonify({
                "error": "recipe not found"
            }), 404

        response = jsonify(recipe.to_dict())
        response.headers["Cache-Control"] = "no-store"

        return response, 200

    @app.post("/recipes")
    @internal_service_required
    def create_recipe():

        identity = current_identity()

        if identity is None:
            return jsonify({"error": "log in first"}), 401

        data = request.get_json(silent=True)
        error = validate_recipe(data)

        if error:
            return jsonify({"error": error}), 400

        recipe = Recipe(
            title=data["title"].strip(),
            ingredients=data["ingredients"],
            instructions=data.get("instructions", ""),
            is_public=data.get("is_public", False),
            owner_id=identity["id"]
        )

        try:
            db.session.add(recipe)
            db.session.flush()
            result = recipe.to_dict()
            db.session.commit()

        except IntegrityError:
            db.session.rollback()
            return jsonify({
                "error": "recipe title already exists"
            }), 409

        return jsonify(result), 201

    @app.patch("/recipes/<int:recipe_id>")
    @internal_service_required
    def update_recipe(recipe_id):

        identity = current_identity()

        if identity is None:
            return jsonify({"error": "log in first"}), 401

        recipe = db.session.get(Recipe, recipe_id)

        if recipe is None:
            return jsonify({
                "error": "recipe not found"
            }), 404

        if not can_modify(recipe, identity):
            return jsonify({
                "error": "forbidden: you do not own this recipe"
            }), 403

        data = request.get_json(silent=True)
        error = validate_recipe(data, partial=True)

        if error:
            return jsonify({"error": error}), 400

        changes = {}

        for field in (
            "title", "ingredients",
            "instructions", "is_public"
        ):
            if field in data:
                changes[field] = data[field]

        if "title" in changes:
            changes["title"] = changes["title"].strip()

        if not changes:
            return jsonify(recipe.to_dict()), 200

        statement = update(Recipe).where(
            Recipe.id == recipe_id
        )

        if identity["role"] != "admin":
            statement = statement.where(
                Recipe.owner_id == identity["id"]
            )

        try:
            result = db.session.execute(
                statement.values(**changes)
            )

            if result.rowcount != 1:
                db.session.rollback()
                return jsonify({
                    "error": "recipe changed during update"
                }), 409

            db.session.refresh(recipe)
            updated = recipe.to_dict()
            db.session.commit()

        except IntegrityError:
            db.session.rollback()
            return jsonify({
                "error": "recipe title already exists"
            }), 409

        return jsonify(updated), 200

    @app.delete("/recipes/<int:recipe_id>")
    @internal_service_required
    def delete_recipe(recipe_id):

        identity = current_identity()

        if identity is None:
            return jsonify({"error": "log in first"}), 401

        recipe = db.session.get(Recipe, recipe_id)

        if recipe is None:
            return jsonify({
                "error": "recipe not found"
            }), 404

        if not can_modify(recipe, identity):
            return jsonify({
                "error": "forbidden: you do not own this recipe"
            }), 403

        statement = delete(Recipe).where(
            Recipe.id == recipe_id
        )

        if identity["role"] != "admin":
            statement = statement.where(
                Recipe.owner_id == identity["id"]
            )

        result = db.session.execute(statement)

        if result.rowcount != 1:
            db.session.rollback()
            return jsonify({
                "error": "recipe changed during deletion"
            }), 409

        db.session.commit()

        return "", 204

    return app


if __name__ == "__main__":

    app = create_app()

    app.run(
        host="127.0.0.1",
        port=5002,
        debug=False,
        use_reloader=False
    )
