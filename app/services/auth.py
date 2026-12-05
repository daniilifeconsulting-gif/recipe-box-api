from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
import jwt
from datetime import datetime, timedelta, timezone

from flask import current_app
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from ..extensions import db
from ..models import User


def register_user(data):
    if not isinstance(data, dict):
        return {"error": "JSON body required"}, 400

    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return {"error": "valid username required"}, 400

    if not isinstance(email, str) or "@" not in email:
        return {"error": "valid email required"}, 400

    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        return {"error": "password must be 12-128 characters"}, 400

    username = username.strip()
    email = email.strip().lower()

    if len(username) > 50 or len(email) > 254:
        return {"error": "input too long"}, 400

    password_hash = generate_password_hash(
        password, method="pbkdf2:sha256"
    )

    user = User(
        username=username,
        email=email,
        password_hash=password_hash
    )

    try:
        db.session.add(user)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return {"error": "username or email already exists"}, 409

    return {"message": "user registered"}, 201


def create_access_token(user, secret):
    now = datetime.now(timezone.utc)

    return jwt.encode(
        {
            "sub": str(user.id),
            "username": user.username,
            "role": user.role,
            "iat": now,
            "exp": now + timedelta(minutes=30)
        },
        secret,
        algorithm="HS256"
    )


def authenticate_user(data):
    if not isinstance(data, dict):
        return {"error": "JSON body required"}, 400

    username = data.get("username")
    password = data.get("password")

    if not isinstance(username, str) or not username.strip():
        return {"error": "valid username required"}, 400

    if not isinstance(password, str) or not password:
        return {"error": "valid password required"}, 400

    if len(username) > 50 or len(password) > 128:
        return {"error": "invalid credentials"}, 400

    secret = current_app.config.get("JWT_SECRET_KEY")

    if not secret:
        return {"error": "authentication unavailable"}, 503

    user = db.session.scalar(
        select(User).where(
            User.username == username.strip()
        )
    )

    if not user or not check_password_hash(
        user.password_hash, password
    ):
        return {"error": "invalid credentials"}, 401

    token = create_access_token(user, secret)

    return {
        "username": user.username,
        "token": token
    }, 200


def verify_access_token(token, secret):
    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp"]}
        )

        user_id = int(claims["sub"])

        if user_id <= 0:
            return None

        return user_id

    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None
