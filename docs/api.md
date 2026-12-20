# API 接口文档

## 1. 项目说明

本项目第一阶段通过 HTTP REST API 实现前端与 Backend 之间的通信。

当前采用 Mock 算子生成与模拟执行方式，完成从任务提交到结果展示的基本流程。

当前支持范围：

- 算子：`vector_add`
- 数据类型：`float32`
- 输入形状：一维正整数长度
- 生成方式：Mock Generator
- 执行方式：受控模拟执行
- 性能记录：模拟数据，不代表真实 GPU 性能
- 数据存储：SQLite

API 请求和响应中的数据结构应与 `contracts/` 中定义的 Pydantic 模型保持一致。

## 2. 基本约定

| 项目 | 约定 |
|---|---|
| API 前缀 | `/api` |
| 数据格式 | JSON |
| 字符编码 | UTF-8 |
| HTTP 方法 | GET、POST |
| 默认服务地址 | `http://127.0.0.1:8000` |
| API 文档地址 | `http://127.0.0.1:8000/docs` |

## 3. 任务状态

任务状态由 `contracts.common.TaskStatus` 定义。

| 状态 | 含义 |
|---|---|
| `pending` | 任务已创建，等待处理 |
| `generating` | 正在生成算子代码 |
| `generated` | 算子代码已生成 |
| `running` | 正在执行算子 |
| `evaluating` | 正在进行正确性评估 |
| `completed` | 任务全部完成 |
| `failed` | 任务执行失败 |

失败阶段通过 `failure_stage` 表示：

| 失败阶段 | 含义 |
|---|---|
| `generation_failed` | 代码生成阶段失败 |
| `execution_failed` | 算子执行阶段失败 |
| `evaluation_failed` | 正确性评估阶段失败 |

失败阶段不是新的任务状态。

任务失败时，`status` 为 `failed`，具体失败位置由 `failure_stage` 表示。

## 4. API 接口

当前实际实现以下四个接口：

| 接口 | HTTP 方法 | 功能 |
|---|---|---|
| `/api/health` | GET | 检查后端运行状态 |
| `/api/tasks` | POST | 创建并执行算子任务 |
| `/api/tasks` | GET | 分页查询任务列表 |
| `/api/tasks/{task_id}` | GET | 查询任务详情及完整执行结果 |

注意：当前没有单独实现 `/api/tasks/{task_id}/result` 接口。任务详情接口已经返回完整的任务执行结果。

## 5. 检查后端状态

### 5.1 接口信息

`GET /api/health`

作用：检查 Backend 是否正常运行。

### 5.2 成功响应

HTTP 状态码：`200 OK`

```json
{
  "status": "ok",
  "message": "Kernel Agent Platform Backend is running"
}
```

## 6. 创建任务

### 6.1 接口信息

`POST /api/tasks`

作用：创建一个新的算子生成与测试任务，并同步执行第一阶段的 Mock 流程。

### 6.2 请求参数

请求体：

```json
{
  "operator": "vector_add",
  "description": "计算两个向量对应位置元素之和",
  "shape": [4],
  "dtype": "float32"
}
```

字段说明：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `operator` | string | 是 | 算子名称，目前支持 `vector_add` |
| `description` | string | 否 | 任务描述 |
| `shape` | integer array | 是 | 张量形状，目前只支持一维正整数 |
| `dtype` | string | 否 | 数据类型，默认 `float32` |

### 6.3 成功响应

HTTP 状态码：`201 Created`

由于当前 Backend 在创建任务请求中同步执行整个 Mock 流程，因此成功时通常直接返回 `completed` 状态的完整结果。

响应示例：

```json
{
  "task": {
    "task_id": "task_001",
    "operator": "vector_add",
    "description": "计算两个向量对应位置元素之和",
    "shape": [4],
    "dtype": "float32",
    "status": "completed",
    "failure_stage": null
  },
  "generation": {
    "success": true,
    "code": "def vector_add(a, b): return a + b",
    "language": "python",
    "error": null
  },
  "execution": {
    "success": true,
    "output": [1, 3, 5, 7],
    "error": null
  },
  "evaluation": {
    "passed": true,
    "expected": [1, 3, 5, 7],
    "actual": [1, 3, 5, 7],
    "max_abs_error": 0.0,
    "tolerance": 0.0001,
    "message": "结果一致"
  },
  "benchmark": {
    "latency_ms": 0.01,
    "is_simulated": true,
    "measurement_method": "mock",
    "note": "模拟记录，不代表真实 GPU 性能"
  }
}
```

