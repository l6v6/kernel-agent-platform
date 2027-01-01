const API_BASE = window.location.port === "8765" ? "http://127.0.0.1:8000/api" : "/api";
const PAGE_SIZE = 20;
const form = document.querySelector("#task-form");
const promptForm = document.querySelector("#prompt-form");
const formMessage = document.querySelector("#form-message");
const refreshButton = document.querySelector("#refresh-button");
const emptyState = document.querySelector("#empty-state");
const taskDetail = document.querySelector("#task-detail");
const listEmptyState = document.querySelector("#list-empty-state");
const taskTable = document.querySelector("#task-table");
const taskListBody = document.querySelector("#task-list-body");
const statusFilter = document.querySelector("#status-filter");
const listRefreshButton = document.querySelector("#list-refresh-button");
const previousPageButton = document.querySelector("#previous-page");
const nextPageButton = document.querySelector("#next-page");
const pipeline = document.querySelector("#task-progress");
const pipelineStatus = document.querySelector("#pipeline-status");
const statusLabels = {
  pending: "等待执行", retrieving: "检索知识", generating: "生成代码", generated: "代码已生成",
  running: "GPU 执行与评测", evaluating: "核对评测结果", optimizing: "根据反馈优化",
  publishing: "写入知识库", completed: "已完成", failed: "失败",
};
const failureLabels = {
  generation_failed: "代码生成", execution_failed: "执行或编译", evaluation_failed: "正确性评测",
};
const operatorLabels = {
  vector_add: "向量加法", vector_mul: "向量逐元素乘法", relu: "ReLU",
  matmul: "矩阵乘法", row_sum: "按行求和", softmax: "Softmax",
  fused_silu_mul: "融合 SiLU 乘法",
};
const dtypeLabels = { float32: "FP32", float16: "FP16", bfloat16: "BF16" };
const referenceLabels = { kernel: "已验证 Kernel", experience: "优化经验", failure: "失败案例" };
const measurementLabels = { cuda_events: "CUDA 事件计时", mock: "模拟计时" };
const diagnosticLabels = {
  "Output shape, dtype, or device mismatch.": "输出的形状、数据类型或设备与 PyTorch 不一致。",
  "Non-finite output.": "输出包含无穷大或无效数值。",
  "Input was modified.": "候选代码修改了原始输入。",
  "Output differs from PyTorch reference.": "输出与 PyTorch 参考结果的差异超出容差。",
  "GPU execution timed out; check the named container on the host.": "GPU 执行超时，请检查服务器上的任务容器。",
  "GPU container failed. Check Docker, image and GPU availability.": "GPU 容器运行失败，请检查 Docker、镜像和设备。",
  "Invalid GPU worker response.": "GPU 返回的报文无法识别。",
  "Codex generation timed out.": "Codex 生成代码超时。",
  "Codex launcher was not found on PATH.": "系统找不到 Codex 启动器。",
};
const statusLabel = (status) => statusLabels[status] || "未知状态";
const dtypeLabel = (dtype) => dtypeLabels[dtype] || dtype;
for (const option of statusFilter.options) {
  if (option.value) option.textContent = statusLabel(option.value);
}
const stages = [
  { key: "pending", label: "接收任务" },
  { key: "generating", label: "生成 Triton" },
  { key: "running", label: "编译与执行" },
  { key: "evaluating", label: "核对正确性" },
  { key: "completed", label: "性能与保存" },
];
const workbenchStages = [
  stages[0], { key: "retrieving", label: "检索知识" }, stages[1],
  { key: "running", label: "GPU 对照评测" },
  { key: "optimizing", label: "反馈与第二轮" },
  { key: "publishing", label: "记录知识" }, stages.at(-1),
];
const terminal = new Set(["completed", "failed"]);
let currentTaskId = null;
let currentOffset = 0;
let currentTotal = 0;
let listRequest = 0;
let watchVersion = 0;
let candidateSignature = null;
let candidateTaskId = null;
let activityTaskId = null;
let activityCount = 0;
let referenceSignature = null;

function setMessage(message, isError = false) {
  formMessage.textContent = message;
  formMessage.classList.toggle("error", isError);
}

function showError(targetId, error) {
  const target = document.querySelector(`#${targetId}`);
  target.textContent = error ? localizeDiagnostic(error.message || String(error)) : "";
  target.classList.toggle("hidden", !error);
}

