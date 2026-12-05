import pytest
import pytest_asyncio

from sqlalchemy import text


PASSWORD = "SecurePassword123!"


async def register_and_login(client, email, name):

    response = await client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
            "name": name,
        },
    )

    assert response.status_code == 200, response.text

    user = response.json()

    response = await client.post(
        "/auth/login",
        json={
            "email": email,
            "password": PASSWORD,
        },
    )

    assert response.status_code == 200, response.text

    token = response.json()["access_token"]

    headers = {
        "Authorization": f"Bearer {token}"
    }

    return user, headers


async def create_task(client, headers, title):

    response = await client.post(
        "/tasks",
        headers=headers,
        json={"title": title},
    )

    assert response.status_code == 200, response.text

    return response.json()


@pytest_asyncio.fixture
async def users(client):

    first_user = await register_and_login(
        client,
        "first@example.com",
        "First User",
    )

    second_user = await register_and_login(
        client,
        "second@example.com",
        "Second User",
    )

    return first_user, second_user


@pytest_asyncio.fixture
async def admin(client, test_engine):

    user, headers = await register_and_login(
        client,
        "admin@example.com",
        "Administrator",
    )

    async with test_engine.begin() as connection:

        database = await connection.scalar(
            text("SELECT current_database()")
        )

        assert database.startswith(
            "task_management_test_"
        )

        await connection.execute(
            text(
                "UPDATE users "
                "SET role = 'ADMIN' "
                "WHERE id = :user_id"
            ),
            {"user_id": user["id"]},
        )

    user["role"] = "ADMIN"

    return user, headers


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    ["GET", "PUT", "DELETE"],
)
async def test_cannot_access_another_users_task(
    client,
    users,
    method,
):

    first, second = users

    _, first_headers = first
    _, second_headers = second

    task = await create_task(
        client,
        first_headers,
        "Private task",
    )

    task_id = task["id"]

    kwargs = {}

    if method == "PUT":

        kwargs["json"] = {
            "title": "Unauthorized modification"
        }

    response = await client.request(
        method,
        f"/tasks/{task_id}",
        headers=second_headers,
        **kwargs,
    )

    assert response.status_code == 404

    # The original task must remain unchanged.

    response = await client.get(
        f"/tasks/{task_id}",
        headers=first_headers,
    )

    assert response.status_code == 200
    assert response.json() == task


@pytest.mark.asyncio
async def test_users_have_isolated_task_lists(
    client,
    users,
):

    first, second = users

    first_user, first_headers = first
    second_user, second_headers = second

    first_task = await create_task(
        client,
        first_headers,
        "First user's task",
    )

    second_task = await create_task(
        client,
        second_headers,
        "Second user's task",
    )

    for user, headers, task in [
        (first_user, first_headers, first_task),
        (second_user, second_headers, second_task),
    ]:

        response = await client.get(
            "/tasks",
            headers=headers,
        )

        assert response.status_code == 200

        data = response.json()

        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0]["id"] == task["id"]

        assert all(
            item["user_id"] == user["id"]
            for item in data["items"]
        )


