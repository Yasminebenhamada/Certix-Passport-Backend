
from functools import wraps
from typing import Callable

from flask import g

from app.models.user_role import UserRole
from app.utils.api_response import error_response


def roles_required(*allowed_roles: UserRole):
    def decorator(view: Callable):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.current_user_role not in allowed_roles:
                return error_response(
                    "You do not have permission to access this resource.",
                    "FORBIDDEN",
                    403,
                )

            return view(*args, **kwargs)

        return wrapped

    return decorator
