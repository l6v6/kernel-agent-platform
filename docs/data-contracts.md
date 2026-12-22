# 模块数据契约说明

本文档说明 Kernel Agent Platform 各模块之间共享的数据结构、字段含义和使用约定。项目通过 `contracts/` 中的 Pydantic v2 模型统一数据格式，降低 backend、agent、executor、evaluator、storage 和 frontend 之间的集成成本。

当前数据契约同时覆盖第一阶段任务处理流程和第二阶段知识库管理功能。

---

## 1. 数据契约与共享模型

### 1.1 什么是数据契约

数据契约（Data Contract）用于规定不同模块之间传递的数据结构和接口规范，主要包括：

- 数据包含哪些字段；
- 每个字段的数据类型；
- 哪些字段是必填项；
- 字段的具体含义；
- 模块之间如何传递数据；
- 数据不符合要求时如何处理。

本项目包含 backend、agent、executor、evaluator、storage、knowledge 和 frontend 等模块。不同模块需要交换任务信息、代码生成结果、执行结果、评估结果以及知识库记录。如果每个模块自行定义数据格式，容易出现字段名称和数据类型不一致的问题。因此，所有跨模块共享的数据结构应优先在 `contracts/` 中定义。

### 1.2 为什么使用 Pydantic

项目使用 Pydantic v2 定义共享数据模型。Pydantic 可以根据模型字段检查输入数据，并支持模型与 Python 字典、JSON 之间的转换。

例如：

```python
from pydantic import BaseModel

class Example(BaseModel):
    name: str
    age: int

example = Example(name="test", age=18)
```

如果传入的数据不符合字段类型或约束，Pydantic 会产生校验错误。

本项目使用 Pydantic 的原因：

- **统一数据格式：** 不同模块使用相同模型，避免重复定义。
- **自动数据校验：** 检查字段类型、必填项和取值约束。
- **提高可读性：** 可以通过模型直接了解模块输入和输出。
- **方便模块集成：** 上游模块返回的模型可以传递给下游模块。
- **方便 API 处理：** 模型可以转换为字典和 JSON，便于 FastAPI 接收和响应。

Pydantic 负责数据结构定义、校验和序列化，不负责任务调度、算子生成、算子执行或数据库存储；这些功能由对应业务模块完成。

### 1.3 共享模型的存放位置

所有模块共同使用的数据模型统一放在项目根目录的 `contracts/` 文件夹中。

```text
kernel-agent-platform/
├── contracts/
│   ├── __init__.py
│   ├── common.py
│   ├── task.py
│   ├── results.py
│   └── knowledge.py
├── backend/
├── agent/
├── executor/
├── evaluator/
├── knowledge/
├── storage/
├── frontend/
└── tests/
```

各文件职责：

| 文件 | 职责 |
|---|---|
| `__init__.py` | 汇总导出共享模型，方便其他模块统一导入 |
| `common.py` | 定义基础模型、错误信息、任务状态和第一阶段任务失败阶段 |
| `task.py` | 定义任务创建请求、正式任务和测试用例 |
| `results.py` | 定义代码生成结果、执行结果、正确性评估结果、性能评估结果和统一任务结果 |
| `knowledge.py` | 定义第二阶段五类知识模型、验证状态、知识库失败阶段、更新请求模型和统一检索模型 |

`contracts/` 属于系统公共数据层，不应依赖某个具体业务模块。

### 1.4 统一基础模型 ContractModel

所有共享模型继承 `ContractModel`。当前项目的 `ContractModel` 定义在 `contracts/common.py` 中：

```python
from pydantic import BaseModel, ConfigDict

class ContractModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
    )
```

其中：

- `BaseModel`：Pydantic 提供的基础模型类。
- `ConfigDict`：用于设置模型行为。
- `extra="forbid"`：不允许输入模型中没有定义的额外字段。
- `validate_assignment=True`：修改模型属性时也执行数据校验。

所有公共模型应继承该类，以保持统一的校验规则。

### 1.5 本项目使用的 Pydantic 功能

