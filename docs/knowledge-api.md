# Knowledge Base API 接口文档

## 1. 文档说明

### 1.1 文档目的

本文档定义 Kernel Agent Platform 第二阶段知识库模块的 API 接口规范。知识库统一管理算子、Kernel 实现、硬件信息、优化经验和失败案例，为后续 Kernel 生成、已有实现检索及优化决策提供结构化知识。

本文档中的请求字段和响应字段以 `contracts/knowledge.py` 为准。若接口文档与代码不一致，应先统一公共契约，再实现路由和业务逻辑。

### 1.2 设计原则

1. 所有知识数据统一通过后端 API 管理，前端不直接访问 SQLite。
2. 后端负责请求校验、业务规则、关联关系和数据库操作。
3. 新建记录时，`id`、`created_at` 和 `updated_at` 由后端生成。
4. 修改记录时，后端自动更新 `updated_at`。
5. 删除记录前检查关联数据，避免产生无效引用。
6. 每条知识具有明确的 `validation_status`，不得把模拟结果当作真实硬件验证结果。
7. API 数据结构与 `contracts/knowledge.py` 中的 Pydantic 模型保持一致。
8. 本阶段检索以 SQLite 结构化过滤和关键词匹配为主，不把向量数据库作为必要依赖。

### 1.3 知识库分类

| 类型 | API 类型标识 | 对应模型 | 说明 |
|---|---|---|---|
| 算子知识 | `operator` | `OperatorKnowledge` | 算子的计算定义、输入输出和参考实现 |
| Kernel 知识 | `kernel` | `KernelKnowledge` | 算子的具体代码、语言和启动配置 |
| 硬件知识 | `hardware` | `HardwareKnowledge` | GPU/NPU 型号、架构、内存和软件环境 |
| 优化经验 | `experience` | `OptimizationExperience` | 优化方法、适用条件和前后指标 |
| 失败案例 | `failure` | `FailureCase` | 生成、编译、执行、正确性或性能阶段的问题 |

---

## 2. 通用 API 约定

### 2.1 API 基础路径

所有知识库接口统一使用：

```text
/api/knowledge
```

### 2.2 请求和响应格式

- 请求和响应均使用 `application/json`。
- 字符编码为 UTF-8。
- 时间字段使用 ISO 8601 格式，建议统一使用 UTC 时间。
- 路径中的 `{record_id}` 表示对应知识记录的 ID。

### 2.3 通用列表响应

所有列表接口以及统一检索接口使用 `KnowledgeListResponse`：

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

| 字段 | 类型 | 说明 |
|---|---|---|
| `items` | `array[object]` | 当前页数据。分类列表中为对应类别的知识对象；统一检索中可以混合不同类别 |
| `total` | integer | 符合筛选条件的记录总数，不是当前页数量 |
| `limit` | integer | 本次请求的最大返回数量 |
| `offset` | integer | 本次请求的起始偏移量 |

`KnowledgeListResponse.items` 使用 `list[dict[str, Any]]`，是为了支持统一检索返回多种不同类型的知识对象。分类列表仍应返回对应的完整知识字段。

### 2.4 单条记录响应

创建、获取和修改成功时，直接返回对应的知识对象，不额外套一层 `data`：

- 算子：`OperatorKnowledge`
- Kernel：`KernelKnowledge`
- 硬件：`HardwareKnowledge`
- 优化经验：`OptimizationExperience`
- 失败案例：`FailureCase`

响应中包含客户端可写的知识字段，以及后端维护的 `id`、`validation_status`、`created_at` 和 `updated_at`。

### 2.5 删除响应

删除成功时返回 HTTP 200：

```json
{
  "message": "删除成功",
  "id": "被删除记录的ID"
}
```

### 2.6 HTTP 状态码

| 状态码 | 含义 | 使用场景 |
|---|---|---|
| 200 | OK | 查询、修改或删除成功 |
| 201 | Created | 创建知识记录成功 |
| 400 | Bad Request | 请求参数或业务条件不合法 |
| 404 | Not Found | 指定记录不存在 |
| 409 | Conflict | 存在关联记录或发生数据冲突 |
| 422 | Unprocessable Entity | 请求数据未通过 Pydantic 模型校验 |
| 500 | Internal Server Error | 后端发生未处理异常 |

### 2.7 验证状态

