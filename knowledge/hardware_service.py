"""Hardware knowledge CRUD and catalog registration for Phase 2.

This module stores hardware specifications as knowledge records. It does not
probe machines or claim that a catalog entry has been tested on real hardware.
"""

from datetime import datetime, timezone
from typing import Any, Protocol
from uuid import uuid4

from contracts.knowledge import (
    HardwareKnowledge,
    HardwareKnowledgeCreate,
    HardwareKnowledgeUpdate,
    KnowledgeListResponse,
    KnowledgeSearchQuery,
    KnowledgeStatus,
)


class KnowledgeRepository(Protocol):
    """The repository interface shared with the Storage member."""

    def create_knowledge(self, knowledge_type: str, record: dict) -> dict: ...

    def list_knowledge(
        self, knowledge_type: str, filters: dict, limit: int, offset: int
    ) -> tuple[list[dict], int]: ...

    def get_knowledge(self, knowledge_type: str, record_id: str) -> dict | None: ...

    def update_knowledge(
        self, knowledge_type: str, record_id: str, updates: dict
    ) -> dict | None: ...

    def delete_knowledge(self, knowledge_type: str, record_id: str) -> bool: ...

    def has_references(self, knowledge_type: str, record_id: str) -> bool: ...


class HardwareNotFoundError(LookupError):
    """Raised when a hardware record does not exist."""


class HardwareConflictError(RuntimeError):
    """Raised when a hardware record is still referenced by other knowledge."""


class HardwareService:
    """Manage HardwareKnowledge records through the shared repository."""

    kind = "hardware"

    # Keep this allowlist aligned with the filter fields supported by the
    # repository. Values are always passed as parameters, never SQL fragments.
    _allowed_filters = frozenset(
        {
            "keyword",
            "vendor",
            "model",
            "device_type",
            "architecture",
            "compute_capability",
            "tags",
        }
    )

    # Changes to these fields invalidate any previous manual verification.
    _specification_fields = frozenset(
        {
            "name",
            "vendor",
            "model",
            "device_type",
            "architecture",
            "memory_capacity_gb",
            "compute_capability",
            "software_stack",
            "specification_source",
        }
    )

    def __init__(self, repository: KnowledgeRepository):
        self.repository = repository

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _validate_required_text(record: HardwareKnowledgeCreate) -> None:
        required = {
            "name": record.name,
            "vendor": record.vendor,
            "model": record.model,
            "device_type": record.device_type,
        }
        empty = [key for key, value in required.items() if not value.strip()]
        if empty:
            raise ValueError(
                "以下字段不能为空或仅包含空白字符: " + ", ".join(empty)
            )

    def create(
        self, data: HardwareKnowledgeCreate | dict[str, Any]
    ) -> HardwareKnowledge:
        """Create an unverified hardware specification record."""
        request = HardwareKnowledgeCreate.model_validate(data)
        self._validate_required_text(request)

        now = self._now()
        record = request.model_dump(mode="json")
        record.update(
            id=f"hardware_{uuid4().hex}",
            validation_status=KnowledgeStatus.UNVERIFIED.value,
            created_at=now,
            updated_at=now,
        )
        saved = self.repository.create_knowledge(self.kind, record)
        return HardwareKnowledge.model_validate(saved)

    def get(self, record_id: str) -> HardwareKnowledge:
        """Return one hardware record or raise HardwareNotFoundError."""
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("hardware_id 不能为空")
        record = self.repository.get_knowledge(self.kind, record_id)
        if record is None:
            raise HardwareNotFoundError(f"硬件记录不存在: {record_id}")
        return HardwareKnowledge.model_validate(record)

    def list(
        self,
        filters: dict[str, Any] | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> KnowledgeListResponse:
        """Return a validated, paginated hardware list."""
        KnowledgeSearchQuery.model_validate({"limit": limit, "offset": offset})

        active_filters = dict(filters or {})
        unknown = set(active_filters) - self._allowed_filters
        if unknown:
            raise ValueError(
                "不支持的硬件筛选字段: " + ", ".join(sorted(unknown))
            )
        active_filters = {
            key: value
            for key, value in active_filters.items()
            if value is not None and value != []
        }

        rows, total = self.repository.list_knowledge(
            self.kind, active_filters, limit, offset
        )
        return KnowledgeListResponse(
            items=[
                HardwareKnowledge.model_validate(row).model_dump(mode="json")
                for row in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    def update(
        self,
        record_id: str,
        data: HardwareKnowledgeUpdate | dict[str, Any],
    ) -> HardwareKnowledge:
        """Apply a partial update without erasing fields that were omitted.

        Explicit null values remain in the update payload for nullable fields,
        while the Pydantic Update contract rejects null for non-nullable fields.
        """
        request = HardwareKnowledgeUpdate.model_validate(data)
        changes = request.model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise ValueError("更新请求不能为空")

        current = self.get(record_id)
        create_fields = set(HardwareKnowledgeCreate.model_fields)
        current_fields = current.model_dump(
            mode="json", include=create_fields
        )
        merged = HardwareKnowledgeCreate.model_validate(current_fields | changes)
        self._validate_required_text(merged)

        if self._specification_fields.intersection(changes):
            changes["validation_status"] = KnowledgeStatus.UNVERIFIED.value

        changes["updated_at"] = self._now()
        saved = self.repository.update_knowledge(
            self.kind, record_id, changes
        )
        if saved is None:
            raise HardwareNotFoundError(f"硬件记录不存在: {record_id}")
        return HardwareKnowledge.model_validate(saved)

    def delete(self, record_id: str) -> dict[str, str]:
        """Delete a hardware record only when no knowledge references it."""
        self.get(record_id)
        if self.repository.has_references(self.kind, record_id):
            raise HardwareConflictError(
                f"硬件记录仍被 Kernel、优化经验或失败案例引用，不能删除: {record_id}"
            )
        if not self.repository.delete_knowledge(self.kind, record_id):
            raise HardwareNotFoundError(f"硬件记录不存在: {record_id}")
        return {"message": "删除成功", "id": record_id}

    def find_by_vendor_model(
        self, vendor: str, model: str
    ) -> HardwareKnowledge | None:
        """Find a catalog item by its manufacturer and model name."""
        result = self.list(
            {"vendor": vendor, "model": model},
            limit=100,
            offset=0,
        )
        if not result.items:
            return None
        # vendor + model is the catalog's natural key. If old data contains
        # duplicates, return the first stable repository-ordered match.
        return HardwareKnowledge.model_validate(result.items[0])
