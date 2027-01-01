# Kernel Agent Platform

**从一句提示词，到经过 GPU 验证的 Triton 内核。**

在网页输入「生成长度 1031 的 FP16 ReLU」，即可跟踪任务进度、查看候选源码和 PyTorch 对照结果，并打开本次引用的知识库记录。

[启动与真机配置](docs/phase3-local-setup.md) · [测试报告与答辩演示](docs/phase3-test-report.md) · [架构](docs/architecture.md) · [任务 API](docs/api.md) · [知识库 API](docs/knowledge-api.md)

## 工作方式

| 环节 | 平台行为 |
| --- | --- |
| 提交 | 网页将提示词解析为支持的算子、形状和精度 |
| 生成 | FastAPI 调用 Codex CLI 或兼容 API，并将相关知识记录用于候选生成和优化 |
| 评测 | Docker GPU worker 运行 Triton，与 PyTorch 对照正确性并测量耗时 |
| 归档 | SQLite 保存任务、候选结果和知识记录，网页可查看历史与来源 |

真实模式支持向量加法、向量逐元素乘法、ReLU、矩阵乘法、按行求和、Softmax 和融合 SiLU 乘法，包含 FP32、FP16、BF16。KernelBench L1 #1 使用官方 FP32 输入。支持的形状与尺寸详见[真机配置](docs/phase3-local-setup.md)。

## 本地启动

在仓库根目录执行。默认 Mock 模式可体验基础任务及知识库。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.seed_phase3_demo
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

打开 [算子工作台](http://127.0.0.1:8000/) 或 [交互式 API 文档](http://127.0.0.1:8000/docs)。导入脚本可重复运行，包含 19 条答辩展示记录。自然语言真实生成需要配置模型和 GPU，见[真实模式配置](docs/phase3-local-setup.md)。

## 代码入口

| 路径 | 职责 |
| --- | --- |
| [frontend](frontend/) | 算子工作台、任务状态、候选与知识库 |
| [backend](backend/) | FastAPI 入口、任务调度与工作台编排 |
| [agent](agent/) | 代码生成 |
| [executor](executor/) | 模拟执行、Docker 与 GPU 执行 |
| [evaluator](evaluator/) | 正确性验证与基准评测 |
| [knowledge](knowledge/) · [storage](storage/) | 知识服务与 SQLite 持久化 |
| [tests](tests/) · [scripts](scripts/) | 回归测试、联调检查与演示数据导入 |

## 运行测试

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
node --test frontend/*.test.js
```
