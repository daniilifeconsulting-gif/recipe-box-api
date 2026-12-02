import sqlite3
import jwt
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, jsonify, request
from werkzeug.security import generate_password_hash, check_password_hash

from ..db import get_db

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return jsonify({"error": "valid username required"}), 400

    if not isinstance(email, str) or "@" not in email:
        return jsonify({"error": "valid email required"}), 400

    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        return jsonify({"error": "password must be 12-128 characters"}), 400

    username = username.strip()
    email = email.strip().lower()

    if len(username) > 50 or len(email) > 254:
        return jsonify({"error": "input too long"}), 400

    password_hash = generate_password_hash(
        password, method="pbkdf2:sha256"
    )

    db = get_db()

    try:
        db.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (username, email, password_hash)
        )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return jsonify({"error": "username or email already exists"}), 409

    return jsonify({"message": "user registered"}), 201


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body required"}), 400

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return jsonify({"error": "valid username required"}), 400

    if not isinstance(password, str) or not password:
        return jsonify({"error": "valid password required"}), 400

    if len(username) > 50 or len(password) > 128:
        return jsonify({"error": "invalid credentials"}), 400

    secret = current_app.config.get("JWT_SECRET_KEY")

    if not secret:
        return jsonify({"error": "authentication unavailable"}), 503

    db = get_db()
    user = db.execute(
        "SELECT id, username, password_hash, role FROM users WHERE username = ?",
        (username.strip(),)
    ).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "invalid credentials"}), 401

    now = datetime.now(timezone.utc)

    token = jwt.encode(
    {
        "sub": str(user["id"]),
        "username": user["username"],
        "role": user["role"],
        "iat": now,
        "exp": now + timedelta(minutes=30)
    },
    secret,
    algorithm="HS256"
)

    return jsonify({
        "username": user["username"],
        "token": token
    }), 200
