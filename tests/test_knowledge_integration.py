"""End-to-end API/manager/repository contract tests for Phase 2."""

from fastapi.testclient import TestClient

from backend.main import create_app
from storage import SQLiteTaskRepository
from tests.knowledge_fakes import MemoryKnowledgeRepository


def test_knowledge_lifecycle_and_relationships(tmp_path):
    client = TestClient(create_app(
        repository=SQLiteTaskRepository(tmp_path / "tasks.sqlite3"),
        knowledge_repository=MemoryKnowledgeRepository(),
    ))

    operator = client.post("/api/knowledge/operators", json={
        "name": "matmul",
        "description": "矩阵乘法",
        "tags": ["matrix", "compute"],
        "category": "linear_algebra",
    })
    assert operator.status_code == 201
    operator_id = operator.json()["id"]

    hardware = client.post("/api/knowledge/hardware", json={
        "name": "NVIDIA RTX 3090",
        "vendor": "NVIDIA",
        "model": "RTX 3090",
        "memory_capacity_gb": 24,
    })
    assert hardware.status_code == 201
    hardware_id = hardware.json()["id"]

    kernel = client.post("/api/knowledge/kernels", json={
        "name": "matmul_triton",
        "operator_id": operator_id,
        "language": "triton",
        "code": "kernel source",
        "hardware_ids": [hardware_id],
    })
    assert kernel.status_code == 201
    kernel_id = kernel.json()["id"]

    experience = client.post("/api/knowledge/experiences", json={
        "name": "matmul tiling experience",
        "operator_id": operator_id,
        "kernel_id": kernel_id,
        "hardware_id": hardware_id,
        "optimization_method": "tiling",
        "conclusion": "需要真实测试确认效果",
    })
    assert experience.status_code == 201
    experience_id = experience.json()["id"]

    failure = client.post("/api/knowledge/failures", json={
        "name": "matmul compilation failure",
        "operator_id": operator_id,
        "kernel_id": kernel_id,
        "hardware_id": hardware_id,
        "failure_stage": "compilation",
        "error_message": "示例编译错误",
    })
    assert failure.status_code == 201
    failure_id = failure.json()["id"]

    results = client.get("/api/knowledge/search", params=[
        ("keyword", "matmul"),
        ("type", "all"),
        ("tag", "matrix"),
    ])
    # Only the Operator has the matrix tag, so the combined filters return it.
    assert results.status_code == 200
    assert results.json()["total"] == 1
    assert results.json()["items"][0]["type"] == "operator"

    update = client.put(f"/api/knowledge/failures/{failure_id}", json={
        "resolved": True,
        "resolution": "修正类型定义",
    })
    assert update.status_code == 200
    assert update.json()["resolved"] is True

    # Referenced records cannot be deleted.
    assert client.delete(f"/api/knowledge/operators/{operator_id}").status_code == 409
    assert client.delete(f"/api/knowledge/kernels/{kernel_id}").status_code == 409
    assert client.delete(f"/api/knowledge/hardware/{hardware_id}").status_code == 409

    # Remove dependent records, then remove the referenced records.
    assert client.delete(f"/api/knowledge/failures/{failure_id}").status_code == 200
    assert client.delete(f"/api/knowledge/experiences/{experience_id}").status_code == 200
    assert client.delete(f"/api/knowledge/kernels/{kernel_id}").status_code == 200
    assert client.delete(f"/api/knowledge/hardware/{hardware_id}").status_code == 200
    assert client.delete(f"/api/knowledge/operators/{operator_id}").status_code == 200


def test_phase1_task_api_remains_available_with_knowledge_api(tmp_path):
    client = TestClient(create_app(
        repository=SQLiteTaskRepository(tmp_path / "tasks.sqlite3"),
        knowledge_repository=MemoryKnowledgeRepository(),
    ))

    response = client.post("/api/tasks", json={
        "operator": "vector_add",
        "description": "add two vectors",
        "shape": [4],
        "dtype": "float32",
    })

    assert response.status_code == 201
    assert response.json()["task"]["status"] == "completed"
    assert client.get("/api/health").status_code == 200
