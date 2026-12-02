import sqlite3

from flask import Blueprint, g, jsonify, request

from app import (
    get_db,
    recipe_to_dict,
    current_identity,
    current_user_id,
    owner_or_admin_required
)

recipes_bp = Blueprint("recipes", __name__, url_prefix="/recipes")


@recipes_bp.get("")
def list_recipes():
    identity = current_identity()
    db = get_db()

    if identity and identity["role"] == "admin":
        rows = db.execute(
            "SELECT * FROM recipes ORDER BY id"
        ).fetchall()
    else:
        user_id = identity["id"] if identity else None

        rows = db.execute(
            "SELECT * FROM recipes "
            "WHERE is_public = 1 OR owner_id = ? "
            "ORDER BY id",
            (user_id,)
        ).fetchall()

    return jsonify([recipe_to_dict(r) for r in rows])


@recipes_bp.get("/<int:recipe_id>")
def get_recipe(recipe_id):
    identity = current_identity()
    db = get_db()

    if identity and identity["role"] == "admin":
        row = db.execute(
            "SELECT * FROM recipes WHERE id = ?",
            (recipe_id,)
        ).fetchone()
    else:
        user_id = identity["id"] if identity else None

        row = db.execute(
            "SELECT * FROM recipes "
            "WHERE id = ? AND (is_public = 1 OR owner_id = ?)",
            (recipe_id, user_id)
        ).fetchone()

    if row is None:
        return jsonify({"error": "recipe not found"}), 404

    return jsonify(recipe_to_dict(row))


@recipes_bp.post("")
def create_recipe():
    user_id = current_user_id()

    if user_id is None:
        return jsonify({"error": "log in first"}), 401

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "a JSON body is required"}), 400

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
            return jsonify({"error": f"{name} must be text"}), 400

        if name != "instructions" and not value.strip():
            return jsonify({"error": f"{name} cannot be empty"}), 400

        if len(value) > 10000:
            return jsonify({"error": f"{name} is too long"}), 400

    if not isinstance(is_public, bool):
        return jsonify({"error": "is_public must be boolean"}), 400

    if "owner_id" in data:
        return jsonify({"error": "owner_id cannot be supplied"}), 400

    db = get_db()

    try:
        cur = db.execute(
            """INSERT INTO recipes
                (title, ingredients, instructions, is_public, owner_id)
                VALUES (?, ?, ?, ?, ?)""",
            (
                title.strip(),
                ingredients.strip(),
                instructions.strip(),
                int(is_public),
                user_id
            )
        )
        db.commit()

    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (cur.lastrowid,)
    ).fetchone()

    return jsonify(recipe_to_dict(row)), 201


@recipes_bp.patch("/<int:recipe_id>")
@owner_or_admin_required
def update_recipe(recipe_id):
    identity = g.identity

    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({"error": "a JSON body is required"}), 400

    fields, values = [], []

    for column in ("title", "ingredients", "instructions"):
        if column in data:
            value = data[column]

            if not isinstance(value, str):
                return jsonify({"error": f"{column} must be text"}), 400

            if column != "instructions" and not value.strip():
                return jsonify({"error": f"{column} cannot be empty"}), 400

            if len(value) > 10000:
                return jsonify({"error": f"{column} is too long"}), 400

            fields.append(f"{column} = ?")
            values.append(value.strip())

    if "is_public" in data:
        if not isinstance(data["is_public"], bool):
            return jsonify({"error": "is_public must be boolean"}), 400

        fields.append("is_public = ?")
        values.append(int(data["is_public"]))

    if "owner_id" in data:
        return jsonify({"error": "ownership cannot be changed"}), 400

    if not fields:
        return jsonify({"error": "nothing to update"}), 400

    db = get_db()

    values.extend((recipe_id, identity["id"], identity["role"]))

    try:
        cur = db.execute(
            f"UPDATE recipes SET {', '.join(fields)} WHERE id = ? "
            "AND (owner_id = ? OR ? = 'admin')",
            values
        )

        if cur.rowcount == 0:
            db.rollback()
            return jsonify({"error": "recipe changed; retry"}), 409

        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({"error": "a recipe with that title already exists"}), 409

    row = db.execute(
        "SELECT * FROM recipes WHERE id = ?",
        (recipe_id,)
    ).fetchone()

    return jsonify(recipe_to_dict(row)), 200


@recipes_bp.delete("/<int:recipe_id>")
@owner_or_admin_required
def delete_recipe(recipe_id):
    identity = g.identity

    db = get_db()

    cur = db.execute(
        "DELETE FROM recipes WHERE id = ? "
        "AND (owner_id = ? OR ? = 'admin')",
        (recipe_id, identity["id"], identity["role"])
    )

    if cur.rowcount == 0:
        db.rollback()
        return jsonify({"error": "recipe changed; retry"}), 409

    db.commit()

    return "", 204
