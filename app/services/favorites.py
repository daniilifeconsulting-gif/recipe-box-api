from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Favorite, Recipe
from ..recipe_data import get_visible_recipe, visible_recipes


def add_favorite(recipe_id, identity):
    if identity is None:
        return {"error": "log in first"}, 401

    recipe = get_visible_recipe(recipe_id, identity)

    if recipe is None:
        return {"error": "recipe not found"}, 404

    favorite = Favorite(
        user_id=identity["id"],
        recipe_id=recipe_id
    )

    try:
        db.session.add(favorite)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        if get_visible_recipe(recipe_id, identity) is None:
            return {"error": "recipe not found"}, 404

        existing = db.session.scalar(
            select(Favorite).where(
                Favorite.user_id == identity["id"],
                Favorite.recipe_id == recipe_id
            )
        )

        if existing is not None:
            return {"error": "recipe already favorited"}, 409

        raise

    return {
        "message": "recipe added to favorites",
        "recipe_id": recipe_id
    }, 201


def remove_favorite(recipe_id, identity):
    if identity is None:
        return {"error": "log in first"}, 401

    statement = delete(Favorite).where(
        Favorite.user_id == identity["id"],
        Favorite.recipe_id == recipe_id
    )

    result = db.session.execute(statement)

    if result.rowcount == 0:
        db.session.rollback()
        return {"error": "favorite not found"}, 404

    db.session.commit()

    return None, 204


def list_favorites(identity):
    if identity is None:
        return {"error": "log in first"}, 401

    statement = (
        visible_recipes(identity)
        .join(
            Favorite,
            Favorite.recipe_id == Recipe.id
        )
        .where(
            Favorite.user_id == identity["id"]
        )
        .order_by(
            Favorite.created_at.desc(),
            Favorite.id.desc()
        )
    )

    recipes = db.session.scalars(statement).all()

    return [
        recipe.to_dict()
        for recipe in recipes
    ], 200
