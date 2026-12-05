import pytest

from app import create_app
from app.extensions import db
from app.models import User, Recipe


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "testing-only-secret-key-at-least-32-characters"
    )
    monkeypatch.setenv(
        "DATABASE_PATH",
        str(tmp_path / "unused.db")
    )

    app = create_app("testing")

    assert app.config["TESTING"]

    with app.test_client() as client:
        yield client


@pytest.fixture
def recipe_data(client):
    password = "SecureTestPassword123"
    headers = {}

    for username in ("owner", "other", "admin"):
        response = client.post(
            "/register",
            json={
                "username": username,
                "email": f"{username}@example.com",
                "password": password
            }
        )

        assert response.status_code == 201

    with client.application.app_context():
        admin = db.session.scalar(
            db.select(User).where(
                User.username == "admin"
            )
        )

        admin.role = "admin"
        db.session.commit()

    for username in ("owner", "other", "admin"):
        response = client.post(
            "/login",
            json={
                "username": username,
                "password": password
            }
        )

        assert response.status_code == 200

        headers[username] = {
            "Authorization":
                f"Bearer {response.get_json()['token']}"
        }

    ids = {}

    for visibility in ("public", "private"):
        response = client.post(
            "/recipes",
            headers=headers["owner"],
            json={
                "title": f"{visibility} recipe",
                "ingredients": "flour, water",
                "instructions": "mix ingredients",
                "is_public": visibility == "public"
            }
        )

        assert response.status_code == 201

        ids[visibility] = response.get_json()["id"]

    return headers, ids


def test_public_recipe_detail(client, recipe_data):
    headers, ids = recipe_data

    response = client.get(
        f"/recipes/{ids['public']}"
    )

    assert response.status_code == 200


@pytest.mark.parametrize(
    "identity, expected",
    [
        ("anonymous", 404),
        ("other", 404),
        ("owner", 200),
        ("admin", 200)
    ]
)
def test_private_recipe_detail(
    client, recipe_data, identity, expected
):
    headers, ids = recipe_data

    response = client.get(
        f"/recipes/{ids['private']}",
        headers=headers.get(identity, {})
    )

    assert response.status_code == expected


@pytest.mark.parametrize(
    "identity, expected",
    [
        ("anonymous", 401),
        ("other", 403),
        ("owner", 204),
        ("admin", 204)
    ]
)
def test_recipe_deletion(
    client, recipe_data, identity, expected
):
    headers, ids = recipe_data

    recipe_id = ids["private"]

    response = client.delete(
        f"/recipes/{recipe_id}",
        headers=headers.get(identity, {})
    )

    assert response.status_code == expected

    with client.application.app_context():
        recipe = db.session.get(Recipe, recipe_id)

        if expected == 204:
            assert recipe is None
        else:
            assert recipe is not None


def test_owner_cannot_be_changed(client, recipe_data):
    headers, ids = recipe_data

    response = client.patch(
        f"/recipes/{ids['private']}",
        headers=headers["owner"],
        json={"owner_id": 999}
    )

    assert response.status_code == 400


def test_owner_cannot_be_supplied(client, recipe_data):
    headers, ids = recipe_data

    response = client.post(
        "/recipes",
        headers=headers["owner"],
        json={
            "title": "ownership injection",
            "ingredients": "flour",
            "owner_id": 999
        }
    )

    assert response.status_code == 400


def test_duplicate_recipe_title(client, recipe_data):
    headers, ids = recipe_data

    response = client.post(
        "/recipes",
        headers=headers["owner"],
        json={
            "title": "public recipe",
            "ingredients": "flour",
            "is_public": True
        }
    )

    assert response.status_code == 409


def test_visibility_change(client, recipe_data):
    headers, ids = recipe_data

    recipe_id = ids["public"]

    assert client.get(
        f"/recipes/{recipe_id}"
    ).status_code == 200

    response = client.patch(
        f"/recipes/{recipe_id}",
        headers=headers["owner"],
        json={"is_public": False}
    )

    assert response.status_code == 200

    assert client.get(
        f"/recipes/{recipe_id}"
    ).status_code == 404

    assert client.get(
        f"/recipes/{recipe_id}",
        headers=headers["owner"]
    ).status_code == 200

    public_recipes = client.get(
        "/recipes"
    ).get_json()

    assert recipe_id not in [
        recipe["id"]
        for recipe in public_recipes
    ]


def test_private_recipe_default(client, recipe_data):
    headers, ids = recipe_data

    response = client.post(
        "/recipes",
        headers=headers["owner"],
        json={
            "title": "default private recipe",
            "ingredients": "flour"
        }
    )

    assert response.status_code == 201
    assert response.get_json()["is_public"] is False


def test_missing_recipe(client, recipe_data):
    headers, ids = recipe_data

    response = client.get("/recipes/999999")

    assert response.status_code == 404
