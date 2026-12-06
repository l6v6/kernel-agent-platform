# 正确性评估与 SQLite 存储

第一阶段使用 `contracts/` 的共享模型，不需要 GPU 或模型 API。

## 正确性

`evaluate(expected, actual, tolerance=0.0001)` 接收一维 list/tuple 数值向量，返回 `EvaluationResult`。最大绝对误差小于或等于容差时通过；空向量视为一致；长度不同返回 `passed=false`、`max_abs_error=None`。非数值、布尔值、NaN/无穷、嵌套向量及非法容差抛出 `ValueError`，由调用方处理。该阶段不实现相对误差或真实张量比较。

## 存储

`SQLiteTaskRepository(path)` 接受 SQLite 文件路径并自动初始化表；不接受 `:memory:`，以确保重新连接后仍可读取。调用 `save_task_result(TaskResult)` 按 task_id 插入或更新完整 JSON 快照；`get_task_result(task_id)` 返回共享模型或 None。`list_task_results(status=None, limit=20, offset=0)` 返回 `(结果列表, 总数)`，支持状态过滤和分页。它使用 SQLite 标准库，不需要额外数据库服务。存储路径由调用方决定，父目录需要已存在。

与当前后端接口对接示例：

```python
from storage import SQLiteTaskRepository
from backend.main import create_app
app = create_app(repository=SQLiteTaskRepository("tasks.sqlite"))
```

当前 `backend.main` 还依赖尚未合并的 executor 和 ground_truth，以上装配需要对应模块合入后才能运行。后端默认仍使用内存仓库，正式切换及列表 API 由组长集成。每次 save 是独立事务；只保存调用方传入的快照，不自动记录完整历史。模型含 `Any` 的字段须可 JSON 序列化，NaN 和无穷值会被拒绝，避免静默变成 null。若执行输出包含此类值，当前 TaskManager 保存评估失败记录时也会失败，需要与组长确认统一的异常值存储约定。数据库文件不应提交到仓库。

## 验证

`python -m pytest`；在 Windows、Python 3.11.18、Pydantic 2.14.4 和 pytest 9.2.0 下 45 项通过。包含独立单元测试，以及 TaskManager 使用受控执行器和 SQLite、真实 mock 生成器及 mock 性能模块的接口测试。测试数据和性能记录均为模拟数据；不代表真实 GPU、真实执行器或完整 API 已通过验收。
