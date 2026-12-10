"""Verify the original 18 acceptance criteria through the gateway."""

import requests

from sqlalchemy import select, func

from microservices.users_service import db as users_db, User


def api(services, method, path, **kwargs):
    """Send a real HTTP request through the API Gateway."""

    return requests.request(
        method,
        f"{services['base_url']}{path}",
        timeout=5,
        **kwargs,
    )


def registration_data(**changes):
    data = {
        "username": "new_test_user",
        "email": "new@example.com",
        "password": "IntegrationTest2026Secure",
    }

    data.update(changes)
    return data


def user_count(services):
    with services["users_app"].app_context():
        return users_db.session.scalar(
            select(func.count()).select_from(User)
        )


def recipe_ids(response):
    assert response.status_code == 200, response.text

    return {
        recipe["id"]
        for recipe in response.json()
    }


# ==================================================
# REGISTRATION: 5 ACCEPTANCE CRITERIA
# ==================================================


def test_01_duplicate_username(services):
    response = api(
        services,
        "POST",
        "/register",
        json=registration_data(username="test_owner"),
    )

    assert response.status_code == 409
    assert response.json()["error"] == (
        "username/email already exists"
    )


def test_02_missing_username(services):
    for value in (None, "", "   "):
        response = api(
            services,
            "POST",
            "/register",
            json=registration_data(username=value),
        )

        assert response.status_code == 400
        assert response.json()["error"] == (
            "valid username required"
        )


def test_03_missing_or_invalid_email(services):
    for value in (None, "", "invalid-email"):
        response = api(
            services,
            "POST",
            "/register",
            json=registration_data(email=value),
        )

        assert response.status_code == 400
        assert response.json()["error"] == (
            "valid email required"
        )


def test_04_invalid_password_length(services):
    for value in ("a" * 11, "a" * 129):
        response = api(
            services,
            "POST",
            "/register",
            json=registration_data(password=value),
        )

        assert response.status_code == 400
        assert response.json()["error"] == (
            "password must be between 12 and 128 characters"
        )


def test_05_failed_registration_creates_no_user(services):
    before = user_count(services)

    invalid_requests = [
        registration_data(username="test_owner"),
        registration_data(username=None),
        registration_data(email="invalid"),
        registration_data(password="short"),
    ]

    for data in invalid_requests:
        response = api(
            services,
            "POST",
            "/register",
            json=data,
        )

        assert response.status_code in (400, 409)

    after = user_count(services)

    assert before == after


# ==================================================
# LOGIN: 6 ACCEPTANCE CRITERIA
# ==================================================


def test_06_successful_login(services):
    response = api(
        services,
        "POST",
        "/login",
        json={
            "username": "test_owner",
            "password": services["test_password"],
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["username"] == "test_owner"
    assert isinstance(data["token"], str)
    assert len(data["token"].split(".")) == 3


def test_07_incorrect_password(services):
    response = api(
        services,
        "POST",
        "/login",
        json={
            "username": "test_owner",
            "password": "incorrect-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["error"] == "invalid credentials"


def test_08_unknown_username(services):
    response = api(
        services,
        "POST",
        "/login",
        json={
            "username": "nonexistent_user",
            "password": services["test_password"],
        },
    )

    assert response.status_code == 401
    assert response.json()["error"] == "invalid credentials"


def test_09_missing_login_username(services):
    response = api(
        services,
        "POST",
        "/login",
        json={
            "password": services["test_password"],
        },
    )

    assert response.status_code == 400
    assert response.json()["error"] == (
        "valid username required"
    )


def test_10_missing_login_password(services):
    response = api(
        services,
        "POST",
        "/login",
        json={
            "username": "test_owner",
        },
    )

    assert response.status_code == 400
    assert response.json()["error"] == (
        "valid password required"
    )


def test_11_failed_login_returns_no_jwt(services):
    invalid_requests = [
        {
            "username": "test_owner",
            "password": "wrong-password",
        },
        {
            "username": "nonexistent_user",
            "password": services["test_password"],
        },
        {
            "username": "test_owner",
        },
        {
            "password": services["test_password"],
        },
    ]

    for data in invalid_requests:
        response = api(
            services,
            "POST",
            "/login",
            json=data,
        )

        assert response.status_code in (400, 401)
        assert "token" not in response.json()


# ==================================================
# PROTECTED ACCESS: 7 ACCEPTANCE CRITERIA
# ==================================================


def test_12_anonymous_public_recipes_only(services):
    response = api(
        services,
        "GET",
        "/recipes",
    )

    assert recipe_ids(response) == {1}

    assert all(
        recipe["is_public"]
        for recipe in response.json()
    )


def test_13_invalid_jwt_public_recipes_only(services):
    for authorization in (
        "Bearer invalid-token",
        "Bearer",
        "Invalid malformed-token",
    ):
        response = api(
            services,
            "GET",
            "/recipes",
            headers={
                "Authorization": authorization,
            },
        )

        assert recipe_ids(response) == {1}


def test_14_regular_user_recipe_visibility(
    services,
    owner_headers,
    other_headers,
):
    owner_response = api(
        services,
        "GET",
        "/recipes",
        headers=owner_headers,
    )

    other_response = api(
        services,
        "GET",
        "/recipes",
        headers=other_headers,
    )

    assert recipe_ids(owner_response) == {1, 2}
    assert recipe_ids(other_response) == {1, 3}


def test_15_admin_sees_all_recipes(
    services,
    admin_headers,
):
    response = api(
        services,
        "GET",
        "/recipes",
        headers=admin_headers,
    )

    assert recipe_ids(response) == {1, 2, 3}


def test_16_unauthorized_patch_returns_401(services):
    for headers in (
        {},
        {"Authorization": "Bearer invalid-token"},
    ):
        response = api(
            services,
            "PATCH",
            "/recipes/1",
            headers=headers,
            json={
                "title": "Unauthorized Change",
            },
        )

        assert response.status_code == 401
        assert response.json()["error"] == "log in first"


def test_17_nonowner_patch_returns_403(
    services,
    other_headers,
):
    response = api(
        services,
        "PATCH",
        "/recipes/1",
        headers=other_headers,
        json={
            "title": "Forbidden Change",
        },
    )

    assert response.status_code == 403
    assert response.json()["error"] == (
        "forbidden: you do not own this recipe"
    )


def test_18_owner_and_admin_patch_returns_200(
    services,
    owner_headers,
    admin_headers,
):
    original = api(
        services,
        "GET",
        "/recipes/1",
        headers=owner_headers,
    )

    assert original.status_code == 200
    original_title = original.json()["title"]

    try:
        owner_response = api(
            services,
            "PATCH",
            "/recipes/1",
            headers=owner_headers,
            json={
                "title": "Owner Updated Pancakes",
            },
        )

        assert owner_response.status_code == 200
        assert owner_response.json()["title"] == (
            "Owner Updated Pancakes"
        )

        admin_response = api(
            services,
            "PATCH",
            "/recipes/1",
            headers=admin_headers,
            json={
                "title": "Admin Updated Pancakes",
            },
        )

        assert admin_response.status_code == 200
        assert admin_response.json()["title"] == (
            "Admin Updated Pancakes"
        )

        persisted = api(
            services,
            "GET",
            "/recipes/1",
            headers=owner_headers,
        )

        assert persisted.status_code == 200
        assert persisted.json()["title"] == (
            "Admin Updated Pancakes"
        )

    finally:
        restored = api(
            services,
            "PATCH",
            "/recipes/1",
            headers=admin_headers,
            json={
                "title": original_title,
            },
        )

        assert restored.status_code == 200
