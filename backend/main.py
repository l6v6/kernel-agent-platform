"""
FastAPI application entry point.

Phase 1 Task API and Phase 2 Knowledge API are composed here. The two
repositories are injected independently so the existing task persistence
remains unchanged while the knowledge repository is developed in parallel.
"""

import importlib.util
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from agent.generator import generate
from backend.knowledge_manager import KnowledgeManager
from backend.kernel_workbench import KernelWorkbench
from backend.knowledge_routes import create_knowledge_router
from backend.routes import create_router
from backend.task_manager import TaskManager
from evaluator.benchmark import measure, measure_gpu
from evaluator.correctness import evaluate
from evaluator.ground_truth import compute_expected
from executor.runner import run
from storage import SQLiteTaskRepository


def create_app(repository=None, knowledge_repository=None):
    """Create the FastAPI application.

    Args:
        repository: Optional Phase 1 task repository, mainly for tests.
        knowledge_repository: Optional Phase 2 repository. When omitted,
            storage.SQLiteKnowledgeRepository is loaded if its module exists.
            The expected constructor accepts the shared SQLite database path.
    """

    app = FastAPI(
        title="Kernel Agent Platform",
        description="GPU 算子自动生成与测试平台",
        version="0.2.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:8765", "http://localhost:8765"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    default_db = (
        Path(__file__).resolve().parents[1] / "data" / "tasks.sqlite3"
    )
    database_path = Path(
        os.getenv("KERNEL_AGENT_DB_PATH", str(default_db))
    )

    if repository is None:
        database_path.parent.mkdir(parents=True, exist_ok=True)
        repository = SQLiteTaskRepository(database_path)
    else:
        injected_path = getattr(repository, "database_path", None)
        if injected_path:
            database_path = Path(injected_path)

    mode = os.getenv("KERNEL_AGENT_MODE", "mock").strip().lower()
    if mode == "mock":
        generator, executor, benchmark = generate, run, measure
    elif mode == "real":
        from agent.llm_generator import create_llm_generator
        from executor.docker_gpu import GPUConfig, DockerGPUExecutor

        generator = create_llm_generator()
        executor = DockerGPUExecutor(GPUConfig.from_env())
        benchmark = measure_gpu
    else:
        raise ValueError("KERNEL_AGENT_MODE must be mock or real")

    task_manager = TaskManager(
        generator=generator,
        executor=executor,
        ground_truth=compute_expected,
        evaluator=evaluate,
        benchmark=benchmark,
        repository=repository,
    )

    app.state.task_manager = task_manager
    app.state.repository = repository

    # Storage is developed in parallel. Until its repository module exists,
    # Phase 1 remains runnable and tests may inject an in-memory repository.
    if knowledge_repository is None and importlib.util.find_spec(
        "storage.knowledge_repository"
    ):
        from storage.knowledge_repository import SQLiteKnowledgeRepository

        knowledge_repository = SQLiteKnowledgeRepository(database_path)

    app.state.knowledge_repository = knowledge_repository
    app.state.knowledge_manager = None
    if knowledge_repository is not None:
        knowledge_manager = KnowledgeManager(knowledge_repository)
        app.state.knowledge_manager = knowledge_manager
        app.include_router(
            create_knowledge_router(knowledge_manager),
            prefix="/api",
        )

    workbench = None
    if mode == "real" and knowledge_repository is not None:
        workbench = KernelWorkbench(task_manager, app.state.knowledge_manager, os.getenv("KERNELBENCH_DIR"))
    app.include_router(create_router(task_manager, workbench), prefix="/api", tags=["Tasks"])
    frontend = Path(__file__).resolve().parents[1] / "frontend"
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
