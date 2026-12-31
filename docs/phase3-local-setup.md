# Phase 3 本地适配与联调

## 当前范围

默认使用 Phase 1 Mock。可选的 `real` 模式可通过已登录的 Codex 或 OpenAI 兼容的 Chat Completions 接口生成实现 `launch(a, b)` 的 Triton 源码。Docker GPU worker 接收源码和测试输入，在单卡容器内运行，返回结果和 CUDA event 耗时。现有正确性评估通过后才保存性能结果。

结构化任务接口支持一维 `float32 vector_add`，长度上限 65536。网页算子工作台另支持自然语言提交 `vector_add`、`relu` 和 `matmul`，在真实模式下运行两轮候选实验。

## 联调前准备

1. 确认 API 提供方、兼容接口的 Base URL（通常以 `/v1` 结尾）、模型 ID、项目专用 Key 和费用额度。
2. 向实验室管理员确认服务器、GPU 编号、镜像和 Docker 使用权限。镜像需要预装兼容的 PyTorch、Triton 和 CUDA 运行环境。
3. 运行后端的机器须能通过 Docker CLI 访问获准的 GPU Docker daemon。Windows 可在管理员允许时使用 SSH Docker context。广州中转只转发 SSH，需先配置可用的 SSH 主机别名。实验室容器内不默认拥有 Docker 权限。
4. 确认镜像已存在于该 daemon。执行器使用 `--pull never`，不会自动下载镜像。使用 `docker info`、`docker images` 和服务器上的 `nvidia-smi` 检查环境。

## Windows PowerShell 示例

在项目根目录填写实际获准的配置。以下尖括号内容需要替换。

```powershell
$env:KERNEL_AGENT_LLM_BASE_URL = "https://<API主机>/v1"
$env:KERNEL_AGENT_LLM_MODEL = "<模型ID>"
$secret = Read-Host "输入 API Key" -AsSecureString
$env:KERNEL_AGENT_LLM_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
$env:KERNEL_AGENT_GPU_IMAGE = "<管理员批准的镜像名称>"
$env:KERNEL_AGENT_GPU_DEVICE = "<分配的GPU编号或UUID>"
$env:KERNEL_AGENT_MODE = "real"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

可选环境变量 `KERNEL_AGENT_LLM_TIMEOUT` 和 `KERNEL_AGENT_GPU_TIMEOUT` 的单位为秒，默认分别为 60 和 120。GPU 超时后会尝试清理本次创建的容器。若清理失败，请联系管理员检查。

密钥只放在进程环境中。不要提交密钥、打印环境变量或将密钥贴到聊天。测试结束后停止服务，并执行

```powershell
Remove-Item Env:KERNEL_AGENT_LLM_API_KEY
Remove-Item Env:KERNEL_AGENT_MODE
```

## 通过 SSH 使用实验室 GPU

本机只有 SSH 客户端时，可使用已配置的 SSH 主机别名在服务器上运行 Docker。广州中转连接 WZ6 的示例配置如下，放在个人 SSH 配置文件中。使用自己的账号和获准的密钥，先确认主机指纹并验证免交互登录。

```text
Host wz6-phase3
    HostName 172.18.218.215
    Port 22002
    User chenyw
    IdentitiesOnly yes
    IdentityFile ~/.ssh/your_key
