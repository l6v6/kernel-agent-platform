"""Business orchestration for Phase 2 knowledge records.

The manager depends on a repository protocol instead of SQLite. Storage must
implement the protocol below; this keeps HTTP/business logic independent from
database details and allows backend tests to use an in-memory fake.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Protocol
from uuid import uuid4

from pydantic import BaseModel

from contracts.knowledge import (
    FailureCase,
    FailureCaseCreate,
    FailureCaseUpdate,
    HardwareKnowledge,
    HardwareKnowledgeCreate,
    HardwareKnowledgeUpdate,
    KernelKnowledge,
    KernelKnowledgeCreate,
    KernelKnowledgeUpdate,
    KnowledgeListResponse,
    KnowledgeSearchQuery,
    KnowledgeStatus,
    OperatorKnowledge,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
    OptimizationExperience,
    OptimizationExperienceCreate,
    OptimizationExperienceUpdate,
)

KnowledgeType = Literal["operator", "kernel", "hardware", "experience", "failure"]


class KnowledgeNotFoundError(Exception):
    """Raised when a record or referenced record does not exist."""


class KnowledgeConflictError(Exception):
    """Raised when a record cannot be deleted because it is referenced."""


class KnowledgeRepository(Protocol):
    """Stable interface implemented by storage/knowledge_repository.py."""

    def create_knowledge(self, knowledge_type: KnowledgeType, record: dict[str, Any]) -> dict[str, Any]: ...
    def list_knowledge(self, knowledge_type: KnowledgeType, filters: dict[str, Any], limit: int, offset: int) -> tuple[list[dict[str, Any]], int]: ...
    def get_knowledge(self, knowledge_type: KnowledgeType, record_id: str) -> dict[str, Any] | None: ...
    def update_knowledge(self, knowledge_type: KnowledgeType, record_id: str, updates: dict[str, Any]) -> dict[str, Any] | None: ...
    def delete_knowledge(self, knowledge_type: KnowledgeType, record_id: str) -> bool: ...
    def has_references(self, knowledge_type: KnowledgeType, record_id: str) -> bool: ...
    def search_knowledge(self, query: KnowledgeSearchQuery) -> tuple[list[dict[str, Any]], int]: ...


CREATE_MODELS: dict[str, type[BaseModel]] = {
    "operator": OperatorKnowledgeCreate,
    "kernel": KernelKnowledgeCreate,
    "hardware": HardwareKnowledgeCreate,
    "experience": OptimizationExperienceCreate,
    "failure": FailureCaseCreate,
}
UPDATE_MODELS: dict[str, type[BaseModel]] = {
    "operator": OperatorKnowledgeUpdate,
    "kernel": KernelKnowledgeUpdate,
    "hardware": HardwareKnowledgeUpdate,
    "experience": OptimizationExperienceUpdate,
    "failure": FailureCaseUpdate,
}
READ_MODELS: dict[str, type[BaseModel]] = {
    "operator": OperatorKnowledge,
    "kernel": KernelKnowledge,
    "hardware": HardwareKnowledge,
    "experience": OptimizationExperience,
    "failure": FailureCase,
}
RELATION_LABELS = {"operator": "算子", "kernel": "Kernel", "hardware": "硬件"}


class KnowledgeManager:
    """Coordinate knowledge validation, relations, CRUD and retrieval."""

    def __init__(self, repository: KnowledgeRepository):
        if repository is None:
            raise ValueError("KnowledgeRepository 不能为空")
        self.repository = repository

    @staticmethod
    def _to_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, BaseModel):
            return value.model_dump(mode="json")
        if isinstance(value, dict):
            return dict(value)
        raise TypeError("知识记录必须是 Pydantic 模型或字典")

    @staticmethod
    def _normalize_enum_values(values: dict[str, Any]) -> dict[str, Any]:
        normalized: dict[str, Any] = {}
        for key, value in values.items():
            if hasattr(value, "value"):
                normalized[key] = value.value
            elif isinstance(value, list):
                normalized[key] = [
                    item.value if hasattr(item, "value") else item
                    for item in value
                ]
            else:
                normalized[key] = value
        return normalized

    def _read_model(self, knowledge_type: KnowledgeType, record: Any) -> BaseModel:
        if record is None:
            raise KnowledgeNotFoundError("知识记录不存在")
        return READ_MODELS[knowledge_type].model_validate(self._to_dict(record))

    def _ensure_exists(self, knowledge_type: KnowledgeType, record_id: str) -> None:
        if self.repository.get_knowledge(knowledge_type, record_id) is None:
            label = RELATION_LABELS[knowledge_type]
            raise KnowledgeNotFoundError(f"关联的{label}记录不存在：{record_id}")

    def _validate_relations(self, knowledge_type: KnowledgeType, record: dict[str, Any]) -> None:
        if knowledge_type in {"kernel", "experience"}:
            self._ensure_exists("operator", record["operator_id"])

        if knowledge_type == "kernel":
            for hardware_id in record.get("hardware_ids", []):
                self._ensure_exists("hardware", hardware_id)
            return

        if knowledge_type in {"experience", "failure"}:
            for field, related_type in (
                ("operator_id", "operator"),
                ("kernel_id", "kernel"),
                ("hardware_id", "hardware"),
            ):
                related_id = record.get(field)
                if related_id:
                    self._ensure_exists(related_type, related_id)

    def create(self, knowledge_type: KnowledgeType, data: BaseModel | dict[str, Any]) -> BaseModel:
        if knowledge_type not in CREATE_MODELS:
            raise ValueError(f"不支持的知识类型：{knowledge_type}")
        validated = CREATE_MODELS[knowledge_type].model_validate(self._to_dict(data))
        record = validated.model_dump(mode="json")
        self._validate_relations(knowledge_type, record)

        now = datetime.now(timezone.utc).isoformat()
        record.update({
            "id": f"{knowledge_type}_{uuid4().hex}",
            "validation_status": KnowledgeStatus.UNVERIFIED.value,
            "created_at": now,
            "updated_at": now,
        })
        saved = self.repository.create_knowledge(knowledge_type, record)
        return self._read_model(knowledge_type, saved or record)

    def list(
        self,
        knowledge_type: KnowledgeType,
        filters: dict[str, Any] | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> KnowledgeListResponse:
        if knowledge_type not in READ_MODELS:
            raise ValueError(f"不支持的知识类型：{knowledge_type}")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
            raise ValueError("limit 必须在 1 到 100 之间")
        if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
            raise ValueError("offset 不能小于 0")

        clean_filters = self._normalize_enum_values(filters or {})
        clean_filters = {
            key: value for key, value in clean_filters.items()
            if value is not None and value != []
        }
        records, total = self.repository.list_knowledge(
            knowledge_type, clean_filters, limit, offset
        )
        items = [
            self._read_model(knowledge_type, item).model_dump(mode="json")
            for item in records
        ]
        return KnowledgeListResponse(
            items=items, total=total, limit=limit, offset=offset
        )

    def get(self, knowledge_type: KnowledgeType, record_id: str) -> BaseModel:
        record = self.repository.get_knowledge(knowledge_type, record_id)
        return self._read_model(knowledge_type, record)

    def update(
        self,
        knowledge_type: KnowledgeType,
        record_id: str,
        data: BaseModel | dict[str, Any],
    ) -> BaseModel:
        if knowledge_type not in UPDATE_MODELS:
            raise ValueError(f"不支持的知识类型：{knowledge_type}")
        current = self.repository.get_knowledge(knowledge_type, record_id)
        if current is None:
            raise KnowledgeNotFoundError(f"知识记录不存在：{record_id}")

        # A Pydantic Update model already knows which fields the caller supplied.
        # Preserve that field set here: dumping all defaults would turn omitted
        # optional fields into explicit nulls and incorrectly reject valid PATCH-like
        # updates (or erase existing values).
        if isinstance(data, BaseModel):
            update_payload = data.model_dump(mode="json", exclude_unset=True)
        else:
            update_payload = dict(data)

        validated = UPDATE_MODELS[knowledge_type].model_validate(update_payload)
        # Keep explicit nulls for nullable fields; omitted fields remain untouched.
        updates = validated.model_dump(mode="json", exclude_unset=True)
        if not updates:
            raise ValueError("更新请求不能为空")

        merged = self._to_dict(current)
        merged.update(updates)
        self._validate_relations(knowledge_type, merged)
        updates["updated_at"] = datetime.now(timezone.utc).isoformat()

        # Kernel semantic/runtime changes invalidate the aggregate status.
        # Phase 2 still permits manual correctness/performance data entry.
        # Phase 3 will move authoritative verification writes to a controlled flow.
        kernel_verification_fields = {
            "operator_id", "language", "code", "supported_dtypes",
            "supported_shapes", "launch_config", "hardware_ids",
        }
        if knowledge_type == "kernel" and kernel_verification_fields.intersection(updates):
            updates["validation_status"] = KnowledgeStatus.UNVERIFIED.value
            updates["correctness_passed"] = None
            updates["performance_metrics"] = {}

        saved = self.repository.update_knowledge(knowledge_type, record_id, updates)
        if saved is None:
            raise KnowledgeNotFoundError(f"知识记录不存在：{record_id}")
        return self._read_model(knowledge_type, saved)

    def delete(self, knowledge_type: KnowledgeType, record_id: str) -> dict[str, str]:
        current = self.repository.get_knowledge(knowledge_type, record_id)
        if current is None:
            raise KnowledgeNotFoundError(f"知识记录不存在：{record_id}")
        if self.repository.has_references(knowledge_type, record_id):
            raise KnowledgeConflictError("该知识记录仍被其他知识引用，不能直接删除")
        if not self.repository.delete_knowledge(knowledge_type, record_id):
            raise KnowledgeNotFoundError(f"知识记录不存在：{record_id}")
        return {"message": "删除成功", "id": record_id}

    def search(self, query: KnowledgeSearchQuery | dict[str, Any]) -> KnowledgeListResponse:
        validated = (
            query if isinstance(query, KnowledgeSearchQuery)
            else KnowledgeSearchQuery.model_validate(query)
        )
        records, total = self.repository.search_knowledge(validated)
        items: list[dict[str, Any]] = []
        for record in records:
            item = self._to_dict(record)
            if "type" not in item:
                raise ValueError("统一检索结果缺少 type 字段")
            items.append(item)
        return KnowledgeListResponse(
            items=items, total=total, limit=validated.limit, offset=validated.offset
        )
