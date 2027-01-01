# Kernel Agent Platform

## Phase 2 知识库

当前平台提供 Operator、Kernel、Hardware、Optimization Experience 和 Failure Case 的 CRUD、关联保护、SQLite 持久化和统一检索。知识库通过 FastAPI 与前端页面访问，接口见 `docs/knowledge-api.md`。

按下方启动步骤运行后，打开 http://127.0.0.1:8765 并进入知识库。后端默认监听 8000，接口文档位于 http://127.0.0.1:8000/docs 。

验收记录见 `docs/phase2-acceptance.md`。

## Phase 3 真实模型与 GPU

默认使用 Mock。真实模式提供网页算子工作台，支持向量加法、向量逐元素乘法、ReLU、矩阵乘法、按行求和、Softmax 和融合 SiLU 乘法，数据类型可选 FP32、FP16 或 BF16。也可提交使用官方 FP32 输入的 KernelBench L1 #1。后端使用已登录的 Codex 或兼容 API 生成 Triton 源码，通过 Docker 在 GPU 上完成 PyTorch 对照、候选迭代和验证结果回写。网页展示各步动态和实际引用的知识记录。用 Uvicorn 在本机启动后，打开后端地址的根路径即可使用。配置、联调和验收记录见 `docs/phase3-local-setup.md`。

基于大语言模型的 GPU 算子自动生成与测试平台。

## 1. 项目简介

Kernel Agent Platform 是一个面向 GPU 算子自动生成与测试的实验性平台。

项目旨在探索利用大语言模型自动生成算子代码，并通过执行、正确性验证和性能评估形成完整的算子开发流程。

当前第一阶段主要完成平台基础架构和 Mock 闭环，不依赖真实大语言模型 API 或 GPU。

系统支持提交算子任务，并完成模拟代码生成、受控模拟执行、正确性评估、模拟性能记录和结果持久化。

## 2. 当前实现范围

第一阶段主要支持：

| 功能 | 当前实现 |
|---|---|
| 算子类型 | `vector_add` |
| 数据类型 | `float32` |
| 输入形状 | 一维向量 |
| 代码生成 | Mock Generator |
| 算子执行 | 受控模拟执行 |
| 正确性验证 | Ground Truth + Correctness Evaluator |
| 性能评估 | Mock Benchmark |
| 数据存储 | SQLite |
| 后端服务 | FastAPI |
| 前端页面 | HTML、CSS、JavaScript |
| 自动化测试 | pytest |

注意：

- 当前 Generator 返回预设的模拟代码，不是真实 LLM 生成。
- 当前 Executor 使用受控模拟逻辑，不执行任意生成代码。
- 当前 Benchmark 记录的是模拟性能数据，不代表真实 GPU 性能。
- 当前阶段尚未接入真实 GPU 算子执行和真实模型 API。

## 3. 系统工作流程

```text
用户
  |
  v
Frontend
  |
  | HTTP / JSON
  v
Backend API
  |
  v
Task Manager
  |
  +----------------------+
  |                      |
  v                      v
Generator             Ground Truth
  |                      |
  v                      |
Executor <---------------+
  |
  v
Correctness Evaluator
  |
  v
Benchmark
  |
  v
SQLite Storage
  |
  v
Frontend 展示任务结果
```

第一阶段以 `vector_add` 为例，完成从任务提交到结果展示的模拟闭环。

## 4. 项目目录结构

```text
kernel-agent-platform/
│
├── agent/
│   └── generator.py
│
├── backend/
│   ├── main.py
│   ├── routes.py
│   └── task_manager.py
│
├── contracts/
│   ├── __init__.py
│   ├── common.py
│   ├── task.py
│   └── results.py
│
├── evaluator/
│   ├── __init__.py
│   ├── ground_truth.py
│   ├── correctness.py
│   └── benchmark.py
│
├── executor/
│   ├── __init__.py
│   └── runner.py
│
├── storage/
│   ├── __init__.py
│   └── database.py
│
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
│
├── tests/
│   ├── test_benchmark.py
│   ├── test_correctness.py
│   ├── test_executor.py
│   ├── test_generator.py
│   ├── test_integration.py
│   ├── test_routes.py
│   ├── test_storage.py
│   └── test_task_manager.py
│
├── docs/
│   ├── api.md
│   ├── architecture.md
│   ├── correctness-storage.md
│   ├── data-contracts.md
│   ├── development.md
│   ├── experiment-log.md
│   ├── generator.md
│   ├── requirements.md
│   ├── team-work-plan.md
│   └── workflow.md
│
├── requirements.txt
├── requirements-dev.txt
├── README.md
└── .gitignore
```

实际目录以仓库当前内容为准。

## 5. 环境要求

建议使用：

- Python 3.11.x
- Pydantic v2
- FastAPI
- Uvicorn
- pytest
- HTTPX
- SQLite
- 现代浏览器

第一阶段不要求安装 CUDA、Triton 或真实 GPU 运行环境。

## 6. 环境配置

以下命令以 Windows PowerShell 为例。

