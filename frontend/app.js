const API_BASE = window.location.port === "8765" ? "http://127.0.0.1:8000/api" : "/api";
const PAGE_SIZE = 20;
const form = document.querySelector("#task-form");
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
let currentTaskId = null;
let currentOffset = 0;
let currentTotal = 0;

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
  document.querySelector("#benchmark-result").textContent = benchmark ? `${benchmark.latency_ms} ms · ${benchmark.measurement_method} · ${benchmark.is_simulated ? "模拟数据，不代表真实 GPU 性能" : "实测数据"}` : "暂无性能记录";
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
  setMessage("正在加载任务详情……");
  try {
    renderTask(await request(`/tasks/${encodeURIComponent(taskId)}`));
    setMessage("任务详情已加载。");
    window.scrollTo({ top: document.querySelector("#task-detail").offsetTop - 24, behavior: "smooth" });
  } catch (error) {
    setMessage(error.message, true);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(form);
  const shape = formData.get("shape").split(",").map((value) => Number(value.trim()));
  if (shape.length !== 1 || shape.some((dimension) => !Number.isInteger(dimension) || dimension <= 0)) {
    setMessage("当前仅支持一个正整数 Shape，例如 4。", true);
    return;
  }
  setMessage("正在提交任务……");
  try {
    const result = await request("/tasks", { method: "POST", body: JSON.stringify({ operator: formData.get("operator"), description: formData.get("description") || null, shape, dtype: formData.get("dtype") }) });
    renderTask(result);
    currentOffset = 0;
    await loadTasks();
    setMessage("任务提交成功。");
  } catch (error) {
    setMessage(error.message, true);
  }
});

refreshButton.addEventListener("click", () => currentTaskId && loadTask(currentTaskId));
listRefreshButton.addEventListener("click", () => loadTasks().catch((error) => setMessage(error.message, true)));
statusFilter.addEventListener("change", () => { currentOffset = 0; loadTasks().catch((error) => setMessage(error.message, true)); });
previousPageButton.addEventListener("click", () => { currentOffset = Math.max(0, currentOffset - PAGE_SIZE); loadTasks().catch((error) => setMessage(error.message, true)); });
nextPageButton.addEventListener("click", () => { if (currentOffset + PAGE_SIZE < currentTotal) currentOffset += PAGE_SIZE; loadTasks().catch((error) => setMessage(error.message, true)); });

loadTasks().catch((error) => setMessage(error.message, true));
