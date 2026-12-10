"""API gateway for Recipe Box microservices."""

import requests

from flask import Flask, jsonify, request, Response

from microservices.shared import (
    USERS_SERVICE_URL,
    RECIPES_SERVICE_URL,
    DOWNSTREAM_TIMEOUT,
    INTERNAL_SERVICE_TOKEN,
    INTERNAL_TOKEN_HEADER,
    get_request_identity
)


class DownstreamUnavailable(Exception):
    pass


def call_service(base_url, path, method="GET", forward_body=False):

    headers = {
        INTERNAL_TOKEN_HEADER: INTERNAL_SERVICE_TOKEN
    }

    authorization = request.headers.get("Authorization")

    if authorization:
        headers["Authorization"] = authorization

    body = None

    if forward_body:
        body = request.get_data()

        if request.content_type:
            headers["Content-Type"] = request.content_type

    try:
        return requests.request(
            method=method,
            url=f"{base_url}{path}",
            headers=headers,
            data=body,
            timeout=DOWNSTREAM_TIMEOUT,
            allow_redirects=False
        )

    except requests.RequestException:
        raise DownstreamUnavailable()


def forward_response(upstream):

    response = Response(
        upstream.content,
        status=upstream.status_code
    )

    allowed_headers = {
        "content-type",
        "cache-control",
        "retry-after",
        "x-cache",
        "x-ratelimit-limit",
        "x-ratelimit-remaining",
        "x-ratelimit-reset"
    }

    for name, value in upstream.headers.items():
        if name.lower() in allowed_headers:
            response.headers[name] = value

    return response


def create_app():

    app = Flask(__name__)

    @app.errorhandler(DownstreamUnavailable)
    def downstream_unavailable(error):

        return jsonify({
            "error": "downstream service unavailable"
        }), 503

    @app.get("/")
    def index():

        return jsonify({
            "message": "Recipe Box API Gateway",
            "recipes": "/recipes",
            "dashboard": "/dashboard"
        }), 200

    @app.get("/health")
    def health():

        return jsonify({
            "service": "gateway",
            "status": "healthy"
        }), 200

    @app.post("/register")
    def register():

        upstream = call_service(
            USERS_SERVICE_URL,
            "/register",
            method="POST",
            forward_body=True
        )

        return forward_response(upstream)

    @app.post("/login")
    def login():

        upstream = call_service(
            USERS_SERVICE_URL,
            "/login",
            method="POST",
            forward_body=True
        )

        return forward_response(upstream)

    @app.route("/recipes", methods=["GET", "POST"])
    def recipes():

        upstream = call_service(
            RECIPES_SERVICE_URL,
            "/recipes",
            method=request.method,
            forward_body=request.method == "POST"
        )

        return forward_response(upstream)

    @app.route(
        "/recipes/<int:recipe_id>",
        methods=["GET", "PATCH", "DELETE"]
    )
    def recipe_detail(recipe_id):

        upstream = call_service(
            RECIPES_SERVICE_URL,
            f"/recipes/{recipe_id}",
            method=request.method,
            forward_body=request.method == "PATCH"
        )

        return forward_response(upstream)

    @app.get("/dashboard")
    def dashboard():

        claims = get_request_identity()

        if claims is None:
            return jsonify({
                "error": "log in first"
            }), 401

        identity_response = call_service(
            USERS_SERVICE_URL,
            "/internal/identity"
        )

        if identity_response.status_code == 401:
            return forward_response(identity_response)

        if identity_response.status_code != 200:
            raise DownstreamUnavailable()

        try:
            identity = identity_response.json()

        except ValueError:
            raise DownstreamUnavailable()

        if (
            not isinstance(identity, dict)
            or identity.get("id") != int(claims["sub"])
            or identity.get("role") not in ("user", "admin")
        ):
            raise DownstreamUnavailable()

        result = {
            "user": identity,
            "recipes": None,
            "degraded": False,
            "missing": []
        }

        try:
            recipes_response = call_service(
                RECIPES_SERVICE_URL,
                "/recipes"
            )

            if recipes_response.status_code == 200:

                recipes_data = recipes_response.json()

                if not isinstance(recipes_data, list):
                    raise DownstreamUnavailable()

                result["recipes"] = recipes_data

            elif recipes_response.status_code == 401:

                return forward_response(recipes_response)

            else:
                raise DownstreamUnavailable()

        except (DownstreamUnavailable, ValueError):

            result["degraded"] = True
            result["missing"] = ["recipes"]

        response = jsonify(result)
        response.headers["Cache-Control"] = "no-store"

        return response, 200

    return app


if __name__ == "__main__":

    app = create_app()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )
