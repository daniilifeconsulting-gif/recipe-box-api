import pytest

from app import create_app
from sqlalchemy import select, func
from app.extensions import db
from app.models import User, Recipe



@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "testing-only-secret-key-not-for-production"
    )
    monkeypatch.setenv(
        "DATABASE_PATH",
        str(tmp_path / "unused.db")
    )

    app = create_app("testing")
    assert app.config["TESTING"] is True

    yield app.test_client()


VALID_USER = {
    "username": "test_user",
    "email": "test@example.com",
    "password": "SecureTestPassword123"
}


def register_user(client):
    response = client.post("/register", json=VALID_USER)
    assert response.status_code == 201
    return response


def user_count(client):
    with client.application.app_context():
        return db.session.scalar(
            select(func.count()).select_from(User)
        )


def test_successful_registration(client):
    response = register_user(client)

    assert response.get_json() == {
        "message": "user registered"
    }
    assert user_count(client) == 1

    with client.application.app_context():
        user = db.session.scalar(select(User))

        assert user is not None
        assert user.role == "user"
        assert user.password_hash != VALID_USER["password"]

@pytest.mark.parametrize("field,value", [
    ("username", "another_user"),
    ("email", "another@example.com"),
])
def test_duplicate_registration(client, field, value):
    register_user(client)

    data = VALID_USER.copy()
    data[field] = value

    response = client.post("/register", json=data)

    assert response.status_code == 409
    assert response.get_json() == {
        "error": "username or email already exists"
    }
    assert user_count(client) == 1


@pytest.mark.parametrize("field,value,error", [
    ("username", None, "valid username required"),
    ("email", None, "valid email required"),
    ("email", "invalid-email", "valid email required"),
    ("password", "short", "password must be 12-128 characters"),
    ("password", "a" * 129, "password must be 12-128 characters"),
])
def test_invalid_registration(client, field, value, error):
    data = VALID_USER.copy()

    if value is None:
        data.pop(field)
    else:
        data[field] = value

    response = client.post("/register", json=data)

    assert response.status_code == 400
    assert response.get_json() == {"error": error}
    assert user_count(client) == 0


def test_successful_login(client):
    register_user(client)

    response = client.post("/login", json={
        "username": VALID_USER["username"],
        "password": VALID_USER["password"]
    })

    assert response.status_code == 200

    data = response.get_json()

    assert data["username"] == VALID_USER["username"]
    assert data["token"]


@pytest.mark.parametrize("credentials,status,error", [
    (
        {"username": "test_user", "password": "wrong"},
        401,
        "invalid credentials"
    ),
    (
        {"username": "unknown_user", "password": "wrong"},
        401,
        "invalid credentials"
    ),
    (
        {"password": "SecureTestPassword123"},
        400,
        "valid username required"
    ),
    (
        {"username": "test_user"},
        400,
        "valid password required"
    ),
])
def test_failed_login(client, credentials, status, error):
    register_user(client)

    response = client.post("/login", json=credentials)

    assert response.status_code == status
    assert response.get_json() == {"error": error}
    assert "token" not in response.get_json()


@pytest.fixture
def protected_data(client):
    tokens = {}
    users = {}

    for username in ("owner", "other", "admin"):
        response = client.post("/register", json={
            "username": username,
            "email": f"{username}@example.com",
            "password": "SecureTestPassword123"
        })
        assert response.status_code == 201

    with client.application.app_context():
        admin = db.session.scalar(
            select(User).where(User.username == "admin")
        )
        assert admin is not None
        admin.role = "admin"

        for user in db.session.scalars(select(User)):
            users[user.username] = user.id

        recipes = [
            ("Public Recipe", 1, users["owner"]),
            ("Owner Private Recipe", 0, users["owner"]),
            ("Other Private Recipe", 0, users["other"])
        ]

        for title, public, owner_id in recipes:
            db.session.add(
                Recipe(
                    title=title,
                    ingredients="Test ingredients",
                    instructions="",
                    is_public=public,
                    owner_id=owner_id
                )
            )

        db.session.commit()

    for username in users:
        response = client.post("/login", json={
            "username": username,
            "password": "SecureTestPassword123"
        })

        assert response.status_code == 200
        tokens[username] = response.get_json()["token"]

    return tokens


def auth_headers(token):
    if token is None:
        return {}

    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("token_type", ["missing", "invalid"])
def test_public_recipe_access(client, protected_data, token_type):
    token = None if token_type == "missing" else "invalid-token"

    response = client.get(
        "/recipes",
        headers=auth_headers(token)
    )

    assert response.status_code == 200
    titles = {r["title"] for r in response.get_json()}
    assert titles == {"Public Recipe"}


