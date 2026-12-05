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
