"""
Shared data models for the kernel-agent-platform project.

Other modules should import commonly used models from this package.
Phase-specific models can also be imported directly from their modules.
"""

from .common import (
    ContractModel,
    ErrorInfo,
    TaskStatus,
    FailureStage,
)

from .task import (
    TaskCreate,
    Task,
    TestCase,
)

from .results import (
    GenerationResult,
    ExecutionResult,
    EvaluationResult,
    BenchmarkResult,
    TaskResult,
)

from .knowledge import (
    KnowledgeStatus,
    KnowledgeFailureStage,
    KnowledgeCreateBase,
    KnowledgeBase,
    KnowledgeUpdateBase,
    TensorSpec,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
    OperatorKnowledge,
    KernelKnowledgeCreate,
    KernelKnowledgeUpdate,
    KernelKnowledge,
    HardwareKnowledgeCreate,
    HardwareKnowledgeUpdate,
    HardwareKnowledge,
    OptimizationExperienceCreate,
    OptimizationExperienceUpdate,
    OptimizationExperience,
    FailureCaseCreate,
    FailureCaseUpdate,
    FailureCase,
    KnowledgeSearchQuery,
    KnowledgeListResponse,
)

__all__ = [
    # Common
    "ContractModel",
    "ErrorInfo",
    "TaskStatus",
    "FailureStage",
    # Phase 1 task models
    "TaskCreate",
    "Task",
    "TestCase",
    "GenerationResult",
    "ExecutionResult",
    "EvaluationResult",
    "BenchmarkResult",
    "TaskResult",
    # Phase 2 knowledge models
    "KnowledgeStatus",
    "KnowledgeFailureStage",
    "KnowledgeCreateBase",
    "KnowledgeBase",
    "KnowledgeUpdateBase",
    "TensorSpec",
    "OperatorKnowledgeCreate",
    "OperatorKnowledgeUpdate",
    "OperatorKnowledge",
    "KernelKnowledgeCreate",
    "KernelKnowledgeUpdate",
    "KernelKnowledge",
    "HardwareKnowledgeCreate",
    "HardwareKnowledgeUpdate",
    "HardwareKnowledge",
    "OptimizationExperienceCreate",
    "OptimizationExperienceUpdate",
    "OptimizationExperience",
    "FailureCaseCreate",
    "FailureCaseUpdate",
    "FailureCase",
    "KnowledgeSearchQuery",
    "KnowledgeListResponse",
]
