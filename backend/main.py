
"""
项目后端启动入口。

负责：
1. 创建各模块实例或导入模块函数
2. 组装 TaskManager
3. 创建 FastAPI 应用
"""

from fastapi import FastAPI

from backend.routes import create_router
from backend.task_manager import TaskManager

from agent.generator import generate
from executor.runner import run

from evaluator.ground_truth import compute_expected
from evaluator.correctness import evaluate
from evaluator.benchmark import measure


def create_app(repository=None):
    """
    创建 FastAPI 应用。

    repository:
        可传入 D 提供的 SQLite Repository。
        未传入时，TaskManager 暂时使用内存存储。
    """

    app = FastAPI(
        title="Kernel Agent Platform",
        description="GPU 算子自动生成与测试平台",
        version="0.1.0",
    )

    # 组装各个模块
    task_manager = TaskManager(
        generator=generate,
        executor=run,
        ground_truth=compute_expected,
        evaluator=evaluate,
        benchmark=measure,
        repository=repository,
    )

    # 注册路由
    app.include_router(
        create_router(task_manager),
        prefix="/api",
        tags=["Tasks"],
    )

    return app


app = create_app()
