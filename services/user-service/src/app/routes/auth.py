from flask import Blueprint

from app.controllers.auth import (
    forgot_password,
    login,
    logout,
    resend_confirmation,
    refresh,
    register,
    reset_password,
    verify_access,
    verify_refresh,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

auth_bp.add_url_rule("/register", view_func=register, methods=["POST"])
auth_bp.add_url_rule("/login", view_func=login, methods=["POST"])
auth_bp.add_url_rule(
    "/resend-confirmation",
    view_func=resend_confirmation,
    methods=["POST"],
)
auth_bp.add_url_rule(
    "/forgot-password",
    view_func=forgot_password,
    methods=["POST"],
)
auth_bp.add_url_rule(
    "/reset-password",
    view_func=reset_password,
    methods=["POST"],
)
auth_bp.add_url_rule("/refresh", view_func=refresh, methods=["POST"])
auth_bp.add_url_rule("/logout", view_func=logout, methods=["POST"])
auth_bp.add_url_rule("/verify-access", view_func=verify_access, methods=["GET"])
auth_bp.add_url_rule("/verify-refresh", view_func=verify_refresh, methods=["GET"])