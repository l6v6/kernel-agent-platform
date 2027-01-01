
"""
Result models returned by different modules.
"""

from datetime import datetime, timezone
from typing import Any

from pydantic import Field, model_validator

from .common import ContractModel, ErrorInfo, TaskStatus
from .task import Task


class GenerationResult(ContractModel):
    """
    Result returned by the agent module.
    """

    success: bool = Field(
        description="Whether code generation succeeded",
    )

    code: str | None = Field(
        default=None,
        description="Generated source code",
    )

    language: str = Field(
        default="python",
        description="Programming language",
    )

    error: ErrorInfo | None = Field(
        default=None,
        description="Error information",
    )

    @model_validator(mode="after")
    def validate_result(self):
        """
        Successful generation must contain code.
        Failed generation must contain error information.
        """

        if self.success:
            if not self.code:
                raise ValueError(
                    "Successful generation must contain code"
                )

            if self.error is not None:
                raise ValueError(
                    "Successful generation cannot contain an error"
                )

        else:
            if self.error is None:
                raise ValueError(
                    "Failed generation must contain error information"
                )

            if self.code is not None:
                raise ValueError(
                    "Failed generation cannot contain code"
                )

        return self


class GPUEnvironment(ContractModel):
    """Device and runtime reported by the GPU worker."""

    device_name: str = Field(min_length=1, max_length=128)
    compute_capability: str = Field(pattern=r"^\d+\.\d+$")
    torch_version: str = Field(min_length=1, max_length=64)
    triton_version: str = Field(min_length=1, max_length=64)
    cuda_version: str = Field(min_length=1, max_length=64)
    image: str = Field(min_length=1, max_length=512)
    device_selector: str = Field(min_length=1, max_length=128)


class ExecutionResult(ContractModel):
    """
    Result returned by the executor module.
    """

    success: bool = Field(
        description="Whether execution succeeded",
    )

    output: Any = Field(
        default=None,
        description="Actual execution output",
    )

    gpu_latency_ms: float | None = Field(
        default=None, ge=0, allow_inf_nan=False,
        description="CUDA event timing from the GPU worker, when available",
    )

    gpu_environment: GPUEnvironment | None = None

    error: ErrorInfo | None = Field(
        default=None,
        description="Error information",
    )

    @model_validator(mode="after")
    def validate_result(self):
        """
        Successful execution cannot contain an error.
        Failed execution must contain error information.
        """

        if self.success and self.error is not None:
            raise ValueError(
                "Successful execution cannot contain an error"
            )

        if not self.success and self.error is None:
            raise ValueError(
                "Failed execution must contain error information"
            )

        if not self.success and self.output is not None:
            raise ValueError(
                "Failed execution cannot contain output"
            )

        if not self.success and (self.gpu_latency_ms is not None or self.gpu_environment is not None):
            raise ValueError("Failed execution cannot contain GPU measurement data")

        return self


class EvaluationResult(ContractModel):
    """
    Result returned by the correctness evaluator.
    """

    passed: bool = Field(
        description="Whether correctness evaluation passed",
    )

    expected: Any = Field(
        description="Expected output",
    )

    actual: Any = Field(
        description="Actual output",
    )

    max_abs_error: float | None = Field(
        default=None,
        ge=0,
        description="Maximum absolute error",
    )

    tolerance: float = Field(
        default=0.0001,
        ge=0,
        description="Allowed error tolerance",
    )

    message: str = Field(
        description="Evaluation message",
    )


class BenchmarkResult(ContractModel):
    """
    Performance measurement result.
    """

    latency_ms: float = Field(
        ge=0,
        description="Latency in milliseconds",
    )

    is_simulated: bool = Field(
        default=True,
        description="Whether this is simulated performance data",
    )

    measurement_method: str = Field(
        default="mock",
        description="Measurement method",
    )

    note: str | None = Field(
        default=None,
        description="Additional information",
    )

    gpu_environment: GPUEnvironment | None = None


class CandidateResult(ContractModel):
    round: int = Field(ge=1, le=2)
    code: str | None = None
    passed: bool = False
    trials: int = Field(default=0, ge=0, le=5)
    max_abs_error: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    latency_ms: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    baseline_ms: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    speedup: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    throughput: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    throughput_unit: str | None = None
    peak_allocated_bytes: int | None = Field(default=None, ge=0)
    baseline_peak_allocated_bytes: int | None = Field(default=None, ge=0)
    expected_sample: list[float] = Field(default_factory=list, max_length=8)
    actual_sample: list[float] = Field(default_factory=list, max_length=8)
    error: str | None = None
    atol: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    rtol: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class ExperimentReference(ContractModel):
    id: str
    type: str
    name: str


class WorkbenchEvent(ContractModel):
    status: TaskStatus
    message: str
    round: int | None = Field(default=None, ge=1, le=2)
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class WorkbenchResult(ContractModel):
    references: list[str] = Field(default_factory=list)
    reference_details: list[ExperimentReference] = Field(default_factory=list)
    events: list[WorkbenchEvent] = Field(default_factory=list)
    candidates: list[CandidateResult] = Field(default_factory=list)
    winner: int | None = None
    knowledge_id: str | None = None
    experience_id: str | None = None
    failure_ids: list[str] = Field(default_factory=list)
    knowledge_error: str | None = None


class TaskResult(ContractModel):
    """
    Combined result of the entire task pipeline.

    Some fields can be None if the task has not reached
    the corresponding stage or failed before that stage.
    """

    task: Task = Field(
        description="Basic task information",
    )

    generation: GenerationResult | None = Field(
        default=None,
        description="Code generation result",
    )

    execution: ExecutionResult | None = Field(
        default=None,
        description="Execution result",
    )

    evaluation: EvaluationResult | None = Field(
        default=None,
        description="Correctness evaluation result",
    )

    benchmark: BenchmarkResult | None = Field(
        default=None,
        description="Performance measurement result",
    )

    workbench: WorkbenchResult | None = None
