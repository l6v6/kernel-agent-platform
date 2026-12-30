"""Optimization experience management using shared contracts."""
from datetime import datetime, timezone
from uuid import uuid4

from contracts.knowledge import (KnowledgeListResponse, KnowledgeSearchQuery, KnowledgeStatus,
    OptimizationExperience, OptimizationExperienceCreate, OptimizationExperienceUpdate)


from knowledge.errors import KnowledgeNotFoundError, KnowledgeConflictError


class _RecordService:
    kind = None
    model = None
    create_model = None
    update_model = None

    def __init__(self, repository):
        self.repository = repository

    def _relations(self, record):
        for field, kind in (("operator_id", "operator"), ("kernel_id", "kernel"), ("hardware_id", "hardware")):
            identifier = record.get(field)
            if identifier and self.repository.get_knowledge(kind, identifier) is None:
                raise KnowledgeNotFoundError(f"Referenced {kind} does not exist: {identifier}")

    def create(self, data):
        request = self.create_model.model_validate(data)
        fields = request.model_dump(mode="json")
        self._relations(fields)
        now = datetime.now(timezone.utc).isoformat()
        record = {**fields, "id": f"{self.kind}_{uuid4().hex}", "created_at": now,
                  "updated_at": now, "validation_status": KnowledgeStatus.UNVERIFIED.value}
        return self.model.model_validate(self.repository.create_knowledge(self.kind, record))

    def get(self, record_id):
        record = self.repository.get_knowledge(self.kind, record_id)
        if record is None:
            raise KnowledgeNotFoundError(f"{self.kind} does not exist: {record_id}")
        return self.model.model_validate(record)

    def list(self, filters=None, limit=20, offset=0):
        KnowledgeSearchQuery.model_validate({"limit": limit, "offset": offset}, strict=True)
        records, total = self.repository.list_knowledge(self.kind, filters or {}, limit, offset)
        return KnowledgeListResponse(items=[self.model.model_validate(r).model_dump(mode="json") for r in records],
                                     total=total, limit=limit, offset=offset)

    def update(self, record_id, data):
        changes = self.update_model.model_validate(data).model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise ValueError("Update request cannot be empty")
        current = self.get(record_id).model_dump(mode="json")
        merged = current | changes
        self.model.model_validate(merged)
        self._relations(merged)
        changes["updated_at"] = datetime.now(timezone.utc).isoformat()
        result = self.repository.update_knowledge(self.kind, record_id, changes)
        if result is None:
            raise KnowledgeNotFoundError(f"{self.kind} does not exist: {record_id}")
        return self.model.model_validate(result)

    def delete(self, record_id):
        self.get(record_id)
        if self.repository.has_references(self.kind, record_id):
            raise KnowledgeConflictError("知识记录仍被引用，不能删除")
        if not self.repository.delete_knowledge(self.kind, record_id):
            raise KnowledgeNotFoundError(f"{self.kind} does not exist: {record_id}")
        return {"message": "删除成功", "id": record_id}


class ExperienceService(_RecordService):
    kind = "experience"
    model = OptimizationExperience
    create_model = OptimizationExperienceCreate
    update_model = OptimizationExperienceUpdate
