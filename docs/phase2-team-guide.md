# Phase 2 Team Development Guide

## 1. 开发目标

本阶段需要在 Phase 1 的基础上建立知识库。

所有成员必须遵守：

- `docs/knowledge-base-design.md`
- `docs/knowledge-api.md`
- `contracts/knowledge.py`

这三个文件是本阶段的统一设计依据。

## 2. 统一开发规则

### 2.1 数据模型

所有知识模型必须从：

`contracts/knowledge.py`

导入。

不允许各模块重新定义 OperatorKnowledge、KernelKnowledge、HardwareKnowledge 等共享模型。

### 2.2 API

所有知识库 API 使用：

`/api/knowledge/`

所有列表接口采用：

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

### 2.3 数据库

继续使用第一阶段 SQLite。

不允许每个模块创建自己的数据库。

数据库表和关联关系统一由 Storage 模块负责。

### 2.4 Git 协作

所有新功能通过独立 feature 分支开发。

每位成员：

1. 从最新 dev 创建自己的分支。
2. 只修改自己负责的文件。
3. 编写对应测试。
4. 本地运行测试。
5. 提交代码。
6. Push 到 GitHub。
7. 创建 PR，目标分支为 dev。

不要直接修改 main。

## 3. 组员分工

### 项目负责人：Knowledge Architecture + Backend Integration

负责：

- 统一数据契约。
- 统一 API 规范。
- Knowledge Manager。
- Knowledge API Routes。
- Backend 主入口集成。
- 知识库 API 测试。
- 最终集成测试。

负责文件：

```text
contracts/knowledge.py
backend/knowledge_routes.py
backend/knowledge_manager.py
tests/test_knowledge_routes.py
tests/test_knowledge_integration.py
docs/knowledge-base-design.md
docs/knowledge-api.md
docs/phase2-team-guide.md
backend/main.py
```

其中，本文档和数据契约由项目负责人先行制定。

### Member A：Frontend

负责知识库前端页面。

建议文件：

```text
frontend/knowledge.html
frontend/knowledge.css
frontend/knowledge.js
frontend/knowledge_api.js
```

同时修改：

```text
frontend/index.html
```

要求：

- 展示五类知识。
- 支持列表展示。
- 支持新增、查看、编辑和删除。
- 支持关键词检索。
- 通过统一 API 与 Backend 通信。
- 不将最终页面建立在硬编码模拟数据上。

前端可以先用临时数据开发布局，但最终必须连接真实 Backend API。

### Member B：Operator + Kernel Knowledge

负责：

```text
knowledge/operator_service.py
knowledge/kernel_service.py
knowledge/operator_kernel_validator.py
tests/test_operator_service.py
tests/test_kernel_service.py
```

要求：

- 实现 Operator CRUD 业务逻辑。
- 实现 Kernel CRUD 业务逻辑。
- 维护 Operator 与 Kernel 的关联。
- 检查 Kernel 对应的 Operator 是否存在。
- 检查必要字段。
- 使用统一 contracts 模型。

### Member C：Hardware Knowledge

负责：

```text
knowledge/hardware_service.py
knowledge/hardware_catalog.py
tests/test_hardware_service.py
docs/hardware-data-sources.md
```

要求：

- 实现 Hardware CRUD。
- 建立初始硬件信息目录。
- 区分官方硬件规格与实际测试环境。
- 保存规格来源。
- 不虚构实验数据。
- 使用统一 contracts 模型。

### Member D：Storage + Retrieval + Experience + Failure

负责：

```text
storage/knowledge_repository.py
knowledge/experience_service.py
knowledge/failure_service.py
knowledge/retrieval.py

tests/test_knowledge_repository.py
tests/test_knowledge_retrieval.py
tests/test_experience_failure.py
```

同时修改：

```text
storage/database.py
```

要求：

- 在现有 SQLite 中增加知识库表。
- 不破坏第一阶段 task_results 表。
- 实现五类知识的持久化。
- 实现 Kernel-Hardware 多对多关联。
- 实现优化经验管理。
- 实现失败案例管理。
- 实现关键词和结构化检索。
- 编写对应测试。

## 4. 开发顺序

第一步：

项目负责人发布统一数据契约和 API 文档。

第二步：

所有成员阅读统一规范，确认负责文件和接口。

第三步：

各成员分别开发自己的模块。

第四步：

各模块完成单元测试。

第五步：

项目负责人整合 Knowledge Manager 和 Backend Routes。

第六步：

前端连接真实 API。

第七步：

运行完整测试，完成知识库验收。

## 5. 不允许出现的问题

- 不允许自行修改共享数据模型而不通知负责人。
- 不允许自行改变 API 路径。
- 不允许各自创建不同的数据库。
- 不允许直接修改其他成员负责的文件。
- 不允许把 Mock 数据标记成真实 GPU 测试数据。
- 不允许未经测试就提交 PR。
- 不允许为了完成第二阶段而提前引入不必要的复杂技术。

## 6. 第二阶段验收目标

最终至少需要实现：

1. 五类知识的新增、查询、修改和删除。
2. SQLite 持久化。
3. Operator 与 Kernel 关联。
4. Kernel 与 Hardware 关联。
5. Optimization Experience 管理。
6. Failure Case 管理。
7. 关键词检索和关联检索。
8. 统一 Backend API。
9. 前端知识库管理页面。
10. 自动化测试。

完成上述目标后，知识库能够为第三阶段真实 LLM Kernel 生成和优化提供数据支持。