| 功能 | 作用 | 项目中的用途 |
|---|---|---|
| `BaseModel` | 定义数据模型 | 定义 Task、TestCase 和知识库对象 |
| `Field` | 设置字段约束和默认值 | 设置必填项、字符串长度和数值范围 |
| `field_validator` | 对单个字段进行自定义校验 | 检查任务张量 shape 中的维度 |
| `model_validator` | 对整个模型进行联合校验 | 检查生成结果字段关系、更新请求中的显式 null |
| `ConfigDict` | 设置模型行为 | 禁止额外字段、开启赋值校验 |
| `Enum` | 定义固定选项 | 统一任务状态、知识验证状态和失败阶段 |
| `model_dump()` | 将模型转换为 Python 字典 | 用于业务处理和持久化前转换 |
| `model_dump_json()` | 将模型转换为 JSON 字符串 | 用于 JSON 序列化 |

项目使用 Python 3.11 和 Pydantic v2，应使用 `field_validator`、`model_validator` 等 v2 风格接口，不使用 Pydantic v1 的 `validator` 和 `root_validator` 写法。

### 1.6 共享模型与业务模块的关系

共享模型只负责定义数据格式，不负责实现业务逻辑。例如：

```python
from contracts import Task, GenerationResult

def generate(task: Task) -> GenerationResult:
    ...
```

`Task` 规定生成模块接收什么数据，`GenerationResult` 规定生成模块返回什么数据，而 `generate()` 才是真正执行代码生成业务逻辑的函数。

第二阶段知识库模块也采用相同原则：`OperatorKnowledgeCreate` 规定创建请求的数据格式，具体创建、查询和保存行为由 backend 和 storage 实现。

### 1.7 数据模型修改原则

共享模型是各模块共同遵守的接口约定，不能由某个组员随意修改。需要增加或修改字段时，应遵循以下步骤：

1. 提出修改原因和使用场景。
2. 检查修改是否影响其他模块。
3. 与项目负责人及相关模块开发人员讨论。
4. 统一修改 `contracts/` 中的模型。
5. 同步修改 `docs/data-contracts.md`、`docs/knowledge-api.md` 等相关文档。
6. 修改相关模块和单元测试。
7. 通过集成测试后再合并。

---

## 2. 通用数据约定

### 2.1 模型传递和序列化

模块之间传递时优先使用 Pydantic 模型对象；通过 HTTP API 或保存为 JSON 时，使用模型的 JSON 序列化结果。数据库存储复杂字段时，可以将字典和列表序列化为 JSON。

### 2.2 通用错误信息 ErrorInfo

错误信息统一采用以下结构：

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `code` | `str` | 是 | 错误代码 |
| `message` | `str` | 是 | 错误描述 |

示例：

```json
{
  "code": "GENERATION_ERROR",
  "message": "Mock generation failed"
}
```

建议错误代码：

| 错误代码 | 含义 |
|---|---|
| `INVALID_TASK` | 任务数据不合法 |
| `GENERATION_ERROR` | 算子代码生成失败 |
| `EXECUTION_ERROR` | 执行过程失败 |
| `EVALUATION_ERROR` | 正确性评估失败 |
| `TASK_NOT_FOUND` | 找不到指定任务 |
| `INTERNAL_ERROR` | 未预期的内部错误 |

### 2.3 两类失败阶段枚举必须区分

项目中有两个含义不同的失败阶段枚举，不能使用同一个模型名。

**第一阶段任务流程：`contracts.common.FailureStage`**

| 枚举值 | 含义 |
|---|---|
| `generation_failed` | 代码生成阶段失败 |
| `execution_failed` | 算子执行阶段失败 |
| `evaluation_failed` | 正确性评估阶段失败 |

它与 `Task.failure_stage` 配合使用。任务失败时，`Task.status` 为 `failed`，`failure_stage` 表示具体失败环节。

**第二阶段知识库：`contracts.knowledge.KnowledgeFailureStage`**

| 枚举值 | 含义 |
|---|---|
| `generation` | 代码生成阶段 |
| `compilation` | 代码编译阶段 |
| `execution` | 代码执行阶段 |
| `correctness` | 正确性验证阶段 |
| `performance` | 性能测试阶段 |
| `other` | 其他阶段 |

它用于 `FailureCase.failure_stage` 和 `KnowledgeSearchQuery.failure_stage`。

不能把 `generation_failed` 传给知识库失败案例，也不能把 `compilation` 传给第一阶段任务的 `Task.failure_stage`。

---

## 3. 第一阶段任务数据 Task

### 3.1 TaskCreate：创建任务请求

前端向 backend 提交任务时，使用 `TaskCreate`。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `operator` | `str` | 是 | 算子名称 |
| `description` | `str \| None` | 否 | 任务描述 |
| `shape` | `list[int]` | 是 | 张量形状 |
| `dtype` | `str` | 否 | 数据类型，默认 `float32` |

