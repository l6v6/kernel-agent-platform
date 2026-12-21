对，第三份文件应该是 **`docs/knowledge-api.md`**，也就是第二阶段的 Backend API 规范。

这份文件是给所有组员和他们使用的 Agent 阅读的，目的是统一后端接口。这样前端组知道怎么调用，知识库组知道怎么提供数据，硬件组也知道自己的数据应该按照什么格式提交。

下面给你完整内容，可以直接复制。

## 1. 新建文件

在 VS Code 左侧资源管理器中：

1. 找到项目根目录下的 `docs` 文件夹。
2. 右键 `docs`。
3. 选择「新建文件」。
4. 文件名填写：

```text
knowledge-api.md
```

完整路径：

```text
kernel-agent-platform/
└── docs/
    └── knowledge-api.md
```

## 2. 完整代码

把下面全部内容复制进去：

# Kernel Agent Platform — Phase 2 Backend API Specification

## 1. 文档目的

本文档规定 Kernel Agent Platform 第二阶段知识库模块的 Backend API 接口。

本阶段的主要目标是建立统一的知识管理、查询和检索接口，为后续 GPU Kernel 自动生成与优化提供结构化知识支持。

所有参与开发的成员必须遵循本文档中的接口约定。

本文档主要面向：

- Backend 开发人员
- Frontend 开发人员
- Operator Knowledge 开发人员
- Kernel Knowledge 开发人员
- Hardware Knowledge 开发人员
- Optimization Experience 和 Failure Case 开发人员

---

## 2. 基本约定

### 2.1 API 基础地址

Backend 默认运行地址：

```text
http://127.0.0.1:8000
```

所有 API 统一使用：

```text
/api
```

作为路径前缀。

例如：

```text
GET /api/knowledge/operators
```

### 2.2 数据格式

请求和响应统一使用 JSON。

请求头：

```http
Content-Type: application/json
```

### 2.3 HTTP 状态码

| 状态码 | 含义 |
|---|---|
| 200 | 请求成功 |
| 201 | 创建成功 |
| 204 | 删除成功，没有响应内容 |
| 400 | 请求参数错误 |
| 404 | 对应资源不存在 |
| 422 | 请求数据格式或字段验证失败 |
| 500 | Backend 内部错误 |

### 2.4 ID 和时间字段

所有知识条目的：

- `id`
- `created_at`
- `updated_at`

由 Backend 自动生成或维护。

客户端创建知识条目时，不需要提交这些字段。

每条知识记录使用唯一 ID 标识。

时间统一使用 ISO 8601 格式，例如：

```text
2026-12-21T10:30:00Z
```

---

# 3. 知识库数据类型

第二阶段知识库包含五类核心数据。

| 类型 | 说明 |
|---|---|
| Operator Knowledge | 算子定义与计算语义 |
| Kernel Knowledge | 算子的 Kernel 实现 |
| Hardware Knowledge | GPU/NPU 等硬件信息 |
| Optimization Experience | 算子或 Kernel 优化经验 |
| Failure Case | 生成、编译、执行或测试失败记录 |

对应 API 路径：

```text
/api/knowledge/operators
/api/knowledge/kernels
/api/knowledge/hardware
/api/knowledge/experiences
/api/knowledge/failures
```

---

# 4. 通用数据字段

所有知识条目都应包含以下基础字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| id | string | Backend 生成 | 唯一标识 |
| name | string | 是 | 知识条目名称 |
| description | string | 否 | 描述 |
| tags | string[] | 否 | 标签 |
| source | string | 否 | 数据来源 |
| validation_status | string | 是 | 验证状态 |
| created_at | datetime | Backend 生成 | 创建时间 |
| updated_at | datetime | Backend 维护 | 更新时间 |

验证状态统一使用：

| 状态 | 含义 |
|---|---|
| unverified | 尚未验证 |
| mock_verified | 仅通过模拟流程验证 |
| correctness_verified | 已通过真实正确性验证 |
| performance_verified | 已完成真实性能验证 |

注意：

`mock_verified` 不代表代码已经在真实 GPU 上正确运行。

`performance_verified` 不能仅凭模拟耗时设置，必须有真实硬件性能测试依据。

---

# 5. Operator Knowledge API

Operator Knowledge 用于描述算子本身的计算语义。

例如：

- vector_add
- matmul
- softmax
- attention

## 5.1 创建算子

```http
POST /api/knowledge/operators
```

请求示例：

