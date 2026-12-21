"""
Knowledge base data contracts.

This module defines the shared data models for Phase 2.

All knowledge-related modules must use these models
instead of defining their own independent data structures.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import Field, field_validator

from contracts.common import ContractModel


# ============================================================
# 1. Common Enumerations
# ============================================================


class KnowledgeStatus(str, Enum):
    """
    Validation status of a knowledge record.

    unverified:
        Knowledge has been added but not verified.

    mock_verified:
        Only verified using mock or simulated logic.

    correctness_verified:
        Correctness has been verified.

    performance_verified:
        Correctness and real performance have been verified.
    """

    UNVERIFIED = "unverified"

    MOCK_VERIFIED = "mock_verified"

    CORRECTNESS_VERIFIED = "correctness_verified"

    PERFORMANCE_VERIFIED = "performance_verified"


class FailureStage(str, Enum):
    """Stage where a kernel or operator failure occurred."""

    GENERATION = "generation"

    COMPILATION = "compilation"

    EXECUTION = "execution"

    CORRECTNESS = "correctness"

    PERFORMANCE = "performance"

    OTHER = "other"


# ============================================================
# 2. Common Knowledge Fields
# ============================================================


class KnowledgeBase(ContractModel):
    """
    Common fields shared by all knowledge records.
    """

    id: str = Field(
        min_length=1,
        description="Unique knowledge record ID",
    )

    name: str = Field(
        min_length=1,
        description="Knowledge record name",
    )

    description: str | None = Field(
        default=None,
        description="Detailed description",
    )

    tags: list[str] = Field(
        default_factory=list,
        description="Searchable tags",
    )

    source: str | None = Field(
        default=None,
        description="Source or reference of the knowledge",
    )

    validation_status: KnowledgeStatus = Field(
        default=KnowledgeStatus.UNVERIFIED,
        description="Knowledge validation status",
    )

    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
    )


# ============================================================
# 3. Operator Knowledge
# ============================================================


class TensorSpec(ContractModel):
    """Description of an operator input or output tensor."""

    name: str = Field(min_length=1)

    shape: list[int] = Field(
        default_factory=list,
        description="Tensor shape; empty means dynamic or unspecified",
    )

    dtype: str = Field(
        default="float32",
        min_length=1,
    )


class OperatorKnowledge(KnowledgeBase):
    """
    Knowledge about an operator.

    Describes what the operator computes,
    rather than how it is implemented.
    """

    category: str = Field(
        default="general",
        description="Operator category",
    )

    formula: str | None = Field(
        default=None,
        description="Mathematical formula",
    )

    inputs: list[TensorSpec] = Field(
        default_factory=list,
    )

    outputs: list[TensorSpec] = Field(
        default_factory=list,
    )

    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"],
    )

    reference_implementation: str | None = Field(
        default=None,
        description="Reference implementation or code",
    )


# ============================================================
# 4. Kernel Knowledge
# ============================================================


class KernelKnowledge(KnowledgeBase):
    """
    Knowledge about a concrete kernel implementation.

    Describes how an operator is implemented.
    """

    operator_id: str = Field(
        min_length=1,
        description="Related operator ID",
    )

    language: str = Field(
        default="triton",
        min_length=1,
    )

    code: str = Field(
        min_length=1,
        description="Kernel source code",
    )

    framework: str | None = Field(
        default=None,
        description="Framework, such as Triton or CUDA",
    )

    supported_dtypes: list[str] = Field(
        default_factory=lambda: ["float32"],
    )

    supported_shapes: list[list[int]] = Field(
        default_factory=list,
    )

    launch_config: dict[str, Any] = Field(
        default_factory=dict,
        description="Kernel launch parameters",
    )

    hardware_ids: list[str] = Field(
        default_factory=list,
        description="Related hardware IDs",
    )

    correctness_passed: bool | None = Field(
        default=None,
        description="Whether correctness has been verified",
    )

    performance_metrics: dict[str, Any] = Field(
        default_factory=dict,
        description="Measured performance information",
    )


# ============================================================
# 5. Hardware Knowledge
# ============================================================


class HardwareKnowledge(KnowledgeBase):
    """
    Knowledge about hardware devices.
    """

    vendor: str = Field(
        min_length=1,
        description="Hardware vendor",
    )

    model: str = Field(
        min_length=1,
        description="Hardware model",
    )

    device_type: str = Field(
        default="GPU",
        description="GPU, NPU, CPU, etc.",
    )

    architecture: str | None = Field(
        default=None,
        description="Hardware architecture",
    )

    memory_capacity_gb: float | None = Field(
        default=None,
        gt=0,
    )

    compute_capability: str | None = Field(
        default=None,
        description="NVIDIA compute capability when applicable",
    )

    software_stack: dict[str, Any] = Field(
        default_factory=dict,
        description="CUDA, driver, framework and related environment",
    )

    specification_source: str | None = Field(
        default=None,
        description="Official specification source",
    )


# ============================================================
# 6. Optimization Experience
# ============================================================


class OptimizationExperience(KnowledgeBase):
    """
    Knowledge about optimization methods and their effects.
    """

    operator_id: str = Field(
        min_length=1,
    )

    kernel_id: str | None = Field(
        default=None,
    )

    hardware_id: str | None = Field(
        default=None,
    )

    optimization_method: str = Field(
        min_length=1,
        description="Optimization method",
    )

    conditions: str | None = Field(
        default=None,
        description="Conditions where the optimization applies",
    )

    before_metrics: dict[str, Any] = Field(
        default_factory=dict,
    )

    after_metrics: dict[str, Any] = Field(
        default_factory=dict,
    )

    conclusion: str = Field(
        min_length=1,
        description="Optimization conclusion",
    )

    evidence: str | None = Field(
        default=None,
        description="Experiment or evidence reference",
    )


# ============================================================
# 7. Failure Case
# ============================================================


class FailureCase(KnowledgeBase):
    """
    Knowledge about failed generation, compilation,
    execution, correctness or performance.
    """

    operator_id: str | None = None

    kernel_id: str | None = None

    hardware_id: str | None = None

    failure_stage: FailureStage = Field(
        default=FailureStage.OTHER,
    )

    error_code: str | None = None

    error_message: str = Field(
        min_length=1,
    )

    context: dict[str, Any] = Field(
        default_factory=dict,
        description="Input shape, dtype, environment and other context",
    )

    possible_cause: str | None = None

    resolution: str | None = None

    resolved: bool = False


# ============================================================
# 8. Validation Helpers
# ============================================================


class KnowledgeSearchQuery(ContractModel):
    """Common search parameters for knowledge retrieval."""

    keyword: str | None = None

    tags: list[str] = Field(
        default_factory=list,
    )

    limit: int = Field(
        default=20,
        ge=1,
        le=100,
    )

    offset: int = Field(
        default=0,
        ge=0,
    )


class KnowledgeListResponse(ContractModel):
    """Common paginated response structure."""

    items: list[dict[str, Any]]

    total: int

    limit: int

    offset: int