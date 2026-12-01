import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from flask import current_app

from app.extensions import db
from app.models.email_confirmation_token import EmailConfirmationToken
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.services.email import EmailService
from app.utils.action_tokens import (
    hash_action_token,
    is_action_token_expired,
)


class EmailConfirmationError(Exception):
    def __init__(self, message: str, status_code: int):
        super().__init__(message)
        self.status_code = status_code


class EmailConfirmationService:
    @staticmethod
    def create_and_send(user: User) -> None:
        EmailService.ensure_configured()
        now = datetime.now(timezone.utc)
        raw_token = secrets.token_urlsafe(32)
        expires_at = now + timedelta(
            minutes=current_app.config["EMAIL_CONFIRMATION_EXPIRES_MINUTES"]
        )

        try:
            db.session.execute(
                db.update(EmailConfirmationToken)
                .where(
                    EmailConfirmationToken.user_id == user.id,
                    EmailConfirmationToken.used_at.is_(None),
                )
                .values(used_at=now)
            )
            db.session.add(
                EmailConfirmationToken(
                    user_id=user.id,
                    token_hash=hash_action_token(raw_token),
                    expires_at=expires_at,
                )
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        confirmation_url = (
            f"{current_app.config['APP_BASE_URL']}/auth/confirm-email"
            f"?token={quote(raw_token, safe='')}"
        )
        EmailService.send_confirmation_email(
            recipient=user.email,
            recipient_name=user.first_name,
            confirmation_url=confirmation_url,
        )

    @staticmethod
    def resend(email: str) -> None:
        user = UserRepository.get_by_email(email)
        if user is None or user.email_confirmed or not user.is_active:
            return

        EmailConfirmationService.create_and_send(user)

    @staticmethod
    def confirm(raw_token: str) -> None:
        if not raw_token:
            raise EmailConfirmationError(
                "Confirmation token is required.",
                400,
            )

        now = datetime.now(timezone.utc)
        token_record = db.session.execute(
            db.select(EmailConfirmationToken)
            .where(
                EmailConfirmationToken.token_hash
                == hash_action_token(raw_token)
            )
            .with_for_update()
        ).scalar_one_or_none()

        if (
            token_record is None
            or token_record.used_at is not None
            or is_action_token_expired(token_record.expires_at, now)
        ):
            raise EmailConfirmationError(
                "The confirmation link is invalid or expired.",
                400,
            )

        user = db.session.get(User, token_record.user_id)
        if user is None or user.email_confirmed:
            raise EmailConfirmationError(
                "The confirmation link is invalid or expired.",
                400,
            )

        user.email_confirmed = True
        db.session.execute(
            db.update(EmailConfirmationToken)
            .where(
                EmailConfirmationToken.user_id == user.id,
                EmailConfirmationToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        db.session.commit()