@pytest.mark.parametrize("username,private_title", [
    ("owner", "Owner Private Recipe"),
    ("other", "Other Private Recipe"),
])
def test_regular_user_recipe_access(
    client, protected_data, username, private_title
):
    response = client.get(
        "/recipes",
        headers=auth_headers(protected_data[username])
    )

    assert response.status_code == 200

    titles = {r["title"] for r in response.get_json()}

    assert titles == {"Public Recipe", private_title}


def test_admin_recipe_access(client, protected_data):
    response = client.get(
        "/recipes",
        headers=auth_headers(protected_data["admin"])
    )

    assert response.status_code == 200

    titles = {r["title"] for r in response.get_json()}

    assert titles == {
        "Public Recipe",
        "Owner Private Recipe",
        "Other Private Recipe"
    }


@pytest.mark.parametrize("token_type", ["missing", "invalid"])
def test_unauthenticated_update(
    client, protected_data, token_type
):
    token = None if token_type == "missing" else "invalid-token"

    response = client.patch(
        "/recipes/1",
        json={"title": "Unauthorized Change"},
        headers=auth_headers(token)
    )

    assert response.status_code == 401
    assert response.get_json() == {
        "error": "log in first"
    }


def test_nonowner_update(client, protected_data):
    response = client.patch(
        "/recipes/1",
        json={"title": "Unauthorized Change"},
        headers=auth_headers(protected_data["other"])
    )

    assert response.status_code == 403
    assert response.get_json() == {
        "error": "forbidden: you do not own this recipe"
    }


@pytest.mark.parametrize("username", ["owner", "admin"])
def test_authorized_update(client, protected_data, username):
    response = client.patch(
        "/recipes/1",
        json={"title": "Updated Recipe"},
        headers=auth_headers(protected_data[username])
    )

    assert response.status_code == 200
    assert response.get_json()["title"] == "Updated Recipe"


@pytest.mark.parametrize("problem", [
    "expired",
    "missing_claim",
    "wrong_signature"
])
def test_invalid_jwt_edge_cases(client, protected_data, problem):
    import jwt
    from datetime import datetime, timedelta, timezone

    secret = client.application.config["JWT_SECRET_KEY"]
    now = datetime.now(timezone.utc)

    with client.application.app_context():
        user = db.session.scalar(
            select(User).where(User.username == "owner")
        )
        assert user is not None
        user_id = user.id

    claims = {
        "sub": str(user_id),
        "iat": now - timedelta(minutes=10),
        "exp": now + timedelta(minutes=30)
    }

    if problem == "expired":
        claims["exp"] = now - timedelta(minutes=1)

    elif problem == "missing_claim":
        claims.pop("exp")

    elif problem == "wrong_signature":
        secret = "different-testing-only-signing-key"

    token = jwt.encode(
        claims,
        secret,
        algorithm="HS256"
    )

    response = client.get(
        "/recipes",
        headers=auth_headers(token)
    )

    assert response.status_code == 200
    assert {r["title"] for r in response.get_json()} == {
        "Public Recipe"
    }

    response = client.patch(
        "/recipes/1",
        json={"title": "Unauthorized Update"},
        headers=auth_headers(token)
    )

    assert response.status_code == 401
    assert response.get_json() == {
        "error": "log in first"
    }


def test_deleted_user_token(client, protected_data):
    token = protected_data["admin"]

    with client.application.app_context():
        admin = db.session.scalar(
            select(User).where(User.username == "admin")
        )
        assert admin is not None
        db.session.delete(admin)
        db.session.commit()

    response = client.patch(
        "/recipes/1",
        json={"title": "Unauthorized Update"},
        headers=auth_headers(token)
    )

    assert response.status_code == 401
    assert response.get_json() == {
        "error": "log in first"
    }


@pytest.mark.parametrize("token_type", [
    "missing",
    "invalid",
    "valid"
])
def test_recipe_creation_authentication(
    client, protected_data, token_type
):
    tokens = {
        "missing": None,
        "invalid": "invalid-token",
        "valid": protected_data["owner"]
    }

    response = client.post(
        "/recipes",
        json={
            "title": "New Test Recipe",
            "ingredients": "Test ingredients",
            "instructions": "Mix ingredients",
            "is_public": False
        },
        headers=auth_headers(tokens[token_type])
    )

    with client.application.app_context():
        recipe = db.session.scalar(
            select(Recipe).where(
                Recipe.title == "New Test Recipe"
            )
        )

        owner = db.session.scalar(
            select(User).where(User.username == "owner")
        )
        assert owner is not None

        if token_type == "valid":
            assert response.status_code == 201
            assert response.get_json()["title"] == "New Test Recipe"
            assert recipe is not None
            assert recipe.owner_id == owner.id

        else:
            assert response.status_code == 401
            assert response.get_json() == {
                "error": "log in first"
            }
            assert recipe is None
