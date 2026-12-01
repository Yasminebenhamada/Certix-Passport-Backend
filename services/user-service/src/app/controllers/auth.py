from flask import g, make_response, request
from flask_jwt_extended import (
    get_jwt,
    get_jwt_identity,
    verify_jwt_in_request,
)
from flask_jwt_extended.exceptions import JWTExtendedException

from app.repositories.user_repository import UserRepository
from app.utils.api_response import success_response, error_response
from app.validators.auth import validate_login, validate_registration
from app.services.auth import AuthService, AuthError


def register():
    try:
        data = validate_registration(request.get_json(silent=True))
        result = AuthService.register(data)

        return success_response(
            message="Registration successful.",
            data=result,
            status_code=201,
        )

    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )

    except AuthError as exc:
        return error_response(
            message=str(exc),
            code="AUTH_ERROR",
            status_code=exc.status_code,
        )


def login():
    try:
        data = validate_login(request.get_json(silent=True))
        result = AuthService.login(data)

        return success_response(
            message="Login successful.",
            data=result,
        )

    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )

    except AuthError as exc:
        return error_response(
            message=str(exc),
            code="AUTH_ERROR",
            status_code=exc.status_code,
        )


def refresh():
    try:
        result = AuthService.refresh(
            user_id=g.current_user_id,
            old_jti=g.current_token_jti,
        )

        return success_response(
            message="Token refreshed successfully.",
            data=result,
        )

    except AuthError as exc:
        return error_response(
            message="Token refresh failed.",
            code="AUTH_ERROR",
            status_code=exc.status_code,
        )


def logout():
    try:
        AuthService.logout(
            jti=g.current_token_jti,
            user_id=g.current_user_id,
        )

        return success_response(
            message="Logged out successfully.",
            data=None,
        )

    except AuthError as exc:
        return error_response(
            message="Logout failed.",
            code="AUTH_ERROR",
            status_code=exc.status_code,
        )


def _verify_gateway_token(*, refresh: bool):
    try:
        verify_jwt_in_request(refresh=refresh)
    except JWTExtendedException:
        return error_response(
            message="Missing or invalid token.",
            code="UNAUTHORIZED",
            status_code=401,
        )

    try:
        user = UserRepository.get_by_id(int(get_jwt_identity()))
    except (TypeError, ValueError):
        user = None

    if user is None:
        return error_response(
            message="Missing or invalid token.",
            code="UNAUTHORIZED",
            status_code=401,
        )

    if not user.is_active:
        return error_response(
            message="This account has been deactivated.",
            code="ACCOUNT_DISABLED",
            status_code=403,
        )

    response = make_response("", 204)
    response.headers["X-Auth-User-Id"] = str(user.id)
    response.headers["X-Auth-User-Role"] = user.role.value
    if refresh:
        response.headers["X-Auth-Token-Jti"] = get_jwt()["jti"]
    return response


def verify_access():
    return _verify_gateway_token(refresh=False)


def verify_refresh():
    return _verify_gateway_token(refresh=True)