知识记录使用 `validation_status: KnowledgeStatus` 标记当前验证程度。

| 状态 | 标识 | 含义 |
|---|---|---|
| 未验证 | `unverified` | 已录入知识库，尚未验证 |
| 模拟验证 | `mock_verified` | 通过模拟流程验证，不代表真实硬件运行结果 |
| 正确性验证通过 | `correctness_verified` | 已通过真实正确性测试 |
| 性能验证通过 | `performance_verified` | 已完成正确性验证，并获得真实设备性能数据 |

约束：

- 新建记录默认使用 `unverified`。
- 不能仅凭模拟执行将记录标记为 `correctness_verified`。
- 不能仅凭模拟耗时将记录标记为 `performance_verified`。
- `performance_verified` 必须以正确性验证通过为前提。
- 知识内容或关键运行配置发生变化后，应重新评估原有验证结论。
- `validation_status` 属于后端维护的读取字段，不通过普通创建或修改请求直接设置。

### 2.8 创建、读取和修改模型

每种知识有三类模型：

- `*Create`：创建请求模型，只包含客户端提交的业务字段。
- `*`：读取模型，包含业务字段和后端生成的元数据。
- `*Update`：局部更新请求模型，所有可更新字段均可省略。

修改接口沿用仓库当前约定，使用 HTTP `PUT`，但其语义为**局部更新**：

1. 只修改请求中实际出现的字段。
2. 未出现的字段保持原值。
3. `id`、`created_at`、`updated_at` 和 `validation_status` 不接受客户端修改。
4. 对于创建模型中允许为 `null` 的字段，更新请求显式传入 `null` 表示清空该字段。
5. 对于创建模型中不允许为 `null` 的字段，更新请求显式传入 `null` 会校验失败。
6. 后端应使用 `model_dump(exclude_unset=True)` 提取更新内容；不要使用 `exclude_none=True`，否则会丢失“清空 nullable 字段”的操作。

例如，只修改算子描述：

```json
{
  "description": "两个输入向量逐元素相加"
}
```

若请求体为 `{}`，表示没有字段需要修改。后端可以返回原记录，也可以按项目约定拒绝空更新；建议拒绝并返回 400，避免无意义写入。

### 2.9 标签参数约定

为了兼容当前 API 文档，分类列表和统一检索接口使用可重复传入的单数参数 `tag`：

```http
GET /api/knowledge/operators?tag=elementwise&tag=vector
```

`KnowledgeSearchQuery` 中对应的 Python 字段名称为 `tags: list[str]`。路由层应将收到的多个 `tag` 值映射到 `tags`，再构造 `KnowledgeSearchQuery`。不要在文档中混用一个叫 `tag` 的单字符串模型字段和 `tags` 列表模型字段。

---

## 3. 算子知识 API

算子知识描述计算任务本身，包括计算含义、输入输出、支持的数据类型和参考实现。

基础路径：

```text
/api/knowledge/operators
```

### 3.1 创建算子知识

**请求**

```http
POST /api/knowledge/operators
```

**请求体示例**

```json
{
  "name": "vector_add",
  "description": "两个向量对应位置元素相加",
  "tags": ["elementwise", "vector"],
  "source": "manual",
  "category": "elementwise",
  "formula": "C[i] = A[i] + B[i]",
  "inputs": [
    {"name": "a", "shape": [1024], "dtype": "float32"},
    {"name": "b", "shape": [1024], "dtype": "float32"}
  ],
  "outputs": [
    {"name": "c", "shape": [1024], "dtype": "float32"}
  ],
  "supported_dtypes": ["float32"],
  "reference_implementation": "torch.add(a, b)"
}
```

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 算子名称 |
| `description` | string/null | 否 | 算子描述 |
| `tags` | array[string] | 否 | 标签，默认空列表 |
| `source` | string/null | 否 | 知识来源 |
| `category` | string | 否 | 算子类别，默认 `general` |
| `formula` | string/null | 否 | 数学计算公式 |
| `inputs` | array[TensorSpec] | 否 | 输入张量信息，默认空列表 |
| `outputs` | array[TensorSpec] | 否 | 输出张量信息，默认空列表 |
| `supported_dtypes` | array[string] | 否 | 支持的数据类型，默认 `["float32"]` |
| `reference_implementation` | string/null | 否 | 参考实现 |

