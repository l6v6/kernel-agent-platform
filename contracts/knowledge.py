"""Knowledge-base data contracts for Phase 2.

Create models contain client-provided business fields only.
Read models contain persisted fields and backend-generated metadata.
Update models support partial updates; callers should use
model_dump(exclude_unset=True) to preserve omitted fields.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, ClassVar, Literal

from pydantic import Field, model_validator

from contracts.common import ContractModel


class KnowledgeStatus(str, Enum):
    """Verification status of a knowledge record."""

    UNVERIFIED = "unverified"
    MOCK_VERIFIED = "mock_verified"
    CORRECTNESS_VERIFIED = "correctness_verified"
    PERFORMANCE_VERIFIED = "performance_verified"


class KnowledgeFailureStage(str, Enum):
    """Failure stage used by knowledge-base failure cases.

    This is deliberately separate from contracts.common.FailureStage,
    which describes failure stages in the Phase 1 task pipeline.
    """

    GENERATION = "generation"
    COMPILATION = "compilation"
    EXECUTION = "execution"
    CORRECTNESS = "correctness"
    PERFORMANCE = "performance"
    OTHER = "other"


# ============================================================
# Common fields
# ============================================================


class KnowledgeCreateBase(ContractModel):
    """Fields supplied by the client when creating a knowledge record."""

    name: str = Field(min_length=1)
    description: str | None = None
    tags: list[str] = Field(default_factory=list)
    source: str | None = None


class KnowledgeBase(KnowledgeCreateBase):
    """Complete persisted knowledge record."""

    id: str = Field(min_length=1)
    validation_status: KnowledgeStatus = KnowledgeStatus.UNVERIFIED
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class KnowledgeUpdateBase(ContractModel):
    """Common fields for partial updates.

    Every field defaults to None so it can be omitted from a partial update.
    Explicit null is accepted only for fields that are nullable in the
    corresponding Create model. Use model_dump(exclude_unset=True), not
    model_dump(exclude_none=True), so an explicit null can clear nullable
    fields while omitted fields remain unchanged.
    """

    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    tags: list[str] | None = None
    source: str | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = frozenset(
        {"name", "tags"}
    )

    @model_validator(mode="after")
    def reject_null_for_non_nullable_fields(self):
        """Reject explicit null for fields that cannot be null on creation."""

        invalid_fields = [
            field_name
            for field_name in self._non_nullable_update_fields
            if field_name in self.model_fields_set
            and getattr(self, field_name) is None
        ]
        if invalid_fields:
            names = ", ".join(sorted(invalid_fields))
            raise ValueError(
                f"The following fields cannot be null: {names}"
            )
        return self


class TensorSpec(ContractModel):
    """Input or output tensor specification."""

    name: str = Field(min_length=1)
    shape: list[int] = Field(default_factory=list)
    dtype: str = Field(default="float32", min_length=1)


# ============================================================
# Operator
# ============================================================


class OperatorKnowledgeCreate(KnowledgeCreateBase):
    category: str = "general"
    formula: str | None = None
    inputs: list[TensorSpec] = Field(default_factory=list)
    outputs: list[TensorSpec] = Field(default_factory=list)
    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"]
    )
    reference_implementation: str | None = None


class OperatorKnowledgeUpdate(KnowledgeUpdateBase):
    category: str | None = None
    formula: str | None = None
    inputs: list[TensorSpec] | None = None
    outputs: list[TensorSpec] | None = None
    supported_dtypes: list[str] | None = None
    reference_implementation: str | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = (
        KnowledgeUpdateBase._non_nullable_update_fields
        | frozenset(
            {"category", "inputs", "outputs", "supported_dtypes"}
        )
    )


class OperatorKnowledge(KnowledgeBase):
    category: str = "general"
    formula: str | None = None
    inputs: list[TensorSpec] = Field(default_factory=list)
    outputs: list[TensorSpec] = Field(default_factory=list)
    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"]
    )
    reference_implementation: str | None = None


# ============================================================
# Kernel
# ============================================================


class KernelKnowledgeCreate(KnowledgeCreateBase):
    operator_id: str = Field(min_length=1)
    language: str = Field(default="triton", min_length=1)
    code: str = Field(min_length=1)
    framework: str | None = None
    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"]
    )
    supported_shapes: list[list[int]] = Field(default_factory=list)
    launch_config: dict[str, Any] = Field(default_factory=dict)
    hardware_ids: list[str] = Field(default_factory=list)

    # None means that correctness has not been tested yet.
    correctness_passed: bool | None = None
    performance_metrics: dict[str, Any] = Field(default_factory=dict)


class KernelKnowledgeUpdate(KnowledgeUpdateBase):
    operator_id: str | None = Field(default=None, min_length=1)
    language: str | None = Field(default=None, min_length=1)
    code: str | None = Field(default=None, min_length=1)
    framework: str | None = None
    supported_dtypes: list[str] | None = None
    supported_shapes: list[list[int]] | None = None
    launch_config: dict[str, Any] | None = None
    hardware_ids: list[str] | None = None
    correctness_passed: bool | None = None
    performance_metrics: dict[str, Any] | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = (
        KnowledgeUpdateBase._non_nullable_update_fields
        | frozenset(
            {
                "operator_id",
                "language",
                "code",
                "supported_dtypes",
                "supported_shapes",
                "launch_config",
                "hardware_ids",
                "performance_metrics",
            }
        )
    )


class KernelKnowledge(KnowledgeBase):
    operator_id: str = Field(min_length=1)
    language: str = Field(default="triton", min_length=1)
    code: str = Field(min_length=1)
    framework: str | None = None
    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"]
    )
    supported_shapes: list[list[int]] = Field(default_factory=list)
    launch_config: dict[str, Any] = Field(default_factory=dict)
    hardware_ids: list[str] = Field(default_factory=list)
    correctness_passed: bool | None = None
    performance_metrics: dict[str, Any] = Field(default_factory=dict)


# ============================================================
# Hardware
# ============================================================


class HardwareKnowledgeCreate(KnowledgeCreateBase):
    vendor: str = Field(min_length=1)
    model: str = Field(min_length=1)
    device_type: str = "GPU"
    architecture: str | None = None
    memory_capacity_gb: float | None = Field(default=None, gt=0)
    compute_capability: str | None = None
    software_stack: dict[str, Any] = Field(default_factory=dict)
    specification_source: str | None = None


class HardwareKnowledgeUpdate(KnowledgeUpdateBase):
    vendor: str | None = Field(default=None, min_length=1)
    model: str | None = Field(default=None, min_length=1)
    device_type: str | None = None
    architecture: str | None = None
    memory_capacity_gb: float | None = Field(default=None, gt=0)
    compute_capability: str | None = None
    software_stack: dict[str, Any] | None = None
    specification_source: str | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = (
        KnowledgeUpdateBase._non_nullable_update_fields
        | frozenset({"vendor", "model", "device_type", "software_stack"})
    )


class HardwareKnowledge(KnowledgeBase):
    vendor: str = Field(min_length=1)
    model: str = Field(min_length=1)
    device_type: str = "GPU"
    architecture: str | None = None
    memory_capacity_gb: float | None = Field(default=None, gt=0)
    compute_capability: str | None = None
    software_stack: dict[str, Any] = Field(default_factory=dict)
    specification_source: str | None = None


# ============================================================
# Optimization Experience
# ============================================================


class OptimizationExperienceCreate(KnowledgeCreateBase):
    operator_id: str = Field(min_length=1)
    kernel_id: str | None = None
    hardware_id: str | None = None
    optimization_method: str = Field(min_length=1)
    conditions: dict[str, Any] = Field(default_factory=dict)
    before_metrics: dict[str, Any] = Field(default_factory=dict)
    after_metrics: dict[str, Any] = Field(default_factory=dict)
    conclusion: str = Field(min_length=1)
    evidence: str | None = None


class OptimizationExperienceUpdate(KnowledgeUpdateBase):
    operator_id: str | None = Field(default=None, min_length=1)
    kernel_id: str | None = Field(default=None, min_length=1)
    hardware_id: str | None = Field(default=None, min_length=1)
    optimization_method: str | None = Field(default=None, min_length=1)
    conditions: dict[str, Any] | None = None
    before_metrics: dict[str, Any] | None = None
    after_metrics: dict[str, Any] | None = None
    conclusion: str | None = Field(default=None, min_length=1)
    evidence: str | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = (
        KnowledgeUpdateBase._non_nullable_update_fields
        | frozenset(
            {
                "operator_id",
                "optimization_method",
                "conditions",
                "before_metrics",
                "after_metrics",
                "conclusion",
            }
        )
    )


class OptimizationExperience(KnowledgeBase):
    operator_id: str = Field(min_length=1)
    kernel_id: str | None = None
    hardware_id: str | None = None
    optimization_method: str = Field(min_length=1)
    conditions: dict[str, Any] = Field(default_factory=dict)
    before_metrics: dict[str, Any] = Field(default_factory=dict)
    after_metrics: dict[str, Any] = Field(default_factory=dict)
    conclusion: str = Field(min_length=1)
    evidence: str | None = None


# ============================================================
# Failure Case
# ============================================================


class FailureCaseCreate(KnowledgeCreateBase):
    operator_id: str | None = None
    kernel_id: str | None = None
    hardware_id: str | None = None
    failure_stage: KnowledgeFailureStage = KnowledgeFailureStage.OTHER
    error_code: str | None = None
    error_message: str = Field(min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    possible_cause: str | None = None
    resolution: str | None = None
    resolved: bool = False


class FailureCaseUpdate(KnowledgeUpdateBase):
    operator_id: str | None = Field(default=None, min_length=1)
    kernel_id: str | None = Field(default=None, min_length=1)
    hardware_id: str | None = Field(default=None, min_length=1)
    failure_stage: KnowledgeFailureStage | None = None
    error_code: str | None = None
    error_message: str | None = Field(default=None, min_length=1)
    context: dict[str, Any] | None = None
    possible_cause: str | None = None
    resolution: str | None = None
    resolved: bool | None = None

    _non_nullable_update_fields: ClassVar[frozenset[str]] = (
        KnowledgeUpdateBase._non_nullable_update_fields
        | frozenset({"failure_stage", "error_message", "context", "resolved"})
    )


class FailureCase(KnowledgeBase):
    operator_id: str | None = None
    kernel_id: str | None = None
    hardware_id: str | None = None
    failure_stage: KnowledgeFailureStage = KnowledgeFailureStage.OTHER
    error_code: str | None = None
    error_message: str = Field(min_length=1)
    context: dict[str, Any] = Field(default_factory=dict)
    possible_cause: str | None = None
    resolution: str | None = None
    resolved: bool = False


# ============================================================
# Search and list response
# ============================================================


class KnowledgeSearchQuery(ContractModel):
    keyword: str | None = None
    type: Literal[
        "operator",
        "kernel",
        "hardware",
        "experience",
        "failure",
        "all",
    ] = "all"
    operator_id: str | None = None
    kernel_id: str | None = None
    hardware_id: str | None = None
    language: str | None = None
    failure_stage: KnowledgeFailureStage | None = None
    resolved: bool | None = None
    tags: list[str] = Field(default_factory=list)
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class KnowledgeListResponse(ContractModel):
    """Paginated response; dict items allow mixed knowledge types in search."""

    items: list[dict[str, Any]] = Field(default_factory=list)
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
