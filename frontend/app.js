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
let watchVersion = 0;
let candidateSignature = null;
let candidateTaskId = null;

function setMessage(message, isError = false) {
  formMessage.textContent = message;
  formMessage.classList.toggle("error", isError);
}

function showError(targetId, error) {
  const target = document.querySelector(`#${targetId}`);
  target.textContent = error ? `${error.code || "ERROR"}: ${error.message || error}` : "";
  target.classList.toggle("hidden", !error);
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
    : `正在处理 · ${currentStages[activeIndex]?.label || task.status}`;
  if (pipelineStatus.textContent !== status) pipelineStatus.textContent = status;
}

function renderWorkbench(result) {
  const { task, workbench } = result;
  document.querySelector("#prompt-exchange").classList.toggle("hidden", !task.prompt);
  document.querySelector("#workbench-result").classList.toggle("hidden", !workbench);
  if (!workbench) return;
  document.querySelector("#prompt-user").textContent = task.prompt;
  const dimensions = task.operator === "matmul" ? "M×K×N" : "长度";
  document.querySelector("#prompt-assistant").textContent = `任务已解析为 ${task.operator} · ${task.dtype} · ${dimensions} ${task.shape.join("×")}${task.kernelbench_case ? " · KernelBench Level 1 #1" : ""}`;
  document.querySelector("#reuse-prompt").onclick = () => {
    const input = promptForm.elements.namedItem("prompt");
    input.value = task.prompt;
    input.focus();
  };
  const evidence = document.querySelector("#knowledge-evidence");
  evidence.textContent = workbench.references.length
    ? `知识引用 · ${workbench.references.join("、")}`
    : "暂无匹配的历史验证记录。";
  const rows = document.querySelector("#candidate-rows");
  const signature = JSON.stringify([task.task_id, workbench.winner, workbench.candidates]);
  if (candidateSignature !== signature) {
    const expandedRounds = candidateTaskId === task.task_id
      ? new Set([...rows.querySelectorAll("details[open]")].map((item) => item.dataset.round))
      : new Set();
    rows.replaceChildren();
    candidateTaskId = task.task_id;
    candidateSignature = signature;
    for (const candidate of workbench.candidates) {
      const row = document.createElement("tr");
      const values = [
        `第 ${candidate.round} 轮${candidate.round === workbench.winner ? " · 已选" : ""}`,
        candidate.passed ? `通过 ${candidate.trials}/5` : candidate.error || "未通过",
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
  document.querySelector("#task-status").textContent = task.status;
  document.querySelector("#task-operator").textContent = task.operator;
  document.querySelector("#task-shape").textContent = `[${task.shape.join(", ")}]`;
  document.querySelector("#task-dtype").textContent = task.dtype;
  document.querySelector("#failure-stage").textContent = task.failure_stage || "—";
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
  benchmarkDetails.textContent = benchmark ? `${benchmark.latency_ms} ms · ${benchmark.measurement_method} · ${benchmark.is_simulated ? "模拟数据，不代表真实 GPU 性能" : "实测数据"}` : "暂无性能记录";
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
    [task.operator, `[${task.shape.join(", ")}]`, task.dtype].forEach((value) => {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    });
    const statusCell = document.createElement("td");
    const status = document.createElement("span");
    status.className = `status status-${task.status}`;
    status.textContent = task.status;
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
  const params = new URLSearchParams({ limit: PAGE_SIZE, offset: currentOffset });
  if (statusFilter.value) params.set("status", statusFilter.value);
  renderTaskList(await request(`/tasks?${params}`));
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
  while (version === watchVersion) {
    const result = await request(`/tasks/${encodeURIComponent(taskId)}`);
    if (version !== watchVersion) return;
    renderTask(result);
    if (terminal.has(result.task.status)) {
      await loadTasks();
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
    setMessage("当前仅支持一个正整数 Shape，例如 4。", true);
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
