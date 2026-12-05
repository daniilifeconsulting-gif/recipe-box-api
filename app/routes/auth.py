from ..extensions import limiter
from flask import Blueprint, jsonify, request

from ..services.auth import register_user, authenticate_user


auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
@limiter.limit("3 per minute")
def register():
    data = request.get_json(silent=True)
    result, status = register_user(data)
    return jsonify(result), status


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    data = request.get_json(silent=True)
    result, status = authenticate_user(data)
    return jsonify(result), status
