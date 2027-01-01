# Phase 2：Knowledge Base Design

## 1. 阶段目标

第二阶段的主要目标是构建一个面向 GPU 算子自动生成与优化的结构化知识库。

第一阶段已经完成基础任务管理、Mock Generator、受控模拟执行、正确性评估、模拟性能记录和 SQLite 持久化。

第二阶段将在第一阶段的基础上增加知识管理能力，为第三阶段接入真实 LLM 和 GPU Kernel 执行环境提供知识支持。

本阶段重点不是实现真实 LLM 生成，也不是实现真实 GPU 执行，而是建立统一、可管理、可查询、可扩展的知识体系。

## 2. 知识库组成

知识库包含五种核心知识类型。

### 2.1 Operator Knowledge

算子知识描述一个算子需要完成什么计算。

例如：

- Vector Add
- Matrix Multiplication
- Softmax
- Layer Normalization
- Attention

主要保存：

- 算子名称
- 算子类别
- 数学公式
- 输入张量
- 输出张量
- 支持的数据类型
- 参考实现

Operator 表示计算任务本身，不代表具体的 GPU 实现方式。

### 2.2 Kernel Knowledge

Kernel 知识描述某个算子具体如何实现。

主要保存：

- Kernel 名称
- 关联的 Operator
- 编程语言
- Kernel 源代码
- 支持的数据类型
- 支持的输入规模
- Launch Configuration
- 关联硬件
- 正确性验证状态
- 性能测试信息

一个 Operator 可以对应多个 Kernel。

例如，MatMul 可以存在普通实现、Tiling 实现和其他优化实现。

### 2.3 Hardware Knowledge

硬件知识描述 Kernel 运行所依赖的计算设备和软件环境。

主要保存：

- 厂商
- 设备型号
- 设备类型
- 硬件架构
- 显存容量
- Compute Capability
- CUDA、Driver、Framework 等软件环境
- 参数来源

硬件规格信息和实际测试信息必须区分。

官方规格不等于本项目已经完成实测。

### 2.4 Optimization Experience

优化经验描述某种优化方法、适用条件和实验结果。

主要保存：

- 关联 Operator
- 关联 Kernel
- 关联 Hardware
- 优化方法
- 适用条件
- 优化前指标
- 优化后指标
- 结论
- 实验依据

例如：

某种 Tiling 策略在特定矩阵规模和硬件环境下改善了 MatMul 的执行性能。

如果没有真实实验数据，不得填写虚构的性能提升结果。

### 2.5 Failure Case

失败案例记录 Kernel 开发过程中出现的问题。

主要保存：

- 关联 Operator
- 关联 Kernel
- 关联 Hardware
- 失败阶段
- 错误代码
- 错误信息
- 发生时的输入和环境
- 可能原因
- 解决方法
- 是否已经解决

失败案例可以用于后续 LLM 生成和优化时的错误规避。

## 3. 知识之间的关联

整体关系：

Operator 1 --- N Kernel

Kernel N --- M Hardware

Optimization Experience 可以关联 Operator、Kernel 和 Hardware。

Failure Case 可以关联 Operator、Kernel 和 Hardware。

关联关系必须通过稳定的 ID 建立，不应仅依赖名称匹配。

## 4. 统一数据契约

所有知识模型统一定义在：

`contracts/knowledge.py`

其他模块必须从该文件导入模型。

不得在各自的业务模块中重新定义同名数据结构。

核心模型：
- KnowledgeBase
- KnowledgeCreateBase
- KnowledgeUpdateBase
- OperatorKnowledgeCreate
- OperatorKnowledgeUpdate
- OperatorKnowledge
- KernelKnowledgeCreate
- KernelKnowledgeUpdate
- KernelKnowledge
- HardwareKnowledgeCreate
- HardwareKnowledgeUpdate
- HardwareKnowledge
- OptimizationExperienceCreate
- OptimizationExperienceUpdate
- OptimizationExperience
- FailureCaseCreate
- FailureCaseUpdate
- FailureCase
- KnowledgeStatus
- KnowledgeFailureStage
- KnowledgeSearchQuery
- KnowledgeListResponse

新增字段或修改字段时，必须先与项目负责人沟通，并同步修改 API 文档和测试。

## 5. 知识验证状态

所有知识记录统一使用以下验证状态：

| 状态 | 含义 |
|---|---|
| unverified | 尚未验证 |
| mock_verified | 仅通过模拟逻辑验证 |
| correctness_verified | 已通过正确性验证 |
| performance_verified | 已通过正确性和真实性能验证 |

不能将模拟结果标记为真实 GPU 性能验证结果。

## 6. 数据库存储原则

第二阶段继续使用第一阶段的 SQLite。

不单独创建第二套数据库。

知识库数据应与现有任务数据共存，并且不能破坏已有任务记录。