`TensorSpec` 包含 `name`、`shape` 和 `dtype`：

| 字段 | 类型 | 说明 |
|---|---|---|
| `name` | string | 张量名称 |
| `shape` | array[integer] | 张量形状，默认空列表 |
| `dtype` | string | 数据类型，默认 `float32` |

成功响应：HTTP 201，返回 `OperatorKnowledge`。

### 3.2 获取算子列表

**请求**

```http
GET /api/knowledge/operators
```

**可选查询参数**

| 参数 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `keyword` | string | 无 | 按名称或描述进行关键词搜索 |
| `tag` | string，可重复 | 无 | 按标签筛选；多个值按项目约定组合筛选 |
| `limit` | integer | 20 | 每页数量，范围 1–100 |
| `offset` | integer | 0 | 分页偏移量，最小为 0 |

示例：

```http
GET /api/knowledge/operators?keyword=vector&tag=elementwise&limit=20&offset=0
```

成功响应：HTTP 200，返回 `KnowledgeListResponse`，其中 `items` 为算子知识对象。

### 3.3 获取单个算子

```http
GET /api/knowledge/operators/{operator_id}
```

返回指定算子的完整 `OperatorKnowledge`。记录不存在时返回 404。

### 3.4 修改算子知识

```http
PUT /api/knowledge/operators/{operator_id}
```

请求体使用 `OperatorKnowledgeUpdate`。可更新字段：

`name`、`description`、`tags`、`source`、`category`、`formula`、`inputs`、`outputs`、`supported_dtypes`、`reference_implementation`。

只提交需要修改的字段。`description`、`formula` 和 `reference_implementation` 可以显式传入 `null` 清空；`name`、`tags`、`category`、`inputs`、`outputs` 和 `supported_dtypes` 不允许显式传入 `null`。

成功响应：HTTP 200，返回修改后的 `OperatorKnowledge`。

### 3.5 删除算子知识

```http
DELETE /api/knowledge/operators/{operator_id}
```

如果算子仍被 Kernel、优化经验或失败案例引用，默认返回 409，不允许直接删除。成功时返回通用删除响应。

---

## 4. Kernel 知识 API

Kernel 知识保存算子的具体实现。一个算子可以对应多个 Kernel，不同 Kernel 可以采用不同语言、优化策略和硬件配置。

基础路径：

```text
/api/knowledge/kernels
```

### 4.1 创建 Kernel 知识

**请求**

```http
POST /api/knowledge/kernels
```

**请求体示例**

```json
{
  "name": "vector_add_triton",
  "description": "使用 Triton 实现的向量加法 Kernel",
  "tags": ["triton", "elementwise"],
  "source": "manual",
  "operator_id": "operator_001",
  "language": "triton",
  "code": "@triton.jit\ndef vector_add_kernel(...):\n    ...",
  "framework": "triton",
  "supported_dtypes": ["float32"],
  "supported_shapes": [[1024]],
  "launch_config": {"block_size": 1024, "num_warps": 4},
  "hardware_ids": [],
  "correctness_passed": null,
  "performance_metrics": {}
}
```

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | Kernel 名称 |
| `description` | string/null | 否 | Kernel 描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string/null | 否 | 来源 |
| `operator_id` | string | 是 | 关联算子 ID，必须存在 |
| `language` | string | 否 | 编程语言，默认 `triton` |
| `code` | string | 是 | Kernel 源代码 |
| `framework` | string/null | 否 | 所属框架 |
| `supported_dtypes` | array[string] | 否 | 支持的数据类型，默认 `["float32"]` |
| `supported_shapes` | array[array[integer]] | 否 | 支持的张量形状 |
| `launch_config` | object | 否 | Kernel 启动配置 |
| `hardware_ids` | array[string] | 否 | 适用硬件 ID 列表 |
| `correctness_passed` | boolean/null | 否 | 是否通过正确性测试；`null` 表示尚未测试 |
| `performance_metrics` | object | 否 | 性能指标，默认空对象 |

仅保存代码不代表代码已经成功编译、执行或通过测试。`hardware_ids` 中的每个 ID 必须关联已有硬件记录。

成功响应：HTTP 201，返回 `KernelKnowledge`。

### 4.2 获取 Kernel 列表

```http
GET /api/knowledge/kernels
```

可选查询参数：

