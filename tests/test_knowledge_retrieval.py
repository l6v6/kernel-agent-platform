from contracts.knowledge import KnowledgeSearchQuery
from knowledge.retrieval import KnowledgeRetriever
from storage.knowledge_repository import SQLiteKnowledgeRepository


def test_search_filters_pagination_and_associations(tmp_path):
    repo = SQLiteKnowledgeRepository(tmp_path / "db")
    base = {"created_at": "2026-01-01", "tags": ["fast", "gpu"], "description": "Vector operation"}
    repo.create_knowledge("operator", {**base, "id": "o", "name": "Vector"})
    repo.create_knowledge("hardware", {**base, "id": "h", "name": "Device"})
    for n in range(3):
        repo.create_knowledge("kernel", {**base, "id": f"k{n}", "name": "Kernel", "operator_id": "o", "hardware_ids": ["h"], "language": "triton"})
    retriever = KnowledgeRetriever(repo)
    page = retriever.search(KnowledgeSearchQuery(type="kernel", keyword="vector", tags=["gpu", "fast"], hardware_id="h", limit=2, offset=1))
    assert page.total == 3 and [r["id"] for r in page.items] == ["k1", "k0"]
    assert all(r["type"] == "kernel" for r in page.items)
    assert retriever.search({"type": "all", "keyword": "vector"}).total == 5
    assert repo.list_knowledge("kernel", {"operator_id": "o", "language": "triton"}, 10, 0)[1] == 3
    assert repo.list_knowledge("kernel", {"tags": ["missing"]}, 10, 0)[1] == 0


def test_hardware_model_and_failure_error_are_searchable(tmp_path):
    repo = SQLiteKnowledgeRepository(tmp_path / "db")
    base = {"created_at": "2026", "tags": [], "name": "entry"}
    repo.create_knowledge("hardware", {**base, "id": "h", "model": "RTX 4090"})
    repo.create_knowledge("failure", {**base, "id": "f", "error_message": "compiler failed"})
    assert repo.list_knowledge("hardware", {"keyword": "4090"}, 20, 0)[1] == 1
    assert repo.list_knowledge("failure", {"keyword": "compiler"}, 20, 0)[1] == 1
