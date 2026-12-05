import asyncio
import smtplib
import time

from email import policy
from email.parser import BytesParser
from types import SimpleNamespace

import httpx
import pytest

from testcontainers.core.container import DockerContainer

from src.api.routes import tasks as task_routes
from src.notifications import email


@pytest.fixture
def mailpit():

    with DockerContainer(
        "axllent/mailpit@sha256:23a2ef85bc50853ab3093645d1d64679afd8887e89da5e48a88940c172591a4e"
    ).with_exposed_ports(
        1025,
        8025,
    ) as container:

        host = container.get_container_host_ip()

        smtp_port = int(
            container.get_exposed_port(1025)
        )

        http_port = int(
            container.get_exposed_port(8025)
        )

        base_url = f"http://{host}:{http_port}"

        deadline = time.monotonic() + 60

        ready = False

        # Wait until both SMTP and HTTP are ready.

        with httpx.Client(
            timeout=2,
            trust_env=False,
        ) as http_client:

            while time.monotonic() < deadline:

                try:

                    response = http_client.get(
                        f"{base_url}/api/v1/messages"
                    )

                    if response.status_code == 200:

                        with smtplib.SMTP(
                            host=host,
                            port=smtp_port,
                            timeout=2,
                        ) as smtp:

                            code, _ = smtp.noop()

                            if code == 250:

                                ready = True
                                break

                except (
                    httpx.RequestError,
                    smtplib.SMTPException,
                    OSError,
                ):

                    pass

                time.sleep(0.5)

        assert ready, "Mailpit did not become ready"

        yield SimpleNamespace(
            host=host,
            smtp_port=smtp_port,
            base_url=base_url,
        )


async def get_messages(mail_client):

    response = await mail_client.get(
        "/api/v1/messages"
    )

    assert response.status_code == 200

    return response.json().get("messages") or []


@pytest.mark.asyncio
async def test_real_smtp_notification(
    client,
    mailpit,
    monkeypatch,
):

    # Configure the temporary SMTP server.

    smtp_settings = SimpleNamespace(
        smtp_host=mailpit.host,
        smtp_port=mailpit.smtp_port,
        smtp_from_email="no-reply@example.com",
        smtp_timeout=5,
    )

    monkeypatch.setattr(
        email,
        "get_settings",
        lambda: smtp_settings,
    )

    # Replace the Mock from conftest with
    # the real email sender.

    monkeypatch.setattr(
        task_routes,
        "send_task_created_email",
        email.send_task_created_email,
    )

    credentials = {
        "email": "smtp-test@example.com",
        "password": "SecurePassword123!",
    }

    # Register a user.

    response = await client.post(
        "/auth/register",
        json={
            **credentials,
            "name": "SMTP Integration User",
        },
    )

    assert response.status_code == 200, response.text

    # Authenticate.

    response = await client.post(
        "/auth/login",
        json=credentials,
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}",
    }

    async with httpx.AsyncClient(
        base_url=mailpit.base_url,
        timeout=5,
        trust_env=False,
    ) as mail_client:

        # Initially the mailbox must be empty.

        assert await get_messages(mail_client) == []

        # An invalid request must not send email.

        response = await client.post(
            "/tasks",
            headers=headers,
            json={"title": "   "},
        )

        assert response.status_code == 422

        assert await get_messages(mail_client) == []

        # Create a valid task.

        title = "Real SMTP integration test"

        response = await client.post(
            "/tasks",
            headers=headers,
            json={"title": title},
        )

        assert response.status_code == 200, response.text

        task = response.json()

        # Wait for the message to appear in Mailpit.

        deadline = time.monotonic() + 10

        messages = []

        while time.monotonic() < deadline:

            messages = await get_messages(
                mail_client
            )

            if messages:

                break

            await asyncio.sleep(0.2)

        assert len(messages) == 1

        message_id = messages[0]["ID"]

        # Retrieve the original email.

        response = await mail_client.get(
            f"/api/v1/message/{message_id}/raw"
        )

        assert response.status_code == 200

        message = BytesParser(
            policy=policy.default
        ).parsebytes(response.content)

        # Verify email headers.

        assert str(message["From"]) == (
            "no-reply@example.com"
        )

        assert str(message["To"]) == (
            credentials["email"]
        )

        assert str(message["Subject"]) == (
            f"Task #{task['id']} created"
        )

        # Verify email body.

        body = message.get_body(
            preferencelist=("plain",)
        )

        assert body is not None

        content = body.get_content()

        assert f"Task ID: {task['id']}" in content

        assert f"Title: {title}" in content

        assert "Task Management System" in content

        # Another invalid request must not
        # create an additional message.

        response = await client.post(
            "/tasks",
            headers=headers,
            json={"title": ""},
        )

        assert response.status_code == 422

        assert len(
            await get_messages(mail_client)
        ) == 1