```json
{
  "name": "vector_add",
  "description": "Element-wise addition of two vectors",
  "category": "elementwise",
  "formula": "C[i] = A[i] + B[i]",
  "inputs": [
    {
      "name": "A",
      "shape": [1024],
      "dtype": "float32"
    },
    {
      "name": "B",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "outputs": [
    {
      "name": "C",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "supported_dtypes": [
    "float32",
    "float16"
  ],
  "reference_implementation": "C = A + B",
  "tags": [
    "vector",
    "elementwise"
  ],
  "source": "manual"
}
```

响应：

```json
{
  "id": "operator-001",
  "name": "vector_add",
  "description": "Element-wise addition of two vectors",
  "category": "elementwise",
  "formula": "C[i] = A[i] + B[i]",
  "inputs": [
    {
      "name": "A",
      "shape": [1024],
      "dtype": "float32"
    },
    {
      "name": "B",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "outputs": [
    {
      "name": "C",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "supported_dtypes": [
    "float32",
    "float16"
  ],
  "reference_implementation": "C = A + B",
  "tags": [
    "vector",
    "elementwise"
  ],
  "source": "manual",
  "validation_status": "unverified",
  "created_at": "2026-12-21T10:30:00Z",
  "updated_at": "2026-12-21T10:30:00Z"
}
```

## 5.2 查询算子列表

```http
GET /api/knowledge/operators
```

支持的查询参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 按名称或描述搜索 |
| tag | string | 按标签筛选 |
| limit | integer | 每页数量，默认 20 |
| offset | integer | 偏移量，默认 0 |

示例：

```http
GET /api/knowledge/operators?keyword=vector&limit=20&offset=0
```

## 5.3 查询单个算子

```http
GET /api/knowledge/operators/{operator_id}
```

## 5.4 更新算子

```http
PUT /api/knowledge/operators/{operator_id}
```

请求体使用创建算子时的字段结构。

更新成功后，Backend 自动更新 `updated_at`。

## 5.5 删除算子

```http
DELETE /api/knowledge/operators/{operator_id}
```

成功返回：

```http
204 No Content
```

如果算子不存在，返回 404。

---

# 6. Kernel Knowledge API

Kernel Knowledge 用于存储算子的具体实现。

一个 Operator 可以对应多个 Kernel 实现。

例如：

- 同一个 matmul 算子可以有多个 Triton Kernel。
- 不同 Kernel 可以采用不同的 tile size。
- 不同 Kernel 可以针对不同 GPU 进行优化。

## 6.1 创建 Kernel

```http
POST /api/knowledge/kernels
```

请求示例：

```json
{
  "name": "vector_add_triton_v1",
  "description": "Basic Triton implementation of vector addition",
  "operator_id": "operator-001",
  "language": "triton",
  "code": "@triton.jit\ndef vector_add_kernel(...):\n    pass",
  "framework": "triton",
  "supported_dtypes": [
    "float32"
  ],
  "supported_shapes": [
    [1024],
    [4096]
  ],
  "launch_config": {
    "num_warps": 4,
    "block_size": 256
  },
  "hardware_ids": [
    "hardware-001"
  ],
  "correctness_passed": false,
  "performance_metrics": {},
  "tags": [
    "vector_add",
    "triton"
  ],
  "source": "manual"
}
```

说明：

- `operator_id` 关联对应的算子。
- `language` 表示实现语言，例如 triton、cuda。
- `code` 保存 Kernel 源代码。
- `supported_shapes` 记录支持的输入形状。
- `launch_config` 保存启动配置。
- `hardware_ids` 表示关联的硬件记录。
- `correctness_passed` 表示是否通过真实正确性测试。
- `performance_metrics` 保存真实性能指标。

注意：

创建 Kernel 记录不代表代码已经编译或执行。

如果尚未经过真实测试，`correctness_passed` 应为 `false`，验证状态应为 `unverified`。

## 6.2 查询 Kernel 列表

```http
GET /api/knowledge/kernels
```

支持参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 按名称或描述搜索 |
| operator_id | string | 按算子筛选 |
| hardware_id | string | 按硬件筛选 |
| language | string | 按实现语言筛选 |
| tag | string | 按标签筛选 |
| limit | integer | 每页数量 |
| offset | integer | 偏移量 |

示例：

```http
GET /api/knowledge/kernels?operator_id=operator-001&language=triton
```

## 6.3 查询单个 Kernel

```http
GET /api/knowledge/kernels/{kernel_id}
```

