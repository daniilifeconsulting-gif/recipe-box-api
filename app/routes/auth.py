from flask import Blueprint, jsonify, request

from ..services.auth import register_user, authenticate_user


auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True)
    result, status = register_user(data)
    return jsonify(result), status


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True)
    result, status = authenticate_user(data)
    return jsonify(result), status