说明：

1. `task_id` 由 Backend 自动生成。
2. `task` 保存任务基本信息。
3. `generation` 保存代码生成结果。
4. `execution` 保存模拟执行结果。
5. `evaluation` 保存正确性评估结果。
6. `benchmark` 保存模拟性能记录。
7. 如果某个阶段没有产生结果，对应字段可以为 `null`。

注意：以上是成功任务的示例。实际响应字段以 `contracts/results.py` 中定义的模型为准。

## 7. 查询任务列表

### 7.1 接口信息

`GET /api/tasks`

作用：查询已经保存的任务列表。

支持按照任务状态筛选和分页查询。

### 7.2 查询参数

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|---|---|---|---|---|
| `status` | string | 否 | 无 | 按任务状态筛选 |
| `limit` | integer | 否 | 20 | 每页数量，范围为 1～100 |
| `offset` | integer | 否 | 0 | 分页偏移量 |

请求示例：

```text
GET /api/tasks?limit=20&offset=0
```

按状态筛选：

```text
GET /api/tasks?status=completed&limit=20&offset=0
```

### 7.3 成功响应

HTTP 状态码：`200 OK`

```json
{
  "items": [
    {
      "task_id": "task_001",
      "operator": "vector_add",
      "description": "计算两个向量对应位置元素之和",
      "shape": [4],
      "dtype": "float32",
      "status": "completed",
      "failure_stage": null
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

说明：

- `items`：当前页的任务基本信息。
- `total`：符合筛选条件的任务总数。
- `limit`：本次查询的最大返回数量。
- `offset`：本次查询的分页偏移量。

## 8. 查询任务详情

### 8.1 接口信息

`GET /api/tasks/{task_id}`

作用：根据任务 ID 查询完整任务信息和执行结果。

### 8.2 请求示例

```text
GET /api/tasks/task_001
```

### 8.3 成功响应

HTTP 状态码：`200 OK`

返回的数据结构与创建任务成功时的 `TaskResult` 一致，包括：

- `task`
- `generation`
- `execution`
- `evaluation`
- `benchmark`

### 8.4 任务不存在

HTTP 状态码：`404 Not Found`

```json
{
  "detail": "未找到该任务"
}
```

## 9. 错误处理

当前后端使用 FastAPI 的 HTTPException 处理部分请求错误。

| HTTP 状态码 | 场景 |
|---|---|
| 200 | 查询成功 |
| 201 | 创建任务成功 |
| 400 | 任务参数或业务输入不合法 |
| 404 | 找不到指定任务 |
| 422 | 请求体或查询参数不符合 FastAPI/Pydantic 校验要求 |
| 500 | 未预期的服务端异常 |

错误响应示例：

```json
{
  "detail": "未找到该任务"
}
```

注意：当前实际代码并没有统一实现包含 `code` 和 `message` 的自定义错误响应模型。不要假设所有错误都使用统一的错误 JSON 结构。

## 10. 手动接口测试

启动 Backend 后，可以访问 FastAPI 自动生成的接口文档：

```text
http://127.0.0.1:8000/docs
```

建议按以下顺序测试：

1. 调用 `GET /api/health`，检查后端是否正常运行。
2. 调用 `POST /api/tasks`，提交一个 `vector_add` 任务。
3. 检查返回的 `TaskResult`。
4. 调用 `GET /api/tasks`，检查任务是否出现在列表中。
5. 调用 `GET /api/tasks/{task_id}`，检查任务详情。
6. 检查生成代码、模拟执行结果和正确性评估。
7. 检查性能数据是否标记为模拟数据。

## 11. API 与共享模型的关系

API 是前端与 Backend 之间的通信接口，共享模型是项目内部各模块统一使用的数据结构。

| 模块 | 作用 |
|---|---|
| `contracts/` | 定义项目内部统一的数据模型 |
| `backend/` | 接收 API 请求、校验数据、管理任务流程 |
| `agent/` | 生成算子代码 |
| `executor/` | 执行或模拟执行算子 |
| `evaluator/` | 评估正确性和性能 |
| `storage/` | 保存任务和执行结果 |
| `frontend/` | 调用 API 并展示数据 |

如果修改了共享模型中的字段或类型，需要同步检查：

1. 对应 API 请求和响应。
2. 前端的数据处理逻辑。
3. 数据库存储和读取逻辑。
4. 相关自动化测试。
5. API 文档。