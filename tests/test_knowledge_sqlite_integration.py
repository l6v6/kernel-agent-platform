"""Exercise the composed API against an isolated SQLite database."""
from fastapi.testclient import TestClient

from backend.main import create_app
from storage import SQLiteTaskRepository
from storage.knowledge_repository import SQLiteKnowledgeRepository


def client_for(path):
    return TestClient(create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path)))


def test_all_knowledge_lifecycle_and_persistence(tmp_path):
    path = tmp_path / "knowledge.sqlite3"
    client = client_for(path)

    def create(kind, **payload):
        response = client.post("/api/knowledge/" + kind, json=payload)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    op = create("operators", name="向量加法")
    hw = create("hardware", name="测试硬件", vendor="NVIDIA", model="test")
    kernel = create("kernels", name="加法实现", operator_id=op, code="test", hardware_ids=[hw])
    exp = create("experiences", name="分块", operator_id=op, kernel_id=kernel,
                 hardware_id=hw, optimization_method="tiling", conclusion="待验证")
    failure = create("failures", name="编译失败", operator_id=op, kernel_id=kernel,
                     hardware_id=hw, error_message="类型错误")
    records = [("operators", op), ("hardware", hw), ("kernels", kernel),
               ("experiences", exp), ("failures", failure)]
    for kind, ident in records:
        url = "/api/knowledge/" + kind
        assert client.get(url).json()["total"] == 1
        assert client.get(url + "/" + ident).status_code == 200
        response = client.put(url + "/" + ident, json={"description": "中文修改"})
        assert response.status_code == 200
    reopened = client_for(path)
    for kind, ident in records:
        assert reopened.get("/api/knowledge/" + kind + "/" + ident).json()["description"] == "中文修改"
    for kind, ident in records[:3]:
        assert reopened.delete("/api/knowledge/" + kind + "/" + ident).status_code == 409
    for kind, ident in reversed([records[i] for i in [0, 1, 2, 3, 4]]):
        url = "/api/knowledge/" + kind + "/" + ident
        assert reopened.delete(url).status_code == 200
        assert reopened.get(url).status_code == 404


def test_domain_rules_apply_to_api(tmp_path):
    client = client_for(tmp_path / "knowledge.sqlite3")
    assert client.post("/api/knowledge/operators", json={"name": " "}).status_code == 400
    op = client.post("/api/knowledge/operators", json={"name": "add"}).json()["id"]
    hw = client.post("/api/knowledge/hardware", json={"name": "gpu", "vendor": "nvidia", "model": "test"}).json()["id"]
    payload = {"name": "kernel", "operator_id": op, "code": "test", "hardware_ids": [hw, hw]}
    assert client.post("/api/knowledge/kernels", json=payload).status_code == 400
    payload["hardware_ids"] = ["missing"]
    assert client.post("/api/knowledge/kernels", json=payload).status_code == 404
    assert client.get("/api/knowledge/kernels").json()["total"] == 0
