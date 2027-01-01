
"""
FastAPI 路由模块。

负责接收前端请求，并调用 TaskManager。
"""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from contracts.task import TaskCreate
from contracts.common import TaskStatus
from contracts.workbench import PromptRequest, parse_prompt

logger = logging.getLogger(__name__)

def create_router(task_manager, workbench=None):
    router = APIRouter()

    @router.get("/health")
    def health_check():
        return {
            "status": "ok",
            "message": "Kernel Agent Platform Backend is running",
        }

    @router.post("/tasks", status_code=201)
    def create_task(request: TaskCreate):
        """创建并执行算子任务。"""

        try:
            result = task_manager.create_task(request)
            return result.model_dump(mode="json")

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            )

        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"任务执行失败：{str(exc)}",
            )

    def run_submitted_task(task):
        try:
            task_manager.run_task(task)
        except Exception:
            logger.error("Background task %s ended with an error", task.task_id)

    @router.post("/tasks/submit", status_code=202)
    def submit_task(request: TaskCreate, background: BackgroundTasks):
        task = task_manager.queue_task(request)
        background.add_task(run_submitted_task, task)
        return {"task_id": task.task_id}

    @router.post("/workbench/interpret")
    def interpret_prompt(request: PromptRequest):
        try:
            operator, shape, case, dtype = parse_prompt(request.prompt)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        return {"operator": operator, "shape": shape, "dtype": dtype, "kernelbench_case": case}

    @router.post("/workbench/submit", status_code=202)
    def submit_prompt(request: PromptRequest, background: BackgroundTasks):
        if workbench is None:
            raise HTTPException(status_code=503, detail="请使用真实模型和 GPU 模式启动算子工作台。")
        try:
            operator, shape, case, dtype = parse_prompt(request.prompt)
            reference, revision = workbench.reference(case)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        task = task_manager.queue_task(TaskCreate(operator=operator, shape=shape, dtype=dtype), prompt=request.prompt,
                                       kernelbench_case=case, kernelbench_revision=revision)
        background.add_task(workbench.run, task, reference)
        return {"task_id": task.task_id}

    @router.get("/tasks")
    def list_tasks(
        status: TaskStatus | None = None,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ):
        """分页查询任务列表，可按状态筛选。"""

        try:
            results, total = task_manager.list_tasks(
                status=status,
                limit=limit,
                offset=offset,
            )

            return {
                "items": [
                    result.task.model_dump(mode="json")
                    for result in results
                ],
                "total": total,
                "limit": limit,
                "offset": offset,
            }

        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=str(exc),
            )

    @router.get("/tasks/{task_id}")
    def get_task(task_id: str):
        """查询单个任务的完整结果。"""

        result = task_manager.get_task(task_id)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="未找到该任务",
            )

        return result.model_dump(mode="json")

    return router
