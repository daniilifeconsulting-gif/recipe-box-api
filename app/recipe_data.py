def list_recipes_for_user(db, identity):
    if identity and identity["role"] == "admin":
        return db.execute(
            "SELECT * FROM recipes ORDER BY id"
        ).fetchall()

    user_id = identity["id"] if identity else None

    return db.execute(
        "SELECT * FROM recipes "
        "WHERE is_public = 1 OR owner_id = ? "
        "ORDER BY id",
        (user_id,)
    ).fetchall()