建议建立以下数据表：

- operators
- kernels
- hardware
- optimization_experiences
- failure_cases
- kernel_hardware

所有表均应包含必要的 ID、创建时间和更新时间。

Kernel 与 Hardware 使用关联表保存多对多关系。

具体数据库实现由 Storage 模块负责。

## 7. Backend 设计原则

Backend 负责：

1. 接收知识库 API 请求。
2. 校验请求数据。
3. 调用 Knowledge Manager。
4. 返回统一的 JSON 响应。

Knowledge Manager 负责协调知识库业务逻辑。

Repository 负责实际数据库读写。

业务逻辑不得直接散落在 API 路由中。

## 8. 知识检索

第二阶段先实现结构化和关键词检索。

支持：

- 根据名称查询。
- 根据关键词查询。
- 根据标签查询。
- 根据 Operator ID 查询关联 Kernel。
- 根据 Hardware ID 查询关联 Kernel。
- 查询优化经验。
- 查询失败案例。

本阶段暂不强制引入向量数据库。

后续第三阶段可以在现有检索接口上增加语义检索能力。

## 9. 与第三阶段的关系

第三阶段的目标是接入真实 LLM 和 GPU。

知识库将为第三阶段提供：

1. 算子定义和计算语义。
2. 历史 Kernel 实现。
3. 硬件环境信息。
4. 已验证的优化经验。
5. 历史失败案例。

未来的工作流程：

用户提交算子任务

→ 查询 Operator Knowledge

→ 检索相关 Kernel

→ 查询 Hardware Knowledge

→ 检索 Optimization Experience 和 Failure Case

→ LLM 生成 Kernel

→ GPU 编译和执行

→ 正确性验证和性能测试

→ 将新的验证结果写回知识库。

因此，第二阶段的数据结构必须考虑第三阶段的使用需求。

## 10. 第二阶段暂不实现的功能

本阶段暂不要求：

- 真实 LLM API 调用。
- 真实 GPU Kernel 生成。
- 真实 GPU 编译和执行。
- 自动化多轮 Kernel 优化。
- 复杂 Agent 协作。
- 强制引入向量数据库。
- 大规模自动知识抽取。

本阶段首先保证知识能够正确录入、保存、查询、修改、删除和展示。

## 11. Backend 与 Storage 的 Repository 接口约定

为便于 Backend 和 Storage 并行开发，KnowledgeManager 不直接依赖 SQLite，而是依赖 Repository 接口。storage/knowledge_repository.py 应实现以下方法：

```python
create_knowledge(knowledge_type: str, record: dict) -> dict

list_knowledge(
    knowledge_type: str,
    filters: dict,
    limit: int,
    offset: int
) -> tuple[list[dict], int]

get_knowledge(knowledge_type: str, record_id: str) -> dict | None

update_knowledge(
    knowledge_type: str,
    record_id: str,
    updates: dict
) -> dict | None

delete_knowledge(knowledge_type: str, record_id: str) -> bool

has_references(knowledge_type: str, record_id: str) -> bool

search_knowledge(
    query: KnowledgeSearchQuery
) -> tuple[list[dict], int]
```


接口约定：

1. knowledge_type 只能是 operator、kernel、hardware、experience、failure。
2. Repository 与 Manager 之间使用 JSON 兼容字典；枚举保存为字符串，时间保存为 ISO-8601 字符串。
3. create_knowledge 返回创建后的完整记录。
4. list_knowledge 返回当前页记录和满足条件的总数。
5. get_knowledge、update_knowledge 在记录不存在时返回 None。
6. delete_knowledge 返回是否实际删除。
7. has_references 检查会阻止删除的关联记录。
8. search_knowledge 支持混合类型；每条结果必须增加 type 字段。
9. Repository 不负责 HTTP 状态码、请求模型校验和业务错误消息。
10. 关联检查和删除操作应考虑 SQLite 外键约束，避免并发写入留下孤立关联。

如果 Storage 需要调整方法签名，必须先与项目负责人确认，再同步修改 Manager、测试和本文件。

## 12. 第二阶段 Kernel 验证字段的使用边界

第二阶段允许在知识记录中保存人工录入的 correctness_passed 和 performance_metrics，以支持知识整理、实验记录和前端展示。

但这些字段本身不代表系统已经完成真实编译、运行或 GPU 性能测试。新建记录的 validation_status 仍默认为 unverified，不能因为字段被填写就自动升级为 correctness_verified 或 performance_verified。

当 Kernel 代码或关键运行配置变化时，Manager 会将 validation_status 设回 unverified，并清除与旧实现对应的正确性和性能字段，避免把旧数据误认为新代码的验证结果。

第三阶段接入真实验证流程后，再将验证数据的权威写入权限收敛到受控测试流程，并记录可追溯的设备、软件环境和测量证据。