### 6.1 克隆项目

```powershell
git clone https://github.com/l6v6/kernel-agent-platform.git

cd kernel-agent-platform
```

### 6.2 切换到 dev 分支

```powershell
git switch dev

git pull origin dev
```

### 6.3 创建 Python 虚拟环境

```powershell
py -3.11 -m venv .venv
```

### 6.4 激活虚拟环境

```powershell
.\.venv\Scripts\Activate.ps1
```

如果 PowerShell 不允许执行激活脚本，也可以不激活，直接使用虚拟环境解释器的完整路径执行命令。

### 6.5 安装依赖

安装项目运行依赖和开发测试依赖：

```powershell
python -m pip install -r requirements-dev.txt
```

## 7. 启动项目

项目由 Backend 和 Frontend 两部分组成。

需要分别启动两个服务。

### 7.1 启动 Backend

在项目根目录打开第一个 PowerShell 终端。

确保当前目录为项目根目录：

```powershell
cd "你的项目路径\kernel-agent-platform"
```

激活虚拟环境：

```powershell
.\.venv\Scripts\Activate.ps1
```

启动 FastAPI：

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

启动成功后，Backend 默认地址为：

```text
http://127.0.0.1:8000
```

API 自动文档：

```text
http://127.0.0.1:8000/docs
```

健康检查：

```text
http://127.0.0.1:8000/api/health
```

### 7.2 启动 Frontend

保持 Backend 继续运行。

在 VS Code 中新建第二个终端。

进入项目根目录：

```powershell
cd "你的项目路径\kernel-agent-platform"
```

启动 Python 静态文件服务：

```powershell
python -m http.server 8765 --directory frontend
```

Frontend 默认地址：

```text
http://127.0.0.1:8765
```

在浏览器中打开该地址即可访问前端页面。

注意：

Frontend 和 Backend 需要同时运行。

关闭对应终端会停止相应服务。

## 8. 测试

确保已经安装开发依赖。

在项目根目录执行：

### 8.1 运行全部自动化测试

```powershell
python -m pytest -q
```

### 8.2 查看详细测试信息

```powershell
python -m pytest -v
```

### 8.3 运行单个模块测试

例如：

```powershell
python -m pytest tests/test_generator.py -v
```

```powershell
python -m pytest tests/test_executor.py -v
```

```powershell
python -m pytest tests/test_storage.py -v
```

测试结果应以实际执行输出为准。

## 9. 数据库说明

项目第一阶段使用 SQLite 保存任务及其执行结果。

默认数据库路径：

```text
data/tasks.sqlite3
```

也可以通过环境变量指定数据库路径：

```powershell
$env:KERNEL_AGENT_DB_PATH = "data/my_tasks.sqlite3"
```

然后启动 Backend。

数据库文件属于本地运行数据，不应提交到 Git 仓库。

项目 `.gitignore` 已配置忽略 SQLite 数据库文件。

## 10. API 接口

当前主要接口：

| HTTP 方法 | API | 功能 |
|---|---|---|
| GET | `/api/health` | 检查后端状态 |
| POST | `/api/tasks` | 创建并执行任务 |
| GET | `/api/tasks` | 查询任务列表 |
| GET | `/api/tasks/{task_id}` | 查询任务详情 |

详细请求参数、响应结构和测试方式见：

`docs/api.md`

## 11. 项目开发规范

项目采用 Git 分支协作方式。

- `main`：稳定版本分支。
- `dev`：团队集成开发分支。
- `feature/*`：功能开发分支。
- `fix/*`：问题修复分支。
- `docs/*`：文档修改分支。
- `test/*`：测试开发分支。

所有新功能和修复原则上通过 Pull Request 合并到 `dev`。

经过集成测试和阶段验收后，再将稳定版本从 `dev` 合并到 `main`。

详细流程见：

`docs/development.md`

## 12. Phase 1 历史限制与后续工作

当前阶段主要完成平台的基础架构和模拟闭环。

后续可以逐步扩展：

1. 接入真实 LLM API。
2. 支持更多算子类型。
3. 接入 Triton 等 GPU Kernel 开发框架。
4. 建立真实 GPU 执行环境。
5. 增加 Kernel 正确性与性能评估。
6. 构建算子知识库。
7. 保存历史实现、硬件信息和优化经验。
8. 支持知识检索与生成反馈。

这些内容属于后续开发目标，不代表当前版本已经实现。

## 13. 相关文档

| 文档 | 内容 |
|---|---|
| `docs/architecture.md` | 系统架构设计 |
| `docs/api.md` | API 接口规范 |
| `docs/data-contracts.md` | 共享数据模型 |
| `docs/workflow.md` | 系统工作流程 |
| `docs/requirements.md` | 项目需求 |
| `docs/team-work-plan.md` | 团队分工 |
| `docs/development.md` | 开发与协作规范 |
| `docs/generator.md` | Generator 模块说明 |
| `docs/correctness-storage.md` | 正确性评估和存储说明 |
| `docs/experiment-log.md` | 实验记录 |
