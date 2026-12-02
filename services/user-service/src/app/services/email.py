import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from html import escape

from flask import current_app


logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


class EmailService:
    @staticmethod
    def ensure_configured() -> None:
        config = current_app.config
        if not config.get("SMTP_HOST") or not config.get("SMTP_FROM_ADDRESS"):
            raise EmailDeliveryError("SMTP email delivery is not configured.")
        if bool(config.get("SMTP_USERNAME")) != bool(config.get("SMTP_PASSWORD")):
            raise EmailDeliveryError("SMTP credentials are incomplete.")
        if config.get("SMTP_USE_TLS") and config.get("SMTP_USE_SSL"):
            raise EmailDeliveryError(
                "SMTP_USE_TLS and SMTP_USE_SSL cannot both be enabled."
            )

    @staticmethod
    def _send(
        *,
        recipient: str,
        subject: str,
        text_content: str,
        html_content: str,
    ) -> None:
        EmailService.ensure_configured()
        config = current_app.config
        try:
            message = EmailMessage()
            message["Subject"] = subject
            message["From"] = formataddr(
                (config["SMTP_FROM_NAME"], config["SMTP_FROM_ADDRESS"]),
                charset="utf-8",
            )
            message["To"] = recipient
            message.set_content(text_content)
            message.add_alternative(html_content, subtype="html")

            if config["SMTP_USE_SSL"]:
                client = smtplib.SMTP_SSL(
                    config["SMTP_HOST"],
                    config["SMTP_PORT"],
                    timeout=config["SMTP_TIMEOUT_SECONDS"],
                    context=ssl.create_default_context(),
                )
            else:
                client = smtplib.SMTP(
                    config["SMTP_HOST"],
                    config["SMTP_PORT"],
                    timeout=config["SMTP_TIMEOUT_SECONDS"],
                )

            with client:
                if config["SMTP_USE_TLS"]:
                    client.starttls(context=ssl.create_default_context())
                if config.get("SMTP_USERNAME"):
                    client.login(
                        config["SMTP_USERNAME"],
                        config["SMTP_PASSWORD"],
                    )
                client.send_message(message)
        except (OSError, smtplib.SMTPException, ValueError) as exc:
            logger.error(
                "SMTP email delivery failed (%s).",
                type(exc).__name__,
            )
            raise EmailDeliveryError("Email could not be sent.") from exc

    @staticmethod
    def send_confirmation_email(
        *,
        recipient: str,
        recipient_name: str,
        confirmation_url: str,
    ) -> None:
        safe_name = escape(recipient_name)
        safe_url = escape(confirmation_url, quote=True)
        EmailService._send(
            recipient=recipient,
            subject="Confirm your Certix Passport email",
            text_content=(
                f"Hello {recipient_name},\n\n"
                f"Confirm your email address: {confirmation_url}\n\n"
                "This link expires and can only be used once."
            ),
            html_content=(
                f"<p>Hello {safe_name},</p>"
                "<p>Confirm your email address by opening this link:</p>"
                f'<p><a href="{safe_url}">Confirm email address</a></p>'
                "<p>This link expires and can only be used once.</p>"
            ),
        )

    @staticmethod
    def send_password_reset_email(
        *,
        recipient: str,
        recipient_name: str,
        reset_url: str,
    ) -> None:
        safe_name = escape(recipient_name)
        safe_url = escape(reset_url, quote=True)
        EmailService._send(
            recipient=recipient,
            subject="Reset your Certix Passport password",
            text_content=(
                f"Hello {recipient_name},\n\n"
                f"Reset your password: {reset_url}\n\n"
                "This link expires and can only be used once."
            ),
            html_content=(
                f"<p>Hello {safe_name},</p>"
                "<p>Reset your password by opening this link:</p>"
                f'<p><a href="{safe_url}">Reset password</a></p>'
                "<p>This link expires and can only be used once.</p>"
            ),
        )
