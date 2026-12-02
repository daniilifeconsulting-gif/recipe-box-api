import os
import sqlite3
from pathlib import Path

from app import create_app
from app.db import get_db


dev_path = Path(os.environ["DATABASE_PATH"]).resolve()


def dev_user_count():
    connection = sqlite3.connect(
        dev_path.as_uri() + "?mode=ro",
        uri=True
    )
    try:
        return connection.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()[0]
    finally:
        connection.close()


dev_before = dev_user_count()

print("=== BEFORE TESTING ===")
print("Development database:", dev_path)
print("Development user count:", dev_before)

app = create_app("testing")
client = app.test_client()

test_path = Path(app.config["DATABASE_PATH"]).resolve()

assert test_path != dev_path
assert app.config["TESTING"] is True

with app.app_context():
    test_before = get_db().execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

print("Testing database:", test_path)
print("Testing user count before:", test_before)

print("\n=== TEST REGISTRATION ===")

response = client.post("/register", json={
    "username": "test_isolation_user",
    "email": "testuser@example.com",
    "password": "TestIsolation2026Secure"
})

print("Registration status:", response.status_code)
print("Registration response:", response.get_json())

assert response.status_code == 201

print("\n=== TEST LOGIN ===")

response = client.post("/login", json={
    "username": "test_isolation_user",
    "password": "TestIsolation2026Secure"
})

print("Login status:", response.status_code)
print("Token received:", bool(response.get_json().get("token")))

assert response.status_code == 200
assert response.get_json().get("token")

with app.app_context():
    test_after = get_db().execute(
        "SELECT COUNT(*) FROM users"
    ).fetchone()[0]

    dev_user_in_test = get_db().execute(
        "SELECT COUNT(*) FROM users WHERE email = ?",
        ("devuser@example.com",)
    ).fetchone()[0]

dev_after = dev_user_count()

connection = sqlite3.connect(
    dev_path.as_uri() + "?mode=ro",
    uri=True
)

try:
    test_user_in_dev = connection.execute(
        "SELECT COUNT(*) FROM users WHERE email = ?",
        ("testuser@example.com",)
    ).fetchone()[0]
finally:
    connection.close()

print("\n=== ISOLATION RESULTS ===")
print("Testing users before:", test_before)
print("Testing users after:", test_after)
print("Development users before:", dev_before)
print("Development users after:", dev_after)
print("Development user found in testing:", dev_user_in_test)
print("Testing user found in development:", test_user_in_dev)

assert test_before == 0
assert test_after == 1
assert dev_before == dev_after
assert dev_user_in_test == 0
assert test_user_in_dev == 0

print("\nSUCCESS: Database isolation verified.")
