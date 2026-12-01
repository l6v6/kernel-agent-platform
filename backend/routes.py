
"""
FastAPI 路由模块。

负责接收前端请求，并调用 TaskManager。
"""

from fastapi import APIRouter, HTTPException

from contracts.task import TaskCreate


def create_router(task_manager):
    """
    创建 API 路由。

    task_manager 由 main.py 创建后传入。
    """

    router = APIRouter()

    @router.get("/health")
    def health_check():
        return {
            "status": "ok",
            "message": "Kernel Agent Platform Backend is running",
        }

    @router.post("/tasks")
    def create_task(request: TaskCreate):
        """
        创建并执行算子任务。
        """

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

    @router.get("/tasks/{task_id}")
    def get_task(task_id: str):
        """
        查询任务结果。
        """

        result = task_manager.get_task(task_id)

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="未找到该任务",
            )

        return result.model_dump(mode="json")

    return router
