from flask import Blueprint, g, jsonify

from ..middleware import login_required
from ..services.favorites import (
    add_favorite,
    remove_favorite,
    list_favorites
)


favorites_bp = Blueprint("favorites", __name__)


@favorites_bp.after_request
def prevent_favorites_caching(response):
    response.headers["Cache-Control"] = "no-store"
    return response


@favorites_bp.post("/recipes/<int:recipe_id>/favorite")
@login_required
def create_favorite(recipe_id):
    result, status = add_favorite(
        recipe_id,
        g.identity
    )

    return jsonify(result), status


@favorites_bp.delete("/recipes/<int:recipe_id>/favorite")
@login_required
def delete_favorite(recipe_id):
    result, status = remove_favorite(
        recipe_id,
        g.identity
    )

    if status == 204:
        return "", 204

    return jsonify(result), status


@favorites_bp.get("/favorites")
@login_required
def get_favorites():
    result, status = list_favorites(
        g.identity
    )

    return jsonify(result), status
