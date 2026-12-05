const API_BASE = "/api";

const form = document.querySelector("#task-form");
const formMessage = document.querySelector("#form-message");
const refreshButton = document.querySelector("#refresh-button");
const emptyState = document.querySelector("#empty-state");
const taskDetail = document.querySelector("#task-detail");
let currentTaskId = null;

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
  if (value === null || value === undefined) return "暂无数据";
  return JSON.stringify(value, null, 2);
}

function renderTask(result) {
  const task = result.task;
  currentTaskId = task.task_id;
  emptyState.classList.add("hidden");
  taskDetail.classList.remove("hidden");
  refreshButton.disabled = false;

  document.querySelector("#task-summary").textContent = `最近任务：${task.task_id}`;
  document.querySelector("#task-id").textContent = task.task_id;
  document.querySelector("#task-status").textContent = task.status;
  document.querySelector("#task-operator").textContent = task.operator;
  document.querySelector("#task-shape").textContent = `[${task.shape.join(", ")}]`;
  document.querySelector("#task-dtype").textContent = task.dtype;

  const generation = result.generation;
  document.querySelector("#generation-code").textContent = generation?.code || "暂无生成代码";
  showError("generation-error", generation?.error);

  const execution = result.execution;
  document.querySelector("#execution-output").textContent = formatValue(execution?.output);
  showError("execution-error", execution?.error);

  const evaluation = result.evaluation;
  const evaluationElement = document.querySelector("#evaluation-result");
  evaluationElement.className = `evaluation-card ${evaluation ? (evaluation.passed ? "pass" : "fail") : ""}`;
  evaluationElement.textContent = evaluation
    ? `${evaluation.passed ? "通过" : "失败"}：${evaluation.message}（最大绝对误差：${evaluation.max_abs_error ?? "—"}，容差：${evaluation.tolerance}）`
    : "暂无评估结果";

  const benchmark = result.benchmark;
  document.querySelector("#benchmark-result").innerHTML = benchmark
    ? `<strong>${benchmark.latency_ms} ms</strong> · ${benchmark.measurement_method} · ${benchmark.is_simulated ? "模拟数据，不代表真实 GPU 性能" : "实测数据"}`
    : "暂无性能记录";
}

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === "object" ? `${detail.code}: ${detail.message}` : detail || "请求失败");
  }
  return data;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const formData = new FormData(form);
  const shape = formData.get("shape").split(",").map((value) => Number(value.trim()));

  if (shape.some((dimension) => !Number.isInteger(dimension) || dimension <= 0)) {
    setMessage("Shape 必须由正整数组成，例如 4 或 4,8。", true);
    return;
  }

  setMessage("正在提交任务……");
  try {
    const result = await request("/tasks", {
      method: "POST",
      body: JSON.stringify({
        operator: formData.get("operator"),
        description: formData.get("description") || null,
        shape,
        dtype: formData.get("dtype"),
      }),
    });
    renderTask(result);
    setMessage("任务提交成功。");
  } catch (error) {
    setMessage(error.message, true);
  }
});

refreshButton.addEventListener("click", async () => {
  if (!currentTaskId) return;
  setMessage("正在刷新任务……");
  try {
    renderTask(await request(`/tasks/${encodeURIComponent(currentTaskId)}`));
    setMessage("任务已刷新。");
  } catch (error) {
    setMessage(error.message, true);
  }
});