function localizeDiagnostic(message) {
  for (const [source, label] of Object.entries(diagnosticLabels)) {
    message = message.replace(source, label);
  }
  return message;
}

function formatValue(value) {
  return value === null || value === undefined ? "暂无数据" : JSON.stringify(value, null, 2);
}

function renderProgress(result) {
  const { task } = result;
  const currentStages = task.prompt ? workbenchStages : stages;
  const events = new Map((task.progress || []).map((event) => [event.status, event.recorded_at]));
  if (task.prompt) {
    const firstRunning = task.progress.find((event) => event.status === "running");
    if (firstRunning) events.set("running", firstRunning.recorded_at);
  }
  const failed = task.status === "failed";
  const failureTarget = {
    generation_failed: "generating", execution_failed: "running", evaluation_failed: "evaluating",
  }[task.failure_stage] || "completed";
  let activeKey = failed ? failureTarget : task.status === "generated" ? "generating" : task.status;
  if (task.prompt && activeKey === "evaluating") activeKey = "running";
  if (task.prompt && events.has("optimizing") && ["running", "evaluating"].includes(task.status)) {
    activeKey = "optimizing";
  }
  const activeIndex = currentStages.findIndex(({ key }) => key === activeKey);
  pipeline.replaceChildren();
  currentStages.forEach(({ key, label }, index) => {
    const state = (index < activeIndex && (!task.prompt || !terminal.has(task.status) || events.has(key)))
      || (key === "completed" && task.status === "completed")
      ? "done" : index === activeIndex ? (failed ? "failed" : "active") : "waiting";
    const item = document.createElement("li");
    item.dataset.state = state;
    const name = document.createElement("strong");
    name.textContent = label;
    const detail = document.createElement("small");
    const time = events.get(key);
    const statusText = { done: "已完成", failed: "失败", active: "进行中", waiting: "待开始" }[state];
    detail.textContent = time ? `${statusText} · ${new Date(time).toLocaleTimeString()}` : statusText;
    item.append(name, detail);
    if (state === "active" || state === "failed") item.setAttribute("aria-current", "step");
    pipeline.append(item);
  });
  const status = failed ? "任务失败，查看下方失败阶段和错误详情。"
    : task.status === "completed" ? "任务完成，结果已保存。"
    : `正在处理 · ${currentStages[activeIndex]?.label || statusLabel(task.status)}`;
  if (pipelineStatus.textContent !== status) pipelineStatus.textContent = status;
}

function renderActivity(task, workbench) {
  const section = document.querySelector("#agent-activity");
  section.classList.toggle("hidden", !task.prompt);
  if (!task.prompt) return;
  const list = document.querySelector("#agent-events");
  const events = workbench?.events || [];
  if (activityTaskId !== task.task_id || activityCount > events.length) {
    activityTaskId = task.task_id;
    activityCount = 0;
    list.replaceChildren();
  }
  if (!events.length) {
    const message = task.status === "pending" ? "任务已接收，等待执行。" : "这条历史任务没有保存逐步回复，可查看上方进度和下方证据。";
    if (list.textContent !== message) {
      const item = document.createElement("li");
      item.textContent = message;
      list.replaceChildren(item);
    }
    return;
  }
  if (!activityCount) list.replaceChildren();
  for (const event of events.slice(activityCount)) {
    const item = document.createElement("li");
    const heading = document.createElement("strong");
    heading.textContent = `${statusLabel(event.status)}${event.round ? ` · 第 ${event.round} 轮` : ""}`;
    const time = document.createElement("time");
    time.dateTime = event.recorded_at;
    time.textContent = new Date(event.recorded_at).toLocaleTimeString();
    const message = document.createElement("p");
    message.textContent = localizeDiagnostic(event.message);
    item.append(heading, time, message);
    list.append(item);
  }
  activityCount = events.length;
}