| 参数 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `keyword` | string | 无 | 按名称或描述搜索 |
| `operator_id` | string | 无 | 按算子筛选 |
| `hardware_id` | string | 无 | 按硬件筛选 |
| `language` | string | 无 | 按编程语言筛选 |
| `tag` | string，可重复 | 无 | 按标签筛选 |
| `limit` | integer | 20 | 每页数量，范围 1–100 |
| `offset` | integer | 0 | 分页偏移量 |

示例：

```http
GET /api/knowledge/kernels?operator_id=operator_001&language=triton
```

成功响应：HTTP 200，返回 `KnowledgeListResponse`，其中 `items` 为 Kernel 知识对象。

### 4.3 获取单个 Kernel

```http
GET /api/knowledge/kernels/{kernel_id}
```

返回完整 `KernelKnowledge`，包括代码、支持的数据类型、硬件关联和启动配置。

### 4.4 修改 Kernel

```http
PUT /api/knowledge/kernels/{kernel_id}
```

请求体使用 `KernelKnowledgeUpdate`。可更新字段：

`name`、`description`、`tags`、`source`、`operator_id`、`language`、`code`、`framework`、`supported_dtypes`、`supported_shapes`、`launch_config`、`hardware_ids`、`correctness_passed`、`performance_metrics`。

nullable 字段 `description`、`source`、`framework` 和 `correctness_passed` 可以显式传入 `null`。其余字段不允许显式传入 `null`。空列表和空对象可以用于清空对应集合或配置。

Kernel 代码或关键运行配置发生变化后，后端应将原有验证结论重新置为待确认状态，不能直接沿用旧的正确性和性能结论。

成功响应：HTTP 200，返回修改后的 `KernelKnowledge`。

### 4.5 删除 Kernel

```http
DELETE /api/knowledge/kernels/{kernel_id}
```

如果 Kernel 仍被优化经验或失败案例引用，默认返回 409。成功时返回通用删除响应。

---

## 5. 硬件知识 API

硬件知识描述 Kernel 的运行环境，例如 NVIDIA GPU、华为昇腾 NPU 等。

基础路径：

```text
/api/knowledge/hardware
```

### 5.1 创建硬件知识

**请求**

```http
POST /api/knowledge/hardware
```

**请求体示例**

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

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 硬件名称 |
| `description` | string/null | 否 | 硬件描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string/null | 否 | 知识来源 |
| `vendor` | string | 是 | 厂商 |
| `model` | string | 是 | 硬件型号 |
| `device_type` | string | 否 | 设备类型，默认 `GPU` |
| `architecture` | string/null | 否 | 硬件架构 |
| `memory_capacity_gb` | number/null | 否 | 显存或设备内存容量，单位 GB，必须大于 0 |
| `compute_capability` | string/null | 否 | 计算能力信息 |
| `software_stack` | object | 否 | 软件环境，默认空对象 |
| `specification_source` | string/null | 否 | 硬件规格来源 |

未确认的硬件参数应明确标记为待确认，不应随意填写。

成功响应：HTTP 201，返回 `HardwareKnowledge`。

### 5.2 获取硬件列表

```http
GET /api/knowledge/hardware
```

可选查询参数：`keyword`、重复的 `tag`、`limit` 和 `offset`。其中 `keyword` 用于按名称、型号或描述搜索，分页参数规则与其他列表接口相同。

### 5.3 获取单个硬件

```http
GET /api/knowledge/hardware/{hardware_id}
```

返回完整 `HardwareKnowledge`。

### 5.4 修改硬件知识

```http
PUT /api/knowledge/hardware/{hardware_id}
```

请求体使用 `HardwareKnowledgeUpdate`。可更新字段：

`name`、`description`、`tags`、`source`、`vendor`、`model`、`device_type`、`architecture`、`memory_capacity_gb`、`compute_capability`、`software_stack`、`specification_source`。

`description`、`source`、`architecture`、`memory_capacity_gb`、`compute_capability` 和 `specification_source` 可以显式传入 `null`；其他字段不允许显式传入 `null`。`memory_capacity_gb` 若不为 `null`，必须大于 0。

### 5.5 删除硬件知识

```http
DELETE /api/knowledge/hardware/{hardware_id}
```

如果硬件仍被 Kernel、优化经验或失败案例引用，默认返回 409。

---

## 6. 优化经验 API

