
"""Independent users and authentication microservice."""

from datetime import datetime, timedelta, timezone

import jwt

from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import URL
from microservices.users_config import UsersConfig

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from microservices.shared import (
    PROJECT_ROOT,
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    JWT_EXPIRATION_MINUTES,
    JWT_ISSUER,
    JWT_AUDIENCE,
    get_request_identity,
    internal_service_required
)


db = SQLAlchemy()
migrate = Migrate()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri="memory://"
)


class User(db.Model):
    """User accounts owned exclusively by this service."""

    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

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

    __table_args__ = (
        db.CheckConstraint(
            "role IN ('user', 'admin')",
            name="ck_users_valid_role"
        ),
    )


def create_access_token(user):
    """Create a signed JWT for an authenticated user."""

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "iat": now,
        "exp": now + timedelta(
            minutes=JWT_EXPIRATION_MINUTES
        )
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )


def create_app(database_path=None, *, enable_rate_limits=True):
    """Create and configure the users service."""

    app = Flask(__name__)

    app.config.from_object(UsersConfig)

    if database_path is None:
        database_uri = UsersConfig.database_uri()
    else:
        database_uri = URL.create(
            "sqlite",
            database=str(database_path)
        )

    app.config["SQLALCHEMY_DATABASE_URI"] = database_uri

    app.config[
        "SQLALCHEMY_TRACK_MODIFICATIONS"
    ] = False

    app.config["RATELIMIT_ENABLED"] = enable_rate_limits
    app.config["RATELIMIT_HEADERS_ENABLED"] = True

    db.init_app(app)
    migrate.init_app(app, db)
    limiter.init_app(app)

    @app.errorhandler(429)
    def rate_limit_exceeded(error):

        response = error.get_response()

        response.set_data(app.json.dumps({
            "error": "rate limit exceeded",
            "message": "Too many requests. Try again later."
        }))

        response.content_type = "application/json"

        return response

    @app.get("/health")
    def health():
        return jsonify({
            "service": "users",
            "status": "healthy"
        }), 200

    @app.post("/register")
    @limiter.limit("3 per minute")
    def register():

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "error": "valid JSON required"
            }), 400

        username = data.get("username")
        email = data.get("email")
        password = data.get("password")

        if (
            not isinstance(username, str)
            or not username.strip()
            or len(username.strip()) > 50
        ):
            return jsonify({
                "error": "valid username required"
            }), 400

        if (
            not isinstance(email, str)
            or "@" not in email.strip()
            or len(email.strip()) > 254
        ):
            return jsonify({
                "error": "valid email required"
            }), 400

        if (
            not isinstance(password, str)
            or not 12 <= len(password) <= 128
        ):
            return jsonify({
                "error": (
                    "password must be between "
                    "12 and 128 characters"
                )
            }), 400

        user = User(
            username=username.strip(),
            email=email.strip().lower(),
            password_hash=generate_password_hash(
                password,
                method="pbkdf2:sha256"
            ),
            role="user"
        )

        try:
            db.session.add(user)
            db.session.commit()

        except IntegrityError:
            db.session.rollback()

            return jsonify({
                "error": "username/email already exists"
            }), 409

        return jsonify({
            "message": "user registered"
        }), 201

    @app.post("/login")
    @limiter.limit("5 per minute")
    def login():

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            return jsonify({
                "error": "valid JSON required"
            }), 400

        username = data.get("username")
        password = data.get("password")

        if (
            not isinstance(username, str)
            or not username.strip()
            or len(username.strip()) > 50
        ):
            return jsonify({
                "error": "valid username required"
            }), 400

        if (
            not isinstance(password, str)
            or not password
            or len(password) > 128
        ):
            return jsonify({
                "error": "valid password required"
            }), 400

        user = db.session.scalar(
            select(User).where(
                User.username == username.strip()
            )
        )

        if user is None or not check_password_hash(
            user.password_hash,
            password
        ):
            return jsonify({
                "error": "invalid credentials"
            }), 401

        return jsonify({
            "username": user.username,
            "token": create_access_token(user)
        }), 200

    @app.get("/internal/identity")
    @internal_service_required
    def identity():
        """Return current identity to a trusted service."""

        claims = get_request_identity()

        if claims is None:
            return jsonify({
                "error": "log in first"
            }), 401

        user = db.session.get(
            User,
            int(claims["sub"])
        )

        if user is None:
            return jsonify({
                "error": "log in first"
            }), 401

        return jsonify({
            "id": user.id,
            "username": user.username,
            "role": user.role
        }), 200

    return app


if __name__ == "__main__":

    app = create_app()

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        use_reloader=False
    )
