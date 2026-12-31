# Phase 3 本地适配与联调

## 当前范围

默认使用 Phase 1 Mock。可选的 `real` 模式可通过已登录的 Codex 或 OpenAI 兼容的 Chat Completions 接口生成实现 `launch(a, b)` 的 Triton 源码。Docker GPU worker 接收源码和测试输入，在单卡容器内运行，返回结果和 CUDA event 耗时。现有正确性评估通过后才保存性能结果。

首版支持一维 `vector_add`、`float32`，长度上限 65536。Gemini 原生接口需要另行适配，兼容接口须由提供方确认支持。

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

在项目根目录使用已安装依赖的 Python 环境运行以下命令。按需选择一项。联调命令直接调用适配器，使用内存保存任务，不需要启动后端或设置 KERNEL_AGENT_MODE。

- `python -m scripts.phase3_check llm` 只需配置所选生成方式。调用一次模型，检查返回的 Python 源码结构。
- `python -m scripts.phase3_check gpu` 需要 GPU 配置以及本机 Docker CLI 或 SSH 连接。使用内置 Triton 加法代码验证 CUDA 执行、正确性和计时。
- `python -m scripts.phase3_check full` 需要两组配置。分别为长度 1024 和 1031 调用模型并运行生成的代码。两次均通过才返回退出码 0。

在当前 Windows 项目中可将 `python` 替换为 `.\venv\Scripts\python.exe`。完成联调后按下方步骤验证 HTTP 接口及持久化。

## 验收

在 API 文档 `/docs` 中提交 `POST /api/tasks`，请求体如下

```json
{"operator":"vector_add","shape":[1024],"dtype":"float32"}
```

确认生成结果包含 Triton 源码、执行成功、正确性通过，且 benchmark 的 `is_simulated` 为 `false`。再测试非整块长度，例如 1031。若失败，保留脱敏错误信息与任务 ID，检查模型返回、Docker 权限和 CUDA 环境。

本地自动化测试使用模拟的 HTTP 与 Docker 响应，不能证明真实 GPU 或 API 已联通。首次真实调用需确认费用与 GPU 使用许可。

## 安全边界

模型生成的代码属于不可信代码。执行器使用无网络、只读根文件系统、临时目录、有限进程数和超时的独立容器，不挂载宿主机目录。GPU 容器仍共享宿主机内核和驱动，需由实验室确认隔离方案与资源限制。不要在共享宿主机上开放未经授权的执行入口。执行结果由容器返回，不能作为对恶意代码的可信证明。
