import pytest

from app import create_app
from app.extensions import db
from app.models import User, Recipe
from app.services.auth import create_access_token


@pytest.fixture
def favorite_client(monkeypatch, tmp_path):
    secret = "testing-only-secret-key-at-least-32-characters"

    monkeypatch.setenv("JWT_SECRET_KEY", secret)
    monkeypatch.setenv(
        "DATABASE_PATH",
        str(tmp_path / "unused.db")
    )

    app = create_app(
        "testing",
        enable_rate_limits=False
    )

    assert app.config["TESTING"]

    with app.app_context():
        owner = User(
            username="favorite_owner",
            email="owner@example.com",
            password_hash="test-only"
        )

        other = User(
            username="favorite_other",
            email="other@example.com",
            password_hash="test-only"
        )

        admin = User(
            username="favorite_admin",
            email="admin@example.com",
            password_hash="test-only",
            role="admin"
        )

        db.session.add_all([owner, other, admin])
        db.session.flush()

        public_recipe = Recipe(
            title="Public Favorite Recipe",
            ingredients="flour",
            instructions="Mix",
            is_public=1,
            user_id=owner.id
        )

        private_recipe = Recipe(
            title="Private Favorite Recipe",
            ingredients="sugar",
            instructions="Mix",
            is_public=0,
            user_id=owner.id
        )

        db.session.add_all([public_recipe, private_recipe])
        db.session.commit()

        data = {
            "public_id": public_recipe.id,
            "private_id": private_recipe.id,
            "owner": {
                "Authorization": "Bearer " +
                create_access_token(owner, secret)
            },
            "other": {
                "Authorization": "Bearer " +
                create_access_token(other, secret)
            },
            "admin": {
                "Authorization": "Bearer " +
                create_access_token(admin, secret)
            }
        }

    with app.test_client() as client:
        yield client, data


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/recipes/1/favorite"),
        ("DELETE", "/recipes/1/favorite"),
        ("GET", "/favorites")
    ]
)
@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Bearer invalid-token"}]
)
def test_favorites_require_authentication(
    favorite_client, method, path, headers
):
    client, data = favorite_client

    response = client.open(
        path,
        method=method,
        headers=headers
    )

    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def test_add_and_list_favorite(favorite_client):
    client, data = favorite_client
    recipe_id = data["public_id"]

    response = client.post(
        f"/recipes/{recipe_id}/favorite",
        headers=data["other"]
    )

    assert response.status_code == 201
    assert response.get_json()["recipe_id"] == recipe_id

    response = client.get(
        "/favorites",
        headers=data["other"]
    )

    assert response.status_code == 200
    assert [r["id"] for r in response.get_json()] == [recipe_id]


def test_duplicate_favorite(favorite_client):
    client, data = favorite_client
    path = f"/recipes/{data['public_id']}/favorite"

    assert client.post(
        path, headers=data["other"]
    ).status_code == 201

    assert client.post(
        path, headers=data["other"]
    ).status_code == 409

    response = client.get(
        "/favorites", headers=data["other"]
    )

    assert len(response.get_json()) == 1


def test_remove_favorite(favorite_client):
    client, data = favorite_client
    path = f"/recipes/{data['public_id']}/favorite"

    assert client.post(
        path, headers=data["other"]
    ).status_code == 201

    response = client.delete(
        path, headers=data["other"]
    )

    assert response.status_code == 204
    assert response.data == b""

    assert client.get(
        "/favorites", headers=data["other"]
    ).get_json() == []

    assert client.delete(
        path, headers=data["other"]
    ).status_code == 404


def test_favorite_ownership(favorite_client):
    client, data = favorite_client
    path = f"/recipes/{data['public_id']}/favorite"

    assert client.post(
        path, headers=data["owner"]
    ).status_code == 201

    assert client.get(
        "/favorites", headers=data["other"]
    ).get_json() == []

    assert client.delete(
        path, headers=data["other"]
    ).status_code == 404

    assert client.post(
        path, headers=data["other"]
    ).status_code == 201

    assert client.delete(
        path, headers=data["other"]
    ).status_code == 204

    response = client.get(
        "/favorites", headers=data["owner"]
    )

    assert len(response.get_json()) == 1


def test_private_recipe_visibility(favorite_client):
    client, data = favorite_client
    path = f"/recipes/{data['private_id']}/favorite"

    assert client.post(
        path, headers=data["other"]
    ).status_code == 404

    assert client.post(
        path, headers=data["owner"]
    ).status_code == 201

    assert client.post(
        path, headers=data["admin"]
    ).status_code == 201

    assert client.get(
        "/favorites", headers=data["other"]
    ).get_json() == []


def test_missing_recipe(favorite_client):
    client, data = favorite_client

    response = client.post(
        "/recipes/999999/favorite",
        headers=data["owner"]
    )

    assert response.status_code == 404


def test_visibility_change_hides_favorite(favorite_client):
    client, data = favorite_client
    recipe_id = data["public_id"]

    assert client.post(
        f"/recipes/{recipe_id}/favorite",
        headers=data["other"]
    ).status_code == 201

    assert client.patch(
        f"/recipes/{recipe_id}",
        headers=data["owner"],
        json={"is_public": False}
    ).status_code == 200

    response = client.get(
        "/favorites", headers=data["other"]
    )

    assert response.status_code == 200
    assert response.get_json() == []

    assert client.delete(
        f"/recipes/{recipe_id}/favorite",
        headers=data["other"]
    ).status_code == 204


def test_recipe_deletion_removes_favorite(favorite_client):
    client, data = favorite_client
    recipe_id = data["public_id"]

    assert client.post(
        f"/recipes/{recipe_id}/favorite",
        headers=data["other"]
    ).status_code == 201

    assert client.delete(
        f"/recipes/{recipe_id}",
        headers=data["owner"]
    ).status_code == 204

    response = client.get(
        "/favorites", headers=data["other"]
    )

    assert response.get_json() == []


def test_favorites_do_not_use_or_invalidate_cache(favorite_client):
    client, data = favorite_client
    path = f"/recipes/{data['public_id']}/favorite"

    assert client.get(
        "/recipes"
    ).headers["X-Cache"] == "MISS"

    assert client.get(
        "/recipes"
    ).headers["X-Cache"] == "HIT"

    response = client.post(
        path, headers=data["other"]
    )

    assert response.status_code == 201
    assert response.headers["Cache-Control"] == "no-store"

    assert client.get(
        "/recipes"
    ).headers["X-Cache"] == "HIT"

    response = client.get(
        "/favorites", headers=data["other"]
    )

    assert response.headers["Cache-Control"] == "no-store"
    assert "X-Cache" not in response.headers

    response = client.delete(
        path, headers=data["other"]
    )

    assert response.status_code == 204
    assert response.headers["Cache-Control"] == "no-store"

    assert client.get(
        "/recipes"
    ).headers["X-Cache"] == "HIT"

    assert client.get(
        "/favorites", headers=data["other"]
    ).get_json() == []
