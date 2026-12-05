import logging
import smtplib

from email.message import EmailMessage

from src.core.config import get_settings


logger = logging.getLogger(__name__)


def send_task_created_email(
    recipient: str,
    task_id: int,
    task_title: str,
) -> None:

    settings = get_settings()

    message = EmailMessage()

    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message["Subject"] = f"Task #{task_id} created"

    message.set_content(
        "A new task has been created.\n\n"
        f"Task ID: {task_id}\n"
        f"Title: {task_title}\n\n"
        "Task Management System"
    )

    try:
        with smtplib.SMTP(
            host=settings.smtp_host,
            port=settings.smtp_port,
            timeout=settings.smtp_timeout,
        ) as smtp:

            smtp.send_message(message)

        logger.info(
            "Task notification sent: task_id=%s",
            task_id,
        )

    except (smtplib.SMTPException, OSError) as exc:

        logger.error(
            "Task notification failed: "
            "task_id=%s, error=%s",
            task_id,
            type(exc).__name__,
        )