function renderReferences(task, workbench) {
  const evidence = document.querySelector("#knowledge-evidence");
  const list = document.querySelector("#knowledge-references");
  const references = workbench.reference_details?.length ? workbench.reference_details : workbench.references
    .map((id) => ({ id, type: id.split("_")[0], name: id }))
    .filter(({ type }) => Object.hasOwn(referenceLabels, type));
  const signature = JSON.stringify([task.task_id, references]);
  list.classList.toggle("hidden", !references.length);
  if (signature !== referenceSignature) {
    referenceSignature = signature;
    list.replaceChildren();
    for (const reference of references) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      link.className = "reference-card";
      link.href = `#knowledge/${encodeURIComponent(reference.type)}/${encodeURIComponent(reference.id)}`;
      const kind = document.createElement("span");
      kind.textContent = referenceLabels[reference.type] || "知识记录";
      const name = document.createElement("strong");
      name.textContent = reference.name;
      link.append(kind, name);
      item.append(link);
      list.append(item);
    }
  }
  evidence.textContent = references.length ? `本次采用了 ${references.length} 条知识参考。`
    : workbench.references.length ? `知识引用 · ${workbench.references.join("、")}`
    : task.status === "retrieving" ? "正在检索相关案例。" : "暂无匹配的历史验证记录。";
}

function renderWorkbench(result) {
  const { task, workbench } = result;
  document.querySelector("#prompt-exchange").classList.toggle("hidden", !task.prompt);
  document.querySelector("#workbench-result").classList.toggle("hidden", !workbench);
  renderActivity(task, workbench);
  if (!task.prompt) return;
  document.querySelector("#prompt-user").textContent = task.prompt;
  const dimensions = task.operator === "matmul" ? "M×K×N" : task.shape.length === 2 ? "行×列" : "长度";
  document.querySelector("#prompt-assistant").textContent = `已识别任务：${operatorLabels[task.operator] || task.operator} · ${dtypeLabel(task.dtype)} · ${dimensions} ${task.shape.join("×")}${task.kernelbench_case ? " · KernelBench Level 1 #1" : ""}`;
  document.querySelector("#reuse-prompt").onclick = () => {
    const input = promptForm.elements.namedItem("prompt");
    input.value = task.prompt;
    input.focus();
  };
  if (!workbench) return;
  renderReferences(task, workbench);
  const rows = document.querySelector("#candidate-rows");
  const signature = JSON.stringify([task.task_id, workbench.winner, workbench.candidates]);
  if (candidateSignature !== signature) {
    const expandedRounds = candidateTaskId === task.task_id
      ? new Set([...rows.querySelectorAll("details[open]")].map((item) => item.dataset.round))
      : new Set();
    rows.replaceChildren();
    candidateTaskId = task.task_id;
    candidateSignature = signature;
    const winner = workbench.candidates.find((candidate) => candidate.round === workbench.winner);
    const comparison = document.querySelector("#latency-comparison");
    comparison.classList.toggle("hidden", !winner?.latency_ms || !winner?.baseline_ms);
    if (winner?.latency_ms && winner?.baseline_ms) {
      const max = Math.max(winner.latency_ms, winner.baseline_ms);
      const verdict = winner.speedup > 1 ? "快于基线" : winner.speedup < 1 ? "慢于基线" : "与基线持平";
      document.querySelector("#latency-caption").textContent = `第 ${winner.round} 轮 · ${winner.speedup.toFixed(3)}× · ${verdict}`;
      for (const [name, latency] of [["triton", winner.latency_ms], ["pytorch", winner.baseline_ms]]) {
        document.querySelector(`#latency-${name}-bar`).style.setProperty("--ratio", `${latency / max * 100}%`);
        document.querySelector(`#latency-${name}`).textContent = `${latency.toFixed(5)} ms`;
      }
    }
    for (const candidate of workbench.candidates) {
      const row = document.createElement("tr");
      row.classList.toggle("selected-candidate", candidate.round === workbench.winner);
      const values = [
        `第 ${candidate.round} 轮${candidate.round === workbench.winner ? " · 已选" : ""}`,
        candidate.passed ? `通过 ${candidate.trials}/5` : localizeDiagnostic(candidate.error || "未通过"),
        candidate.latency_ms == null ? "—" : `${candidate.latency_ms.toFixed(5)} ms`,
        candidate.baseline_ms == null ? "—" : `${candidate.baseline_ms.toFixed(5)} ms`,
        candidate.speedup == null ? "—" : `${candidate.speedup.toFixed(3)}×`,
        candidate.throughput == null ? "—" : `${candidate.throughput.toFixed(3)} ${candidate.throughput_unit}`,
        candidate.peak_allocated_bytes == null ? "—" : `${(candidate.peak_allocated_bytes / 1024).toFixed(1)} KiB`,
      ];
      for (const value of values) {
        const cell = row.insertCell();
        cell.textContent = value;
      }
      const source = row.insertCell();
      if (candidate.code) {
        const details = document.createElement("details");
        details.dataset.round = String(candidate.round);
        details.open = expandedRounds.has(details.dataset.round);
        const summary = document.createElement("summary");
        const code = document.createElement("pre");
        summary.textContent = "查看";
        code.textContent = candidate.code;
        details.append(summary, code);
        source.append(details);
      } else {
        source.textContent = "—";
      }
      rows.append(row);
    }
  }
  const published = [workbench.knowledge_id, workbench.experience_id, ...workbench.failure_ids].filter(Boolean);
  document.querySelector("#knowledge-publication").textContent = workbench.knowledge_error
    || (published.length ? `已写入知识库 · ${published.join("、")}` : "");
}

