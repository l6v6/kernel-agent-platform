# 开发与协作规范

## 1. 基本原则

本项目采用 Git 分支协作方式进行开发。

开发过程中遵循以下原则：

1. `main` 分支用于保存稳定、经过阶段验收的项目版本。
2. `dev` 分支用于团队日常集成开发。
3. 每个新功能或问题修复原则上在独立分支中完成。
4. 所有功能分支通过 Pull Request（PR）合并到 `dev`。
5. 合并前应进行代码审查，并根据修改范围运行相应测试。
6. 只有完成集成测试和阶段验收的版本，才考虑合并到 `main`。
7. 不得将尚未验证的功能直接标记为完成。

## 2. 分支管理规范

项目主要使用以下分支：

| 分支 | 作用 | 使用方式 |
|---|---|---|
| `main` | 稳定版本分支 | 保存经过阶段验收的版本 |
| `dev` | 集成开发分支 | 接收所有功能开发 PR |
| `feature/*` | 功能开发分支 | 开发新功能 |
| `fix/*` | 问题修复分支 | 修复已有问题 |
| `docs/*` | 文档分支 | 修改项目文档 |
| `test/*` | 测试分支 | 增加或修改测试 |

### 2.1 main 分支

`main` 是项目稳定版本分支。

要求：

- 不直接在 `main` 上开发日常功能。
- 不直接将未经集成测试的功能提交到 `main`。
- 只有经过阶段验收的稳定版本才合并到 `main`。
- 合并时保留必要的版本记录。

### 2.2 dev 分支

`dev` 是团队的日常集成开发分支。

要求：

- 各组员的功能开发成果统一合并到 `dev`。
- 合并前应检查代码和测试。
- 解决不同功能之间的接口和依赖冲突。
- 定期运行完整自动化测试。
- 保持分支尽可能可运行。

项目负责人负责协调 `dev` 分支的集成工作。

### 2.3 功能分支

每个组员应从最新的 `dev` 创建自己的功能分支。

例如：

```text
feature/frontend
feature/backend-api
feature/knowledge-base
feature/kernel-generator
fix/task-status
docs/update-api
test/integration-test
```

分支名称应简洁、清晰，尽量使用英文小写和连字符。

## 3. 推荐开发流程

所有组员统一按照以下流程进行开发：

```text
同步远程 dev
      |
      v
更新本地 dev
      |
      v
创建个人功能分支
      |
      v
编写代码和测试
      |
      v
本地运行相关测试
      |
      v
提交 Git Commit
      |
      v
Push 到远程功能分支
      |
      v
创建 Pull Request
      |
      v
Base 选择 dev
Compare 选择个人功能分支
      |
      v
代码审查与测试检查
      |
      v
合并到 dev
      |
      v
集成测试
      |
      v
阶段验收
      |
      v
将稳定版本合并到 main
```

## 4. 常用 Git 命令

以下命令以 Windows PowerShell 为例。

### 4.1 第一次开始新任务

先进入项目根目录：

```powershell
cd "你的项目路径\kernel-agent-platform"
```

检查当前工作区：

```powershell
git status
```

确认没有需要保留的未提交修改后，切换到 `dev`：

```powershell
git switch dev
```

同步远程最新代码：

```powershell
git pull origin dev
```

创建自己的功能分支：

```powershell
git switch -c feature/your-feature
```

例如：

```powershell
git switch -c feature/knowledge-base
```

### 4.2 开发过程中提交代码

查看修改情况：

```powershell
git status
```

查看具体差异：

```powershell
git diff
```

添加本次修改：

```powershell
git add .
```

提交：

```powershell
git commit -m "Add knowledge base module"
```

推送到 GitHub：

```powershell
git push -u origin feature/knowledge-base
```

注意：实际提交信息和分支名称应根据本次工作调整。

### 4.3 创建 Pull Request

在 GitHub 上创建 PR 时：

| 选项 | 应选择 |
|---|---|
| Base repository | 项目主仓库 |
| Base branch | `dev` |
| Head repository | 当前开发仓库 |
| Compare branch | 自己的功能分支 |

例如：

```text
base: dev
compare: feature/knowledge-base
```

所有日常功能开发 PR 的目标分支统一为 `dev`。

### 4.4 PR 合并完成后

合并成功后，先更新本地 `dev`：

```powershell
git switch dev
git pull origin dev
```

确认自己的功能已经进入 `dev`。

如果远程功能分支已经合并且本地没有未提交修改，可以删除本地功能分支：

```powershell
git branch -d feature/knowledge-base
```

删除远程分支由 PR 合并设置或仓库管理员决定。

不要在仍有未合并修改时强制删除分支。

## 5. dev 与 main 的合并流程

`dev` 中积累的功能经过集成测试和阶段验收后，才进行稳定版本发布。

推荐流程：

```text
feature 分支
      |
      v
     dev
      |
      v
运行完整测试
      |
      v
前后端集成测试
      |
      v
阶段验收
      |
      v
创建 dev -> main 的 PR
      |
      v
审查和确认
      |
      v
合并到 main
```

