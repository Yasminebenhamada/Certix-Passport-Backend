import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

from flask import current_app

from app.extensions import db
from app.models.password_reset_token import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.repositories.user_repository import UserRepository
from app.services.email import EmailService
from app.utils.action_tokens import (
    hash_action_token,
    is_action_token_expired,
)


class PasswordResetError(Exception):
    pass


class PasswordResetService:
    @staticmethod
    def request_reset(email: str) -> None:
        user = UserRepository.get_by_email_for_update(email)
        if user is None or not user.is_active:
            return

        now = datetime.now(timezone.utc)
        raw_token = secrets.token_urlsafe(32)
        expires_at = now + timedelta(
            minutes=current_app.config["PASSWORD_RESET_EXPIRES_MINUTES"]
        )

        try:
            db.session.execute(
                db.update(PasswordResetToken)
                .where(
                    PasswordResetToken.user_id == user.id,
                    PasswordResetToken.used_at.is_(None),
                )
                .values(used_at=now)
            )
            db.session.add(
                PasswordResetToken(
                    user_id=user.id,
                    token_hash=hash_action_token(raw_token),
                    expires_at=expires_at,
                )
            )
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        reset_url = (
            f"{current_app.config['FRONTEND_BASE_URL']}/reset-password"
            f"?token={quote(raw_token, safe='')}"
        )
        EmailService.send_password_reset_email(
            recipient=user.email,
            recipient_name=user.first_name,
            reset_url=reset_url,
        )

    @staticmethod
    def reset_password(*, raw_token: str, new_password: str) -> None:
        if not raw_token:
            raise PasswordResetError("Reset token is required.")

        token_hash = hash_action_token(raw_token)
        user_id = db.session.execute(
            db.select(PasswordResetToken.user_id)
            .where(PasswordResetToken.token_hash == token_hash)
        ).scalar_one_or_none()

        if user_id is None:
            raise PasswordResetError(
                "The password reset link is invalid or expired."
            )

        # Lock the user before token rows to serialize with login and refresh.
        user = UserRepository.get_by_id_for_update(user_id)
        if user is None or not user.is_active:
            raise PasswordResetError(
                "The password reset link is invalid or expired."
            )

        token_record = db.session.execute(
            db.select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == token_hash)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).scalar_one_or_none()
        now = datetime.now(timezone.utc)
        if (
            token_record is None
            or token_record.user_id != user.id
            or token_record.used_at is not None
            or is_action_token_expired(token_record.expires_at, now)
        ):
            raise PasswordResetError(
                "The password reset link is invalid or expired."
            )

        user.set_password(new_password)
        db.session.execute(
            db.update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )
        db.session.execute(
            db.update(RefreshToken)
            .where(RefreshToken.user_id == user.id)
            .values(revoked=True)
        )
        db.session.commit()
