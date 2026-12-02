from flask import g, make_response, request
from flask_jwt_extended import (
    get_jwt,
    get_jwt_identity,
    verify_jwt_in_request,
)
from flask_jwt_extended.exceptions import JWTExtendedException

from app.repositories.user_repository import UserRepository
from app.services.email import EmailDeliveryError, EmailService
from app.services.email_confirmation import EmailConfirmationService
from app.services.password_reset import PasswordResetError, PasswordResetService
from app.utils.api_response import success_response, error_response
from app.validators.auth import (
    validate_email_request,
    validate_login,
    validate_password_reset,
    validate_registration,
)
from app.services.auth import AuthService, AuthError


def register():
    try:
        data = validate_registration(request.get_json(silent=True))
        EmailService.ensure_configured()
        result = AuthService.register(data)
        user = UserRepository.get_by_id(result["user"]["id"])
        if user is None:
            raise RuntimeError("Registered user could not be loaded.")
        EmailConfirmationService.create_and_send(user)

        return success_response(
            message="Registration successful. Check your email to confirm your account.",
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

    except EmailDeliveryError:
        return error_response(
            message="The confirmation email could not be sent. Please try again.",
            code="EMAIL_DELIVERY_ERROR",
            status_code=503,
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


def resend_confirmation():
    try:
        email = validate_email_request(request.get_json(silent=True))
        EmailService.ensure_configured()
        try:
            EmailConfirmationService.resend(email)
        except EmailDeliveryError:
            # Keep the response generic; the SMTP service logs delivery failures.
            pass
        return success_response(
            message="If the account needs confirmation, an email will be sent.",
            data=None,
        )
    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )
    except EmailDeliveryError:
        return error_response(
            message="Email delivery is not configured.",
            code="EMAIL_DELIVERY_ERROR",
            status_code=503,
        )


def forgot_password():
    try:
        email = validate_email_request(request.get_json(silent=True))
        EmailService.ensure_configured()
        try:
            PasswordResetService.request_reset(email)
        except EmailDeliveryError:
            # Keep the response generic; the SMTP service logs delivery failures.
            pass
        return success_response(
            message="If an account exists for this email, a reset link will be sent.",
            data=None,
        )
    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )
    except EmailDeliveryError:
        return error_response(
            message="Email delivery is not configured.",
            code="EMAIL_DELIVERY_ERROR",
            status_code=503,
        )


def reset_password():
    try:
        data = validate_password_reset(request.get_json(silent=True))
        PasswordResetService.reset_password(
            raw_token=data["token"],
            new_password=data["new_password"],
        )
        return success_response(
            message="Password reset successfully.",
            data=None,
        )
    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )
    except PasswordResetError as exc:
        return error_response(
            message=str(exc),
            code="PASSWORD_RESET_ERROR",
            status_code=400,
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

    if not user.email_confirmed:
        return error_response(
            message="Email address is not confirmed.",
            code="EMAIL_NOT_CONFIRMED",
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