优化经验记录 Kernel 优化过程中使用的方法、适用条件、优化前后指标和结论。

基础路径：

```text
/api/knowledge/experiences
```

### 6.1 创建优化经验

**请求**

```http
POST /api/knowledge/experiences
```

**请求体示例**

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
  "before_metrics": {"latency_ms": null},
  "after_metrics": {"latency_ms": null},
  "conclusion": "采用连续内存访问方式可能改善访存效率，具体效果需要实际测试。",
  "evidence": "待补充真实实验记录"
}
```

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 优化经验名称 |
| `description` | string/null | 否 | 经验描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string/null | 否 | 来源 |
| `operator_id` | string | 是 | 关联算子 ID，必须存在 |
| `kernel_id` | string/null | 否 | 关联 Kernel ID |
| `hardware_id` | string/null | 否 | 关联硬件 ID |
| `optimization_method` | string | 是 | 优化方法 |
| `conditions` | object | 否 | 适用条件，默认空对象 |
| `before_metrics` | object | 否 | 优化前指标，默认空对象 |
| `after_metrics` | object | 否 | 优化后指标，默认空对象 |
| `conclusion` | string | 是 | 优化结论 |
| `evidence` | string/null | 否 | 实验依据或记录 |

`conditions`、`before_metrics` 和 `after_metrics` 均为 JSON 对象。没有真实性能测试时，不得虚构加速比或延迟数据。

成功响应：HTTP 201，返回 `OptimizationExperience`。

### 6.2 获取优化经验列表

```http
GET /api/knowledge/experiences
```

可选查询参数：`keyword`、`operator_id`、`kernel_id`、`hardware_id`、重复的 `tag`、`limit` 和 `offset`。

### 6.3 获取单条优化经验

```http
GET /api/knowledge/experiences/{experience_id}
```

### 6.4 修改优化经验

```http
PUT /api/knowledge/experiences/{experience_id}
```

请求体使用 `OptimizationExperienceUpdate`。可更新字段：

`name`、`description`、`tags`、`source`、`operator_id`、`kernel_id`、`hardware_id`、`optimization_method`、`conditions`、`before_metrics`、`after_metrics`、`conclusion`、`evidence`。

`description`、`source`、`kernel_id`、`hardware_id` 和 `evidence` 可以显式传入 `null`；其余字段不允许显式传入 `null`。

### 6.5 删除优化经验

```http
DELETE /api/knowledge/experiences/{experience_id}
```

删除成功后返回通用删除响应。

---

## 7. 失败案例 API

失败案例记录 Kernel 生成、编译、执行、正确性测试和性能测试中遇到的问题。

基础路径：

```text
/api/knowledge/failures
```

### 7.1 创建失败案例

**请求**

```http
POST /api/knowledge/failures
```

**请求体示例**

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

**字段说明**

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | string | 是 | 失败案例名称 |
| `description` | string/null | 否 | 案例描述 |
| `tags` | array[string] | 否 | 标签 |
| `source` | string/null | 否 | 来源 |
| `operator_id` | string/null | 否 | 关联算子 ID |
| `kernel_id` | string/null | 否 | 关联 Kernel ID |
| `hardware_id` | string/null | 否 | 关联硬件 ID |
| `failure_stage` | string | 否 | 失败阶段，默认 `other` |
| `error_code` | string/null | 否 | 错误代码 |
| `error_message` | string | 是 | 错误信息 |
| `context` | object | 否 | 失败发生时的上下文，默认空对象 |
| `possible_cause` | string/null | 否 | 可能原因 |
| `resolution` | string/null | 否 | 解决方法 |
| `resolved` | boolean | 否 | 是否已经解决，默认 `false` |

`failure_stage` 使用 `KnowledgeFailureStage`，允许值如下：

| 阶段 | 标识 |
|---|---|
| 代码生成 | `generation` |
| 代码编译 | `compilation` |
| 代码执行 | `execution` |
| 正确性验证 | `correctness` |
| 性能测试 | `performance` |
| 其他 | `other` |

注意：这里的 `KnowledgeFailureStage` 与第一阶段任务流程中的 `contracts.common.FailureStage` 是两个不同枚举，不能混用。

成功响应：HTTP 201，返回 `FailureCase`。

### 7.2 获取失败案例列表

```http
GET /api/knowledge/failures
```

可选查询参数：

| 参数 | 类型 | 说明 |
|---|---|---|
| `keyword` | string | 按名称、描述或错误信息搜索 |
| `operator_id` | string | 按算子筛选 |
| `kernel_id` | string | 按 Kernel 筛选 |
| `hardware_id` | string | 按硬件筛选 |
| `failure_stage` | string | 按失败阶段筛选，取值见上表 |
| `resolved` | boolean | 按解决状态筛选 |
| `tag` | string，可重复 | 按标签筛选 |
| `limit` | integer | 每页数量，默认 20，范围 1–100 |
| `offset` | integer | 分页偏移量，默认 0 |

示例：

```http
GET /api/knowledge/failures?failure_stage=compilation&resolved=false
```

### 7.3 获取单个失败案例

```http
GET /api/knowledge/failures/{failure_id}
```

### 7.4 修改失败案例

```http
PUT /api/knowledge/failures/{failure_id}
```

请求体使用 `FailureCaseUpdate`。可更新字段：

`name`、`description`、`tags`、`source`、`operator_id`、`kernel_id`、`hardware_id`、`failure_stage`、`error_code`、`error_message`、`context`、`possible_cause`、`resolution`、`resolved`。

`description`、`source`、三个关联 ID、`error_code`、`possible_cause` 和 `resolution` 可以显式传入 `null`；`name`、`tags`、`failure_stage`、`error_message`、`context` 和 `resolved` 不允许显式传入 `null`。

示例：

```json
{
  "possible_cause": "已确认是张量类型不匹配",
  "resolution": "统一输入张量的数据类型",
  "resolved": true
}
```

### 7.5 删除失败案例

```http
DELETE /api/knowledge/failures/{failure_id}
```

删除成功后返回通用删除响应。

---

## 8. 统一知识检索 API

统一检索接口允许后续 Agent 根据关键词、知识类型、算子、硬件、语言、失败阶段和标签筛选知识。

**请求**

```http
GET /api/knowledge/search
```

### 8.1 查询参数

| URL 参数 | 类型 | 默认值 | 对应模型字段 | 说明 |
|---|---|---|---|---|
| `keyword` | string | null | `keyword` | 关键词 |
| `type` | string | `all` | `type` | 知识类型 |
| `operator_id` | string | null | `operator_id` | 算子 ID |
| `kernel_id` | string | null | `kernel_id` | Kernel ID |
| `hardware_id` | string | null | `hardware_id` | 硬件 ID |
| `language` | string | null | `language` | Kernel 编程语言 |
| `failure_stage` | string | null | `failure_stage` | 知识库失败阶段 |
| `resolved` | boolean | null | `resolved` | 失败案例解决状态 |
| `tag` | string，可重复 | 无 | `tags: list[str]` | 一个或多个标签 |
| `limit` | integer | 20 | `limit` | 返回数量，范围 1–100 |
| `offset` | integer | 0 | `offset` | 分页偏移量，最小为 0 |

`type` 允许值：`operator`、`kernel`、`hardware`、`experience`、`failure`、`all`。

### 8.2 请求示例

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

查询同时带有两个标签的知识：

```http
GET /api/knowledge/search?tag=triton&tag=elementwise
```

### 8.3 响应结构

成功响应：HTTP 200，使用 `KnowledgeListResponse`：

```json
{
  "items": [
    {
      "id": "kernel_001",
      "name": "vector_add_triton",
      "description": "Triton 向量加法实现",
      "tags": ["triton", "elementwise"],
      "validation_status": "unverified",
      "operator_id": "operator_001",
      "language": "triton",
      "type": "kernel"
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

说明：

- `type` 用于标识检索结果的知识类别；它是统一检索结果中的类型标识，不要求作为各类别基础知识模型的共同字段持久化。
- 不同类别的数据可以统一出现在 `items` 中。
- 每条检索结果至少应包含 `id`、`name`、`description` 和 `type`；还可以包含各知识类别的其他字段。
- 检索结果必须保留原始知识记录的 ID，方便 Agent 后续获取完整数据。

第一阶段检索实现以 SQLite 结构化查询和关键词匹配为主，不要求引入向量数据库。

---

## 9. 数据验证与关联规则

### 9.1 ID 规则

- 所有知识记录 ID 由后端生成，建议使用 UUID。
- 创建接口不允许客户端指定 `id`。
- 修改和删除时必须检查目标记录是否存在。
- 数据库应保证知识记录 ID 唯一。

### 9.2 关联规则

| 数据类型 | 关联对象 | 规则 |
|---|---|---|
| Kernel | Operator | 必须关联已有算子 |
| Kernel | Hardware | 可以关联多个已有硬件 |
| Optimization Experience | Operator | 必须关联已有算子 |
| Optimization Experience | Kernel | 可选；若提供则必须存在 |
| Optimization Experience | Hardware | 可选；若提供则必须存在 |
| Failure Case | Operator | 可选；若提供则必须存在 |
| Failure Case | Kernel | 可选；若提供则必须存在 |
| Failure Case | Hardware | 可选；若提供则必须存在 |

`KernelKnowledge.hardware_ids` 在 API 和 Pydantic 模型中表现为字符串 ID 列表；存储层可以使用 `knowledge_kernel_hardware` 关联表实现多对多关系。两种表达并不冲突。

### 9.3 验证状态规则

- 新建记录默认使用 `unverified`。
- 模拟流程完成后，可以使用 `mock_verified`。
- 真实正确性测试通过后，才可以使用 `correctness_verified`。
- 真实性能测试完成且正确性验证通过后，才可以使用 `performance_verified`。
- Kernel 代码或关键运行配置变化后，需要重新确认验证状态。
- 缺少真实实验数据时，不得将记录标记为真实性能验证通过。

### 9.4 删除规则

默认采用限制删除策略：

- 算子存在关联 Kernel、优化经验或失败案例时，不允许直接删除。
- Kernel 存在关联优化经验或失败案例时，不允许直接删除。
- 硬件存在关联 Kernel、优化经验或失败案例时，不允许直接删除。
- 删除失败时返回 HTTP 409，并说明关联关系。

---

## 10. 数据库设计约定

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

约定：

1. 每张知识表至少包含 `id`、`name`、`description`、`tags`、`source`、`validation_status`、`created_at` 和 `updated_at` 等通用字段。
2. `tags`、`inputs`、`outputs`、`launch_config`、`conditions` 和指标字典等复杂数据可以使用 JSON 序列化方式保存在 SQLite 中。
3. Kernel 与硬件之间可以通过关联表实现多对多关系。
4. 知识库表与原有任务表共存，不得破坏 Phase 1 的任务持久化功能。
5. 数据库表的创建和升级应由现有数据库初始化机制统一管理。

---

## 11. 后端模块职责约定

建议按以下职责组织代码：

```text
contracts/
├── __init__.py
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

### 11.1 `contracts/knowledge.py`

负责定义：

- `KnowledgeStatus` 和 `KnowledgeFailureStage`。
- 五类知识的 Create、Read 和 Update 模型。
- 通用基础字段和张量规格 `TensorSpec`。
- 统一检索参数 `KnowledgeSearchQuery`。
- 分页响应 `KnowledgeListResponse`。

注意：`KnowledgeFailureStage` 是知识库失败案例的阶段枚举；`contracts.common.FailureStage` 是第一阶段任务流水线的失败阶段枚举，二者不可互换。

### 11.2 `backend/knowledge_routes.py`

负责定义 FastAPI 路由、接收请求、校验参数、调用 KnowledgeManager 并返回响应。路由层不应直接编写 SQL。

### 11.3 `backend/knowledge_manager.py`

负责组织知识业务操作、调用 Service 或 Repository、检查关联关系、处理统一检索，以及执行创建、修改和删除规则。

建议统一提供以下方法：

```python
create(knowledge_type, data)
list(knowledge_type, filters)
get(knowledge_type, record_id)
update(knowledge_type, record_id, data)
delete(knowledge_type, record_id)
search(query)
```

`knowledge_type` 允许值：`operator`、`kernel`、`hardware`、`experience`、`failure`。

### 11.4 `storage/knowledge_repository.py`

负责与 SQLite 交互，包括插入、查询、更新、删除知识记录，以及执行关联关系查询。Repository 不负责处理 HTTP 请求。

### 11.5 `knowledge/retrieval.py`

负责关键词检索、结构化筛选、标签筛选和分页，返回适合后续 Agent 使用的检索结果。

---

## 12. 前端对接约定

前端通过 HTTP 请求调用后端 API，不直接访问数据库。基础地址示例：

```javascript
const API_BASE_URL = "http://127.0.0.1:8000";
```

获取算子列表示例：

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

创建算子示例：

```javascript
async function createOperator(operatorData) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators`,
        {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(operatorData)
        }
    );
    if (!response.ok) {
        throw new Error("创建算子失败");
    }
    return await response.json();
}
```

修改算子示例：

```javascript
async function updateOperator(operatorId, updateData) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators/${operatorId}`,
        {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(updateData)
        }
    );
    if (!response.ok) {
        throw new Error("修改算子失败");
    }
    return await response.json();
}
```

删除算子示例：

```javascript
async function deleteOperator(operatorId) {
    const response = await fetch(
        `${API_BASE_URL}/api/knowledge/operators/${operatorId}`,
        { method: "DELETE" }
    );
    if (!response.ok) {
        throw new Error("删除算子失败");
    }
    return await response.json();
}
```

注意：

- 前端应统一处理请求失败和后端错误信息。
- 前端页面应复用现有 `frontend/index.html`、`frontend/app.js` 和 `frontend/styles.css`，不要另建互不关联的前端入口。
- 后端 CORS 配置应允许本地前端访问，并允许 GET、POST、PUT、DELETE 等必要请求方法。

---

## 13. 测试要求

第二阶段知识库模块至少应覆盖以下测试：

### 13.1 算子知识

- 成功创建算子。
- 获取算子列表、单条算子。
- 根据关键词和标签筛选。
- 局部修改算子，检查未提交字段保持不变。
- 检查 nullable 字段可以清空，非 nullable 字段拒绝显式 null。
- 删除无关联算子；存在关联时检查 409。

### 13.2 Kernel 知识

- 成功创建 Kernel，并检查算子关联是否存在。
- 获取列表和单条 Kernel。
- 根据算子、硬件、语言和标签筛选。
- 修改代码、启动配置和硬件关联。
- 检查更新后验证状态按业务规则重新确认。
- 删除 Kernel，并检查关联限制。

### 13.3 硬件知识

- 创建、获取、修改和删除硬件记录。
- 根据关键词和标签筛选。
- 检查内存容量必须为正数或 null。
- 检查有引用的硬件不能直接删除。

### 13.4 优化经验

- 创建优化经验，并检查关联算子、Kernel 和硬件。
- 获取列表和单条经验。
- 根据算子、Kernel、硬件和标签筛选。
- 修改和删除优化经验。

### 13.5 失败案例

- 创建失败案例。
- 检查 `failure_stage` 只能使用 `KnowledgeFailureStage` 的枚举值。
- 获取列表和单条案例。
- 根据失败阶段、关联 ID、标签和 `resolved` 筛选。
- 修改失败原因、解决方法和解决状态。

### 13.6 统一检索

- 根据关键词和知识类型检索。
- 根据算子 ID、Kernel ID、硬件 ID 和语言检索。
- 根据失败阶段和解决状态检索。
- 检查重复 `tag` 参数正确映射到 `KnowledgeSearchQuery.tags`。
- 检查多条件组合和分页。
- 检查混合类型检索结果仍保留 `id`、`name`、`description` 和 `type`。

### 13.7 集成测试

- 前端请求能够到达知识库 API。
- API 能够通过 Manager 调用存储层。
- 数据写入 SQLite 后能够正确读取。
- 服务重启后知识数据仍然存在。
- Phase 1 原有任务接口和任务持久化测试不受影响。

---

## 14. 第二阶段范围说明

当前阶段的重点是知识数据的结构化管理、持久化、关联、基础检索和前端展示。

当前阶段不要求：

- 接入真实大语言模型生成 Kernel。
- 执行任意生成代码。
- 在真实 GPU 上完成编译和性能测试。
- 建设向量数据库或复杂语义检索服务。
- 实现 Agent 自动写入和迭代优化闭环。

以上能力属于后续阶段的扩展方向。当前知识库中的模拟数据和状态必须明确标识，不能被描述为真实 GPU 实验结果。

本阶段验收标准：用户能够通过前端创建、查看、修改和删除五类知识；后端能够将知识持久化到 SQLite；不同知识之间能够建立有效关联；统一检索接口能够根据关键词和结构化条件返回结果；重启后端后数据仍然存在。