@pytest.mark.asyncio
async def test_admin_can_manage_all_tasks(
    client,
    users,
    admin,
):

    first, second = users

    first_user, first_headers = first
    _, second_headers = second

    _, admin_headers = admin

    first_task = await create_task(
        client,
        first_headers,
        "First task",
    )

    second_task = await create_task(
        client,
        second_headers,
        "Second task",
    )

    # Administrator can list all tasks.

    response = await client.get(
        "/tasks",
        headers=admin_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2

    assert {
        task["id"] for task in data["items"]
    } == {
        first_task["id"],
        second_task["id"],
    }

    # Administrator can read another user's task.

    response = await client.get(
        f"/tasks/{first_task['id']}",
        headers=admin_headers,
    )

    assert response.status_code == 200

    # Administrator can update another user's task.

    response = await client.put(
        f"/tasks/{first_task['id']}",
        headers=admin_headers,
        json={"status": "done"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "done"

    # Ownership must not change.

    assert response.json()["user_id"] == (
        first_user["id"]
    )

    # The owner can see the updated task.

    response = await client.get(
        f"/tasks/{first_task['id']}",
        headers=first_headers,
    )

    assert response.status_code == 200
    assert response.json()["status"] == "done"

    # Administrator can delete another user's task.

    response = await client.delete(
        f"/tasks/{second_task['id']}",
        headers=admin_headers,
    )

    assert response.status_code == 204

    response = await client.get(
        f"/tasks/{second_task['id']}",
        headers=second_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "method",
    ["GET", "PUT"],
)
async def test_regular_user_cannot_use_admin_api(
    client,
    users,
    method,
):

    first, _ = users

    user, headers = first

    if method == "GET":

        response = await client.get(
            "/admin/users",
            headers=headers,
        )

    else:

        response = await client.put(
            f"/admin/users/{user['id']}/role",
            headers=headers,
            json={"role": "ADMIN"},
        )

    assert response.status_code == 403

    # Privileges must remain unchanged.

    response = await client.get(
        "/auth/profile",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["role"] == "USER"


@pytest.mark.asyncio
async def test_admin_can_list_users(
    client,
    users,
    admin,
):

    first, second = users

    first_user, _ = first
    second_user, _ = second

    admin_user, admin_headers = admin

    response = await client.get(
        "/admin/users",
        headers=admin_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 3

    assert {
        user["id"] for user in data
    } == {
        first_user["id"],
        second_user["id"],
        admin_user["id"],
    }

    for user in data:

        assert "password" not in user
        assert "hashed_password" not in user


@pytest.mark.asyncio
async def test_role_changes_take_effect_without_new_token(
    client,
    users,
    admin,
):

    first, second = users

    user, user_headers = first
    _, second_headers = second

    _, admin_headers = admin

    foreign_task = await create_task(
        client,
        second_headers,
        "Another user's task",
    )

    task_path = f"/tasks/{foreign_task['id']}"
    role_path = f"/admin/users/{user['id']}/role"

    # Initially, the user has no administrator rights.

    response = await client.get(
        "/admin/users",
        headers=user_headers,
    )

    assert response.status_code == 403

    response = await client.get(
        task_path,
        headers=user_headers,
    )

    assert response.status_code == 404

    # Promote the user.

    response = await client.put(
        role_path,
        headers=admin_headers,
        json={"role": "ADMIN"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"

    # Use the original JWT without logging in again.

    response = await client.get(
        "/admin/users",
        headers=user_headers,
    )

    assert response.status_code == 200

    response = await client.get(
        task_path,
        headers=user_headers,
    )

    assert response.status_code == 200

    # Revoke the administrator privileges.

    response = await client.put(
        role_path,
        headers=admin_headers,
        json={"role": "USER"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "USER"

    # The same JWT must no longer grant admin rights.

    response = await client.get(
        "/admin/users",
        headers=user_headers,
    )

    assert response.status_code == 403

    response = await client.get(
        task_path,
        headers=user_headers,
    )

    assert response.status_code == 404

    response = await client.get(
        "/auth/profile",
        headers=user_headers,
    )

    assert response.status_code == 200
    assert response.json()["role"] == "USER"


@pytest.mark.asyncio
async def test_admin_cannot_demote_self(
    client,
    admin,
):

    user, headers = admin

    response = await client.put(
        f"/admin/users/{user['id']}/role",
        headers=headers,
        json={"role": "USER"},
    )

    assert response.status_code == 403

    response = await client.get(
        "/auth/profile",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json()["role"] == "ADMIN"


@pytest.mark.asyncio
async def test_admin_cannot_update_nonexistent_user(
    client,
    admin,
):

    _, headers = admin

    response = await client.put(
        "/admin/users/999999/role",
        headers=headers,
        json={"role": "ADMIN"},
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_admin_cannot_assign_invalid_role(
    client,
    users,
    admin,
):

    first, _ = users

    user, user_headers = first
    _, admin_headers = admin

    response = await client.put(
        f"/admin/users/{user['id']}/role",
        headers=admin_headers,
        json={"role": "SUPERADMIN"},
    )

    assert response.status_code == 422

    response = await client.get(
        "/auth/profile",
        headers=user_headers,
    )

    assert response.status_code == 200
    assert response.json()["role"] == "USER"
