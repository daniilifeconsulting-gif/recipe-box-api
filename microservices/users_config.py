"""Independent configuration for the Users service."""

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url


PROJECT_ROOT = Path(__file__).resolve().parent.parent

load_dotenv(PROJECT_ROOT / ".env")


class UsersConfig:
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    RATELIMIT_HEADERS_ENABLED = True

    @staticmethod
    def database_uri():
        value = os.getenv("USERS_DATABASE_URL")

        if not value or not value.strip():
            raise RuntimeError(
                "USERS_DATABASE_URL is required"
            )

        url = make_url(value)

        if url.get_backend_name() != "sqlite":
            raise RuntimeError(
                "Users service requires a SQLite database"
            )

        if not url.database or url.database == ":memory:":
            raise RuntimeError(
                "Users service requires a separate database file"
            )

        database = Path(url.database)

        if not database.is_absolute():
            database = PROJECT_ROOT / database

        database = database.resolve()

        monolith_path = os.getenv("DATABASE_PATH")

        if monolith_path:
            monolith_database = Path(monolith_path)

            if not monolith_database.is_absolute():
                monolith_database = PROJECT_ROOT / monolith_database

            if database == monolith_database.resolve():
                raise RuntimeError(
                    "Users service cannot use the monolith database"
                )

        return url.set(database=str(database))
