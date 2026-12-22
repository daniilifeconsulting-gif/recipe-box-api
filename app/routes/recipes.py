import asyncio
import httpx

from sqlalchemy import update, delete
from sqlalchemy.exc import IntegrityError

from flask import Blueprint, current_app, g, jsonify, request

from ..extensions import db
from ..models import Recipe
from ..services.recipe_cache import (
    get_cached_public_recipes,
    invalidate_public_recipes,
    cache_lock
)
from ..recipe_data import (
    list_recipes_for_user,
    get_visible_recipe
)

from ..middleware import (
    current_identity,
    current_user_id,
    owner_or_admin_required
)


recipes_bp = Blueprint(
    "recipes",
    __name__,
    url_prefix="/recipes"
)

@recipes_bp.get("/nutrition/compare")
async def compare_recipe_nutrition():
    base_url = current_app.config["SLOW_SERVICE_BASE_URL"].rstrip("/")
    timeout_seconds = 2.0

    ingredients = ["eggs", "tomatoes", "chicken"]

    async def fetch_nutrition(client, ingredient):
        url = f"{base_url}/nutrition/{ingredient}"

        try:
            response = await asyncio.wait_for(
                client.get(url),
                timeout=timeout_seconds,
            )

            response.raise_for_status()
            return response.json()

        except (asyncio.TimeoutError, httpx.TimeoutException):
            return {
                "ingredient": ingredient,
                "unavailable": True,
                "source": "fallback_timeout",
            }

        except httpx.ConnectError:
            return {
                "ingredient": ingredient,
                "unavailable": True,
                "source": "fallback_connection_error",
            }

        except httpx.HTTPStatusError:
            return {
                "ingredient": ingredient,
                "unavailable": True,
                "source": "fallback_http_error",
            }

        except httpx.RequestError:
            return {
                "ingredient": ingredient,
                "unavailable": True,
                "source": "fallback_request_error",
            }

        except ValueError:
            return {
                "ingredient": ingredient,
                "unavailable": True,
                "source": "fallback_invalid_response",
            }

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(
            *(
                fetch_nutrition(client, ingredient)
                for ingredient in ingredients
            )
        )

    return jsonify(dict(zip(ingredients, results)))

@recipes_bp.get("/nutrition")
async def get_recipe_nutrition():
    base_url = current_app.config["SLOW_SERVICE_BASE_URL"].rstrip("/")

    urls = [
        f"{base_url}/nutrition/eggs",
        f"{base_url}/nutrition/tomatoes",
        f"{base_url}/nutrition/chicken",
    ]

    async with httpx.AsyncClient() as client:
        responses = await asyncio.gather(
            *(client.get(url) for url in urls)
        )

    for response in responses:
        response.raise_for_status()

    return jsonify({
        "eggs": responses[0].json(),
        "tomatoes": responses[1].json(),
        "chicken": responses[2].json(),
    })


@recipes_bp.get("")
def list_recipes():
    if "Authorization" in request.headers:
        identity = current_identity()

        recipes = list_recipes_for_user(identity)

        response = jsonify([
            recipe.to_dict()
            for recipe in recipes
        ])

        response.headers["X-Cache"] = "BYPASS"
        response.headers["Cache-Control"] = "no-store"

        return response

    recipes, cache_status = get_cached_public_recipes()

    response = jsonify(recipes)

    response.headers["X-Cache"] = cache_status
    response.headers["Cache-Control"] = "no-store"

    return response


@recipes_bp.get("/<int:recipe_id>")
def get_recipe(recipe_id):
    identity = current_identity()

    recipe = get_visible_recipe(
        recipe_id, identity
    )

    if recipe is None:
        return jsonify({
            "error": "recipe not found"
        }), 404

    return jsonify(recipe.to_dict())


@recipes_bp.post("")
def create_recipe():
    user_id = current_user_id()

    if user_id is None:
        return jsonify({
            "error": "log in first"
        }), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "a JSON body is required"
        }), 400

    title = data.get("title")
    ingredients = data.get("ingredients")
    instructions = data.get("instructions", "")
    is_public = data.get("is_public", False)

    for name, value in (
        ("title", title),
        ("ingredients", ingredients),
        ("instructions", instructions)
    ):
        if not isinstance(value, str):
            return jsonify({
                "error": f"{name} must be text"
            }), 400

        if name != "instructions" and not value.strip():
            return jsonify({
                "error": f"{name} cannot be empty"
            }), 400

        if len(value) > 10000:
            return jsonify({
                "error": f"{name} is too long"
            }), 400

    if not isinstance(is_public, bool):
        return jsonify({
            "error": "is_public must be boolean"
        }), 400

    if "owner_id" in data or "user_id" in data:
        return jsonify({
            "error": "owner_id cannot be supplied"
        }), 400

    recipe = Recipe(
        title=title.strip(),
        ingredients=ingredients.strip(),
        instructions=instructions.strip(),
        is_public=int(is_public),
        user_id=user_id
    )

    try:
        db.session.add(recipe)
        db.session.flush()

        result = recipe.to_dict()

        with cache_lock:
            db.session.commit()
            invalidate_public_recipes()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "error": "a recipe with that title already exists"
        }), 409

    return jsonify(result), 201


@recipes_bp.patch("/<int:recipe_id>")
@owner_or_admin_required
def update_recipe(recipe_id):
    identity = g.identity

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "a JSON body is required"
        }), 400

    values = {}

    for column in (
        "title",
        "ingredients",
        "instructions"
    ):
        if column in data:
            value = data[column]

            if not isinstance(value, str):
                return jsonify({
                    "error": f"{column} must be text"
                }), 400

            if column != "instructions" and not value.strip():
                return jsonify({
                    "error": f"{column} cannot be empty"
                }), 400

            if len(value) > 10000:
                return jsonify({
                    "error": f"{column} is too long"
                }), 400

            values[column] = value.strip()

    if "is_public" in data:
        if not isinstance(data["is_public"], bool):
            return jsonify({
                "error": "is_public must be boolean"
            }), 400

        values["is_public"] = int(
            data["is_public"]
        )

    if "owner_id" in data or "user_id" in data:
        return jsonify({
            "error": "ownership cannot be changed"
        }), 400

    if not values:
        return jsonify({
            "error": "nothing to update"
        }), 400

    statement = update(Recipe).where(
        Recipe.id == recipe_id
    )

    if identity["role"] != "admin":
        statement = statement.where(
            Recipe.user_id == identity["id"]
        )

    try:
        result = db.session.execute(
            statement.values(**values)
        )

        if result.rowcount == 0:
            db.session.rollback()

            return jsonify({
                "error": "recipe changed; retry"
            }), 409

        recipe = db.session.get(
            Recipe, recipe_id
        )

        db.session.refresh(recipe)

        response = recipe.to_dict()

        with cache_lock:
            db.session.commit()
            invalidate_public_recipes()

    except IntegrityError:
        db.session.rollback()

        return jsonify({
            "error": "a recipe with that title already exists"
        }), 409

    return jsonify(response), 200


@recipes_bp.delete("/<int:recipe_id>")
@owner_or_admin_required
def delete_recipe(recipe_id):
    identity = g.identity

    statement = delete(Recipe).where(
        Recipe.id == recipe_id
    )

    if identity["role"] != "admin":
        statement = statement.where(
            Recipe.user_id == identity["id"]
        )

    result = db.session.execute(statement)

    if result.rowcount == 0:
        db.session.rollback()

        return jsonify({
            "error": "recipe changed; retry"
        }), 409

    with cache_lock:
        db.session.commit()
        invalidate_public_recipes()

    return "", 204
