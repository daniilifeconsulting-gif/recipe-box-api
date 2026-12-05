from sqlalchemy import select, or_

from .extensions import db
from .models import Recipe


def visible_recipes(identity):
    statement = select(Recipe)

    if identity and identity["role"] == "admin":
        return statement

    if identity:
        return statement.where(
            or_(
                Recipe.is_public == 1,
                Recipe.owner_id == identity["id"]
            )
        )

    return statement.where(Recipe.is_public == 1)


def list_recipes_for_user(identity):
    statement = visible_recipes(identity).order_by(
        Recipe.id
    )

    return db.session.scalars(statement).all()


def get_visible_recipe(recipe_id, identity):
    statement = visible_recipes(identity).where(
        Recipe.id == recipe_id
    )

    return db.session.scalar(statement)
