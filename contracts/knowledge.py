
"""
Knowledge base data contracts for Phase 2.

Create models contain user-provided fields only.
Read models contain backend-generated metadata.
All modules should import shared models from this file.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import Field

from contracts.common import ContractModel


class KnowledgeStatus(str, Enum):
    UNVERIFIED = "unverified"
    MOCK_VERIFIED = "mock_verified"
    CORRECTNESS_VERIFIED = "correctness_verified"
    PERFORMANCE_VERIFIED = "performance_verified"


class FailureStage(str, Enum):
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
    """Fields supplied by the client when creating a record."""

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

    # A newly submitted kernel is not automatically verified.
    # The backend should initialize verification as None.
    correctness_passed: bool | None = None
    performance_metrics: dict[str, Any] = Field(default_factory=dict)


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

    # Structured conditions, e.g. shape, dtype, launch config.
    conditions: dict[str, Any] = Field(default_factory=dict)

    before_metrics: dict[str, Any] = Field(default_factory=dict)
    after_metrics: dict[str, Any] = Field(default_factory=dict)

    conclusion: str = Field(min_length=1)
    evidence: str | None = None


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

    failure_stage: FailureStage = FailureStage.OTHER
    error_code: str | None = None
    error_message: str = Field(min_length=1)

    context: dict[str, Any] = Field(default_factory=dict)
    possible_cause: str | None = None
    resolution: str | None = None
    resolved: bool = False


class FailureCase(KnowledgeBase):
    operator_id: str | None = None
    kernel_id: str | None = None
    hardware_id: str | None = None

    failure_stage: FailureStage = FailureStage.OTHER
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
    failure_stage: FailureStage | None = None
    resolved: bool | None = None

    tags: list[str] = Field(default_factory=list)

    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class KnowledgeListResponse(ContractModel):
    items: list[dict[str, Any]] = Field(default_factory=list)
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=100)
    offset: int = Field(ge=0)