第一阶段只支持 `vector_add` 算子和 `float32` 数据类型。

请求示例：

```json
{
  "operator": "vector_add",
  "description": "计算两个向量对应位置元素之和",
  "shape": [4],
  "dtype": "float32"
}
```

`shape` 中的每个维度必须是正整数。

### 3.2 Task：正式任务

backend 接收到创建请求后，生成唯一的 `task_id`，并创建正式任务。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `task_id` | `str` | 是 | 唯一任务编号 |
| `operator` | `str` | 是 | 算子名称 |
| `description` | `str \| None` | 否 | 任务描述 |
| `shape` | `list[int]` | 是 | 张量形状 |
| `dtype` | `str` | 是 | 数据类型 |
| `status` | `TaskStatus` | 是 | 当前任务状态 |
| `failure_stage` | `FailureStage \| None` | 否 | 第一阶段任务失败阶段 |
| `created_at` | `datetime` | 是 | 创建时间 |
| `updated_at` | `datetime` | 是 | 最近更新时间 |

正式任务示例：

```json
{
  "task_id": "task_001",
  "operator": "vector_add",
  "description": "计算两个向量对应位置元素之和",
  "shape": [4],
  "dtype": "float32",
  "status": "pending",
  "failure_stage": null,
  "created_at": "2026-11-20T10:00:00Z",
  "updated_at": "2026-11-20T10:00:00Z"
}
```

约定：

1. `task_id` 由 backend 创建，不由前端指定。
2. `status` 由 backend 和任务流程管理。
3. `failure_stage` 仅在任务失败时填写。
4. `shape` 中的每个维度必须是正整数。

### 3.3 TaskStatus：任务状态

| 状态 | 含义 |
|---|---|
| `pending` | 任务已创建，等待处理 |
| `generating` | 正在生成算子代码 |
| `generated` | 算子代码已生成 |
| `running` | 正在执行算子 |
| `evaluating` | 正在进行正确性评估 |
| `completed` | 任务全部完成 |
| `failed` | 任务失败 |

失败阶段不是新的任务状态。任务失败时，`status` 统一为 `failed`，具体失败阶段通过 `failure_stage` 表示。

---

## 4. 第一阶段测试用例 TestCase

`TestCase` 用于描述执行算子时的输入数据、预期输出和误差容忍范围。backend 或任务编排流程负责准备测试用例，并将其交给 executor 和 evaluator。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `case_id` | `str` | 是 | 测试用例编号 |
| `inputs` | `dict[str, Any]` | 是 | 算子输入数据 |
| `expected_output` | `Any` | 是 | 预期输出 |
| `tolerance` | `float` | 否 | 浮点数误差容忍范围，默认 `0.0001` |

示例：

```json
{
  "case_id": "case_001",
  "inputs": {
    "a": [1, 2, 3, 4],
    "b": [5, 6, 7, 8]
  },
  "expected_output": [6, 8, 10, 12],
  "tolerance": 0.0001
}
```

第一阶段的 `vector_add` 测试用例使用两个向量作为输入。后续支持其他算子时，可以根据算子类型扩展输入结构。

---

## 5. 第一阶段代码生成结果 GenerationResult

所属模块：`agent/`

函数接口：

```python
generate(task: Task) -> GenerationResult
```

成功示例：

```json
{
  "success": true,
  "code": "def vector_add(a, b): return a + b",
  "language": "python",
  "error": null
}
```

失败示例：

