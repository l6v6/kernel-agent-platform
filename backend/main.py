
"""
项目后端启动入口。

负责创建 FastAPI 应用，并组装：
Generator、Executor、Ground Truth、Evaluator、
Benchmark、SQLite Repository 和 TaskManager。
"""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routes import create_router
from backend.task_manager import TaskManager

from agent.generator import generate
from executor.runner import run

from evaluator.ground_truth import compute_expected
from evaluator.correctness import evaluate
from evaluator.benchmark import measure

from storage import SQLiteTaskRepository


def create_app(repository=None):
    """
    创建 FastAPI 应用。

    repository:
        可选的 Repository 实例。

        如果测试时传入临时 SQLite Repository，
        就使用测试数据库。

        如果不传入，则使用项目默认 SQLite 数据库。
    """

    app = FastAPI(
        title="Kernel Agent Platform",
        description="GPU 算子自动生成与测试平台",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:8765", "http://localhost:8765"],
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )

    # 正式运行时默认使用 SQLite。
    if repository is None:
        default_db = (
            Path(__file__).resolve().parents[1]
            / "data"
            / "tasks.sqlite3"
        )

        # 允许通过环境变量指定数据库位置。
        db_path = Path(
            os.getenv("KERNEL_AGENT_DB_PATH", str(default_db))
        )

        # 创建数据库文件所在目录。
        db_path.parent.mkdir(parents=True, exist_ok=True)

        repository = SQLiteTaskRepository(db_path)

    task_manager = TaskManager(
        generator=generate,
        executor=run,
        ground_truth=compute_expected,
        evaluator=evaluate,
        benchmark=measure,
        repository=repository,
    )

    app.state.task_manager = task_manager
    app.state.repository = repository

    app.include_router(
        create_router(task_manager),
        prefix="/api",
        tags=["Tasks"],
    )

    return app


app = create_app()
