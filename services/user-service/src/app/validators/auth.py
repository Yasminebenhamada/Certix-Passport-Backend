
from email_validator import EmailNotValidError, validate_email


def _validate_email_address(value: str) -> str:
    try:
        return validate_email(
            value.strip(),
            check_deliverability=False,
        ).normalized
    except EmailNotValidError as exc:
        raise ValueError("Invalid email address.") from exc


def _validate_password(password: str) -> None:
    if len(password) < 8:
        raise ValueError("Password must contain at least 8 characters.")

    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters.")


def validate_registration(data: object) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    required = ("email", "first_name", "last_name", "password")

    for field in required:
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise ValueError(f"{field} is required.")

    email = _validate_email_address(data["email"])
    first_name = data["first_name"].strip()
    last_name = data["last_name"].strip()
    password = data["password"]

    if len(first_name) > 100 or len(last_name) > 100:
        raise ValueError("Names must not exceed 100 characters.")

    _validate_password(password)

    return {
        "email": email,
        "first_name": first_name,
        "last_name": last_name,
        "password": password,
    }


def validate_login(data: object) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    email = data.get("email")
    password = data.get("password")

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Email is required.")

    if not isinstance(password, str) or not password:
        raise ValueError("Password is required.")

    email = _validate_email_address(email)

    if len(password) > 128:
        raise ValueError("Invalid credentials.")

    return {"email": email, "password": password}


def validate_email_request(data: object) -> str:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    email = data.get("email")
    if not isinstance(email, str) or not email.strip():
        raise ValueError("Email is required.")

    return _validate_email_address(email)


def validate_password_reset(data: object) -> dict:
    if not isinstance(data, dict):
        raise ValueError("Request body must be a JSON object.")

    token = data.get("token")
    password = data.get("new_password")
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Reset token is required.")
    if not isinstance(password, str) or not password:
        raise ValueError("New password is required.")

    _validate_password(password)
    return {"token": token.strip(), "new_password": password}
