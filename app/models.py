from .extensions import db


class User(db.Model):
    __tablename__ = "users"

    __table_args__ = (
        db.CheckConstraint(
            "role IN ('user', 'admin')",
            name="ck_users_valid_role"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.Text,
        nullable=False,
        unique=True
    )

    email = db.Column(
        db.Text,
        nullable=False,
        unique=True
    )

    password_hash = db.Column(
        db.Text,
        nullable=False
    )

    name = db.Column(db.Text)
    phone = db.Column(db.Text)
    address = db.Column(db.Text)

    role = db.Column(
        db.Text,
        nullable=False,
        server_default="user"
    )

    recipes = db.relationship(
        "Recipe",
        back_populates="user"
    )

    favorites = db.relationship(
        "Favorite",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True
    )


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(
        db.Text,
        nullable=False,
        unique=True
    )

    ingredients = db.Column(
        db.Text,
        nullable=False
    )

    instructions = db.Column(
        db.Text,
        nullable=False,
        server_default=db.text("''")
    )

    is_public = db.Column(
        db.Integer,
        nullable=False,
        server_default=db.text("1")
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    user = db.relationship(
        "User",
        back_populates="recipes"
    )

    favorites = db.relationship(
        "Favorite",
        back_populates="recipe",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "ingredients": self.ingredients,
            "instructions": self.instructions,
            "is_public": bool(self.is_public)
        }


class Favorite(db.Model):
    __tablename__ = "favorites"

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "recipe_id",
            name="uq_favorites_user_recipe"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    recipe_id = db.Column(
        db.Integer,
        db.ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.now()
    )

    user = db.relationship(
        "User",
        back_populates="favorites"
    )

    recipe = db.relationship(
        "Recipe",
        back_populates="favorites"
    )