function renderTask(result) {
  const task = result.task;
  currentTaskId = task.task_id;
  emptyState.classList.add("hidden");
  taskDetail.classList.remove("hidden");
  refreshButton.disabled = false;
  document.querySelector("#task-summary").textContent = `当前任务：${task.task_id}`;
  document.querySelector("#task-id").textContent = task.task_id;
  document.querySelector("#task-status").textContent = statusLabel(task.status);
  document.querySelector("#task-operator").textContent = operatorLabels[task.operator] || task.operator;
  document.querySelector("#task-shape").textContent = `[${task.shape.join(", ")}]`;
  document.querySelector("#task-dtype").textContent = dtypeLabel(task.dtype);
  document.querySelector("#failure-stage").textContent = failureLabels[task.failure_stage] || "—";
  renderProgress(result);
  renderWorkbench(result);
  const generation = result.generation;
  document.querySelector("#generation-code").textContent = generation?.code || "暂无生成代码";
  showError("generation-error", generation?.error);
  const execution = result.execution;
  document.querySelector("#execution-output").textContent = formatValue(execution?.output);
  showError("execution-error", execution?.error);
  const evaluation = result.evaluation;
  const evaluationElement = document.querySelector("#evaluation-result");
  evaluationElement.className = `evaluation-card ${evaluation ? (evaluation.passed ? "pass" : "fail") : ""}`;
  evaluationElement.textContent = evaluation ? `${evaluation.passed ? "通过" : "失败"}：${evaluation.message}（最大绝对误差：${evaluation.max_abs_error ?? "—"}，容差：${evaluation.tolerance}）` : "暂无评估结果";
  const benchmark = result.benchmark;
  const benchmarkDetails = document.querySelector("#benchmark-result");
  benchmarkDetails.textContent = benchmark ? `${benchmark.latency_ms} ms · ${measurementLabels[benchmark.measurement_method] || benchmark.measurement_method} · ${benchmark.is_simulated ? "模拟数据，不代表真实 GPU 性能" : "实测数据"}` : "暂无性能记录";
  const gpu = benchmark?.gpu_environment;
  if (gpu) {
    const environment = document.createElement("div");
    environment.textContent = `${gpu.device_name} · CUDA ${gpu.cuda_version} · PyTorch ${gpu.torch_version} · Triton ${gpu.triton_version}`;
    benchmarkDetails.append(environment);
  }
}