```json
{
  "success": false,
  "code": null,
  "language": "python",
  "error": {
    "code": "GENERATION_ERROR",
    "message": "Mock generation failed"
  }
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `success` | `bool` | 是否生成成功 |
| `code` | `str \| None` | 生成的代码 |
| `language` | `str` | 代码语言 |
| `error` | `ErrorInfo \| None` | 错误信息 |

约定：

1. 生成成功时，`code` 必须存在，`error` 为 `None`。
2. 生成失败时，`code` 为 `None`，`error` 必须存在。
3. 第一阶段使用 Mock Generator 返回预先定义的代码。
4. 后续接入真实模型时，尽量保持该接口不变。

---

## 6. 第一阶段执行结果 ExecutionResult

所属模块：`executor/`

函数接口：

```python
run(
    task: Task,
    generation_result: GenerationResult,
    test_case: TestCase
) -> ExecutionResult
```

成功示例：

```json
{
  "success": true,
  "output": [6, 8, 10, 12],
  "error": null
}
```

失败示例：

```json
{
  "success": false,
  "output": null,
  "error": {
    "code": "EXECUTION_ERROR",
    "message": "Mock execution failed"
  }
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `success` | `bool` | 是否执行成功 |
| `output` | `Any` | 实际输出结果 |
| `error` | `ErrorInfo \| None` | 错误信息 |

约定：

1. 执行成功时，`output` 保存实际输出，`error` 为 `None`。
2. 执行失败时，`output` 为 `None`，`error` 必须存在。
3. 第一阶段使用受控 Mock Executor 返回模拟执行结果。
4. 第一阶段不执行任意生成代码。
5. 后续接入真实 GPU 执行环境时，尽量保持该接口不变。

---

## 7. 第一阶段正确性评估结果 EvaluationResult

所属模块：`evaluator/`

函数接口：

```python
evaluate(expected, actual, tolerance) -> EvaluationResult
```

示例：

```json
{
  "passed": true,
  "expected": [6, 8, 10, 12],
  "actual": [6, 8, 10, 12],
  "max_abs_error": 0.0,
  "tolerance": 0.0001,
  "message": "结果一致"
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `passed` | `bool` | 是否通过正确性检查 |
| `expected` | `Any` | 预期输出 |
| `actual` | `Any` | 实际输出 |
| `max_abs_error` | `float \| None` | 最大绝对误差 |
| `tolerance` | `float` | 误差容忍范围 |
| `message` | `str` | 评估说明 |

第一阶段评估规则：

1. 首先检查预期输出和实际输出的长度或形状是否一致。
2. 然后比较对应元素的绝对误差。
3. 所有元素的绝对误差均不超过 `tolerance` 时，判定为通过。
4. 如果执行失败，则不进入正常的正确性比较流程。

---

## 8. 第一阶段性能评估结果 BenchmarkResult

所属模块：`evaluator/`

函数接口：

```python
measure(...) -> BenchmarkResult
```

第一阶段仅记录模拟性能数据。

示例：

```json
{
  "latency_ms": 0.01,
  "is_simulated": true,
  "measurement_method": "mock",
  "note": "模拟记录，不代表真实 GPU 性能"
}
```

| 字段 | 类型 | 含义 |
|---|---|---|
| `latency_ms` | `float` | 延迟，单位为毫秒 |
| `is_simulated` | `bool` | 是否为模拟数据 |
| `measurement_method` | `str` | 测量方式 |
| `note` | `str \| None` | 补充说明 |

约定：

1. 第一阶段 `is_simulated` 必须为 `true`。
2. `measurement_method` 使用 `mock`。
3. 模拟延迟不能作为真实 GPU 性能数据。
4. 后续真实 GPU 阶段再增加设备型号、预热次数、测量次数和统计指标。

---

## 9. 第一阶段统一任务结果 TaskResult

`TaskResult` 用于汇总一个任务的完整执行结果。

| 字段 | 类型 | 含义 |
|---|---|---|
| `task` | `Task` | 任务基本信息 |
| `generation` | `GenerationResult \| None` | 代码生成结果 |
| `execution` | `ExecutionResult \| None` | 执行结果 |
| `evaluation` | `EvaluationResult \| None` | 正确性评估结果 |
| `benchmark` | `BenchmarkResult \| None` | 性能评估结果 |

约定：

- 如果任务在生成阶段失败，后续的 `execution`、`evaluation` 和 `benchmark` 可以为 `None`。
- 如果任务在执行阶段失败，`generation` 可以保留，`execution` 保存失败信息，后续结果可以为 `None`。
- 如果任务在正确性评估阶段失败，应保留已经产生的生成和执行结果。
- 任务失败时，应通过 `Task.status` 和 `Task.failure_stage` 表示失败状态。

---

## 10. 第一阶段 Mock 测试约定

Mock 用于第一阶段在没有真实模型 API 和真实 GPU 环境时，稳定地测试各模块。

约定：

1. 正式的 `Task` 模型中不包含 `mock_should_fail`。
2. Mock 成功和失败由测试代码控制。
3. 可以使用 pytest 的 `monkeypatch`、Mock 或 Stub 替换模块内部依赖。
4. 不要为了测试方便，在正式 API 请求和任务数据中加入仅供测试使用的字段。
5. 测试应覆盖成功、失败和异常输入等情况。

---

## 11. 第二阶段知识库公共模型

第二阶段通过 `contracts/knowledge.py` 统一定义五类知识模型。该文件只定义数据结构和校验规则，不负责 SQLite 操作、API 路由或业务调度。

### 11.1 公共知识字段 KnowledgeCreateBase

五类知识记录共享以下创建字段：

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `name` | `str` | 是 | 知识记录名称，至少 1 个字符 |
| `description` | `str \| None` | 否 | 描述信息 |
| `tags` | `list[str]` | 否 | 标签，默认空列表 |
| `source` | `str \| None` | 否 | 知识来源 |

读取模型 `KnowledgeBase` 在这些字段基础上增加：

| 字段 | 类型 | 含义 |
|---|---|---|
| `id` | `str` | 后端生成的唯一记录 ID |
| `validation_status` | `KnowledgeStatus` | 知识验证状态，默认 `unverified` |
| `created_at` | `datetime` | 创建时间，由后端生成 |
| `updated_at` | `datetime` | 最近更新时间，由后端生成 |

### 11.2 KnowledgeStatus：知识验证状态

| 状态 | 含义 |
|---|---|
| `unverified` | 只录入知识库，尚未验证 |
| `mock_verified` | 通过模拟流程验证，不代表真实硬件结果 |
| `correctness_verified` | 已通过真实正确性测试 |
| `performance_verified` | 已完成正确性验证，并获得真实性能测试结果 |

新建记录默认使用 `unverified`。普通创建和修改请求不应直接修改 `validation_status`，该字段由后端验证流程管理。

### 11.3 TensorSpec：张量规格

`TensorSpec` 描述算子输入或输出张量。

| 字段 | 类型 | 含义 |
|---|---|---|
| `name` | `str` | 张量名称 |
| `shape` | `list[int]` | 张量形状，默认空列表 |
| `dtype` | `str` | 数据类型，默认 `float32` |

### 11.4 OperatorKnowledge：算子知识

算子知识描述计算本身。对应模型：`OperatorKnowledgeCreate`、`OperatorKnowledgeUpdate`、`OperatorKnowledge`。

除公共知识字段外，算子字段如下：

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `category` | `str` | 否 | 算子类别，默认 `general` |
| `formula` | `str \| None` | 否 | 计算公式 |
| `inputs` | `list[TensorSpec]` | 否 | 输入张量，默认空列表 |
| `outputs` | `list[TensorSpec]` | 否 | 输出张量，默认空列表 |
| `supported_dtypes` | `list[str]` | 否 | 支持的数据类型，默认 `["float32"]` |
| `reference_implementation` | `str \| None` | 否 | 参考实现 |

示例：

```json
{
  "name": "vector_add",
  "description": "两个向量逐元素相加",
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

### 11.5 KernelKnowledge：Kernel 知识

Kernel 知识描述某个算子的具体实现。对应模型：`KernelKnowledgeCreate`、`KernelKnowledgeUpdate`、`KernelKnowledge`。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `operator_id` | `str` | 是 | 关联算子 ID |
| `language` | `str` | 否 | 实现语言，默认 `triton` |
| `code` | `str` | 是 | Kernel 源代码 |
| `framework` | `str \| None` | 否 | 所属框架 |
| `supported_dtypes` | `list[str]` | 否 | 支持的数据类型，默认 `["float32"]` |
| `supported_shapes` | `list[list[int]]` | 否 | 支持的张量形状，默认空列表 |
| `launch_config` | `dict[str, Any]` | 否 | Kernel 启动配置，默认空对象 |
| `hardware_ids` | `list[str]` | 否 | 适用硬件 ID，默认空列表 |
| `correctness_passed` | `bool \| None` | 否 | 正确性测试是否通过；`None` 表示尚未测试 |
| `performance_metrics` | `dict[str, Any]` | 否 | 性能指标，默认空对象 |

示例：

```json
{
  "name": "vector_add_triton",
  "description": "Triton 向量加法实现",
  "tags": ["triton", "elementwise"],
  "source": "manual",
  "operator_id": "operator_001",
  "language": "triton",
  "code": "@triton.jit\\ndef vector_add_kernel(...):\\n    ...",
  "framework": "triton",
  "supported_dtypes": ["float32"],
  "supported_shapes": [[1024]],
  "launch_config": {"block_size": 1024, "num_warps": 4},
  "hardware_ids": [],
  "correctness_passed": null,
  "performance_metrics": {}
}
```

`operator_id` 必须关联已有算子。`hardware_ids` 中的每个 ID 必须关联已有硬件。API 模型将 `hardware_ids` 表现为列表；数据库可以通过 `knowledge_kernel_hardware` 关联表保存多对多关系。

### 11.6 HardwareKnowledge：硬件知识

硬件知识描述 Kernel 的运行设备。对应模型：`HardwareKnowledgeCreate`、`HardwareKnowledgeUpdate`、`HardwareKnowledge`。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `vendor` | `str` | 是 | 厂商 |
| `model` | `str` | 是 | 硬件型号 |
| `device_type` | `str` | 否 | 设备类型，默认 `GPU` |
| `architecture` | `str \| None` | 否 | 硬件架构 |
| `memory_capacity_gb` | `float \| None` | 否 | 显存或设备内存容量，单位 GB，若提供必须大于 0 |
| `compute_capability` | `str \| None` | 否 | 计算能力信息 |
| `software_stack` | `dict[str, Any]` | 否 | 软件环境，默认空对象 |
| `specification_source` | `str \| None` | 否 | 规格信息来源 |

示例：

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
  "software_stack": {"cuda": "待确认", "driver": "待确认"},
  "specification_source": "官方产品规格资料"
}
```

### 11.7 OptimizationExperience：优化经验

优化经验记录优化方法、适用条件、前后指标和结论。对应模型：`OptimizationExperienceCreate`、`OptimizationExperienceUpdate`、`OptimizationExperience`。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `operator_id` | `str` | 是 | 关联算子 ID |
| `kernel_id` | `str \| None` | 否 | 关联 Kernel ID |
| `hardware_id` | `str \| None` | 否 | 关联硬件 ID |
| `optimization_method` | `str` | 是 | 优化方法 |
| `conditions` | `dict[str, Any]` | 否 | 适用条件，默认空对象 |
| `before_metrics` | `dict[str, Any]` | 否 | 优化前指标，默认空对象 |
| `after_metrics` | `dict[str, Any]` | 否 | 优化后指标，默认空对象 |
| `conclusion` | `str` | 是 | 优化结论 |
| `evidence` | `str \| None` | 否 | 实验依据或记录 |

示例：

```json
{
  "name": "vector_add 合并访存优化",
  "description": "记录向量加法访存优化经验",
  "tags": ["memory", "coalescing"],
  "source": "experiment",
  "operator_id": "operator_001",
  "kernel_id": "kernel_001",
  "hardware_id": "hardware_001",
  "optimization_method": "coalesced_memory_access",
  "conditions": {"dtype": "float32", "shape": [1024]},
  "before_metrics": {},
  "after_metrics": {},
  "conclusion": "需要通过真实测试确认优化效果",
  "evidence": "待补充真实实验记录"
}
```

`conditions` 和指标字段均为 JSON 对象，不是普通字符串。没有真实性能测试时，不应填写虚构的延迟或加速比。

### 11.8 FailureCase：失败案例

失败案例记录失败阶段、错误信息、上下文和解决状态。对应模型：`FailureCaseCreate`、`FailureCaseUpdate`、`FailureCase`。

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| `operator_id` | `str \| None` | 否 | 关联算子 ID |
| `kernel_id` | `str \| None` | 否 | 关联 Kernel ID |
| `hardware_id` | `str \| None` | 否 | 关联硬件 ID |
| `failure_stage` | `KnowledgeFailureStage` | 否 | 失败阶段，默认 `other` |
| `error_code` | `str \| None` | 否 | 错误代码 |
| `error_message` | `str` | 是 | 错误信息 |
| `context` | `dict[str, Any]` | 否 | 失败上下文，默认空对象 |
| `possible_cause` | `str \| None` | 否 | 可能原因 |
| `resolution` | `str \| None` | 否 | 解决方法 |
| `resolved` | `bool` | 否 | 是否解决，默认 `false` |

示例：

```json
{
  "name": "Kernel 编译失败案例",
  "description": "记录一次编译阶段错误",
  "tags": ["compilation", "triton"],
  "source": "experiment",
  "operator_id": "operator_001",
  "kernel_id": "kernel_001",
  "hardware_id": "hardware_001",
  "failure_stage": "compilation",
  "error_code": "COMPILE_ERROR",
  "error_message": "示例编译错误信息",
  "context": {"language": "triton", "dtype": "float32"},
  "possible_cause": "可能存在类型问题",
  "resolution": null,
  "resolved": false
}
```

### 11.9 五类知识模型的关系

| 知识类型 | 必须关联 | 可选关联 |
|---|---|---|
| Operator | 无 | 无 |
| Kernel | Operator | 多个 Hardware |
| Hardware | 无 | 被 Kernel、Experience、Failure 引用 |
| OptimizationExperience | Operator | Kernel、Hardware |
| FailureCase | 无 | Operator、Kernel、Hardware |

所有可选关联一旦提供，也必须引用已存在的有效记录。

---

## 12. 第二阶段更新模型与局部更新规则

### 12.1 为什么需要 Update 模型

创建请求和更新请求的数据要求不同。创建记录时，某些字段是必填的；局部更新时，客户端只需要提交本次修改的字段。因此，第二阶段为五类知识分别定义 Update 模型：

| 知识类型 | 创建模型 | 更新模型 | 读取模型 |
|---|---|---|---|
| 算子 | `OperatorKnowledgeCreate` | `OperatorKnowledgeUpdate` | `OperatorKnowledge` |
| Kernel | `KernelKnowledgeCreate` | `KernelKnowledgeUpdate` | `KernelKnowledge` |
| 硬件 | `HardwareKnowledgeCreate` | `HardwareKnowledgeUpdate` | `HardwareKnowledge` |
| 优化经验 | `OptimizationExperienceCreate` | `OptimizationExperienceUpdate` | `OptimizationExperience` |
| 失败案例 | `FailureCaseCreate` | `FailureCaseUpdate` | `FailureCase` |

### 12.2 局部更新的处理方式

Update 模型中的字段默认值为 `None`，表示字段可以不出现在请求中。业务层必须使用：

```python
update_data = update_model.model_dump(exclude_unset=True)
```

不要使用：

```python
update_data = update_model.model_dump(exclude_none=True)
```

原因：

- 字段未出现：表示保持数据库中的原值。
- nullable 字段显式传入 `null`：表示清空该字段。
- 非 nullable 字段显式传入 `null`：Pydantic 校验失败。

例如，清空算子的计算公式：

```python
update = OperatorKnowledgeUpdate(formula=None)
update_data = update.model_dump(exclude_unset=True)
# {"formula": None}
```

例如，只修改描述：

```python
update = OperatorKnowledgeUpdate(description="新的描述")
update_data = update.model_dump(exclude_unset=True)
# {"description": "新的描述"}
```

`id`、`created_at`、`updated_at` 和 `validation_status` 不属于普通 Update 请求可以修改的字段。后端更新时应自行维护 `updated_at`，并依据知识内容变化重新评估验证状态。

### 12.3 可显式清空的字段

以下字段在对应 Create 模型中允许为 `None`，因此 Update 请求可以显式传入 `null` 清空：

| Update 模型 | 可清空字段 |
|---|---|
| `OperatorKnowledgeUpdate` | `description`、`source`、`formula`、`reference_implementation` |
| `KernelKnowledgeUpdate` | `description`、`source`、`framework`、`correctness_passed` |
| `HardwareKnowledgeUpdate` | `description`、`source`、`architecture`、`memory_capacity_gb`、`compute_capability`、`specification_source` |
| `OptimizationExperienceUpdate` | `description`、`source`、`kernel_id`、`hardware_id`、`evidence` |
| `FailureCaseUpdate` | `description`、`source`、`operator_id`、`kernel_id`、`hardware_id`、`error_code`、`possible_cause`、`resolution` |

其他字段不允许显式传入 `null`。如需清空列表或对象，应传入空列表 `[]` 或空对象 `{}`，而不是 `null`。

---

## 13. 第二阶段统一检索模型

### 13.1 KnowledgeSearchQuery

`KnowledgeSearchQuery` 定义统一检索条件。

| 模型字段 | 类型 | 默认值 | 含义 |
|---|---|---|---|
| `keyword` | `str \| None` | `None` | 关键词 |
| `type` | Literal | `all` | 知识类型：`operator`、`kernel`、`hardware`、`experience`、`failure`、`all` |
| `operator_id` | `str \| None` | `None` | 算子 ID |
| `kernel_id` | `str \| None` | `None` | Kernel ID |
| `hardware_id` | `str \| None` | `None` | 硬件 ID |
| `language` | `str \| None` | `None` | Kernel 编程语言 |
| `failure_stage` | `KnowledgeFailureStage \| None` | `None` | 知识库失败阶段 |
| `resolved` | `bool \| None` | `None` | 失败案例解决状态 |
| `tags` | `list[str]` | 空列表 | 标签筛选条件 |
| `limit` | `int` | 20 | 每页数量，范围 1–100 |
| `offset` | `int` | 0 | 分页偏移量，最小为 0 |

HTTP API 使用重复的 `tag` 查询参数，例如 `?tag=triton&tag=elementwise`。FastAPI 路由需要将这些值转换为 `KnowledgeSearchQuery.tags` 列表。

### 13.2 KnowledgeListResponse

统一列表和检索响应使用 `KnowledgeListResponse`：

| 字段 | 类型 | 含义 |
|---|---|---|
| `items` | `list[dict[str, Any]]` | 当前页数据；统一检索允许混合知识类型 |
| `total` | `int` | 符合条件的记录总数，必须大于等于 0 |
| `limit` | `int` | 本次请求数量，范围 1–100 |
| `offset` | `int` | 分页偏移量，必须大于等于 0 |

分类列表的 `items` 放置对应类型的完整知识对象。统一检索的每个 item 至少包含 `id`、`name`、`description` 和 `type`，并可以包含该知识类型的其他字段。

---

## 14. contracts 包导出约定

常用公共模型可以从 `contracts` 统一导入：

```python
from contracts import (
    Task,
    TaskCreate,
    TaskResult,
    FailureStage,
    OperatorKnowledgeCreate,
    OperatorKnowledgeUpdate,
    OperatorKnowledge,
    KernelKnowledgeCreate,
    KernelKnowledgeUpdate,
    KernelKnowledge,
    HardwareKnowledgeCreate,
    HardwareKnowledgeUpdate,
    HardwareKnowledge,
    OptimizationExperienceCreate,
    OptimizationExperienceUpdate,
    OptimizationExperience,
    FailureCaseCreate,
    FailureCaseUpdate,
    FailureCase,
    KnowledgeSearchQuery,
    KnowledgeListResponse,
    KnowledgeStatus,
    KnowledgeFailureStage,
)
```

其中：

- `FailureStage` 从 `contracts.common` 导出，用于第一阶段任务流程。
- `KnowledgeFailureStage` 从 `contracts.knowledge` 导出，用于第二阶段知识库失败案例。
- 不要在 `contracts.knowledge` 中再次定义名为 `FailureStage` 的枚举，以免通过 `from contracts import FailureStage` 导入时出现歧义。

也可以直接从子模块导入：

```python
from contracts.knowledge import OperatorKnowledgeCreate
from contracts.common import FailureStage
```

---

## 15. 模块接口汇总

| 模块 | 函数或职责 | 输入 | 输出 |
|---|---|---|---|
| agent | `generate(task)` | `Task` | `GenerationResult` |
| executor | `run(task, generation_result, test_case)` | `Task`、`GenerationResult`、`TestCase` | `ExecutionResult` |
| evaluator | `evaluate(expected, actual, tolerance)` | 预期输出、实际输出、容差 | `EvaluationResult` |
| evaluator | `measure(...)` | 性能测量相关数据 | `BenchmarkResult` |
| backend | 任务编排流程 | 任务及各模块结果 | `TaskResult` |
| backend | 知识库 API 和业务管理 | Create、Update、Search 模型 | 知识对象或 `KnowledgeListResponse` |
| storage | 保存和读取任务 | `Task`、`TaskResult` | 持久化记录 |
| storage | 保存和读取知识 | 五类 Knowledge 模型 | 持久化记录 |
| knowledge | 知识检索与组织 | `KnowledgeSearchQuery` | 知识检索结果 |

共享模型只规定接口形态，业务方法的具体实现由对应模块负责。

---

## 16. 数据契约与代码的关系

项目开发时遵循以下顺序：

1. 首先确定数据字段和模块接口。
2. 在 `contracts/` 中使用 Pydantic 定义对应模型。
3. 各业务模块从 `contracts` 导入模型。
4. 各模块按照数据契约实现函数和 API。
5. 每个模块编写独立的单元测试。
6. 集成时检查上游输出能否直接传递给下游模块。
7. 如需修改共享模型，应同步更新文档、代码和测试。

数据契约文档是模块接口设计的依据，`contracts/` 中的 Python 代码则是这些约定的实际实现。
