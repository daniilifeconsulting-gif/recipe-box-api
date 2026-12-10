import os
from pathlib import Path
from dotenv import load_dotenv

from sqlalchemy import create_engine, select, func
from sqlalchemy.engine import URL

from app import create_app
from app.extensions import db
from app.models import User


def main():
    load_dotenv()
    dev_path = Path(os.environ["DATABASE_PATH"]).resolve()

    assert dev_path.is_file(), "Development database does not exist."

    dev_engine = create_engine(
        URL.create(
            "sqlite",
            database=dev_path.as_uri(),
            query={"mode": "ro", "uri": "true"}
        )
    )

    def dev_user_count(email=None):
        statement = select(func.count()).select_from(User)

        if email is not None:
            statement = statement.where(User.email == email)

        with dev_engine.connect() as connection:
            return connection.scalar(statement)

    try:
        dev_before = dev_user_count()

        assert dev_user_count(
            "seed-owner@localhost.invalid"
        ) == 1

        print("Development seed user verified:", True)

        print("=== BEFORE TESTING ===")
        print("Development database:", dev_path)
        print("Development user count:", dev_before)

        app = create_app("testing")
        client = app.test_client()

        test_path = Path(
            app.config["DATABASE_PATH"]
        ).resolve()

        assert test_path != dev_path
        assert app.config["TESTING"] is True

        with app.app_context():
            test_before = db.session.scalar(
                select(func.count()).select_from(User)
            )

        print("Testing database:", test_path)
        print("Testing user count before:", test_before)

        print("=== TEST REGISTRATION ===")

        response = client.post("/register", json={
            "username": "test_isolation_user",
            "email": "testuser@example.com",
            "password": "TestIsolation2026Secure"
        })

        print("Registration status:", response.status_code)
        print("Registration response:", response.get_json())

        assert response.status_code == 201

        print("=== TEST LOGIN ===")

        response = client.post("/login", json={
            "username": "test_isolation_user",
            "password": "TestIsolation2026Secure"
        })

        print("Login status:", response.status_code)
        print("Token received:", bool(
            response.get_json().get("token")
        ))

        assert response.status_code == 200
        assert response.get_json().get("token")

        with app.app_context():
            test_after = db.session.scalar(
                select(func.count()).select_from(User)
            )

            dev_user_in_test = db.session.scalar(
                select(func.count()).select_from(User).where(
                    User.email == "seed-owner@localhost.invalid"
                )
            )

        dev_after = dev_user_count()

        test_user_in_dev = dev_user_count(
            "testuser@example.com"
        )

        print("=== ISOLATION RESULTS ===")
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

        print("SUCCESS: Database isolation verified.")

    finally:
        dev_engine.dispose()


if __name__ == "__main__":
    main()
