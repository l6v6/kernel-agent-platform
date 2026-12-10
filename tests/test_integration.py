
"""
端到端集成测试。

测试范围：
HTTP API -> TaskManager -> Generator -> Executor
-> Ground Truth -> Correctness -> Benchmark -> SQLite
"""

from fastapi.testclient import TestClient

from backend.main import create_app
from storage import SQLiteTaskRepository


def test_complete_task_pipeline_with_sqlite(tmp_path):
    """
    从创建任务开始，检查完整执行流程和数据库持久化。
    """

    # 1. 创建独立的临时 SQLite 数据库。
    db_path = tmp_path / "integration_tasks.sqlite3"

    repository = SQLiteTaskRepository(db_path)

    # 2. 将 Repository 注入 FastAPI 应用。
    app = create_app(repository=repository)
    client = TestClient(app)

    # 3. 检查后端健康状态。
    health_response = client.get("/api/health")

    assert health_response.status_code == 200
    assert health_response.json()["status"] == "ok"

    # 4. 通过 HTTP 创建 vector_add 任务。
    request_data = {
        "operator": "vector_add",
        "description": "端到端集成测试",
        "shape": [4],
        "dtype": "float32",
    }

    create_response = client.post(
        "/api/tasks",
        json=request_data,
    )

    assert create_response.status_code == 201

    result = create_response.json()

    # 5. 检查任务基本信息。
    task = result["task"]

    task_id = task["task_id"]

    assert task["operator"] == "vector_add"
    assert task["shape"] == [4]
    assert task["dtype"] == "float32"
    assert task["status"] == "completed"
    assert task["failure_stage"] is None

    # 6. 检查 Generator。
    generation = result["generation"]

    assert generation is not None
    assert generation["success"] is True
    assert generation["code"] is not None

    # 7. 检查 Executor。
    execution = result["execution"]

    assert execution is not None
    assert execution["success"] is True

    assert execution["output"] == [
        1.0,
        3.0,
        5.0,
        7.0,
    ]

    # 8. 检查 Correctness。
    evaluation = result["evaluation"]

    assert evaluation is not None
    assert evaluation["passed"] is True

    assert evaluation["expected"] == [
        1.0,
        3.0,
        5.0,
        7.0,
    ]

    assert evaluation["actual"] == [
        1.0,
        3.0,
        5.0,
        7.0,
    ]

    assert evaluation["max_abs_error"] == 0.0

    # 9. 检查 Benchmark。
    benchmark = result["benchmark"]

    assert benchmark is not None
    assert benchmark["latency_ms"] >= 0
    assert benchmark["is_simulated"] is True
    assert benchmark["measurement_method"] == "mock"

    # 10. 通过详情 API 查询任务。
    detail_response = client.get(
        f"/api/tasks/{task_id}"
    )

    assert detail_response.status_code == 200

    detail = detail_response.json()

    assert detail["task"]["task_id"] == task_id
    assert detail["task"]["status"] == "completed"
    assert detail["evaluation"]["passed"] is True

    # 11. 通过任务列表 API 查询。
    list_response = client.get(
        "/api/tasks",
        params={
            "status": "completed",
            "limit": 20,
            "offset": 0,
        },
    )

    assert list_response.status_code == 200

    task_list = list_response.json()

    assert task_list["total"] == 1
    assert len(task_list["items"]) == 1
    assert task_list["items"][0]["task_id"] == task_id

    # 12. 创建一个全新的 Repository 实例。
    # 这一步模拟应用重启后重新连接数据库。
    new_repository = SQLiteTaskRepository(db_path)

    saved_result = new_repository.get_task_result(task_id)

    assert saved_result is not None
    assert saved_result.task.status.value == "completed"

    # 13. 检查数据库中保存的完整结果。
    assert saved_result.generation.success is True
    assert saved_result.execution.success is True
    assert saved_result.evaluation.passed is True
    assert saved_result.benchmark.is_simulated is True
