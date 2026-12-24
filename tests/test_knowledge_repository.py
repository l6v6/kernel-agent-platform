import sqlite3
import pytest
from storage.database import SQLiteTaskRepository
from storage.knowledge_repository import SQLiteKnowledgeRepository


def record(identifier, **fields):
    return {"id": identifier, "name": identifier, "created_at": "2026-01-01T00:00:00Z", "tags": [], **fields}


def test_persistence_relations_and_existing_tasks(tmp_path):
    path = tmp_path / "shared.db"
    SQLiteTaskRepository(path)
    with sqlite3.connect(path) as con:
        con.execute("INSERT INTO task_results VALUES (?, ?, ?, ?)", ("existing", "done", "today", "{}"))
    repo = SQLiteKnowledgeRepository(path)
    repo.create_knowledge("operator", record("op"))
    repo.create_knowledge("hardware", record("hw"))
    repo.create_knowledge("kernel", record("k", operator_id="op", hardware_ids=["hw"]))
    repo.create_knowledge("experience", record("e", operator_id="op", kernel_id="k", hardware_id="hw"))
    repo.create_knowledge("failure", record("f", operator_id="op", kernel_id="k", hardware_id="hw"))
    reopened = SQLiteKnowledgeRepository(path)
    for kind, identifier in [("operator", "op"), ("hardware", "hw"), ("kernel", "k"), ("experience", "e"), ("failure", "f")]:
        assert reopened.get_knowledge(kind, identifier)["id"] == identifier
    assert all(reopened.has_references(kind, identifier) for kind, identifier in [("operator", "op"), ("kernel", "k"), ("hardware", "hw")])
    with pytest.raises(sqlite3.IntegrityError):
        reopened.delete_knowledge("hardware", "hw")
    with sqlite3.connect(path) as con:
        assert con.execute("SELECT task_id FROM task_results").fetchone() == ("existing",)
        assert con.execute("SELECT kernel_id, hardware_id FROM kernel_hardware").fetchall() == [("k", "hw")]
    reopened.update_knowledge("kernel", "k", {"hardware_ids": []})
    assert reopened.get_knowledge("kernel", "k")["hardware_ids"] == []
    assert reopened.delete_knowledge("experience", "e")
    assert reopened.delete_knowledge("failure", "f")
    assert reopened.delete_knowledge("hardware", "hw")
    assert reopened.delete_knowledge("kernel", "k")
    assert reopened.delete_knowledge("operator", "op")
    assert not reopened.delete_knowledge("operator", "missing")


def test_invalid_relationship_rolls_back_update(tmp_path):
    repo = SQLiteKnowledgeRepository(tmp_path / "k.db")
    repo.create_knowledge("operator", record("op"))
    repo.create_knowledge("kernel", record("k", operator_id="op", hardware_ids=[]))
    with pytest.raises(sqlite3.IntegrityError):
        repo.update_knowledge("kernel", "k", {"name": "changed", "hardware_ids": ["missing"]})
    assert repo.get_knowledge("kernel", "k")["name"] == "k"
