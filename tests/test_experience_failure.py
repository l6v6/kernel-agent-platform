import pytest
from pydantic import ValidationError
from knowledge.experience_service import ExperienceService, KnowledgeNotFoundError
from knowledge.failure_service import FailureService
from storage.knowledge_repository import SQLiteKnowledgeRepository


def test_experience_and_failure_lifecycle(tmp_path):
    repo = SQLiteKnowledgeRepository(tmp_path / "db")
    repo.create_knowledge("operator", {"id": "op", "name": "op", "created_at": "2026", "tags": []})
    experiences, failures = ExperienceService(repo), FailureService(repo)
    exp = experiences.create({"name": "tiling", "operator_id": "op", "optimization_method": "tile", "conclusion": "needs testing", "evidence": "note"})
    fail = failures.create({"name": "compile error", "operator_id": "op", "failure_stage": "compilation", "error_message": "failed"})
    assert exp.validation_status == "unverified" and fail.resolved is False
    exp = experiences.update(exp.id, {"evidence": None})
    assert exp.evidence is None and exp.conclusion == "needs testing"
    fail = failures.update(fail.id, {"resolved": True, "resolution": "fixed"})
    assert failures.list({"resolved": True}).total == 1
    assert fail.resolution == "fixed"
    with pytest.raises(KnowledgeNotFoundError):
        experiences.update(exp.id, {"operator_id": "missing"})
    with pytest.raises(ValidationError):
        failures.update(fail.id, {"error_message": None})
    assert experiences.delete(exp.id)["id"] == exp.id
    assert failures.delete(fail.id)["id"] == fail.id
