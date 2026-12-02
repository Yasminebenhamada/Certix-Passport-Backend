
from flask import g, request

from app.services.user import UserService
from app.utils.api_response import success_response, error_response
from app.validators.profile import validate_profile_update


def get_me():
    try:
        user_data = UserService.get_me(g.current_user_id)

        return success_response(
            message="User profile retrieved successfully.",
            data=user_data,
        )

    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )

    except LookupError:
        return error_response(
            message="User not found.",
            code="USER_NOT_FOUND",
            status_code=404,
        )


def update_me():
    try:
        profile_data = validate_profile_update(request.get_json(silent=True))
        user_data = UserService.update_profile(
            g.current_user_id,
            profile_data,
        )
        return success_response(
            message="Profile updated successfully.",
            data=user_data,
        )
    except ValueError as exc:
        return error_response(
            message=str(exc),
            code="VALIDATION_ERROR",
            status_code=400,
        )
    except LookupError as exc:
        return error_response(
            message=str(exc),
            code="USER_NOT_FOUND",
            status_code=404,
        )
