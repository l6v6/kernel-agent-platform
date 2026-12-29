# Hardware Knowledge 数据来源与维护说明

本文档对应第二阶段组员 C 的交付物。硬件知识管理代码位于：

- `knowledge/hardware_service.py`
- `knowledge/hardware_catalog.py`
- `tests/test_hardware_service.py`

## 1. 数据范围

本阶段先维护项目目前涉及的两款 NVIDIA GPU：

| 型号 | 架构 | 显存 | CUDA Compute Capability | CUDA Cores |
|---|---|---:|---:|---:|
| GeForce RTX 4090 | Ada Lovelace | 24 GB GDDR6X | 8.9 | 16,384 |
| GeForce RTX 3090 | Ampere | 24 GB GDDR6X | 8.6 | 10,496 |

上述是厂商公开规格，不是实验室服务器的实时探测结果，也不代表项目已经在这些 GPU 上完成 Kernel 测试。

## 2. 官方数据来源

### 2.1 NVIDIA GeForce RTX 4090

- 官方产品规格页：[GeForce RTX 4090](https://www.nvidia.com/en-us/geforce/graphics-cards/40-series/rtx-4090.html)
- 官方页面列出的规格：Ada Lovelace 架构、24 GB GDDR6X 显存、16,384 个 CUDA Cores。
- Compute Capability：8.9，参考 NVIDIA CUDA GPU 列表。

### 2.2 NVIDIA GeForce RTX 3090

- 官方产品规格页：[GeForce RTX 3090 / 3090 Ti](https://www.nvidia.com/en-us/geforce/graphics-cards/30-series/rtx-3090-3090ti/)
- 官方页面列出的 RTX 3090 规格：Ampere 架构、24 GB GDDR6X 显存、10,496 个 CUDA Cores。
- Compute Capability：8.6，参考 NVIDIA CUDA GPU 列表。

### 2.3 Compute Capability 统一来源

- [NVIDIA CUDA GPU Compute Capability](https://developer.nvidia.com/cuda/gpus)

该页面按 GPU 型号列出 CUDA Compute Capability。目录中的 4090 和 3090 分别记录为 8.9 和 8.6。

## 3. 知识模型字段映射

硬件数据使用 `contracts.knowledge.HardwareKnowledgeCreate`，不在业务模块内重新定义 Pydantic 模型。

| HardwareKnowledge 字段 | 数据来源 / 维护方式 |
|---|---|
| `name` | 项目内可读名称，例如 NVIDIA GeForce RTX 4090 |
| `vendor` | 厂商，当前目录为 NVIDIA |
| `model` | 厂商型号，例如 GeForce RTX 4090 |
| `device_type` | 设备类型，GPU |
| `architecture` | 官方产品资料中的架构名称 |
| `memory_capacity_gb` | 官方显存容量，单位 GB |
| `compute_capability` | NVIDIA CUDA GPU 列表 |
| `software_stack` | 实际机器的软件版本，必须由服务器环境检查后填写；官方目录默认留空 |
| `specification_source` | 对应产品官方规格页 URL |
| `source` | 来源说明，例如 NVIDIA official product specification |
| `tags` | 厂商、设备类型、架构和用途标签 |

CUDA Cores、显存类型等当前共享模型没有独立字段，因此在目录记录的 `description` 中作为说明，不擅自扩展公共数据契约。

## 4. 官方规格与实际运行环境必须区分

硬件目录只回答“该型号官方规格是什么”，不能回答“当前某台服务器实际上装了什么软件”。

实际机器信息至少应单独核实：

- GPU 型号和数量；
- 驱动版本；
- CUDA Runtime / Toolkit 版本；
- PyTorch 版本及其 CUDA 构建版本；
- Triton 版本；
- 可用显存和设备可见性。

这些数据应在获得服务器访问权限后，从真实机器采集并记录到对应 Hardware Knowledge 的 `software_stack`。不得把目录里的默认空对象替换成猜测值。

## 5. 目录初始化

`knowledge.hardware_catalog` 提供：

- `get_hardware_catalog()`：返回经过共享模型校验的目录数据。
- `seed_hardware_catalog(service)`：将目录中不存在的型号写入知识库。

初始化逻辑以 `vendor + model` 作为自然键：

1. 已存在相同厂商和型号时跳过，不创建重复记录。
2. 不覆盖已有记录，避免覆盖实验室真实环境信息。
3. 新写入记录的验证状态保持 `unverified`。
4. 重复执行初始化不会产生重复记录。

目录初始化应由 Backend / 初始化脚本在数据库可用时显式调用；本模块不会在 import 时自动连接数据库或写入数据。

## 6. HardwareService 业务规则

| 方法 | 作用 | 规则 |
|---|---|---|
| `create(data)` | 新增硬件 | 使用 HardwareKnowledgeCreate；生成 ID 和时间；初始状态为 unverified |
| `get(id)` | 查询单条硬件 | 不存在时抛出 HardwareNotFoundError |
| `list(filters, limit, offset)` | 筛选和分页 | 只允许声明过的筛选字段 |
| `update(id, data)` | 局部更新 | 使用 exclude_unset；允许清空 nullable 字段；规格字段变化后重置为 unverified |
| `delete(id)` | 删除硬件 | 被 Kernel、Optimization Experience 或 Failure Case 引用时拒绝删除 |
| `find_by_vendor_model(vendor, model)` | 目录去重查询 | 按厂商和型号精确查找 |

Repository 依赖遵循 Storage 成员约定的以下方法：

```python
create_knowledge(knowledge_type, record)
list_knowledge(knowledge_type, filters, limit, offset)
get_knowledge(knowledge_type, record_id)
update_knowledge(knowledge_type, record_id, updates)
delete_knowledge(knowledge_type, record_id)
has_references(knowledge_type, record_id)
```

## 7. 测试范围

`tests/test_hardware_service.py` 使用内存 Repository 测试业务规则，不依赖实验室 GPU，也不声称完成了真实硬件检测。测试覆盖：

- 新增、查询、筛选、分页、局部更新和删除；
- nullable 字段显式清空与非 nullable 字段校验；
- 必填文本空白校验；
- 规格字段更新后验证状态重置；
- 被 Kernel、Experience 或 Failure 引用时禁止删除；
- RTX 4090 / RTX 3090 目录字段；
- 重复初始化不产生重复记录；
- 初始化不覆盖已有的软件环境信息。

与真实 SQLite 的集成测试由 Storage 成员完成后，再在团队集成分支运行全量测试。