## 6.4 更新 Kernel

```http
PUT /api/knowledge/kernels/{kernel_id}
```

## 6.5 删除 Kernel

```http
DELETE /api/knowledge/kernels/{kernel_id}
```

---

# 7. Hardware Knowledge API

Hardware Knowledge 用于保存硬件平台信息。

例如：

- NVIDIA RTX 3090
- NVIDIA A100
- NVIDIA H100
- Huawei Ascend

## 7.1 创建硬件记录

```http
POST /api/knowledge/hardware
```

请求示例：

```json
{
  "name": "NVIDIA RTX 3090",
  "description": "NVIDIA Ampere architecture GPU",
  "vendor": "NVIDIA",
  "model": "RTX 3090",
  "device_type": "GPU",
  "architecture": "Ampere",
  "memory_capacity_gb": 24,
  "compute_capability": "8.6",
  "software_stack": {
    "cuda": "12.x",
    "driver": "NVIDIA Driver"
  },
  "specification_source": "NVIDIA official specification",
  "tags": [
    "GPU",
    "NVIDIA",
    "Ampere"
  ],
  "source": "manual"
}
```

## 7.2 查询硬件列表

```http
GET /api/knowledge/hardware
```

支持参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 按名称或型号搜索 |
| vendor | string | 厂商 |
| device_type | string | GPU、NPU 等 |
| architecture | string | 架构 |
| tag | string | 标签 |
| limit | integer | 每页数量 |
| offset | integer | 偏移量 |

## 7.3 查询单个硬件

```http
GET /api/knowledge/hardware/{hardware_id}
```

## 7.4 更新硬件

```http
PUT /api/knowledge/hardware/{hardware_id}
```

## 7.5 删除硬件

```http
DELETE /api/knowledge/hardware/{hardware_id}
```

---

# 8. Optimization Experience API

Optimization Experience 用于保存 Kernel 优化经验。

例如：

- 调整 block size。
- 调整 num_warps。
- 使用 shared memory。
- 调整 tile size。
- 减少 global memory access。

优化经验需要尽可能关联对应的 Operator、Kernel 和 Hardware。

## 8.1 创建优化经验

```http
POST /api/knowledge/experiences
```

请求示例：

```json
{
  "name": "Vector Add Block Size Optimization",
  "description": "Optimize vector addition using different block sizes",
  "operator_id": "operator-001",
  "kernel_id": "kernel-001",
  "hardware_id": "hardware-001",
  "optimization_method": "Adjust block size",
  "conditions": {
    "shape": [1024],
    "dtype": "float32"
  },
  "before_metrics": {
    "latency_ms": 0.20
  },
  "after_metrics": {
    "latency_ms": 0.15
  },
  "conclusion": "The new configuration reduced measured latency.",
  "evidence": "Real GPU benchmark result",
  "tags": [
    "block_size",
    "performance"
  ],
  "source": "experiment"
}
```

说明：

`before_metrics` 和 `after_metrics` 应记录真实测量结果。

如果数据来自模拟测试，必须在数据说明中明确标记，不得将模拟结果当作真实 GPU 性能结果。

## 8.2 查询优化经验列表

```http
GET /api/knowledge/experiences
```

支持参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 搜索经验名称或描述 |
| operator_id | string | 按算子筛选 |
| kernel_id | string | 按 Kernel 筛选 |
| hardware_id | string | 按硬件筛选 |
| tag | string | 按标签筛选 |
| limit | integer | 每页数量 |
| offset | integer | 偏移量 |

## 8.3 查询单条经验

```http
GET /api/knowledge/experiences/{experience_id}
```

## 8.4 更新优化经验

```http
PUT /api/knowledge/experiences/{experience_id}
```

## 8.5 删除优化经验

```http
DELETE /api/knowledge/experiences/{experience_id}
```

---

# 9. Failure Case API

Failure Case 用于记录 Kernel 生成、编译、执行、正确性检查或性能测试中遇到的问题。

失败记录不仅用于展示，还将为后续阶段提供错误分析和经验检索依据。

## 9.1 创建失败记录

```http
POST /api/knowledge/failures
```

请求示例：

