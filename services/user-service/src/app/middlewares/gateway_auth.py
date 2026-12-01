import hmac

from flask import Flask, current_app, g, request

from app.models.user_role import UserRole
from app.utils.api_response import error_response

PUBLIC_ENDPOINTS = {
    "auth.register",
    "auth.login",
    "auth.resend_confirmation",
    "auth.forgot_password",
    "auth.reset_password",
    "email_confirmation.confirm_email",
    "health.home",
    "health.health",
}
TOKEN_VALIDATION_ENDPOINTS = {
    "auth.verify_access",
    "auth.verify_refresh",
}


def register_gateway_auth_middleware(app: Flask) -> None:
    @app.before_request
    def load_gateway_identity():
        endpoint = request.endpoint

        if endpoint is None or endpoint in PUBLIC_ENDPOINTS:
            return None

        provided_secret = request.headers.get("X-Gateway-Secret", "")
        configured_secret = current_app.config.get("GATEWAY_SHARED_SECRET") or ""
        if not configured_secret or not hmac.compare_digest(
            provided_secret, configured_secret
        ):
            return error_response(
                message="Request must come through the API gateway.",
                code="UNAUTHORIZED",
                status_code=401,
            )

        if endpoint in TOKEN_VALIDATION_ENDPOINTS:
            return None

        user_id = request.headers.get("X-Auth-User-Id")
        role = request.headers.get("X-Auth-User-Role")
        try:
            g.current_user_id = str(int(user_id))
            g.current_user_role = UserRole(role)
        except (TypeError, ValueError):
            return error_response(
                message="Missing or invalid gateway identity.",
                code="UNAUTHORIZED",
                status_code=401,
            )

        if endpoint in {"auth.refresh", "auth.logout"}:
            g.current_token_jti = request.headers.get("X-Auth-Token-Jti")
            if not g.current_token_jti:
                return error_response(
                    message="Missing refresh token identity.",
                    code="UNAUTHORIZED",
                    status_code=401,
                )

        return None