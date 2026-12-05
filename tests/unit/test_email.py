import smtplib

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from src.notifications import email


@pytest.fixture
def mock_smtp(monkeypatch):

    settings = SimpleNamespace(
        smtp_host="127.0.0.1",
        smtp_port=1025,
        smtp_from_email="no-reply@example.com",
        smtp_timeout=5,
    )

    monkeypatch.setattr(
        email,
        "get_settings",
        lambda: settings,
    )

    smtp = MagicMock()

    monkeypatch.setattr(
        email.smtplib,
        "SMTP",
        smtp,
    )

    return smtp


def test_send_task_created_email(mock_smtp):

    email.send_task_created_email(
        recipient="user@example.com",
        task_id=101,
        task_title="Test Task",
    )

    mock_smtp.assert_called_once_with(
        host="127.0.0.1",
        port=1025,
        timeout=5,
    )

    connection = (
        mock_smtp.return_value.__enter__.return_value
    )

    connection.send_message.assert_called_once()

    message = (
        connection.send_message.call_args.args[0]
    )

    assert message["To"] == "user@example.com"

    assert message["From"] == (
        "no-reply@example.com"
    )

    assert message["Subject"] == "Task #101 created"

    assert "Test Task" in message.get_content()


@pytest.mark.parametrize(
    "error",
    [
        ConnectionRefusedError("Connection refused"),
        smtplib.SMTPException("SMTP error"),
    ],
)
def test_email_failure_is_handled(
    mock_smtp,
    caplog,
    error,
):

    mock_smtp.side_effect = error

    email.send_task_created_email(
        recipient="user@example.com",
        task_id=101,
        task_title="Test Task",
    )

    assert "Task notification failed" in caplog.text
