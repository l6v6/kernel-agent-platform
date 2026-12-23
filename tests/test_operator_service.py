"""Operator contract and repository boundary tests."""

import json
from copy import deepcopy

import pytest
from pydantic import ValidationError

from contracts.knowledge import (
    KnowledgeListResponse,
    KnowledgeStatus,
    OperatorKnowledge,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
    TensorSpec,
)
from knowledge.operator_kernel_validator import (
    KnowledgeConflictError,
    KnowledgeNotFoundError,
)
from knowledge.operator_service import OperatorService


class MemoryRepository:
    """Small test double until the shared knowledge repository lands on dev."""

    def __init__(self):
        self.rows = {}

    def create_knowledge(self, kind, record):
        self.rows[kind, record["id"]] = json.loads(json.dumps(record))
        return deepcopy(record)

    def get_knowledge(self, kind, record_id):
        return deepcopy(self.rows.get((kind, record_id)))

    def update_knowledge(self, kind, record_id, updates):
        record = self.rows.get((kind, record_id))
        if record is not None:
            record.update(json.loads(json.dumps(updates)))
        return deepcopy(record)

    def delete_knowledge(self, kind, record_id):
        return self.rows.pop((kind, record_id), None) is not None

    def has_references(self, kind, record_id):
        return any(row.get(f"{kind}_id") == record_id for row in self.rows.values())

    def list_knowledge(self, kind, filters, limit, offset):
        rows = [row for (key, _), row in self.rows.items() if key == kind]
        for key, value in filters.items():
            if key == "keyword":
                rows = [
                    r for r in rows if value in r["name"] or value in (r["description"] or "")
                ]
            elif key == "tags":
                rows = [r for r in rows if set(value).issubset(r["tags"])]
            elif key == "hardware_id":
                rows = [r for r in rows if value in r["hardware_ids"]]
            else:
                rows = [r for r in rows if r[key] == value]
        return deepcopy(rows[offset : offset + limit]), len(rows)


@pytest.fixture
def operators():
    return OperatorService(MemoryRepository())


def test_operator_lifecycle(operators):
    spec = TensorSpec(name="x", shape=[64])
    created = operators.create(
        OperatorKnowledgeCreate(
            name="abs",
            description="absolute value",
            inputs=[spec],
            tags=["math"],
        )
    )
    assert isinstance(created, OperatorKnowledge)
    assert created.id.startswith("operator_")
    assert created.validation_status == KnowledgeStatus.UNVERIFIED
    assert created.created_at == created.updated_at
    assert operators.get(created.id) == created

    updated = operators.update(created.id, OperatorKnowledgeUpdate(description=None, tags=[]))
    assert updated.description is None
    assert updated.tags == []
    assert updated.name == "abs" and updated.inputs == [spec]
    assert updated.created_at == created.created_at
    assert updated.updated_at >= created.updated_at
    assert operators.get(created.id) == updated

    assert operators.delete(created.id) == {"message": "删除成功", "id": created.id}
    with pytest.raises(KnowledgeNotFoundError):
        operators.get(created.id)
    with pytest.raises(KnowledgeNotFoundError):
        operators.update(created.id, {"name": "changed"})
    with pytest.raises(KnowledgeNotFoundError):
        operators.delete(created.id)


def test_operator_filters_and_paging(operators):
    first = operators.create({"name": "vector_add", "tags": ["math", "vector"]})
    other = operators.create(
        {"name": "sub", "description": "vector", "tags": ["math", "vector"]}
    )
    operators.create({"name": "vector_copy", "tags": ["vector"]})
    operators.create({"name": "abs", "tags": ["math", "vector"]})
    filters = {"keyword": "vector", "tags": ["math", "vector"]}
    start = operators.list(filters, limit=1)
    page = operators.list(filters, limit=1, offset=1)
    assert isinstance(page, KnowledgeListResponse)
    assert (page.total, page.limit, page.offset) == (2, 1, 1)
    assert len(start.items) == len(page.items) == 1
    assert {row["id"] for row in start.items + page.items} == {first.id, other.id}


@pytest.mark.parametrize("limit,offset", [(0, 0), (101, 0), (1, -1), (True, 0)])
def test_invalid_pagination(operators, limit, offset):
    with pytest.raises(ValueError):
        operators.list(limit=limit, offset=offset)


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": " "},
        {"name": "x", "id": "supplied"},
        {"name": "x", "inputs": [{"name": " "}]},
    ],
)
def test_invalid_create_does_not_write(operators, payload):
    with pytest.raises(ValueError):
        operators.create(payload)
    assert operators.list().total == 0


def test_invalid_updates_preserve_original(operators):
    op = operators.create({"name": "sum"})
    for patch in ({"name": None}, {"inputs": None}, {"validation_status": "mock_verified"}):
        with pytest.raises(ValidationError):
            operators.update(op.id, patch)
    for patch in ({}, {"name": "  "}):
        with pytest.raises(ValueError):
            operators.update(op.id, patch)
    assert operators.get(op.id) == op


@pytest.mark.parametrize("kind", ["experience", "failure"])
def test_delete_protects_referenced_operator(operators, kind):
    op = operators.create({"name": "sum"})
    operators.repository.create_knowledge(kind, {"id": "ref", "operator_id": op.id})
    with pytest.raises(KnowledgeConflictError):
        operators.delete(op.id)
    assert operators.get(op.id) == op
