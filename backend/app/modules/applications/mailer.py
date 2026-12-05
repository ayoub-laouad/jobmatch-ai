"""Envoi des candidatures par e-mail via SMTP (Gmail, Outlook...), toujours après validation de l'utilisateur."""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from app.core.config import get_settings


class MailError(RuntimeError):
    pass


def mail_configured() -> bool:
    s = get_settings()
    return bool(s.smtp_host and s.smtp_user and s.smtp_password)


def send_mail(*, to: str, subject: str, body: str, from_name: str, reply_to: str = "",
              attachments: list[tuple[str, bytes]] = ()) -> None:
    s = get_settings()
    if not mail_configured():
        raise MailError("Envoi d'e-mails non configuré : renseigne SMTP_USER et SMTP_PASSWORD dans backend/.env")
    msg = EmailMessage()
    msg["From"] = formataddr((from_name, s.smtp_user))
    msg["To"] = to
    msg["Subject"] = subject
    if reply_to:
        msg["Reply-To"] = reply_to
    msg.set_content(body)
    for filename, data in attachments:
        msg.add_attachment(data, maintype="application", subtype="pdf", filename=filename)
    try:
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=30) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
    except smtplib.SMTPAuthenticationError as e:
        raise MailError("Connexion refusée par le serveur mail. Avec Gmail, utilise un « mot de passe "
                        "d'application » (myaccount.google.com/apppasswords), pas ton mot de passe habituel.") from e
    except smtplib.SMTPRecipientsRefused as e:
        raise MailError(f"Adresse du destinataire refusée : {to}") from e
    except (smtplib.SMTPException, OSError) as e:
        raise MailError(f"Échec de l'envoi : {type(e).__name__}: {e}") from e
