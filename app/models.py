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
        back_populates="owner"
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

    owner_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    owner = db.relationship(
        "User",
        back_populates="recipes"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "ingredients": self.ingredients,
            "instructions": self.instructions,
            "is_public": bool(self.is_public)
        }
