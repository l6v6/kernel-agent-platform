"""Kernel CRUD with operator/hardware reference checks and verification expiry."""

from contracts.knowledge import (
    KernelKnowledge,
    KernelKnowledgeCreate,
    KernelKnowledgeUpdate,
    KnowledgeStatus,
)
from knowledge.operator_kernel_validator import validate_kernel
from knowledge.operator_service import RecordService


class KernelService(RecordService[KernelKnowledge]):
    """Store kernel source as data. Saving a kernel never runs or verifies it."""

    kind = "kernel"
    model = KernelKnowledge
    _verification_fields = frozenset(
        {
            "operator_id",
            "language",
            "code",
            "framework",
            "supported_dtypes",
            "supported_shapes",
            "launch_config",
            "hardware_ids",
        }
    )

    def create(self, data: KernelKnowledgeCreate | dict) -> KernelKnowledge:
        request = KernelKnowledgeCreate.model_validate(data)
        validate_kernel(request, self.repository)
        return self._create(request.model_dump(mode="json"))

    def update(self, record_id: str, data: KernelKnowledgeUpdate | dict) -> KernelKnowledge:
        request = KernelKnowledgeUpdate.model_validate(data)
        changes = request.model_dump(mode="json", exclude_unset=True)
        if not changes:
            raise ValueError("更新请求不能为空")

        current = self.get(record_id)
        fields = current.model_dump(
            mode="json", include=set(KernelKnowledgeCreate.model_fields)
        )
        # Validate the resulting links, but only persist explicitly supplied fields.
        merged = KernelKnowledgeCreate.model_validate(fields | changes)
        validate_kernel(merged, self.repository)
        relevant = self._verification_fields.intersection(changes)
        if any(fields[key] != changes[key] for key in relevant):
            changes.update(
                validation_status=KnowledgeStatus.UNVERIFIED.value,
                correctness_passed=None,
                performance_metrics={},
            )
        return self._update(record_id, changes)
