"""Shared security configuration for Recipe Box microservices."""

import os
import hmac
from pathlib import Path
from functools import wraps

import jwt

from dotenv import load_dotenv
from flask import request, jsonify


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


def required_env(name):
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Required environment variable missing: {name}"
        )

    return value


JWT_SECRET_KEY = required_env("JWT_SECRET_KEY")
INTERNAL_SERVICE_TOKEN = required_env("INTERNAL_SERVICE_TOKEN")

JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_MINUTES = 30
JWT_ISSUER = "recipe-box-users"
JWT_AUDIENCE = "recipe-box-microservices"

USERS_SERVICE_URL = "http://127.0.0.1:5001"
RECIPES_SERVICE_URL = "http://127.0.0.1:5002"

DOWNSTREAM_TIMEOUT = 2.0

INTERNAL_TOKEN_HEADER = "X-Internal-Service-Token"


if len(JWT_SECRET_KEY.encode("utf-8")) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY must be at least 32 bytes"
    )


if len(INTERNAL_SERVICE_TOKEN) < 32:
    raise RuntimeError("Internal service token is too short")


if JWT_SECRET_KEY == INTERNAL_SERVICE_TOKEN:
    raise RuntimeError(
        "JWT secret and internal token must be different"
    )


def verify_access_token(token):
    try:
        claims = jwt.decode(
            token,
            JWT_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            issuer=JWT_ISSUER,
            audience=JWT_AUDIENCE,
            options={
                "require": [
                    "sub",
                    "iat",
                    "exp",
                    "iss",
                    "aud"
                ]
            }
        )

        user_id = int(claims["sub"])

        if user_id <= 0:
            return None

        return claims

    except (
        jwt.InvalidTokenError,
        ValueError,
        TypeError,
        KeyError
    ):
        return None


def get_request_identity():
    authorization = request.headers.get(
        "Authorization",
        ""
    )

    parts = authorization.split()

    if len(parts) != 2:
        return None

    if parts[0].lower() != "bearer":
        return None

    return verify_access_token(parts[1])


def internal_service_required(view):

    @wraps(view)
    def wrapped(*args, **kwargs):

        supplied_token = request.headers.get(
            INTERNAL_TOKEN_HEADER,
            ""
        )

        valid = hmac.compare_digest(
            supplied_token.encode("utf-8"),
            INTERNAL_SERVICE_TOKEN.encode("utf-8")
        )

        if not valid:
            return jsonify({
                "error": "invalid internal service token"
            }), 403

        return view(*args, **kwargs)

    return wrapped
