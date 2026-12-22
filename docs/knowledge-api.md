
# Knowledge Base API 接口文档

## 1. 文档说明

### 1.1 文档目的

本文档定义 Kernel Agent Platform 第二阶段知识库模块的 API 接口规范。

知识库用于统一管理算子、Kernel 实现、硬件信息、优化经验和失败案例，为后续大模型生成 GPU Kernel、检索已有实现以及优化代码提供结构化知识支持。

### 1.2 设计原则

1. 所有知识数据统一通过后端 API 管理。
2. 前端不直接访问 SQLite 数据库。
3. 后端负责数据校验、业务逻辑和数据库操作。
4. 新建知识记录时，由后端自动生成唯一 ID 和时间信息。
5. 修改知识记录时，后端自动更新 `updated_at`。
6. 删除知识记录时，同时处理必要的关联关系。
7. 每条知识都应具有明确的验证状态，不能将模拟验证结果当作真实 GPU 验证结果。
8. API 的数据结构应与 `contracts/knowledge.py` 中定义的 Pydantic 模型保持一致。

### 1.3 知识库分类

| 类型 | API 类型标识 | 说明 |
|---|---|---|
| 算子知识 | `operator` | 算子的计算定义、输入输出、计算公式等 |
| Kernel 知识 | `kernel` | 算子的具体实现代码、编程语言和启动配置等 |
| 硬件知识 | `hardware` | GPU/NPU 型号、架构、显存和软件环境等 |
| 优化经验 | `experience` | Kernel 优化方法、适用条件和优化结果等 |
| 失败案例 | `failure` | 生成、编译、执行、正确性或性能测试中的失败记录 |

---

## 2. 通用约定

### 2.1 API 基础路径

所有知识库接口统一使用：

```text
/api/knowledge
```

例如：

```text
GET /api/knowledge/operators
POST /api/knowledge/operators
```

### 2.2 请求和响应格式

- 请求数据格式：`application/json`
- 响应数据格式：`application/json`
- 字符编码：UTF-8

### 2.3 通用响应结构

成功获取列表时：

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
| `items` | array | 当前页的数据 |
| `total` | integer | 符合条件的记录总数 |
| `limit` | integer | 当前页最大返回数量 |
| `offset` | integer | 当前页的起始偏移量 |

成功创建、查询或修改记录时，直接返回对应的知识对象。

删除成功时：

```json
{
  "message": "删除成功",
  "id": "被删除记录的ID"
}
```

### 2.4 HTTP 状态码

| 状态码 | 含义 | 使用场景 |
|---|---|---|
| 200 | OK | 查询、修改、删除成功 |
| 201 | Created | 创建知识记录成功 |
| 400 | Bad Request | 请求参数或业务条件不合法 |
| 404 | Not Found | 指定记录不存在 |
| 409 | Conflict | 数据冲突，例如违反唯一性约束 |
| 422 | Unprocessable Entity | 请求数据未通过模型校验 |
| 500 | Internal Server Error | 后端发生未处理异常 |

### 2.5 验证状态

知识记录使用 `validation_status` 标记当前验证程度。

| 状态 | 标识 | 含义 |
|---|---|---|
| 未验证 | `unverified` | 仅录入知识库，尚未验证 |
| 模拟验证 | `mock_verified` | 通过模拟流程验证，不代表真实硬件结果 |
| 正确性验证通过 | `correctness_verified` | 已通过真实正确性测试 |
| 性能验证通过 | `performance_verified` | 已完成正确性验证，并获得真实性能测试结果 |

注意：

- 不允许仅凭模拟执行结果将记录标记为 `correctness_verified`。
- 不允许仅凭模拟耗时将记录标记为 `performance_verified`。
- 性能验证状态应建立在正确性验证通过的基础上。

---

# 3. 算子知识 API

算子知识用于描述一个计算任务本身，包括计算含义、输入输出、数据类型和参考实现。

接口统一使用：

```text
/api/knowledge/operators
```

## 3.1 创建算子知识

**请求**

```http
POST /api/knowledge/operators
```

**请求参数示例**