```json
{
  "name": "Kernel Compilation Failure",
  "description": "Compilation failed during Kernel validation",
  "operator_id": "operator-001",
  "kernel_id": "kernel-001",
  "hardware_id": "hardware-001",
  "failure_stage": "compilation",
  "error_code": "COMPILE_ERROR",
  "error_message": "Compilation failed",
  "context": {
    "language": "triton",
    "framework": "triton"
  },
  "possible_cause": "Unsupported operation or invalid Kernel code",
  "resolution": "Review the Kernel implementation and compile again",
  "resolved": false,
  "tags": [
    "compilation",
    "triton"
  ],
  "source": "experiment"
}
```

`failure_stage` 允许值：

| 值 | 含义 |
|---|---|
| generation | 代码生成阶段 |
| compilation | 编译阶段 |
| execution | 执行阶段 |
| correctness | 正确性检查阶段 |
| performance | 性能测试阶段 |
| other | 其他阶段 |

## 9.2 查询失败记录列表

```http
GET /api/knowledge/failures
```

支持参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 搜索错误信息 |
| operator_id | string | 按算子筛选 |
| kernel_id | string | 按 Kernel 筛选 |
| hardware_id | string | 按硬件筛选 |
| failure_stage | string | 按失败阶段筛选 |
| resolved | boolean | 是否已解决 |
| limit | integer | 每页数量 |
| offset | integer | 偏移量 |

## 9.3 查询单条失败记录

```http
GET /api/knowledge/failures/{failure_id}
```

## 9.4 更新失败记录

```http
PUT /api/knowledge/failures/{failure_id}
```

## 9.5 删除失败记录

```http
DELETE /api/knowledge/failures/{failure_id}
```

---

# 10. 统一列表响应格式

所有列表 API 统一返回以下结构：

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

字段说明：

| 字段 | 类型 | 说明 |
|---|---|---|
| items | array | 当前页数据 |
| total | integer | 符合条件的总记录数 |
| limit | integer | 当前页数量限制 |
| offset | integer | 当前页偏移量 |

示例：

