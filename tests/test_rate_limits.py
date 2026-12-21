import pytest

from app import create_app
from app.extensions import limiter


@pytest.fixture
def limited_client(monkeypatch, tmp_path):
    monkeypatch.setenv(
        "JWT_SECRET_KEY",
        "testing-only-secret-key-at-least-32-characters"
    )

    monkeypatch.setenv(
        "DATABASE_PATH",
        str(tmp_path / "unused.db")
    )

    previous_enabled = limiter.enabled

    try:
        limiter.enabled = True

        app = create_app(
            "testing",
            enable_rate_limits=True
        )

        assert app.config["TESTING"]
        assert app.config["RATELIMIT_ENABLED"]

        with app.app_context():
            limiter.reset()

        try:
            with app.test_client() as client:
                yield client

        finally:
            with app.app_context():
                limiter.reset()

    finally:
        limiter.enabled = previous_enabled


def test_login_rate_limit(limited_client):
    statuses = []

    for attempt in range(1, 7):
        response = limited_client.post(
            "/login",
            json={
                "username": "unknown_user",
                "password": "IncorrectPassword123"
            }
        )

        statuses.append(response.status_code)

        print(
            f"\nLogin attempt {attempt}: "
            f"HTTP {response.status_code}"
        )

    assert statuses == [
        401, 401, 401, 401, 401, 429
    ]

    assert response.get_json()["error"] == (
        "rate limit exceeded"
    )

    print("Response:", response.get_json())
    print("Retry-After:", response.headers.get("Retry-After"))


def test_registration_rate_limit(limited_client):
    statuses = []

    for attempt in range(1, 5):
        response = limited_client.post(
            "/register",
            json={
                "username": f"rate_test_{attempt}",
                "email": f"rate_test_{attempt}@example.com",
                "password": "SecureTestPassword123"
            }
        )

        statuses.append(response.status_code)

        print(
            f"\nRegistration attempt {attempt}: "
            f"HTTP {response.status_code}"
        )

    assert statuses == [201, 201, 201, 429]

    assert response.get_json()["error"] == (
        "rate limit exceeded"
    )

    print("Response:", response.get_json())
    print("Retry-After:", response.headers.get("Retry-After"))


def test_recipe_reads_not_limited(limited_client):
    # Exhaust the login allowance first.
    for attempt in range(6):
        response = limited_client.post(
            "/login",
            json={
                "username": "unknown_user",
                "password": "IncorrectPassword123"
            }
        )

    assert response.status_code == 429

    # Recipe browsing should remain available.
    statuses = []

    for attempt in range(20):
        response = limited_client.get("/recipes")

        statuses.append(response.status_code)

    assert statuses == [200] * 20

    print("\nLogin rate limit: HTTP 429")
    print("Recipe list requests: 20/20 HTTP 200")

    # Individual recipe requests should also remain unlimited.
    for attempt in range(20):
        response = limited_client.get("/recipes/999999")

        assert response.status_code == 404

    print("Recipe detail requests: 20/20 HTTP 404")
    print("Recipe reads unaffected by authentication limits.")


def test_rate_limit_separate_ip(limited_client):
    for attempt in range(6):
        response = limited_client.post(
            "/login",
            json={
                "username": "unknown_user",
                "password": "IncorrectPassword123"
            },
            environ_overrides={
                "REMOTE_ADDR": "192.0.2.10"
            }
        )

    assert response.status_code == 429

    response = limited_client.post(
        "/login",
        json={
            "username": "unknown_user",
            "password": "IncorrectPassword123"
        },
        environ_overrides={
            "REMOTE_ADDR": "192.0.2.20"
        }
    )

    assert response.status_code == 401

    print("\nFirst IP: HTTP 429")
    print("Different IP: HTTP 401")
    print("Independent IP allowances verified.")


def test_favorites_not_rate_limited(limited_client):
    response = limited_client.post(
        "/register",
        json={
            "username": "favorites_rate_test",
            "email": "favorites_rate@example.com",
            "password": "SecureTestPassword123"
        }
    )

    assert response.status_code == 201

    response = limited_client.post(
        "/login",
        json={
            "username": "favorites_rate_test",
            "password": "SecureTestPassword123"
        }
    )

    assert response.status_code == 200

    headers = {
        "Authorization": "Bearer " + response.get_json()["token"]
    }

    response = limited_client.post(
        "/recipes",
        headers=headers,
        json={
            "title": "Favorites Rate Test Recipe",
            "ingredients": "flour",
            "instructions": "Mix",
            "is_public": True
        }
    )

    assert response.status_code == 201

    recipe_id = response.get_json()["id"]
    path = f"/recipes/{recipe_id}/favorite"

    for attempt in range(10):
        assert limited_client.post(
            path, headers=headers
        ).status_code == 201

        assert limited_client.get(
            "/favorites", headers=headers
        ).status_code == 200

        assert limited_client.delete(
            path, headers=headers
        ).status_code == 204

    print("\nFavorite additions: 10/10 HTTP 201")
    print("Favorite reads: 10/10 HTTP 200")
    print("Favorite removals: 10/10 HTTP 204")
    print("Favorites unaffected by authentication rate limits.")


def test_favorites_not_rate_limited(limited_client):
    response = limited_client.post(
        "/register",
        json={
            "username": "favorite_limit_user",
            "email": "favorite_limit@example.com",
            "password": "SecureTestPassword123"
        }
    )

    assert response.status_code == 201

    response = limited_client.post(
        "/login",
        json={
            "username": "favorite_limit_user",
            "password": "SecureTestPassword123"
        }
    )

    assert response.status_code == 200

    headers = {
        "Authorization": "Bearer " +
        response.get_json()["token"]
    }

    response = limited_client.post(
        "/recipes",
        headers=headers,
        json={
            "title": "Favorite Rate Limit Test",
            "ingredients": "flour",
            "instructions": "Mix",
            "is_public": True
        }
    )

    assert response.status_code == 201

    recipe_id = response.get_json()["id"]
    path = f"/recipes/{recipe_id}/favorite"

    for attempt in range(10):
        response = limited_client.post(
            path, headers=headers
        )

        assert response.status_code == 201

        response = limited_client.get(
            "/favorites", headers=headers
        )

        assert response.status_code == 200
        assert len(response.get_json()) == 1

        response = limited_client.delete(
            path, headers=headers
        )

        assert response.status_code == 204

    assert limited_client.get(
        "/favorites", headers=headers
    ).get_json() == []

    print("\nFavorite additions: 10/10 HTTP 201")
    print("Favorite list requests: 10/10 HTTP 200")
    print("Favorite removals: 10/10 HTTP 204")
    print("Favorites unaffected by authentication rate limits.")
