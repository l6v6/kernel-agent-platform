from fastapi.testclient import TestClient

from backend.main import create_app
from storage import SQLiteTaskRepository
from tests.knowledge_fakes import MemoryKnowledgeRepository


def make_client(tmp_path):
    task_repository = SQLiteTaskRepository(tmp_path / "tasks.sqlite3")
    knowledge_repository = MemoryKnowledgeRepository()
    return TestClient(create_app(
        repository=task_repository,
        knowledge_repository=knowledge_repository,
    ))


def create_operator(client, name="vector_add", tags=None):
    return client.post("/api/knowledge/operators", json={
        "name": name,
        "description": "两个向量逐元素相加",
        "tags": tags or ["elementwise", "vector"],
        "category": "elementwise",
    })


def test_create_operator_returns_backend_metadata(tmp_path):
    response = create_operator(make_client(tmp_path))
    assert response.status_code == 201
    payload = response.json()
    assert payload["id"].startswith("operator_")
    assert payload["validation_status"] == "unverified"
    assert payload["created_at"]
    assert payload["updated_at"]


def test_operator_list_maps_repeated_tag_query_parameters(tmp_path):
    client = make_client(tmp_path)
    create_operator(client, tags=["elementwise", "vector"])
    create_operator(client, name="relu", tags=["activation"])

    response = client.get(
        "/api/knowledge/operators",
        params=[("tag", "elementwise"), ("tag", "vector")],
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["name"] == "vector_add"


def test_operator_update_is_partial_and_can_clear_nullable_field(tmp_path):
    client = make_client(tmp_path)
    created = create_operator(client).json()

    response = client.put(
        f'/api/knowledge/operators/{created["id"]}',
        json={"description": None, "formula": "C[i] = A[i] + B[i]"},
    )

    assert response.status_code == 200
    assert response.json()["description"] is None
    assert response.json()["formula"] == "C[i] = A[i] + B[i]"
    assert response.json()["name"] == "vector_add"
    assert response.json()["category"] == "elementwise"


def test_update_rejects_null_for_non_nullable_field(tmp_path):
    client = make_client(tmp_path)
    created = create_operator(client).json()

    response = client.put(
        f'/api/knowledge/operators/{created["id"]}',
        json={"category": None},
    )

    assert response.status_code == 422


def test_empty_update_is_rejected(tmp_path):
    client = make_client(tmp_path)
    created = create_operator(client).json()

    response = client.put(
        f'/api/knowledge/operators/{created["id"]}',
        json={},
    )

    assert response.status_code == 400


def test_kernel_requires_existing_operator(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/api/knowledge/kernels", json={
        "name": "orphan_kernel",
        "operator_id": "missing_operator",
        "code": "kernel code",
    })
    assert response.status_code == 404


def test_kernel_can_record_manual_phase2_metrics_without_promoting_status(tmp_path):
    client = make_client(tmp_path)
    operator = create_operator(client).json()

    response = client.post("/api/knowledge/kernels", json={
        "name": "vector_add_triton",
        "operator_id": operator["id"],
        "code": "kernel code",
        "correctness_passed": True,
        "performance_metrics": {"latency_ms": 0.05},
    })

    assert response.status_code == 201
    payload = response.json()
    assert payload["correctness_passed"] is True
    assert payload["performance_metrics"]["latency_ms"] == 0.05
    assert payload["validation_status"] == "unverified"


def test_delete_operator_with_kernel_reference_returns_conflict(tmp_path):
    client = make_client(tmp_path)
    operator = create_operator(client).json()

    kernel = client.post("/api/knowledge/kernels", json={
        "name": "vector_add_triton",
        "operator_id": operator["id"],
        "code": "kernel code",
    })
    assert kernel.status_code == 201

    response = client.delete(f'/api/knowledge/operators/{operator["id"]}')
    assert response.status_code == 409


def test_search_supports_multiple_tags_and_result_type(tmp_path):
    client = make_client(tmp_path)
    operator = create_operator(client).json()

    response = client.get("/api/knowledge/search", params=[
        ("type", "operator"),
        ("tag", "elementwise"),
        ("tag", "vector"),
    ])

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["type"] == "operator"
    assert response.json()["items"][0]["id"] == operator["id"]


def test_failure_stage_invalid_value_is_rejected(tmp_path):
    client = make_client(tmp_path)
    response = client.post("/api/knowledge/failures", json={
        "name": "compile failure",
        "failure_stage": "not_a_stage",
        "error_message": "bad code",
    })
    assert response.status_code == 422


def test_unknown_knowledge_record_returns_404(tmp_path):
    response = make_client(tmp_path).get(
        "/api/knowledge/operators/not-found"
    )
    assert response.status_code == 404


def test_knowledge_routes_allow_cors_put_preflight(tmp_path):
    client = make_client(tmp_path)
    response = client.options(
        "/api/knowledge/operators/operator_001",
        headers={
            "Origin": "http://127.0.0.1:8765",
            "Access-Control-Request-Method": "PUT",
        },
    )

    assert response.status_code == 200
    assert "PUT" in response.headers["access-control-allow-methods"]
