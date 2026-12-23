"""Operator CRUD and common repository operations for operator/kernel records."""

from datetime import UTC, datetime
from typing import Any, Generic, TypeVar
from uuid import uuid4

from contracts.knowledge import (
    KernelKnowledge,
    KnowledgeListResponse,
    KnowledgeSearchQuery,
    KnowledgeStatus,
    OperatorKnowledge,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
)
from knowledge.operator_kernel_validator import (
    KnowledgeConflictError,
    KnowledgeNotFoundError,
    Repository,
    require_record,
    validate_operator,
)

Record = TypeVar("Record", OperatorKnowledge, KernelKnowledge)


class RecordService(Generic[Record]):
    """Keep metadata, pagination and deletion rules identical for both types."""

    kind: str
    model: type[Record]

    def __init__(self, repository: Repository):
        self.repository = repository

    def _create(self, fields: dict[str, Any]) -> Record:
        now = datetime.now(UTC).isoformat()
        record = {
            **fields,
            "id": f"{self.kind}_{uuid4().hex}",
            "created_at": now,
            "updated_at": now,
            "validation_status": KnowledgeStatus.UNVERIFIED.value,
        }
        saved = self.repository.create_knowledge(self.kind, record)
        return self.model.model_validate(saved)

    def get(self, record_id: str) -> Record:
        record = require_record(self.repository, self.kind, record_id)
        return self.model.model_validate(record)

    def list(
        self, filters: dict[str, Any] | None = None, limit: int = 20, offset: int = 0
    ) -> KnowledgeListResponse:
        KnowledgeSearchQuery.model_validate({"limit": limit, "offset": offset}, strict=True)
        active = {
            key: value
            for key, value in (filters or {}).items()
            if value is not None and value != []
        }
        rows, total = self.repository.list_knowledge(self.kind, active, limit, offset)
        return KnowledgeListResponse(
            items=[self.model.model_validate(row).model_dump(mode="json") for row in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    def _update(self, record_id: str, changes: dict[str, Any]) -> Record:
        changes["updated_at"] = datetime.now(UTC).isoformat()
        saved = self.repository.update_knowledge(self.kind, record_id, changes)
        if saved is None:
            raise KnowledgeNotFoundError(f"{self.kind} 记录不存在：{record_id}")
        return self.model.model_validate(saved)

    def delete(self, record_id: str) -> dict[str, str]:
        require_record(self.repository, self.kind, record_id)
        if self.repository.has_references(self.kind, record_id):
            raise KnowledgeConflictError(f"{self.kind} 仍被其他知识引用，不能删除")
        if not self.repository.delete_knowledge(self.kind, record_id):
            raise KnowledgeNotFoundError(f"{self.kind} 记录不存在：{record_id}")
        return {"message": "删除成功", "id": record_id}


class OperatorService(RecordService[OperatorKnowledge]):
    """Manage operator definitions using the shared knowledge repository."""

    kind = "operator"
    model = OperatorKnowledge

    def create(self, data: OperatorKnowledgeCreate | dict) -> OperatorKnowledge:
        request = OperatorKnowledgeCreate.model_validate(data)
        validate_operator(request)
        return self._create(request.model_dump(mode="json"))

    def update(self, record_id: str, data: OperatorKnowledgeUpdate | dict) -> OperatorKnowledge:
        request = OperatorKnowledgeUpdate.model_validate(data)
        changes = request.model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise ValueError("更新请求不能为空")
        current = self.get(record_id)
        fields = current.model_dump(
            mode="json", include=set(OperatorKnowledgeCreate.model_fields)
        )
        validate_operator(OperatorKnowledgeCreate.model_validate(fields | changes))
        return self._update(record_id, changes)