稳定版本合并时：

```text
base: main
compare: dev
```

注意：

- 日常功能 PR：`feature -> dev`
- 阶段版本 PR：`dev -> main`

不要把这两种 PR 的方向混淆。

## 6. Commit 规范

提交信息应简洁说明本次修改内容。

推荐格式：

```text
<type>: <description>
```

常见类型：

| 类型 | 含义 |
|---|---|
| `feat` | 新功能 |
| `fix` | 问题修复 |
| `docs` | 文档修改 |
| `test` | 测试相关 |
| `refactor` | 代码重构 |
| `chore` | 配置或维护工作 |

示例：

```text
feat: add task creation API
```

```text
fix: correct task status update
```

```text
docs: update API documentation
```

```text
test: add integration tests
```

避免只使用 `update`、`test`、`修改一下` 等无法定位具体工作的提交说明。

## 7. Pull Request 检查清单

提交 PR 前，开发者应检查：

- [ ] PR 的 Base 分支为 `dev`。
- [ ] Compare 分支为自己的功能分支。
- [ ] PR 标题能够说明修改内容。
- [ ] PR 描述说明修改原因和主要内容。
- [ ] 已运行相关自动化测试。
- [ ] 没有提交密钥、令牌或密码。
- [ ] 没有提交虚拟环境和缓存文件。
- [ ] 已同步相关文档和配置。
- [ ] 已说明已知问题和未完成内容。

项目负责人或指定审查人员应检查：

- [ ] 是否符合项目现有架构。
- [ ] 是否破坏其他模块的接口。
- [ ] 是否与共享数据模型保持一致。
- [ ] 是否存在明显错误。
- [ ] 测试是否覆盖本次修改的主要功能。
- [ ] 是否可以安全合并到 `dev`。

## 8. Python 开发规范

- 使用清晰的变量名和函数名。
- 一个函数尽量只负责一个主要功能。
- 对外部输入进行必要校验。
- 使用 `contracts/` 中的共享数据模型。
- 不要在多个模块重复定义相同的数据结构。
- 对可能失败的文件、API 和进程操作进行异常处理。
- 不要在日志中输出密钥或敏感信息。
- 为核心业务逻辑编写自动化测试。

## 9. 测试约定

项目测试分为三个层次。

### 9.1 单元测试

验证单个模块或函数的行为。

例如：

- Generator 是否返回正确的数据结构。
- Executor 是否正确处理模拟输入。
- Evaluator 是否正确计算误差。
- Storage 是否正确保存和读取数据。

### 9.2 集成测试

验证多个模块之间的协作。

例如：

- Backend 是否正确调用 Generator。
- TaskManager 是否正确调用 Executor。
- Evaluator 是否能够获得正确输入。
- SQLite 是否能够保存完整任务结果。

### 9.3 端到端测试

验证用户提交任务到查看结果的完整流程。

例如：

```text
Frontend 提交任务
       |
       v
Backend 接收请求
       |
       v
Generator 生成代码
       |
       v
Executor 模拟执行
       |
       v
Evaluator 检查正确性
       |
       v
Benchmark 记录模拟性能
       |
       v
SQLite 保存结果
       |
       v
Frontend 展示结果
```

涉及 GPU 的测试应记录：

- GPU 型号；
- 驱动版本；
- CUDA 版本；
- 框架版本；
- 算子配置；
- 输入规模；
- 测试结果。

如果测试因为环境缺失无法运行，应明确记录原因，不得声称测试通过。

## 10. 安全注意事项

- `.env` 等本地密钥文件不得提交。
- `.env.example` 只能包含变量名和虚构占位值。
- 不要在 Web 后端主进程直接执行不可信的模型生成代码。
- 执行生成代码时应使用隔离环境，并设置超时和资源限制。
- 不要提交本地数据库、虚拟环境和大体积临时文件。

## 11. 新成员开发步骤

新成员加入项目后，建议按以下顺序开始：

1. Clone 项目仓库。
2. 切换到 `dev` 分支。
3. 阅读 `README.md`。
4. 阅读 `docs/architecture.md`。
5. 阅读 `docs/data-contracts.md`。
6. 按照 README 配置 Python 环境。
7. 安装项目依赖。
8. 运行基础测试。
9. 了解自己负责的模块及接口。
10. 从最新 `dev` 创建个人功能分支。
11. 完成开发和测试。
12. 提交 PR 到 `dev`。

## 12. 团队协作与阶段验收

每个开发阶段开始前，应明确：

- 阶段目标；
- 任务分工；
- 模块接口；
- 交付内容；
- 验收标准。

阶段结束时应完成：

1. 检查各组员 PR 是否合并到 `dev`。
2. 运行完整自动化测试。
3. 进行前后端集成测试。
4. 检查文档和配置是否同步。
5. 记录尚未完成的功能。
6. 确认是否满足阶段验收要求。
7. 满足稳定发布条件后，将 `dev` 合并到 `main`。

项目负责人负责协调各模块接口、集成测试和阶段验收。