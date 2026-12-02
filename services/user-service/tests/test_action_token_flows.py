import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from flask import Flask
from sqlalchemy.dialects import postgresql

from app.controllers.auth import forgot_password
from app.repositories.user_repository import UserRepository
from app.services.auth import AuthError, AuthService
from app.services.email import EmailService
from app.services.email_confirmation import (
    EmailConfirmationError,
    EmailConfirmationService,
)
from app.services.password_reset import (
    PasswordResetError,
    PasswordResetService,
)
from app.utils.action_tokens import hash_action_token


class ActionTokenFlowTests(unittest.TestCase):
    def test_user_locking_lookups_compile_to_for_update(self):
        session = MagicMock()
        with patch("app.repositories.user_repository.db.session", session):
            UserRepository.get_by_id_for_update(12)
            id_statement = session.execute.call_args.args[0]
            UserRepository.get_by_email_for_update("member@example.test")
            email_statement = session.execute.call_args.args[0]

        for statement in (id_statement, email_statement):
            sql = str(statement.compile(dialect=postgresql.dialect()))
            self.assertIn("FOR UPDATE", sql)

    def test_confirmation_email_uses_configured_starttls_smtp(self):
        app = Flask(__name__)
        app.config.update(
            SMTP_HOST="smtp.example.test",
            SMTP_PORT=587,
            SMTP_USERNAME="smtp-user",
            SMTP_PASSWORD="smtp-password",
            SMTP_FROM_ADDRESS="no-reply@example.test",
            SMTP_FROM_NAME="Certix Passport",
            SMTP_USE_TLS=True,
            SMTP_USE_SSL=False,
            SMTP_TIMEOUT_SECONDS=5,
        )
        smtp_client = MagicMock()
        smtp_client.__enter__.return_value = smtp_client

        with (
            app.app_context(),
            patch(
                "app.services.email.smtplib.SMTP",
                return_value=smtp_client,
            ) as smtp_constructor,
        ):
            EmailService.send_confirmation_email(
                recipient="member@example.test",
                recipient_name="<Member>",
                confirmation_url="https://example.test/confirm?token=abc",
            )

        smtp_constructor.assert_called_once_with(
            "smtp.example.test",
            587,
            timeout=5,
        )
        smtp_client.starttls.assert_called_once()
        smtp_client.login.assert_called_once_with(
            "smtp-user",
            "smtp-password",
        )
        message = smtp_client.send_message.call_args.args[0]
        self.assertEqual(message["To"], "member@example.test")
        html_body = message.get_body(preferencelist=("html",)).get_content()
        self.assertIn("&lt;Member&gt;", html_body)

    def test_registration_does_not_issue_tokens_before_confirmation(self):
        user = SimpleNamespace(
            id=12,
            email="member@example.test",
            first_name="Test",
            last_name="User",
            is_active=True,
            email_confirmed=False,
            public_slug="test-user",
        )
        with (
            patch(
                "app.services.auth.UserRepository.get_by_email",
                return_value=None,
            ),
            patch.object(AuthService, "_create_student", return_value=user),
        ):
            result = AuthService.register({"email": user.email})

        self.assertTrue(result["email_confirmation_required"])
        self.assertNotIn("access_token", result)
        self.assertNotIn("refresh_token", result)

    def test_confirmation_token_is_consumed_and_marks_user_confirmed(self):
        raw_token = "one-time-confirmation-token"
        token = SimpleNamespace(
            user_id=12,
            token_hash=hash_action_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            used_at=None,
        )
        user = SimpleNamespace(id=12, email_confirmed=False)
        session = MagicMock()
        session.execute.return_value.scalar_one_or_none.return_value = token
        session.get.return_value = user

        with patch("app.services.email_confirmation.db.session", session):
            EmailConfirmationService.confirm(raw_token)

        self.assertTrue(user.email_confirmed)
        session.commit.assert_called_once()
        self.assertEqual(session.execute.call_count, 2)

    def test_expired_confirmation_token_is_rejected(self):
        token = SimpleNamespace(
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
            used_at=None,
        )
        session = MagicMock()
        session.execute.return_value.scalar_one_or_none.return_value = token

        with patch("app.services.email_confirmation.db.session", session):
            with self.assertRaises(EmailConfirmationError):
                EmailConfirmationService.confirm("expired-token")

        session.commit.assert_not_called()

    def test_password_reset_consumes_token_and_revokes_refresh_tokens(self):
        token = SimpleNamespace(
            user_id=12,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            used_at=None,
        )
        user = SimpleNamespace(
            id=12,
            is_active=True,
            set_password=MagicMock(),
        )
        session = MagicMock()
        user_id_result = MagicMock()
        user_id_result.scalar_one_or_none.return_value = 12
        token_result = MagicMock()
        token_result.scalar_one_or_none.return_value = token
        session.execute.side_effect = [
            user_id_result,
            token_result,
            MagicMock(),
            MagicMock(),
        ]

        with (
            patch("app.services.password_reset.db.session", session),
            patch(
                "app.services.password_reset.UserRepository.get_by_id_for_update",
                return_value=user,
            ) as lock_user,
        ):
            PasswordResetService.reset_password(
                raw_token="one-time-reset-token",
                new_password="new-password-123",
            )

        lock_user.assert_called_once_with(12)
        user.set_password.assert_called_once_with("new-password-123")
        session.commit.assert_called_once()
        self.assertEqual(session.execute.call_count, 4)

    def test_used_password_reset_token_is_rejected(self):
        token = SimpleNamespace(
            user_id=12,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
            used_at=datetime.now(timezone.utc),
        )
        session = MagicMock()
        user_id_result = MagicMock()
        user_id_result.scalar_one_or_none.return_value = 12
        token_result = MagicMock()
        token_result.scalar_one_or_none.return_value = token
        session.execute.side_effect = [user_id_result, token_result]
        user = SimpleNamespace(id=12, is_active=True)

        with (
            patch("app.services.password_reset.db.session", session),
            patch(
                "app.services.password_reset.UserRepository.get_by_id_for_update",
                return_value=user,
            ),
        ):
            with self.assertRaises(PasswordResetError):
                PasswordResetService.reset_password(
                    raw_token="already-used-token",
                    new_password="new-password-123",
                )

        session.commit.assert_not_called()

    def test_refresh_locks_user_before_rotating_refresh_token(self):
        user = SimpleNamespace(is_active=True, email_confirmed=True)
        old_token = SimpleNamespace(revoked=False)
        session = MagicMock()
        events = []
        session.execute.side_effect = lambda _statement: (
            events.append("refresh-token"),
            SimpleNamespace(scalar_one_or_none=lambda: old_token),
        )[1]

        with (
            patch("app.services.auth.db.session", session),
            patch(
                "app.services.auth.UserRepository.get_by_id_for_update",
                side_effect=lambda user_id: (events.append("user-lock"), user)[1],
            ) as lock_user,
            patch.object(AuthService, "_store_refresh_token"),
            patch(
                "app.services.auth.create_access_token",
                return_value="new-access-token",
            ),
            patch(
                "app.services.auth.create_refresh_token",
                return_value="new-refresh-token",
            ),
        ):
            result = AuthService.refresh("12", "old-jti")

        lock_user.assert_called_once_with(12)
        self.assertEqual(events, ["user-lock", "refresh-token"])
        self.assertTrue(old_token.revoked)
        self.assertEqual(result["refresh_token"], "new-refresh-token")

    def test_login_requires_confirmed_email(self):
        user = SimpleNamespace(
            check_password=lambda _password: True,
            is_active=True,
            email_confirmed=False,
        )

        with patch(
            "app.services.auth.UserRepository.get_by_email_for_update",
            return_value=user,
        ):
            with self.assertRaises(AuthError) as raised:
                AuthService.login(
                    {"email": "member@example.test", "password": "valid"}
                )

        self.assertEqual(raised.exception.status_code, 403)

    def test_password_reset_request_response_does_not_reveal_account_presence(self):
        app = Flask(__name__)
        app.config.update(
            PASSWORD_RESET_EXPIRES_MINUTES=60,
            FRONTEND_BASE_URL="http://localhost:3000",
        )
        user = SimpleNamespace(
            id=12,
            email="member@example.test",
            first_name="Test",
            is_active=True,
        )

        responses = []
        for email, found_user in (
            ("missing@example.test", None),
            ("member@example.test", user),
        ):
            session = MagicMock()
            with (
                app.test_request_context(
                    "/auth/forgot-password",
                    method="POST",
                    json={"email": email},
                ),
                patch("app.controllers.auth.EmailService.ensure_configured"),
                patch(
                    "app.services.password_reset.UserRepository.get_by_email_for_update",
                    return_value=found_user,
                ),
                patch(
                    "app.services.password_reset.db.session",
                    session,
                ),
                patch(
                    "app.services.email.EmailService.send_password_reset_email"
                ),
            ):
                response, status_code = forgot_password()
                responses.append((status_code, response.get_json()))

        self.assertEqual(responses[0], responses[1])


if __name__ == "__main__":
    unittest.main()
