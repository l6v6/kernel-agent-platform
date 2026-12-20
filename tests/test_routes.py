from fastapi.testclient import TestClient

from backend.main import create_app
from storage import SQLiteTaskRepository


def make_client(tmp_path):
    repository = SQLiteTaskRepository(tmp_path / "tasks.sqlite3")
    return TestClient(create_app(repository=repository))


def create_vector_task(client, shape=(4,)):
    return client.post(
        "/api/tasks",
        json={
            "operator": "vector_add",
            "description": "add two vectors",
            "shape": list(shape),
            "dtype": "float32",
        },
    )


def test_health_check(tmp_path):
    response = make_client(tmp_path).get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_cors_allows_local_frontend(tmp_path):
    response = make_client(tmp_path).options(
        "/api/tasks",
        headers={
            "Origin": "http://127.0.0.1:8765",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:8765"


def test_create_task_runs_real_pipeline_and_returns_created(tmp_path):
    response = create_vector_task(make_client(tmp_path))

    assert response.status_code == 201
    payload = response.json()
    assert payload["task"]["task_id"]
    assert payload["task"]["status"] == "completed"
    assert payload["generation"]["success"] is True
    assert payload["execution"]["success"] is True
    assert payload["evaluation"]["passed"] is True
    assert payload["benchmark"]["is_simulated"] is True


def test_list_tasks_supports_pagination_and_status_filter(tmp_path):
    client = make_client(tmp_path)
    first = create_vector_task(client)
    second = create_vector_task(client, shape=(6,))

    response = client.get("/api/tasks", params={"limit": 1, "offset": 0})
    payload = response.json()

    assert response.status_code == 200
    assert len(payload["items"]) == 1
    assert payload["total"] == 2
    assert payload["limit"] == 1
    assert payload["offset"] == 0
    assert payload["items"][0]["task_id"] in {
        first.json()["task"]["task_id"],
        second.json()["task"]["task_id"],
    }

    filtered = client.get("/api/tasks", params={"status": "completed"})

    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert all(item["status"] == "completed" for item in filtered.json()["items"])


def test_get_task_returns_complete_result(tmp_path):
    client = make_client(tmp_path)
    created = create_vector_task(client).json()
    task_id = created["task"]["task_id"]

    response = client.get(f"/api/tasks/{task_id}")

    assert response.status_code == 200
    assert response.json()["task"]["task_id"] == task_id
    assert response.json()["generation"] is not None
    assert response.json()["execution"] is not None
    assert response.json()["evaluation"] is not None
    assert response.json()["benchmark"] is not None


def test_sqlite_data_survives_reopening_application(tmp_path):
    database_path = tmp_path / "tasks.sqlite3"
    first_client = TestClient(create_app(repository=SQLiteTaskRepository(database_path)))
    task_id = create_vector_task(first_client).json()["task"]["task_id"]

    second_client = TestClient(create_app(repository=SQLiteTaskRepository(database_path)))
    response = second_client.get(f"/api/tasks/{task_id}")

    assert response.status_code == 200
    assert response.json()["task"]["task_id"] == task_id


def test_create_task_rejects_invalid_shape(tmp_path):
    response = make_client(tmp_path).post(
        "/api/tasks",
        json={"operator": "vector_add", "shape": [0], "dtype": "float32"},
    )

    assert response.status_code == 422


def test_get_unknown_task_returns_not_found(tmp_path):
    response = make_client(tmp_path).get("/api/tasks/unknown")

    assert response.status_code == 404
    assert response.json()["detail"] == "未找到该任务"


def test_list_tasks_rejects_invalid_pagination(tmp_path):
    response = make_client(tmp_path).get("/api/tasks", params={"limit": 0})

    assert response.status_code == 422
