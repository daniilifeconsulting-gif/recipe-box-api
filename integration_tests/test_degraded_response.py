"""Verify gateway degradation, timeout, and recovery."""

from contextlib import contextmanager
from threading import Thread
from time import monotonic, sleep

import requests

from flask import Flask, jsonify
from werkzeug.serving import make_server

from microservices.shared import DOWNSTREAM_TIMEOUT


def start_service(services, port, app):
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

    services["running_servers"].append(
        (server, thread)
    )


def stop_service(services, port):
    running = services["running_servers"]

    for server, thread in list(running):
        if server.server_port == port:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)

            running.remove((server, thread))
            return

    raise AssertionError(
        f"No temporary test service on port {port}"
    )


@contextmanager
def replace_service(
    services,
    port,
    original_app,
    replacement_app=None,
):
    stop_service(services, port)

    try:
        if replacement_app is not None:
            start_service(
                services,
                port,
                replacement_app,
            )

        yield

    finally:
        if replacement_app is not None:
            stop_service(services, port)

        start_service(
            services,
            port,
            original_app,
        )


def dashboard(services, headers=None):
    return requests.get(
        f"{services['base_url']}/dashboard",
        headers=headers or {},
        timeout=10,
    )


def assert_healthy(response):
    assert response.status_code == 200

    data = response.json()

    assert data["degraded"] is False
    assert data["missing"] == []

    assert data["user"] == {
        "id": 1,
        "username": "test_owner",
        "role": "user",
    }

    assert {
        recipe["id"]
        for recipe in data["recipes"]
    } == {1, 2}

    assert response.headers["Cache-Control"] == (
        "no-store"
    )


def assert_degraded(response):
    assert response.status_code == 200

    data = response.json()

    assert data["degraded"] is True
    assert data["missing"] == ["recipes"]
    assert data["recipes"] is None

    assert data["user"] == {
        "id": 1,
        "username": "test_owner",
        "role": "user",
    }

    assert response.headers["Cache-Control"] == (
        "no-store"
    )


def test_01_healthy_dashboard(
    services,
    owner_headers,
):
    response = dashboard(
        services,
        owner_headers,
    )

    assert_healthy(response)


def test_02_recipes_service_stopped(
    services,
    owner_headers,
):
    with replace_service(
        services,
        5002,
        services["recipes_app"],
    ):
        response = dashboard(
            services,
            owner_headers,
        )

        assert_degraded(response)


def test_03_direct_recipes_request_returns_503(
    services,
    owner_headers,
):
    with replace_service(
        services,
        5002,
        services["recipes_app"],
    ):
        response = requests.get(
            f"{services['base_url']}/recipes",
            headers=owner_headers,
            timeout=5,
        )

        assert response.status_code == 503

        assert response.json()["error"] == (
            "downstream service unavailable"
        )


def test_04_slow_recipes_service_times_out(
    services,
    owner_headers,
):
    slow_app = Flask("slow_recipes_test")

    @slow_app.get("/recipes")
    def slow_recipes():
        sleep(DOWNSTREAM_TIMEOUT + 1.5)
        return jsonify([])

    with replace_service(
        services,
        5002,
        services["recipes_app"],
        slow_app,
    ):
        started = monotonic()

        response = dashboard(
            services,
            owner_headers,
        )

        elapsed = monotonic() - started

        assert_degraded(response)

        assert DOWNSTREAM_TIMEOUT == 2.0

        assert elapsed >= DOWNSTREAM_TIMEOUT - 0.1

        print(
            f"\nConfigured timeout: "
            f"{DOWNSTREAM_TIMEOUT:.2f} seconds"
        )

        print(
            f"Observed response time: "
            f"{elapsed:.3f} seconds"
        )


def test_05_users_service_unavailable(
    services,
    owner_headers,
):
    with replace_service(
        services,
        5001,
        services["users_app"],
    ):
        response = dashboard(
            services,
            owner_headers,
        )

        assert response.status_code == 503

        assert response.json()["error"] == (
            "downstream service unavailable"
        )


def test_06_dashboard_recovers(
    services,
    owner_headers,
):
    assert_healthy(
        dashboard(services, owner_headers)
    )

    with replace_service(
        services,
        5002,
        services["recipes_app"],
    ):
        assert_degraded(
            dashboard(services, owner_headers)
        )

    assert_healthy(
        dashboard(services, owner_headers)
    )


def test_07_dashboard_requires_authentication(
    services,
):
    for headers in (
        {},
        {"Authorization": "Bearer invalid-jwt"},
    ):
        response = dashboard(
            services,
            headers,
        )

        assert response.status_code == 401

        assert response.json()["error"] == (
            "log in first"
        )
