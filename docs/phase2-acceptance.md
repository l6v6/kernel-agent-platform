# Phase 2 验收记录

## 范围

五类知识的管理、关联、检索和持久化。Phase 1 的模拟执行与性能数据不代表真实 GPU 测试。Phase 3 尚未开始。

## 验证方法

- Python 在项目根目录执行 `python -m pytest -q`。
- 前端执行 `node --test frontend/knowledge.test.js`。
- 启动后端和前端，访问 http://127.0.0.1:8765 ，选择知识类型后进行创建、查看、编辑和删除。
- 使用临时 SQLite 验证五类记录写入、重新创建应用后读取、关联删除保护及删除后 404。自动化用例位于 `tests/test_knowledge_sqlite_integration.py`。

## 本次结果

- 项目原有 Python 3.11.9 环境 166 项通过，Python 3.12.4 隔离环境也通过。
- Node 前端测试 10 项通过。
- 隔离浏览器通过硬件、优化经验、失败案例的创建、详情展示、编辑和删除。删除后列表为空，API 详情查询返回 404。
- 服务经 KnowledgeManager 调用领域服务，缺失关联返回 404，引用保护返回 409，重复硬件 ID 返回 400。

## 运行服务

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
python -m http.server 8765 --directory frontend
```

分别在两个终端运行。最终验收由项目负责人确认。
