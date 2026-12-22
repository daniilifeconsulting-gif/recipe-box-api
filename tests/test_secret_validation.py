"""Regression tests for secure environment configuration."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from app import create_app


PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Synthetic test values only. Never use these in production.
VALID_JWT = "j" * 64
VALID_INTERNAL = "i" * 64


@pytest.mark.parametrize(
    "secret, expected_error",
    [
        (None, "JWT_SECRET_KEY is required"),
        ("", "JWT_SECRET_KEY is required"),
        (" " * 64, "JWT_SECRET_KEY is required"),
        ("short", "JWT_SECRET_KEY must be at least 32 bytes"),
        ("j" * 31, "JWT_SECRET_KEY must be at least 32 bytes"),
    ],
)
def test_flask_rejects_invalid_jwt_secret(
    monkeypatch, tmp_path, secret, expected_error
):
    monkeypatch.setattr(
        "app.load_dotenv", lambda *args, **kwargs: False
    )

    monkeypatch.setenv(
        "DATABASE_PATH", str(tmp_path / "test.db")
    )

    if secret is None:
        monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("JWT_SECRET_KEY", secret)

    with pytest.raises(RuntimeError, match=expected_error):
        create_app("testing", enable_rate_limits=False)


def test_flask_accepts_valid_jwt_secret(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(
        "app.load_dotenv", lambda *args, **kwargs: False
    )

    monkeypatch.setenv("JWT_SECRET_KEY", VALID_JWT)
    monkeypatch.setenv(
        "DATABASE_PATH", str(tmp_path / "test.db")
    )

    app = create_app(
        "testing", enable_rate_limits=False
    )

    assert app.config["JWT_SECRET_KEY"] == VALID_JWT


def run_microservice_import(jwt_secret, internal_token):
    env = os.environ.copy()

    values = {
        "JWT_SECRET_KEY": jwt_secret,
        "INTERNAL_SERVICE_TOKEN": internal_token,
    }

    for name, value in values.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value

    code = (
        "import dotenv; "
        "dotenv.load_dotenv = lambda *a, **k: False; "
        "import microservices.shared"
    )

    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )


@pytest.mark.parametrize(
    "jwt_secret, internal_token, expected_error",
    [
        (None, VALID_INTERNAL, "JWT_SECRET_KEY"),
        ("", VALID_INTERNAL, "JWT_SECRET_KEY"),
        (" " * 64, VALID_INTERNAL, "JWT_SECRET_KEY"),
        ("short", VALID_INTERNAL, "at least 32 bytes"),
        ("j" * 31, VALID_INTERNAL, "at least 32 bytes"),
        (VALID_JWT, None, "INTERNAL_SERVICE_TOKEN"),
        (VALID_JWT, "", "INTERNAL_SERVICE_TOKEN"),
        (VALID_JWT, " " * 64, "INTERNAL_SERVICE_TOKEN"),
        (VALID_JWT, "short", "token is too short"),
        (VALID_JWT, "i" * 31, "token is too short"),
        (VALID_JWT, VALID_JWT, "must be different"),
    ],
)
def test_microservices_reject_invalid_secrets(
    jwt_secret, internal_token, expected_error
):
    result = run_microservice_import(
        jwt_secret, internal_token
    )

    assert result.returncode != 0
    assert "RuntimeError" in result.stderr
    assert expected_error in result.stderr


def test_microservices_accept_valid_secrets():
    result = run_microservice_import(
        VALID_JWT, VALID_INTERNAL
    )

    assert result.returncode == 0, result.stderr
