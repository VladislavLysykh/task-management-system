import asyncio
import secrets

import httpx


BASE_URL = "http://127.0.0.1:8000"


async def main():

    marker = secrets.token_hex(6)

    async with httpx.AsyncClient(
        base_url=BASE_URL,
        timeout=15,
    ) as client:

        # 1. Health check

        response = await client.get("/health")

        assert response.status_code == 200
        assert response.json()["database"] == "connected"

        print("OK: application health")

        # 2. Register two independent users

        users = []

        for number in (1, 2):

            credentials = {
                "email": f"check-{marker}-{number}@example.com",
                "password": "TestPassword123!",
            }

            response = await client.post(
                "/auth/register",
                json={
                    **credentials,
                    "name": f"Check User {number}",
                },
            )

            assert response.status_code == 200, response.text

            user = response.json()

            assert user["role"] == "USER"
            assert "hashed_password" not in user

            users.append((credentials, user["id"]))

        print("OK: user registration")

        # 3. Duplicate registration

        response = await client.post(
            "/auth/register",
            json={
                **users[0][0],
                "name": "Duplicate User",
            },
        )

        assert response.status_code == 409

        print("OK: duplicate email rejected")

        # 4. Login

        headers = []

        for credentials, user_id in users:

            response = await client.post(
                "/auth/login",
                json=credentials,
            )

            assert response.status_code == 200, response.text

            token = response.json()["access_token"]

            headers.append({
                "Authorization": f"Bearer {token}"
            })

        first_user, second_user = headers

        print("OK: authentication and JWT")

        # 5. Profile

        response = await client.get(
            "/auth/profile",
            headers=first_user,
        )

        assert response.status_code == 200
        assert response.json()["id"] == users[0][1]

        print("OK: user profile")

        # 6. Request without JWT

        response = await client.get("/tasks")

        assert response.status_code == 401

        print("OK: unauthenticated access rejected")

        # 7. Create task

        title = f"API check {marker}"

        response = await client.post(
            "/tasks",
            headers=first_user,
            json={
                "title": title,
                "description": "Automated API check",
                "priority": "high",
            },
        )

        assert response.status_code == 200, response.text

        task = response.json()
        task_id = task["id"]

        assert task["user_id"] == users[0][1]

        print("OK: task creation")
        print("Notification task ID:", task_id)

        # 8. Read task

        response = await client.get(
            f"/tasks/{task_id}",
            headers=first_user,
        )

        assert response.status_code == 200
        assert response.json()["title"] == title

        print("OK: task retrieval")

        # 9. Pagination and filters

        response = await client.get(
            "/tasks",
            headers=first_user,
            params={
                "page": 1,
                "page_size": 10,
                "status": "pending",
                "priority": "high",
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["id"] == task_id

        print("OK: pagination and filters")

        # 10. Update task

        response = await client.put(
            f"/tasks/{task_id}",
            headers=first_user,
            json={"status": "done"},
        )

        assert response.status_code == 200
        assert response.json()["status"] == "done"
        assert response.json()["title"] == title

        print("OK: task update")

        # 11. Cross-user access protection

        for method in ("GET", "PUT", "DELETE"):

            kwargs = {}

            if method == "PUT":
                kwargs["json"] = {
                    "title": "Unauthorized change"
                }

            response = await client.request(
                method,
                f"/tasks/{task_id}",
                headers=second_user,
                **kwargs,
            )

            assert response.status_code == 404

        response = await client.get(
            "/tasks",
            headers=second_user,
        )

        assert response.status_code == 200
        assert response.json()["total"] == 0

        print("OK: task ownership protection")

        # 12. Administrative access protection

        response = await client.get(
            "/admin/users",
            headers=first_user,
        )

        assert response.status_code == 403

        response = await client.put(
            f"/admin/users/{users[0][1]}/role",
            headers=first_user,
            json={"role": "ADMIN"},
        )

        assert response.status_code == 403

        print("OK: administrative access protection")

        # 13. Delete task

        response = await client.delete(
            f"/tasks/{task_id}",
            headers=first_user,
        )

        assert response.status_code == 204

        response = await client.get(
            f"/tasks/{task_id}",
            headers=first_user,
        )

        assert response.status_code == 404

        print("OK: task deletion")

        print()
        print("SUCCESS: all API checks passed")


if __name__ == "__main__":
    asyncio.run(main())
