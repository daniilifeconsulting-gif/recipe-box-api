"""Initialize the database using Alembic and seed recipes."""

import secrets

from flask_migrate import upgrade
from sqlalchemy import select, func
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User, Recipe


SEED = [
    (
        "Shakshuka",
        "eggs, tomatoes, peppers, onion, cumin, paprika",
        "Simmer the sauce, crack in the eggs, cover until just set.",
        1,
    ),
    (
        "Overnight oats",
        "rolled oats, milk, yogurt, chia seeds, honey",
        "Stir everything together and refrigerate overnight.",
        1,
    ),
    (
        "Secret family hot sauce",
        "habaneros, garlic, vinegar, a secret ingredient",
        "If we wrote it down here, it wouldn't be a secret.",
        0,
    ),
]


def initialize_database():
    app = create_app("development")

    with app.app_context():

        # Apply the existing Alembic migrations.
        upgrade()

        # Check whether recipes already exist.
        existing = db.session.scalar(
            select(func.count()).select_from(Recipe)
        )

        if existing:
            print(
                f"Database already has {existing} recipes "
                "- nothing to do."
            )
            return

        try:
            # Find or create the dedicated seed owner.
            owner = db.session.scalar(
                select(User).where(
                    User.username == "seed_recipe_owner",
                    User.email == "seed-owner@localhost.invalid"
                )
            )

            if owner is None:
                owner = User(
                    username="seed_recipe_owner",
                    email="seed-owner@localhost.invalid",
                    password_hash=generate_password_hash(
                        secrets.token_urlsafe(48),
                        method="pbkdf2:sha256"
                    ),
                    role="user"
                )

                db.session.add(owner)
                db.session.flush()

            # Create recipes using SQLAlchemy models.
            for title, ingredients, instructions, public in SEED:
                recipe = Recipe(
                    title=title,
                    ingredients=ingredients,
                    instructions=instructions,
                    is_public=public,
                    owner_id=owner.id
                )

                db.session.add(recipe)

            db.session.commit()

            print(
                f"Database initialized and seeded "
                f"with {len(SEED)} recipes."
            )

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    initialize_database()