```

```powershell
ssh -o BatchMode=yes wz6-phase3 docker images
$env:KERNEL_AGENT_GPU_SSH_HOST = "wz6-phase3"
$env:KERNEL_AGENT_GPU_IMAGE = "docker.1ms.run/pytorch/pytorch:2.8.0-cuda12.9-cudnn9-devel"
$env:KERNEL_AGENT_GPU_DEVICE = "0"
$env:KERNEL_AGENT_GPU_TIMEOUT = "300"
.\venv\Scripts\python.exe -m scripts.phase3_check gpu
```

运行前确认镜像、GPU 使用许可及空闲状态。可用 `KERNEL_AGENT_GPU_SSH_CONFIG` 指定独立 SSH 配置文件。未设置主机别名时使用本地 Docker CLI。远程方式通过 SSH 标准输入发送测试数据，在无网络的临时容器内执行，无需在宿主机安装依赖或映射端口。

## 使用已登录的 Codex 生成代码

在已通过订阅中心配置 Codex 的设备上，选择 `codex` 生成方式即可使用本机 ChatGPT 订阅。项目通过已配置的启动器运行 `codex exec`，沿用本机的模型、推理强度、登录续期和用量统计设置。Codex 在临时目录中以只读模式生成 Triton 代码。

```powershell
$env:KERNEL_AGENT_LLM_PROVIDER = "codex"
.\venv\Scripts\python.exe -m scripts.phase3_check llm
```

此方式只需本机已登录的 Codex。配置好 GPU 后，可运行 `python -m scripts.phase3_check full` 或以 `KERNEL_AGENT_MODE=real` 启动后端。后端应只监听本机，因为提交真实任务会消耗订阅用量。使用 Chat Completions 时，将生成方式设为 `openai-compatible` 或移除该环境变量，并按上文提供 API 配置。

## 分步联调

在项目根目录使用已安装依赖的 Python 环境运行以下命令。前三项直接调用适配器，使用内存保存任务。

- `python -m scripts.phase3_check llm` 只需配置所选生成方式。调用一次模型，检查返回的 Python 源码结构。
- `python -m scripts.phase3_check gpu` 需要 GPU 配置以及本机 Docker CLI 或 SSH 连接。使用内置 Triton 加法代码验证 CUDA 执行、正确性和计时。
- `python -m scripts.phase3_check full` 需要两组配置。分别为长度 1024 和 1031 调用模型并运行生成的代码。两次均通过才返回退出码 0。
- `python -m scripts.phase3_check http --port 8000` 向以 `real` 模式启动的本机后端提交这两个任务，并通过 GET 核对已保存的结果、CUDA 计时和环境记录。

在当前 Windows 项目中可将 `python` 替换为 `.\venv\Scripts\python.exe`。完成联调后按下方步骤验证 HTTP 接口及持久化。

## 验收

### 加载答辩知识记录

```powershell
.\venv\Scripts\python.exe -m scripts.seed_phase3_demo
```

导入包包含 3 条算子、4 条通过真实 GPU 验证的 Kernel、2 条 WZ6 设备、4 条优化经验及 3 条失败证据。成功记录来自 WZ6 的实际工作台任务。失败记录包含 1 次真实的 GPU 容器超时，以及 2 次明确标记的本地故障复测。已有同 ID 的记录会保留。可以用 `--db <SQLite路径>` 指向单独的展示库，或在配置了 `KERNEL_AGENT_DB_PATH` 的 PowerShell 中运行。

展示时可先查看普通矩阵乘法和 KernelBench 的对照数据，再打开相关经验与硬件。最后展示失败案例，说明入口检查、数值正确性和 GPU 超时分别如何发现。

### 当前功能边界

真实工作台覆盖三类 `float32` 算子、单 NVIDIA 后端、两轮候选和 KernelBench L1 #1。新增算子、低精度、多硬件或整套 KernelBench 跑分仍需扩展。任务在运行中若遇到后端重启，数据库保留最后状态，当前需要重新提交。实测加速比以同卡 PyTorch Eager 为基线，已有案例并未超越基线。

### 从网页展示提示词、候选与知识反馈

配置模型及 GPU 后，以真实模式运行 `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`，打开 `http://127.0.0.1:8000/`。如果 8000 已被占用，可换成其他空闲本机端口。后端同时服务网页和 API。

在「算子工作台」中输入 `生成一个 128×64×96 的 float32 矩阵乘法`，点击「生成并验证」。尺寸顺序为 M、K、N，也可以写成 A 128×64 和 B 64×96。普通请求的矩阵各维度最大为 512，向量长度最大为 65536。省略尺寸时使用 128×128×128 或向量长度 1031。

网页提交 `POST /api/workbench/submit` 并按任务 ID 刷新状态。后端根据算子、形状和 dtype 检索已有证据，再由 Codex 生成第一版 Triton。GPU worker 运行五组随机输入，逐组与 PyTorch 对照。只有正确的候选进入计时，表格显示 CUDA event 实测时间、同卡 PyTorch Eager 基线和两者比值。计时先预热 5 次，取 5 批（每批 20 次）平均耗时的中位数，排除编译、CPU 到 GPU 传输。吞吐量按算子逻辑工作量计算，峰值分配只统计一次执行过程中 PyTorch CUDA allocator 的增量。第一轮结果作为第二轮的修复或优化反馈，两轮中选择通过验证且实测加速比最高的候选。加速比低于 1 表示本次慢于 PyTorch。

选中的 Kernel、硬件环境、优化比较和失败记录会带任务 ID 写回知识库。可点击「再次生成同一规格」，提交后观察新任务的「知识引用」。只有真实 GPU 评测通过的 Kernel 才能由此路径标记为 `performance_verified`。直接编辑源码或关键配置会清除验证状态。

### 使用 KernelBench 官方工作负载