```json
{
  "name": "vector_add",
  "description": "两个向量对应位置元素相加",
  "tags": ["elementwise", "vector"],
  "source": "manual",
  "category": "elementwise",
  "formula": "C[i] = A[i] + B[i]",
  "inputs": [
    {
      "name": "a",
      "shape": [1024],
      "dtype": "float32"
    },
    {
      "name": "b",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "outputs": [
    {
      "name": "c",
      "shape": [1024],
      "dtype": "float32"
    }
  ],
  "supported_dtypes": ["float32"],
  "reference_implementation": "torch.add(a, b)"
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 算子名称 |
| `description` | string | 否 | 算子描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string | 否 | 知识来源 |
| `category` | string | 否 | 算子类别 |
| `formula` | string | 否 | 数学计算公式 |
| `inputs` | array | 否 | 输入张量信息 |
| `outputs` | array | 否 | 输出张量信息 |
| `supported_dtypes` | array[string] | 否 | 支持的数据类型 |
| `reference_implementation` | string | 否 | 参考实现 |

其中，`inputs` 和 `outputs` 中的每个张量包含：

- `name`：张量名称。
- `shape`：张量形状。
- `dtype`：数据类型。

**成功响应：201 Created**

返回创建完成的算子知识对象，包含后端生成的 `id`、`validation_status`、`created_at` 和 `updated_at`。

## 3.2 获取算子列表

**请求**

```http
GET /api/knowledge/operators
```

**可选查询参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称或描述进行关键词搜索 |
| `tag` | string | 按标签筛选，可重复传入 |
| `limit` | integer | 每页数量，默认 20，最大 100 |
| `offset` | integer | 分页偏移量，默认 0 |

**请求示例**

```http
GET /api/knowledge/operators?keyword=vector&tag=elementwise&limit=20&offset=0
```

多个标签：

```http
GET /api/knowledge/operators?tag=elementwise&tag=vector
```

**成功响应：200 OK**

```json
{
  "items": [
    {
      "id": "operator_001",
      "name": "vector_add",
      "description": "两个向量对应位置元素相加",
      "tags": ["elementwise", "vector"],
      "source": "manual",
      "validation_status": "unverified",
      "category": "elementwise",
      "formula": "C[i] = A[i] + B[i]",
      "inputs": [],
      "outputs": [],
      "supported_dtypes": ["float32"],
      "reference_implementation": "torch.add(a, b)",
      "created_at": "2026-12-22T10:00:00Z",
      "updated_at": "2026-12-22T10:00:00Z"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

## 3.3 获取单个算子

**请求**

```http
GET /api/knowledge/operators/{operator_id}
```

示例：

```http
GET /api/knowledge/operators/operator_001
```

返回对应算子的完整知识对象。

如果记录不存在，返回 `404 Not Found`。

## 3.4 修改算子知识

**请求**

```http
PUT /api/knowledge/operators/{operator_id}
```

**请求示例**

```json
{
  "description": "两个输入向量逐元素相加",
  "formula": "C[i] = A[i] + B[i]",
  "supported_dtypes": ["float16", "float32"]
}
```

约定：

- 仅修改请求中提供的字段。
- 未提供的字段保持原值。
- 不允许通过此接口修改 `id`、`created_at` 和 `updated_at`。
- 后端自动更新 `updated_at`。
- 如果知识内容发生变化，应重新评估原有验证状态，不能直接沿用不再适用的验证结论。

**成功响应：200 OK**

返回修改后的完整算子对象。

## 3.5 删除算子知识

**请求**

```http
DELETE /api/knowledge/operators/{operator_id}
```

约定：

- 删除前应检查该算子是否关联 Kernel、优化经验或失败案例。
- 对于存在关联记录的算子，默认不允许直接删除，返回 `409 Conflict`。
- 如果后续实现级联删除，必须明确处理关联记录，避免留下无效引用。

**成功响应：200 OK**

```json
{
  "message": "删除成功",
  "id": "operator_001"
}
```

---

# 4. Kernel 知识 API

Kernel 知识用于保存算子的具体实现。

一个算子可以对应多个 Kernel，不同 Kernel 可以采用不同编程语言、优化策略和硬件配置。

接口统一使用：

```text
/api/knowledge/kernels
```

## 4.1 创建 Kernel 知识

**请求**

```http
POST /api/knowledge/kernels
```

**请求参数示例**

```json
{
  "name": "vector_add_triton",
  "description": "使用 Triton 实现的向量加法 Kernel",
  "tags": ["triton", "elementwise"],
  "source": "manual",
  "operator_id": "operator_001",
  "language": "triton",
  "code": "import triton\nimport triton.language as tl\n\n@triton.jit\ndef vector_add_kernel(A, B, C, N: tl.constexpr):\n    pid = tl.program_id(0)\n    offsets = pid * 1024 + tl.arange(0, 1024)\n    mask = offsets < N\n    a = tl.load(A + offsets, mask=mask, other=0)\n    b = tl.load(B + offsets, mask=mask, other=0)\n    tl.store(C + offsets, a + b, mask=mask)",
  "framework": "triton",
  "supported_dtypes": ["float32"],
  "supported_shapes": [[1024]],
  "launch_config": {
    "block_size": 1024,
    "num_warps": 4
  },
  "hardware_ids": [],
  "correctness_passed": null,
  "performance_metrics": {}
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | Kernel 名称 |
| `description` | string | 否 | Kernel 描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string | 否 | 知识来源 |
| `operator_id` | string | 是 | 关联的算子 ID |
| `language` | string | 是 | 实现语言 |
| `code` | string | 是 | Kernel 源代码 |
| `framework` | string | 否 | 所属框架 |
| `supported_dtypes` | array[string] | 否 | 支持的数据类型 |
| `supported_shapes` | array[array[integer]] | 否 | 支持的张量形状 |
| `launch_config` | object | 否 | Kernel 启动配置 |
| `hardware_ids` | array[string] | 否 | 适用硬件 ID |
| `correctness_passed` | boolean/null | 否 | 是否通过正确性测试 |
| `performance_metrics` | object | 否 | 性能指标 |

注意：

- `operator_id` 必须关联已有算子。
- `hardware_ids` 中的硬件 ID 必须有效。
- `correctness_passed` 为 `null` 表示尚未进行正确性测试。
- 仅保存代码不代表代码已经成功编译或运行。

## 4.2 获取 Kernel 列表

**请求**

```http
GET /api/knowledge/kernels
```

**可选查询参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称或描述搜索 |
| `operator_id` | string | 按算子筛选 |
| `hardware_id` | string | 按硬件筛选 |
| `language` | string | 按编程语言筛选 |
| `tag` | string | 按标签筛选，可重复传入 |
| `limit` | integer | 每页数量，默认 20，最大 100 |
| `offset` | integer | 分页偏移量，默认 0 |

**请求示例**

```http
GET /api/knowledge/kernels?operator_id=operator_001&language=triton
```

**成功响应：200 OK**

返回分页结构，`items` 中为 Kernel 知识对象。

## 4.3 获取单个 Kernel

**请求**

```http
GET /api/knowledge/kernels/{kernel_id}
```

返回指定 Kernel 的完整信息，包括代码和启动配置。

## 4.4 修改 Kernel

**请求**

```http
PUT /api/knowledge/kernels/{kernel_id}
```

**请求示例**

```json
{
  "description": "更新后的 Triton 向量加法实现",
  "launch_config": {
    "block_size": 512,
    "num_warps": 4
  }
}
```

约定：

- 仅修改提供的字段。
- 自动更新 `updated_at`。
- Kernel 代码发生变化后，原来的正确性和性能验证结论需要重新确认。

## 4.5 删除 Kernel

**请求**

```http
DELETE /api/knowledge/kernels/{kernel_id}
```

如果该 Kernel 仍被优化经验或失败案例引用，默认返回 `409 Conflict`，避免产生无效关联。

---

# 5. 硬件知识 API

硬件知识用于描述 Kernel 的运行环境。

例如 NVIDIA GPU、华为昇腾 NPU 等。

接口统一使用：

```text
/api/knowledge/hardware
```

## 5.1 创建硬件知识

**请求**

```http
POST /api/knowledge/hardware
```

**请求参数示例**

```json
{
  "name": "NVIDIA RTX 3090",
  "description": "NVIDIA Ampere 架构 GPU",
  "tags": ["nvidia", "gpu", "ampere"],
  "source": "manual",
  "vendor": "NVIDIA",
  "model": "RTX 3090",
  "device_type": "GPU",
  "architecture": "Ampere",
  "memory_capacity_gb": 24,
  "compute_capability": "8.6",
  "software_stack": {
    "cuda": "待确认",
    "driver": "待确认",
    "pytorch": "待确认",
    "triton": "待确认"
  },
  "specification_source": "官方产品规格资料"
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 硬件名称 |
| `description` | string | 否 | 硬件描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string | 否 | 知识来源 |
| `vendor` | string | 是 | 厂商 |
| `model` | string | 是 | 硬件型号 |
| `device_type` | string | 否 | 设备类型，例如 GPU、NPU |
| `architecture` | string | 否 | 硬件架构 |
| `memory_capacity_gb` | number/null | 否 | 显存或设备内存容量，单位 GB |
| `compute_capability` | string/null | 否 | 计算能力信息 |
| `software_stack` | object | 否 | 软件环境 |
| `specification_source` | string/null | 否 | 硬件规格来源 |

注意：未确认的硬件参数应明确标记为待确认，不应随意填写。

## 5.2 获取硬件列表

**请求**

```http
GET /api/knowledge/hardware
```

**可选查询参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称、型号或描述搜索 |
| `tag` | string | 按标签筛选，可重复传入 |
| `limit` | integer | 每页数量，默认 20，最大 100 |
| `offset` | integer | 分页偏移量，默认 0 |

## 5.3 获取单个硬件

**请求**

```http
GET /api/knowledge/hardware/{hardware_id}
```

## 5.4 修改硬件知识

**请求**

```http
PUT /api/knowledge/hardware/{hardware_id}
```

修改硬件信息或软件环境。

修改成功后自动更新 `updated_at`。

## 5.5 删除硬件知识

**请求**

```http
DELETE /api/knowledge/hardware/{hardware_id}
```

如果硬件仍被 Kernel、优化经验或失败案例引用，默认返回 `409 Conflict`。

---

# 6. 优化经验 API

优化经验用于记录 Kernel 优化过程中使用的方法、适用条件和优化结果。

这类数据不仅用于展示，也将作为后续 Agent 检索和优化决策的重要依据。

接口统一使用：

```text
/api/knowledge/experiences
```

## 6.1 创建优化经验

**请求**

```http
POST /api/knowledge/experiences
```

**请求参数示例**

```json
{
  "name": "vector_add 合并访存优化",
  "description": "记录向量加法 Kernel 的访存优化经验",
  "tags": ["memory", "coalescing"],
  "source": "experiment",
  "operator_id": "operator_001",
  "kernel_id": "kernel_001",
  "hardware_id": "hardware_001",
  "optimization_method": "coalesced_memory_access",
  "conditions": {
    "operator": "vector_add",
    "dtype": "float32",
    "shape": [1024],
    "hardware": "NVIDIA RTX 3090"
  },
  "before_metrics": {
    "latency_ms": null
  },
  "after_metrics": {
    "latency_ms": null
  },
  "conclusion": "采用连续内存访问方式可能改善访存效率，具体效果需要实际测试。",
  "evidence": "待补充真实实验记录"
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 优化经验名称 |
| `description` | string | 否 | 经验描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string | 否 | 来源 |
| `operator_id` | string | 是 | 关联算子 ID |
| `kernel_id` | string/null | 否 | 关联 Kernel ID |
| `hardware_id` | string/null | 否 | 关联硬件 ID |
| `optimization_method` | string | 是 | 优化方法 |
| `conditions` | object | 否 | 优化适用条件 |
| `before_metrics` | object | 否 | 优化前指标 |
| `after_metrics` | object | 否 | 优化后指标 |
| `conclusion` | string | 是 | 优化结论 |
| `evidence` | string/null | 否 | 实验依据或记录 |

注意：

- `conditions` 是 JSON 对象，不是普通字符串。
- `before_metrics` 和 `after_metrics` 应记录真实测量值或明确标记为未测量。
- 如果没有真实性能测试，不得虚构加速比或延迟数据。

## 6.2 获取优化经验列表

**请求**

```http
GET /api/knowledge/experiences
```

**可选查询参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称、描述或结论搜索 |
| `operator_id` | string | 按算子筛选 |
| `kernel_id` | string | 按 Kernel 筛选 |
| `hardware_id` | string | 按硬件筛选 |
| `tag` | string | 按标签筛选，可重复传入 |
| `limit` | integer | 每页数量，默认 20，最大 100 |
| `offset` | integer | 分页偏移量，默认 0 |

## 6.3 获取单条优化经验

**请求**

```http
GET /api/knowledge/experiences/{experience_id}
```

## 6.4 修改优化经验

**请求**

```http
PUT /api/knowledge/experiences/{experience_id}
```

修改指定优化经验，未提供的字段保持不变。

## 6.5 删除优化经验

**请求**

```http
DELETE /api/knowledge/experiences/{experience_id}
```

删除成功后返回通用删除响应。

---

# 7. 失败案例 API

失败案例用于记录 Kernel 生成、编译、执行、正确性测试和性能测试中遇到的问题。

通过对失败记录进行分类和检索，后续 Agent 可以避免重复出现相同问题。

接口统一使用：

```text
/api/knowledge/failures
```

## 7.1 创建失败案例

**请求**

```http
POST /api/knowledge/failures
```

**请求参数示例**

```json
{
  "name": "Kernel 编译失败案例",
  "description": "记录一次 Kernel 编译阶段的错误",
  "tags": ["compilation", "triton"],
  "source": "experiment",
  "operator_id": "operator_001",
  "kernel_id": "kernel_001",
  "hardware_id": "hardware_001",
  "failure_stage": "compilation",
  "error_code": "COMPILE_ERROR",
  "error_message": "示例编译错误信息",
  "context": {
    "language": "triton",
    "dtype": "float32",
    "shape": [1024]
  },
  "possible_cause": "可能存在代码语法或类型问题",
  "resolution": null,
  "resolved": false
}
```

**参数说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 失败案例名称 |
| `description` | string | 否 | 案例描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string | 否 | 来源 |
| `operator_id` | string/null | 否 | 关联算子 ID |
| `kernel_id` | string/null | 否 | 关联 Kernel ID |
| `hardware_id` | string/null | 否 | 关联硬件 ID |
| `failure_stage` | string | 否 | 失败阶段 |
| `error_code` | string/null | 否 | 错误代码 |
| `error_message` | string | 是 | 错误信息 |
| `context` | object | 否 | 失败发生时的上下文 |
| `possible_cause` | string/null | 否 | 可能原因 |
| `resolution` | string/null | 否 | 解决方法 |
| `resolved` | boolean | 否 | 是否已经解决 |

失败阶段允许值：

| 阶段 | 标识 |
|---|---|
| 代码生成 | `generation` |
| 代码编译 | `compilation` |
| 代码执行 | `execution` |
| 正确性验证 | `correctness` |
| 性能测试 | `performance` |
| 其他 | `other` |

## 7.2 获取失败案例列表

**请求**

```http
GET /api/knowledge/failures
```

**可选查询参数**

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称或错误信息搜索 |
| `operator_id` | string | 按算子筛选 |
| `kernel_id` | string | 按 Kernel 筛选 |
| `hardware_id` | string | 按硬件筛选 |
| `failure_stage` | string | 按失败阶段筛选 |
| `resolved` | boolean | 按解决状态筛选 |
| `tag` | string | 按标签筛选，可重复传入 |
| `limit` | integer | 每页数量，默认 20，最大 100 |
| `offset` | integer | 分页偏移量，默认 0 |

**请求示例**

```http
GET /api/knowledge/failures?failure_stage=compilation&resolved=false
```

## 7.3 获取单个失败案例

**请求**

```http
GET /api/knowledge/failures/{failure_id}
```

## 7.4 修改失败案例

**请求**

```http
PUT /api/knowledge/failures/{failure_id}
```

**请求示例**

```json
{
  "possible_cause": "已确认是张量类型不匹配",
  "resolution": "统一输入张量的数据类型",
  "resolved": true
}
```

## 7.5 删除失败案例

**请求**

```http
DELETE /api/knowledge/failures/{failure_id}
```

---

# 8. 统一知识检索 API

除了按照类别分别查询，知识库还需要提供统一检索入口。

该接口用于后续 Agent 根据算子、硬件、编程语言、标签等条件查找相关知识。

**请求**

```http
GET /api/knowledge/search
```

## 8.1 查询参数

| 参数 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `keyword` | string | null | 关键词 |
| `type` | string | `all` | 知识类型 |
| `operator_id` | string | null | 算子 ID |
| `kernel_id` | string | null | Kernel ID |
| `hardware_id` | string | null | 硬件 ID |
| `language` | string | null | Kernel 编程语言 |
| `failure_stage` | string | null | 失败阶段 |
| `resolved` | boolean | null | 失败案例解决状态 |
| `tag` | string | null | 标签，可重复传入 |
| `limit` | integer | 20 | 返回数量，最大 100 |
| `offset` | integer | 0 | 分页偏移量 |

`type` 允许值：

- `operator`
- `kernel`
- `hardware`
- `experience`
- `failure`
- `all`

## 8.2 请求示例

查询所有与 vector_add 相关的知识：

```http
GET /api/knowledge/search?keyword=vector_add&type=all
```

查询指定算子的 Kernel：

```http
GET /api/knowledge/search?type=kernel&operator_id=operator_001
```

查询适用于指定硬件的 Triton Kernel：

```http
GET /api/knowledge/search?type=kernel&hardware_id=hardware_001&language=triton
```

查询尚未解决的编译失败案例：

```http
GET /api/knowledge/search?type=failure&failure_stage=compilation&resolved=false
```

## 8.3 响应结构

**成功响应：200 OK**

```json
{
  "items": [
    {
      "id": "kernel_001",
      "type": "kernel",
      "name": "vector_add_triton",
      "description": "Triton 向量加法实现",
      "operator_id": "operator_001",
      "language": "triton",
      "validation_status": "unverified"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

说明：

- `type` 表示知识记录的类别。
- 不同类别的数据可以统一出现在 `items` 中。
- 每条记录至少应包含 `id`、`type`、`name` 和 `description`。
- 根据不同知识类型，可以返回额外字段。
- 检索结果应保留原始知识记录的 ID，方便 Agent 后续获取完整数据。

第一阶段的检索实现以 SQLite 结构化查询和关键词匹配为主，不要求引入向量数据库。

---

# 9. 数据验证与关联规则

为了保证知识库数据质量，后端应执行以下校验。

## 9.1 ID 规则

- 所有知识记录的 ID 由后端生成。
- 创建接口不允许客户端指定 ID。
- 不同类型的知识记录应具有唯一 ID。
- 修改和删除时必须检查目标记录是否存在。

建议 ID 使用 UUID，避免不同模块生成重复 ID。

## 9.2 关联规则

| 数据类型 | 关联对象 | 规则 |
|---|---|---|
| Kernel | Operator | 必须关联已有算子 |
| Kernel | Hardware | 可以关联多个硬件 |
| Optimization Experience | Operator | 必须关联已有算子 |
| Optimization Experience | Kernel | 可以关联已有 Kernel |
| Optimization Experience | Hardware | 可以关联已有硬件 |
| Failure Case | Operator | 可以关联算子 |
| Failure Case | Kernel | 可以关联 Kernel |
| Failure Case | Hardware | 可以关联硬件 |

## 9.3 验证状态规则

- 新建记录默认使用 `unverified`。
- 模拟流程完成后，可以使用 `mock_verified`。
- 真实正确性测试通过后，才可以使用 `correctness_verified`。
- 真实性能测试完成且正确性验证通过后，才可以使用 `performance_verified`。
- Kernel 代码或关键运行配置发生变化时，需要重新确认验证状态。
- 不能将缺少实验数据的优化经验标记为已经完成性能验证。

## 9.4 删除规则

默认采用限制删除策略：

- 算子存在关联 Kernel 时，不允许直接删除。
- Kernel 存在关联经验或失败案例时，不允许直接删除。
- 硬件存在关联知识时，不允许直接删除。
- 删除失败时返回 `409 Conflict`，并提示存在的关联关系。

---

# 10. 数据库设计约定

知识库使用项目现有 SQLite 数据库，不单独创建另一套数据库。

建议使用以下数据表：

| 数据表 | 主要用途 |
|---|---|
| `knowledge_operators` | 存储算子知识 |
| `knowledge_kernels` | 存储 Kernel 知识 |
| `knowledge_hardware` | 存储硬件知识 |
| `knowledge_experiences` | 存储优化经验 |
| `knowledge_failures` | 存储失败案例 |
| `knowledge_kernel_hardware` | 存储 Kernel 与硬件之间的多对多关系 |

说明：

1. 每张知识表至少包含 `id`、`name`、`description`、`tags`、`source`、`validation_status`、`created_at` 和 `updated_at` 等通用字段。
2. `tags`、`inputs`、`outputs`、`launch_config`、`conditions` 等复杂数据可以使用 JSON 序列化方式保存在 SQLite 中。
3. Kernel 与硬件之间可以通过关联表实现多对多关系。
4. 知识库表应与原有任务表共存，不得破坏 Phase 1 的任务持久化功能。
5. 数据库表的创建和升级应由现有数据库初始化机制统一管理。

---

# 11. 后端模块职责约定

建议按照以下职责组织代码。

```text
contracts/
└── knowledge.py

backend/
├── main.py
├── knowledge_routes.py
└── knowledge_manager.py

knowledge/
├── __init__.py
├── models.py
├── repository.py
├── service.py
└── retrieval.py

storage/
├── database.py
└── knowledge_repository.py

tests/
├── test_knowledge_routes.py
├── test_knowledge_repository.py
├── test_knowledge_retrieval.py
└── test_knowledge_integration.py
```

### 11.1 contracts/knowledge.py

负责：

- 定义知识库数据模型。
- 定义创建请求模型。
- 定义读取响应模型。
- 定义知识验证状态。
- 定义失败阶段枚举。
- 定义统一检索参数和列表响应。

### 11.2 backend/knowledge_routes.py

负责：

- 定义 FastAPI 路由。
- 接收前端请求。
- 校验请求参数。
- 调用 KnowledgeManager。
- 返回统一响应。

路由层不应直接编写 SQL。

### 11.3 backend/knowledge_manager.py

负责：

- 组织不同知识类型的业务操作。
- 调用对应 Service 或 Repository。
- 检查知识记录之间的关联。
- 处理统一检索。
- 管理数据创建、修改和删除的业务规则。

建议统一提供以下方法：

```python
create(knowledge_type, data)
list(knowledge_type, filters)
get(knowledge_type, record_id)
update(knowledge_type, record_id, data)
delete(knowledge_type, record_id)
search(query)
```

其中：

`knowledge_type` 的允许值为：

```text
operator
kernel
hardware
experience
failure
```

### 11.4 storage/knowledge_repository.py

负责：

- 与 SQLite 数据库交互。
- 插入知识记录。
- 查询知识记录。
- 更新知识记录。
- 删除知识记录。
- 执行关联关系查询。

Repository 不负责处理 HTTP 请求。

### 11.5 knowledge/retrieval.py

负责：

- 根据关键词检索知识。
- 根据算子 ID 筛选知识。
- 根据硬件 ID 筛选知识。
- 根据编程语言筛选 Kernel。
- 根据失败阶段筛选失败案例。
- 返回适合后续 Agent 使用的检索结果。

---

# 12. 前端对接约定

前端通过 HTTP 请求调用后端 API。

基础地址：

```javascript
const API_BASE_URL = "http://127.0.0.1:8000";
```

示例：获取算子列表。

```javascript
async function getOperators() {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators`
    );

    if (!response.ok) {
        throw new Error("获取算子列表失败");
    }

    return await response.json();
}
```

示例：创建算子。

```javascript
async function createOperator(operatorData) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators`,
        {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(operatorData)
        }
    );

    if (!response.ok) {
        throw new Error("创建算子失败");
    }

    return await response.json();
}
```

示例：修改算子。

```javascript
async function updateOperator(operatorId, operatorData) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators/${operatorId}`,
        {
            method: "PUT",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(operatorData)
        }
    );

    if (!response.ok) {
        throw new Error("修改算子失败");
    }

    return await response.json();
}
```

示例：删除算子。

```javascript
async function deleteOperator(operatorId) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators/${operatorId}`,
        {
            method: "DELETE"
        }
    );

    if (!response.ok) {
        throw new Error("删除算子失败");
    }

    return await response.json();
}
```

注意：

- 前端应统一处理请求失败和后端错误信息。
- 不应将数据库操作逻辑写在 JavaScript 中。
- 前端页面应复用现有 `frontend/index.html`、`frontend/app.js` 和 `frontend/styles.css`，不要另起一套互不关联的前端入口。
- 后端需要允许本地前端访问，并在 CORS 配置中允许 GET、POST、PUT、DELETE 等必要请求方法。

---

# 13. 测试要求

第二阶段知识库模块至少应完成以下测试。

## 13.1 算子知识测试

- 成功创建算子。
- 获取算子列表。
- 根据关键词筛选算子。
- 根据标签筛选算子。
- 获取指定算子。
- 修改算子信息。
- 删除没有关联记录的算子。
- 查询不存在的算子。

## 13.2 Kernel 知识测试

- 成功创建 Kernel。
- 创建时检查算子是否存在。
- 获取 Kernel 列表。
- 根据算子 ID 筛选。
- 根据编程语言筛选。
- 获取指定 Kernel。
- 修改 Kernel。
- 删除 Kernel。
- 检查关联关系。

## 13.3 硬件知识测试

- 创建硬件记录。
- 获取硬件列表。
- 根据关键词筛选。
- 获取指定硬件。
- 修改硬件信息。
- 删除没有关联记录的硬件。

## 13.4 优化经验测试

- 创建优化经验。
- 检查关联算子是否存在。
- 检查关联 Kernel 和硬件是否有效。
- 获取优化经验列表。
- 根据算子和硬件筛选。
- 修改和删除优化经验。

## 13.5 失败案例测试

- 创建失败案例。
- 检查失败阶段是否合法。
- 获取失败案例列表。
- 根据失败阶段筛选。
- 根据解决状态筛选。
- 修改失败原因和解决方法。
- 更新解决状态。

## 13.6 统一检索测试

- 根据关键词检索。
- 根据知识类型检索。
- 根据算子 ID 检索。
- 根据硬件 ID 检索。
- 根据编程语言检索。
- 根据失败阶段检索。
- 测试分页功能。
- 测试多种筛选条件组合。

## 13.7 集成测试

至少验证以下完整流程：

1. 创建一个算子。
2. 为该算子创建一个 Kernel。
3. 创建一个硬件记录。
4. 将 Kernel 关联到该硬件。
5. 创建一条优化经验。
6. 创建一条失败案例。
7. 使用统一检索接口查询相关知识。
8. 修改其中一条知识记录。
9. 检查数据库持久化是否正常。
10. 重启后端后再次查询，确认数据仍然存在。

---

# 14. Phase 2 与 Phase 3 的关系

第二阶段知识库不仅用于人工录入和查看数据，还需要为第三阶段的 Agent 提供知识检索能力。

第二阶段主要完成：

- 五类知识的结构化定义。
- 知识数据的增删改查。
- 知识之间的关联管理。
- 基于 SQLite 的数据持久化。
- 基于关键词和条件的知识检索。
- 前端知识库管理和可视化。

第三阶段将进一步使用这些能力：

1. 用户提交算子生成任务。
2. Agent 分析算子需求。
3. Agent 根据算子和硬件条件检索相关知识。
4. Agent 将检索结果作为 Kernel 生成的参考。
5. 生成的 Kernel 进入编译和执行流程。
6. 系统进行正确性和真实性能测试。
7. 将验证通过的 Kernel、优化经验和失败案例写回知识库。

因此，第二阶段的重点是建立可靠、可查询、可复用的知识基础，而不是提前实现完整的 LLM 自动生成和 GPU 优化流程。

---

# 15. 当前阶段实现范围

为了控制第二阶段的开发复杂度，建议按照以下顺序实现：

| 优先级 | 工作内容 | 阶段要求 |
|---|---|---|
| P0 | 五类知识的数据模型 | 必须完成 |
| P0 | SQLite 数据持久化 | 必须完成 |
| P0 | 五类知识的基本 CRUD | 必须完成 |
| P0 | 知识之间的关联校验 | 必须完成 |
| P1 | 统一知识检索 API | 必须完成 |
| P1 | 前端知识管理页面 | 必须完成 |
| P1 | 知识库集成测试 | 必须完成 |
| P2 | 更复杂的检索排序 | 可以后续扩展 |
| P2 | 向量数据库和语义检索 | 不作为当前阶段必需内容 |
| P2 | Agent 自动写入知识库 | 留给第三阶段集成 |

**本阶段验收标准：**

用户能够通过前端创建、查看、修改和删除五类知识；后端能够将知识持久化到 SQLite；不同知识之间能够建立有效关联；统一检索接口能够根据关键词和结构化条件返回结果；重启后端后数据仍然存在。

以上功能完成后，即可认为第二阶段知识库的基础管理与检索功能达到验收要求。
