"""FastAPI routes for Phase 2 knowledge-base CRUD and search."""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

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
    KnowledgeFailureStage,
    KnowledgeListResponse,
    KnowledgeSearchQuery,
    OperatorKnowledge,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
    OptimizationExperience,
    OptimizationExperienceCreate,
    OptimizationExperienceUpdate,
)
from backend.knowledge_manager import (
    KnowledgeConflictError,
    KnowledgeManager,
    KnowledgeNotFoundError,
)


def _invoke(action):
    """Translate manager exceptions into stable HTTP responses."""
    try:
        return action()
    except KnowledgeNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except KnowledgeConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def create_knowledge_router(manager: KnowledgeManager) -> APIRouter:
    """Create the /knowledge router; include it under the /api prefix."""
    router = APIRouter(prefix="/knowledge", tags=["Knowledge"])

    @router.post("/operators", response_model=OperatorKnowledge, status_code=201)
    def create_operator(request: OperatorKnowledgeCreate):
        return _invoke(lambda: manager.create("operator", request))

    @router.get("/operators", response_model=KnowledgeListResponse)
    def list_operators(
        keyword: str | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        return _invoke(lambda: manager.list(
            "operator", {"keyword": keyword, "tags": tag or []}, limit, offset
        ))

    @router.get("/operators/{operator_id}", response_model=OperatorKnowledge)
    def get_operator(operator_id: str):
        return _invoke(lambda: manager.get("operator", operator_id))

    @router.put("/operators/{operator_id}", response_model=OperatorKnowledge)
    def update_operator(operator_id: str, request: OperatorKnowledgeUpdate):
        return _invoke(lambda: manager.update("operator", operator_id, request))

    @router.delete("/operators/{operator_id}")
    def delete_operator(operator_id: str):
        return _invoke(lambda: manager.delete("operator", operator_id))

    @router.post("/kernels", response_model=KernelKnowledge, status_code=201)
    def create_kernel(request: KernelKnowledgeCreate):
        return _invoke(lambda: manager.create("kernel", request))

    @router.get("/kernels", response_model=KnowledgeListResponse)
    def list_kernels(
        keyword: str | None = None,
        operator_id: str | None = None,
        hardware_id: str | None = None,
        language: str | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        filters = {
            "keyword": keyword,
            "operator_id": operator_id,
            "hardware_id": hardware_id,
            "language": language,
            "tags": tag or [],
        }
        return _invoke(lambda: manager.list("kernel", filters, limit, offset))

    @router.get("/kernels/{kernel_id}", response_model=KernelKnowledge)
    def get_kernel(kernel_id: str):
        return _invoke(lambda: manager.get("kernel", kernel_id))

    @router.put("/kernels/{kernel_id}", response_model=KernelKnowledge)
    def update_kernel(kernel_id: str, request: KernelKnowledgeUpdate):
        return _invoke(lambda: manager.update("kernel", kernel_id, request))

    @router.delete("/kernels/{kernel_id}")
    def delete_kernel(kernel_id: str):
        return _invoke(lambda: manager.delete("kernel", kernel_id))

    @router.post("/hardware", response_model=HardwareKnowledge, status_code=201)
    def create_hardware(request: HardwareKnowledgeCreate):
        return _invoke(lambda: manager.create("hardware", request))

    @router.get("/hardware", response_model=KnowledgeListResponse)
    def list_hardware(
        keyword: str | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        return _invoke(lambda: manager.list(
            "hardware", {"keyword": keyword, "tags": tag or []}, limit, offset
        ))

    @router.get("/hardware/{hardware_id}", response_model=HardwareKnowledge)
    def get_hardware(hardware_id: str):
        return _invoke(lambda: manager.get("hardware", hardware_id))

    @router.put("/hardware/{hardware_id}", response_model=HardwareKnowledge)
    def update_hardware(hardware_id: str, request: HardwareKnowledgeUpdate):
        return _invoke(lambda: manager.update("hardware", hardware_id, request))

    @router.delete("/hardware/{hardware_id}")
    def delete_hardware(hardware_id: str):
        return _invoke(lambda: manager.delete("hardware", hardware_id))

    @router.post("/experiences", response_model=OptimizationExperience, status_code=201)
    def create_experience(request: OptimizationExperienceCreate):
        return _invoke(lambda: manager.create("experience", request))

    @router.get("/experiences", response_model=KnowledgeListResponse)
    def list_experiences(
        keyword: str | None = None,
        operator_id: str | None = None,
        kernel_id: str | None = None,
        hardware_id: str | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        filters = {
            "keyword": keyword,
            "operator_id": operator_id,
            "kernel_id": kernel_id,
            "hardware_id": hardware_id,
            "tags": tag or [],
        }
        return _invoke(lambda: manager.list("experience", filters, limit, offset))

    @router.get("/experiences/{experience_id}", response_model=OptimizationExperience)
    def get_experience(experience_id: str):
        return _invoke(lambda: manager.get("experience", experience_id))

    @router.put("/experiences/{experience_id}", response_model=OptimizationExperience)
    def update_experience(experience_id: str, request: OptimizationExperienceUpdate):
        return _invoke(lambda: manager.update("experience", experience_id, request))

    @router.delete("/experiences/{experience_id}")
    def delete_experience(experience_id: str):
        return _invoke(lambda: manager.delete("experience", experience_id))

    @router.post("/failures", response_model=FailureCase, status_code=201)
    def create_failure(request: FailureCaseCreate):
        return _invoke(lambda: manager.create("failure", request))

    @router.get("/failures", response_model=KnowledgeListResponse)
    def list_failures(
        keyword: str | None = None,
        operator_id: str | None = None,
        kernel_id: str | None = None,
        hardware_id: str | None = None,
        failure_stage: KnowledgeFailureStage | None = None,
        resolved: bool | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        filters = {
            "keyword": keyword,
            "operator_id": operator_id,
            "kernel_id": kernel_id,
            "hardware_id": hardware_id,
            "failure_stage": failure_stage,
            "resolved": resolved,
            "tags": tag or [],
        }
        return _invoke(lambda: manager.list("failure", filters, limit, offset))

    @router.get("/failures/{failure_id}", response_model=FailureCase)
    def get_failure(failure_id: str):
        return _invoke(lambda: manager.get("failure", failure_id))

    @router.put("/failures/{failure_id}", response_model=FailureCase)
    def update_failure(failure_id: str, request: FailureCaseUpdate):
        return _invoke(lambda: manager.update("failure", failure_id, request))

    @router.delete("/failures/{failure_id}")
    def delete_failure(failure_id: str):
        return _invoke(lambda: manager.delete("failure", failure_id))

    @router.get("/search", response_model=KnowledgeListResponse)
    def search_knowledge(
        keyword: str | None = None,
        knowledge_type: Literal[
            "operator", "kernel", "hardware", "experience", "failure", "all"
        ] = Query(default="all", alias="type"),
        operator_id: str | None = None,
        kernel_id: str | None = None,
        hardware_id: str | None = None,
        language: str | None = None,
        failure_stage: KnowledgeFailureStage | None = None,
        resolved: bool | None = None,
        tag: list[str] | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        query = KnowledgeSearchQuery(
            keyword=keyword,
            type=knowledge_type,
            operator_id=operator_id,
            kernel_id=kernel_id,
            hardware_id=hardware_id,
            language=language,
            failure_stage=failure_stage,
            resolved=resolved,
            tags=tag or [],
            limit=limit,
            offset=offset,
        )
        return _invoke(lambda: manager.search(query))

    return router