KernelBench 是 LLM 生成算子的正确性和性能评测集。网页输入 `KernelBench L1 #1` 时，worker 按上游的 `Model`、`get_init_inputs()` 和 `get_inputs()` 运行 4096×4096 方阵乘法，再按项目的五组正确性与同卡 CUDA event 协议比较两轮候选。普通提示词运行项目自己的工作负载。单题成绩不等同于上游整套题库的 `fast_p`。上游项目见 [KernelBench](https://github.com/ScalingIntelligence/KernelBench)。

将官方文件放到本机受信目录，并在启动后端的 PowerShell 里设置 `KERNELBENCH_DIR`。以下为本次集成固定的上游版本。

```powershell
$revision = "423217d9fda91e0c2d67e4a43bf62f96f6d104f1"
$env:KERNELBENCH_DIR = Join-Path (Resolve-Path venv).Path "kernelbench-reference"
New-Item -ItemType Directory -Force $env:KERNELBENCH_DIR | Out-Null
$file = "1_Square_matrix_multiplication_.py"
Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/ScalingIntelligence/KernelBench/$revision/KernelBench/level1/$file" -OutFile (Join-Path $env:KERNELBENCH_DIR $file)
Set-Content -Encoding ascii (Join-Path $env:KERNELBENCH_DIR "revision.txt") $revision
```

WZ6 GPU 1 的实测中，官方方阵乘法两轮均通过五组正确性试验。第一次实验的第二轮为 3.176090 ms，对应的 PyTorch Eager 基线为 2.793626 ms，相对基线为 0.880×。从最终网页再次提交时，任务 `f347546a-641b-4a88-9de5-82ea86b2df4f` 引用了上一次的 Kernel 和优化经验，两轮再次全部通过，并记录了上游提交号、吞吐量和峰值分配。结果按相对于各轮基线的比值排名。

普通矩阵乘法 128×64×96、长度 1031 的 ReLU 和向量加法也都在同一块 GPU 上验证通过。同规格普通矩阵乘法的第二次任务检索到了前次 Kernel、优化经验和失败记录。重启后端后，从 SQLite 和网页列表读回了实验记录。

### 结构化任务

展开「使用结构化参数」，选择一维 `float32 vector_add`，例如 Shape 1031。此入口走原有单轮流程，描述作为任务备注。提交后，页面从 `POST /api/tasks/submit` 取得任务 ID，并定期读取 `GET /api/tasks/{task_id}`。

运行中的任务由本次启动的后端处理。若中途退出，SQLite 会保留最后一次记录，任务需要重新提交。答辩可先验证 Codex 登录、SSH、镜像和空闲 GPU，再使用独立数据库跑演示。在 GPU 不可用时，可从历史任务打开已有真实结果并说明测试环境。

在 API 文档 `/docs` 中提交 `POST /api/tasks`，请求体如下

```json
{"operator":"vector_add","shape":[1024],"dtype":"float32"}
```

确认生成结果包含 Triton 源码、执行成功、正确性通过，且 benchmark 的 `is_simulated` 为 `false`。再测试非整块长度，例如 1031。若失败，保留脱敏错误信息与任务 ID，检查模型返回、Docker 权限和 CUDA 环境。

真实 GPU 计时结果会记录设备型号、计算能力、CUDA、PyTorch 和 Triton 版本、镜像标签及配置的设备编号。镜像标签用于追溯运行配置，可能随镜像更新而变化。

### 用户流程验收记录

2026-12-31 使用网页在 WZ6 的 GPU 1 提交两项任务。后端通过已登录的 Codex 生成 Triton 源码，随后在 RTX 4090 D 上执行。环境为 CUDA 12.9、PyTorch 2.8.0+cu129 和 Triton 3.4.0。

| 输入长度 | 最大绝对误差 | CUDA 平均耗时 | 任务 ID |
| ---: | ---: | ---: | --- |
| 1024 | 0 | 0.162416 ms | `b98acef1-7856-4708-a354-e482dc38ce12` |
| 1031 | 0 | 0.158362 ms | `57c229a9-92ab-429e-93d5-5ac7f1817b9e` |

两项均显示已完成、生成源码、正确性评估和实测性能。重启后端后，从网页列表重新打开两项任务，核对详情，并通过 API 逐字段确认 SQLite 读回结果一致。任务列表的失败筛选为空，完成筛选显示两条记录。验收使用独立 SQLite 数据库。

## 安全边界

模型生成的代码属于不可信代码。执行器使用无网络、只读根文件系统、临时目录、有限进程数和超时的独立容器，不挂载宿主机目录。GPU 容器仍共享宿主机内核和驱动，需由实验室确认隔离方案与资源限制。不要在共享宿主机上开放未经授权的执行入口。执行结果由容器返回，不能作为对恶意代码的可信证明。
