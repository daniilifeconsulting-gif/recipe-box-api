"""Standalone entry point for the Users microservice."""

from microservices.users_service import create_app


if __name__ == "__main__":
    app = create_app()

    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        use_reloader=False
    )
