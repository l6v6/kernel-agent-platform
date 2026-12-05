from datetime import datetime, timezone

from fastapi.testclient import TestClient

from backend.routes import create_router
from contracts.common import TaskStatus
from contracts.results import TaskResult
from contracts.task import Task
from fastapi import FastAPI


class FakeTaskManager:
    def __init__(self):
        self.task = Task(
            task_id="task-test-001",
            operator="vector_add",
            shape=[4],
            dtype="float32",
            status=TaskStatus.COMPLETED,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.result = TaskResult(task=self.task)
        self.created_request = None

    def create_task(self, request):
        self.created_request = request
        return self.result

    def get_task(self, task_id):
        if task_id == self.task.task_id:
            return self.result
        return None


def make_client():
    manager = FakeTaskManager()
    app = FastAPI()
    app.include_router(create_router(manager), prefix="/api")
    return TestClient(app), manager


def test_health_check():
    client, _ = make_client()

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_create_task_accepts_valid_request():
    client, manager = make_client()

    response = client.post(
        "/api/tasks",
        json={
            "operator": "vector_add",
            "description": "add two vectors",
            "shape": [4],
            "dtype": "float32",
        },
    )

    assert response.status_code == 200
    assert response.json()["task"]["task_id"] == "task-test-001"
    assert manager.created_request.operator == "vector_add"
    assert manager.created_request.shape == [4]


def test_create_task_rejects_invalid_shape():
    client, manager = make_client()

    response = client.post(
        "/api/tasks",
        json={
            "operator": "vector_add",
            "shape": [0],
            "dtype": "float32",
        },
    )

    assert response.status_code == 422
    assert manager.created_request is None


def test_get_task_returns_task_result():
    client, _ = make_client()

    response = client.get("/api/tasks/task-test-001")

    assert response.status_code == 200
    assert response.json()["task"]["status"] == "completed"


def test_get_task_returns_not_found():
    client, _ = make_client()

    response = client.get("/api/tasks/unknown")

    assert response.status_code == 404
    assert response.json()["detail"] == "未找到该任务"