function renderTaskList(payload) {
  currentTotal = payload.total;
  taskListBody.replaceChildren();
  listEmptyState.classList.toggle("hidden", payload.items.length > 0);
  taskTable.classList.toggle("hidden", payload.items.length === 0);
  document.querySelector("#list-summary").textContent = `共 ${payload.total} 个任务`;
  document.querySelector("#page-summary").textContent = `第 ${Math.floor(payload.offset / payload.limit) + 1} 页`;
  previousPageButton.disabled = payload.offset === 0;
  nextPageButton.disabled = payload.offset + payload.limit >= payload.total;
  payload.items.forEach((task) => {
    const row = document.createElement("tr");
    const taskCell = document.createElement("td");
    const taskButton = document.createElement("button");
    taskButton.className = "task-link";
    taskButton.type = "button";
    taskButton.textContent = task.task_id;
    taskButton.addEventListener("click", () => loadTask(task.task_id));
    taskCell.append(taskButton);
    row.append(taskCell);
    [operatorLabels[task.operator] || task.operator, `[${task.shape.join(", ")}]`, dtypeLabel(task.dtype)].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status status-${task.status}`;
    status.textContent = statusLabel(task.status);
    statusCell.append(status);
    row.append(statusCell);
    const createdCell = document.createElement("td");
    createdCell.textContent = new Date(task.created_at).toLocaleString();
    row.append(createdCell);
    taskListBody.append(row);
  });
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, { headers: { "Content-Type": "application/json" }, ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === "object" ? `${detail.code}: ${detail.message}` : detail || "请求失败");
  }
  return data;
}

async function loadTasks() {
  const version = ++listRequest;
  const params = new URLSearchParams({ limit: PAGE_SIZE, offset: currentOffset });
  if (statusFilter.value) params.set("status", statusFilter.value);
  const results = await request(`/tasks?${params}`);
  if (version === listRequest) renderTaskList(results);
}

async function loadTask(taskId) {
  const version = ++watchVersion;
  setMessage("正在加载任务详情……");
  try {
    const result = await request(`/tasks/${encodeURIComponent(taskId)}`);
    if (version !== watchVersion) return;
    renderTask(result);
    setMessage("任务详情已加载。");
    window.scrollTo({ top: document.querySelector("#task-detail").offsetTop - 24, behavior: "smooth" });
    if (!terminal.has(result.task.status)) await watchTask(taskId, version);
  } catch (error) {
    if (version === watchVersion) setMessage(error.message, true);
  }
}

async function watchTask(taskId, version) {
  let previousStatus;
  while (version === watchVersion) {
    const result = await request(`/tasks/${encodeURIComponent(taskId)}`);
    if (version !== watchVersion) return;
    renderTask(result);
    if (previousStatus !== result.task.status) {
      previousStatus = result.task.status;
      loadTasks().catch(() => {});
    }
    if (terminal.has(result.task.status)) {
      if (version === watchVersion) {
        const failed = result.task.status === "failed";
        setMessage(failed ? "任务执行失败。" : "任务已完成。", failed);
      }
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 800));
  }
}

async function submitTask(path, payload, submitButton) {
  setMessage("正在提交任务……");
  submitButton.disabled = true;
  const version = ++watchVersion;
  try {
    const { task_id: taskId } = await request(path, { method: "POST", body: JSON.stringify(payload) });
    if (version !== watchVersion) return;
    currentOffset = 0;
    const result = await request(`/tasks/${encodeURIComponent(taskId)}`);
    if (version !== watchVersion) return;
    renderTask(result);
    document.querySelector("#pipeline-title").scrollIntoView({ behavior: "smooth", block: "center" });
    setMessage("任务已提交，可在执行进度中查看阶段。");
    await watchTask(taskId, version);
  } catch (error) {
    if (version === watchVersion) setMessage(error.message, true);
  } finally {
    submitButton.disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const formData = new FormData(form);
  const shape = formData.get("shape").split(",").map((value) => Number(value.trim()));
  if (shape.length !== 1 || shape.some((dimension) => !Number.isInteger(dimension) || dimension <= 0)) {
    setMessage("当前仅支持一维输入，请填写一个正整数，例如 4。", true);
    return;
  }
  submitTask("/tasks/submit", {
    operator: formData.get("operator"), description: formData.get("description") || null,
    shape, dtype: formData.get("dtype"),
  }, form.querySelector("button[type=submit]"));
});

promptForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const prompt = new FormData(promptForm).get("prompt").trim();
  if (!prompt) {
    setMessage("请输入算子需求。", true);
    return;
  }
  submitTask("/workbench/submit", { prompt }, promptForm.querySelector("button[type=submit]"));
});
promptForm.querySelectorAll("[data-prompt]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = promptForm.elements.namedItem("prompt");
    input.value = button.dataset.prompt;
    input.focus();
  });
});

refreshButton.addEventListener("click", () => currentTaskId && loadTask(currentTaskId));
listRefreshButton.addEventListener("click", () => loadTasks().catch((error) => setMessage(error.message, true)));
statusFilter.addEventListener("change", () => { currentOffset = 0; loadTasks().catch((error) => setMessage(error.message, true)); });
previousPageButton.addEventListener("click", () => { currentOffset = Math.max(0, currentOffset - PAGE_SIZE); loadTasks().catch((error) => setMessage(error.message, true)); });
nextPageButton.addEventListener("click", () => { if (currentOffset + PAGE_SIZE < currentTotal) currentOffset += PAGE_SIZE; loadTasks().catch((error) => setMessage(error.message, true)); });

loadTasks().catch((error) => setMessage(error.message, true));