```json
{
  "items": [
    {
      "id": "operator-001",
      "name": "vector_add",
      "description": "Element-wise vector addition",
      "validation_status": "unverified"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

---

# 11. 统一错误响应格式

所有 API 错误尽可能使用统一 JSON 结构：

```json
{
  "detail": "Resource not found"
}
```

例如：

查询不存在的算子：

```http
GET /api/knowledge/operators/not-exist
```

返回：

```json
{
  "detail": "Operator not found"
}
```

参数验证失败时，允许使用 FastAPI 默认的 422 错误响应格式。

---

# 12. Knowledge Retrieval API

除了普通 CRUD 接口，第二阶段还需要提供统一知识检索入口。

该接口主要为第三阶段的 Agent 提供知识查询能力。

## 12.1 统一检索接口

```http
GET /api/knowledge/search
```

支持参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| keyword | string | 关键词 |
| type | string | 知识类型 |
| operator_id | string | 算子 ID |
| hardware_id | string | 硬件 ID |
| tag | string | 标签 |
| limit | integer | 返回数量 |
| offset | integer | 偏移量 |

`type` 允许值：

```text
operator
kernel
hardware
experience
failure
all
```

请求示例：

```http
GET /api/knowledge/search?keyword=vector&type=kernel
```

响应示例：

```json
{
  "items": [
    {
      "id": "kernel-001",
      "type": "kernel",
      "name": "vector_add_triton_v1",
      "description": "Basic Triton implementation",
      "validation_status": "unverified"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

说明：

第一版只要求实现基于 SQLite 的结构化字段和关键词检索。

本阶段暂时不要求引入向量数据库或 Embedding 模型。

---

# 13. API 路由汇总

| 方法 | 路径 | 功能 |
|---|---|---|
| POST | /api/knowledge/operators | 创建算子 |
| GET | /api/knowledge/operators | 查询算子列表 |
| GET | /api/knowledge/operators/{id} | 查询单个算子 |
| PUT | /api/knowledge/operators/{id} | 更新算子 |
| DELETE | /api/knowledge/operators/{id} | 删除算子 |
| POST | /api/knowledge/kernels | 创建 Kernel |
| GET | /api/knowledge/kernels | 查询 Kernel 列表 |
| GET | /api/knowledge/kernels/{id} | 查询单个 Kernel |
| PUT | /api/knowledge/kernels/{id} | 更新 Kernel |
| DELETE | /api/knowledge/kernels/{id} | 删除 Kernel |
| POST | /api/knowledge/hardware | 创建硬件 |
| GET | /api/knowledge/hardware | 查询硬件列表 |
| GET | /api/knowledge/hardware/{id} | 查询单个硬件 |
| PUT | /api/knowledge/hardware/{id} | 更新硬件 |
| DELETE | /api/knowledge/hardware/{id} | 删除硬件 |
| POST | /api/knowledge/experiences | 创建优化经验 |
| GET | /api/knowledge/experiences | 查询优化经验列表 |
| GET | /api/knowledge/experiences/{id} | 查询单条经验 |
| PUT | /api/knowledge/experiences/{id} | 更新优化经验 |
| DELETE | /api/knowledge/experiences/{id} | 删除优化经验 |
| POST | /api/knowledge/failures | 创建失败记录 |
| GET | /api/knowledge/failures | 查询失败记录列表 |
| GET | /api/knowledge/failures/{id} | 查询单条失败记录 |
| PUT | /api/knowledge/failures/{id} | 更新失败记录 |
| DELETE | /api/knowledge/failures/{id} | 删除失败记录 |
| GET | /api/knowledge/search | 统一知识检索 |

---

# 14. 开发约束

所有成员在开发时必须遵循以下约定：

1. 所有知识库 API 使用 `/api/knowledge/` 作为统一前缀。
2. 所有请求和响应使用 JSON。
3. 所有数据结构必须遵循 `contracts/knowledge.py`。
4. 不允许各模块自行定义互不兼容的数据字段。
5. 所有知识条目的 ID 由 Backend 生成。
6. 所有知识记录必须保留验证状态。
7. 模拟数据不能冒充真实 GPU 测试结果。
8. Kernel 源代码作为知识记录保存，不代表 Backend 可以直接执行任意代码。
9. SQLite 是第二阶段默认存储方案。
10. 第一版检索采用结构化字段和关键词检索，不强制使用向量数据库。
11. 新增 API 必须编写对应测试。
12. 不得破坏第一阶段已有的任务管理 API。

---

# 15. 与第三阶段的关系

第二阶段建立的知识库需要为第三阶段的 Agent 工作流提供数据。

第三阶段预计使用以下流程：

1. 用户提交算子任务。
2. Agent 根据算子名称、输入形状、数据类型和目标硬件查询知识库。
3. 检索相关 Operator Knowledge。
4. 检索相关 Kernel Knowledge。
5. 检索相关 Hardware Knowledge。
6. 检索相关 Optimization Experience。
7. 参考历史 Failure Case。
8. LLM 生成新的 Kernel。
9. 在真实 GPU 环境中编译和执行。
10. 进行正确性和性能测试。
11. 将经过验证的 Kernel 和优化经验写回知识库。

因此，第二阶段的 API 不仅要满足当前前端展示需求，还要保证第三阶段 Agent 能够通过统一接口检索和使用知识。

---

# 16. 当前阶段实现优先级

为了避免第二阶段工作量失控，建议按照以下顺序实现：

### P0：必须完成

- 五类知识数据的基础 CRUD。
- SQLite 持久化。
- 统一列表响应。
- 基础参数验证。
- 基础测试。

### P1：第二阶段核心功能

- 关键词检索。
- 按 operator_id、hardware_id 等字段筛选。
- 统一 `/api/knowledge/search` 接口。
- 前端能够调用 Backend API。

### P2：后续完善

- 更复杂的知识关联查询。
- 更完善的检索排序。
- 向量检索。
- Embedding。
- Agent 自动知识写回。

P2 不属于当前第一版的必要工作。

---

**文档结束。**

## 3. 保存后检查

按 `Ctrl + S` 保存。

然后在 PowerShell 执行：

```powershell
git status
```

应该能看到：

```text
Untracked files:
    docs/knowledge-base-design.md
    docs/knowledge-api.md
```

如果你还没有创建 `docs/phase2-team-guide.md`，暂时不用担心。

## 4. 这里有一个重要提醒

这份是**接口设计规范**，不是已经实现好的 Backend 代码。

目前我们先让组员统一按照这些接口开发，后续再由你负责统筹：

- `contracts/knowledge.py`：统一数据模型。
- `backend/knowledge_routes.py`：API 路由。
- `backend/knowledge_manager.py`：知识库业务管理。
- `storage/knowledge_repository.py`：知识库数据存取。

另外，正式开始分工前，要把这份 API 规范和 `contracts/knowledge.py` 对照检查一遍，尤其是检索参数和创建数据的字段，避免出现文档与代码不一致。

**下一步应该完成第三份 `phase2-team-guide.md`，把组员的文件归属、需要交给 Agent 的参考文件、开发要求和提交方式全部写清楚。**