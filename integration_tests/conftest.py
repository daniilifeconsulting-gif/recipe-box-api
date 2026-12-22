"""Isolated integration testing environment for Recipe Box."""

from threading import Thread
from pathlib import Path
from flask_migrate import upgrade

import pytest
import requests

from werkzeug.serving import make_server
from werkzeug.security import generate_password_hash

from microservices.users_service import (
    create_app as create_users_app,
    db as users_db,
    User,
)

from microservices.recipes_service import (
    create_app as create_recipes_app,
    db as recipes_db,
    Recipe,
)

from microservices.gateway import (
    create_app as create_gateway_app,
)


BASE_URL = "http://127.0.0.1:5000"
TEST_PASSWORD = "IntegrationTest2026Secure"


@pytest.fixture(scope="module")
def services(tmp_path_factory):
    """Start three services using isolated temporary databases."""

    test_dir = tmp_path_factory.mktemp("microservices")

    users_path = test_dir / "users.db"
    recipes_path = test_dir / "recipes.db"

    users_app = create_users_app(
        database_path=users_path,
        enable_rate_limits=False,
    )

    recipes_app = create_recipes_app(
        database_path=recipes_path,
    )

    gateway_app = create_gateway_app()

    password_hash = generate_password_hash(
        TEST_PASSWORD,
        method="pbkdf2:sha256",
    )

    # Apply Users migrations before inserting test accounts.
    users_migration_dir = (
        Path(__file__).resolve().parent.parent
        / "users_migrations"
    )

    with users_app.app_context():
        upgrade(directory=str(users_migration_dir))

    # Create synthetic testing accounts.
    with users_app.app_context():
        users_db.session.add_all([
            User(
                id=1,
                username="test_owner",
                email="owner@example.com",
                password_hash=password_hash,
                role="user",
            ),
            User(
                id=2,
                username="test_other",
                email="other@example.com",
                password_hash=password_hash,
                role="user",
            ),
            User(
                id=3,
                username="test_admin",
                email="admin@example.com",
                password_hash=password_hash,
                role="admin",
            ),
        ])

        users_db.session.commit()

    # Create synthetic testing recipes.
    with recipes_app.app_context():
        recipes_db.session.add_all([
            Recipe(
                id=1,
                title="Public Pancakes",
                ingredients="Flour and eggs",
                instructions="Mix and cook",
                is_public=True,
                owner_id=1,
            ),
            Recipe(
                id=2,
                title="Owner Private Recipe",
                ingredients="Secret ingredients",
                instructions="Mix and bake",
                is_public=False,
                owner_id=1,
            ),
            Recipe(
                id=3,
                title="Other Private Recipe",
                ingredients="Other ingredients",
                instructions="Prepare and cook",
                is_public=False,
                owner_id=2,
            ),
        ])

        recipes_db.session.commit()

    running_servers = []

    try:
        for port, app in [
            (5001, users_app),
            (5002, recipes_app),
            (5000, gateway_app),
        ]:
            server = make_server(
                "127.0.0.1",
                port,
                app,
                threaded=True,
            )

            thread = Thread(
                target=server.serve_forever,
                daemon=True,
            )

            thread.start()

            running_servers.append((server, thread))

        # Confirm all three services are responding.
        for port in (5000, 5001, 5002):
            response = requests.get(
                f"http://127.0.0.1:{port}/health",
                timeout=3,
            )

            assert response.status_code == 200

        yield {
            "base_url": BASE_URL,
            "running_servers": running_servers,
            "users_app": users_app,
            "recipes_app": recipes_app,
            "users_path": users_path,
            "recipes_path": recipes_path,
            "test_password": TEST_PASSWORD,
        }

    finally:
        # Shut down test services even when a test fails.
        for server, thread in reversed(running_servers):
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

        with users_app.app_context():
            users_db.session.remove()
            users_db.engine.dispose()

        with recipes_app.app_context():
            recipes_db.session.remove()
            recipes_db.engine.dispose()


@pytest.fixture
def login(services):
    """Obtain a JWT through the real API Gateway."""

    def authenticate(username, password=TEST_PASSWORD):
        response = requests.post(
            f"{services['base_url']}/login",
            json={
                "username": username,
                "password": password,
            },
            timeout=5,
        )

        assert response.status_code == 200, response.text

        token = response.json().get("token")

        assert token

        return {
            "Authorization": f"Bearer {token}"
        }

    return authenticate


@pytest.fixture
def owner_headers(login):
    return login("test_owner")


@pytest.fixture
def other_headers(login):
    return login("test_other")


@pytest.fixture
def admin_headers(login):
    return login("test_admin")
