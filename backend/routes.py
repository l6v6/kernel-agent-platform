
"""
FastAPI 路由模块。

负责接收前端请求，并调用 TaskManager。
"""

from fastapi import APIRouter, HTTPException, Query

from contracts.task import TaskCreate
from contracts.common import TaskStatus


def create_router(task_manager):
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
