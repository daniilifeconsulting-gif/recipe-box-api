"""Verify microservice trust boundaries."""

import requests

from microservices.shared import (
    INTERNAL_SERVICE_TOKEN,
    INTERNAL_TOKEN_HEADER,
)


RECIPES_URL = "http://127.0.0.1:5002"
USERS_URL = "http://127.0.0.1:5001"


def recipe_payload():
    return {
        "title": "Trust Boundary Test Recipe",
        "ingredients": "Test ingredients",
        "instructions": "Test instructions",
        "is_public": False,
    }


def test_recipes_rejects_missing_internal_token(
    services,
    owner_headers,
):
    response = requests.post(
        f"{RECIPES_URL}/recipes",
        headers=owner_headers,
        json=recipe_payload(),
        timeout=5,
    )

    assert response.status_code == 403
    assert response.json()["error"] == (
        "invalid internal service token"
    )


def test_recipes_rejects_wrong_internal_token(
    services,
    owner_headers,
):
    headers = {
        **owner_headers,
        INTERNAL_TOKEN_HEADER: "invalid-service-token",
    }

    response = requests.post(
        f"{RECIPES_URL}/recipes",
        headers=headers,
        json=recipe_payload(),
        timeout=5,
    )

    assert response.status_code == 403
    assert response.json()["error"] == (
        "invalid internal service token"
    )


def test_recipes_rejects_missing_user_jwt(services):
    response = requests.post(
        f"{RECIPES_URL}/recipes",
        headers={
            INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN,
        },
        json=recipe_payload(),
        timeout=5,
    )

    assert response.status_code == 401
    assert response.json()["error"] == "log in first"


def test_recipes_rejects_invalid_user_jwt(services):
    response = requests.post(
        f"{RECIPES_URL}/recipes",
        headers={
            INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN,
            "Authorization": "Bearer invalid-jwt",
        },
        json=recipe_payload(),
        timeout=5,
    )

    assert response.status_code == 401
    assert response.json()["error"] == "log in first"


def test_recipes_accepts_both_valid_credentials(
    services,
    owner_headers,
):
    headers = {
        **owner_headers,
        INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN,
    }

    response = requests.get(
        f"{RECIPES_URL}/recipes",
        headers=headers,
        timeout=5,
    )

    assert response.status_code == 200

    ids = {
        recipe["id"]
        for recipe in response.json()
    }

    assert ids == {1, 2}


def test_users_identity_rejects_missing_internal_token(
    services,
    owner_headers,
):
    response = requests.get(
        f"{USERS_URL}/internal/identity",
        headers=owner_headers,
        timeout=5,
    )

    assert response.status_code == 403
    assert response.json()["error"] == (
        "invalid internal service token"
    )


def test_users_identity_rejects_invalid_jwt(services):
    response = requests.get(
        f"{USERS_URL}/internal/identity",
        headers={
            INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN,
            "Authorization": "Bearer invalid-jwt",
        },
        timeout=5,
    )

    assert response.status_code == 401
    assert response.json()["error"] == "log in first"


def test_users_identity_accepts_both_credentials(
    services,
    owner_headers,
):
    headers = {
        **owner_headers,
        INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN,
    }

    response = requests.get(
        f"{USERS_URL}/internal/identity",
        headers=headers,
        timeout=5,
    )

    assert response.status_code == 200

    assert response.json() == {
        "id": 1,
        "username": "test_owner",
        "role": "user",
    }


def test_gateway_replaces_client_internal_token(
    services,
    owner_headers,
):
    headers = {
        **owner_headers,
        INTERNAL_TOKEN_HEADER: "spoofed-client-token",
    }

    response = requests.get(
        f"{services['base_url']}/recipes",
        headers=headers,
        timeout=5,
    )

    assert response.status_code == 200

    ids = {
        recipe["id"]
        for recipe in response.json()
    }

    assert ids == {1, 2}


def test_gateway_does_not_expose_internal_identity(
    services,
    owner_headers,
):
    response = requests.get(
        f"{services['base_url']}/internal/identity",
        headers=owner_headers,
        timeout=5,
    )

    assert response.status_code == 404
