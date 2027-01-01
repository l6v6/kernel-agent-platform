"""CPU-only tests for opt-in Phase 3 adapters. No API or GPU calls."""
import io
import json
import subprocess
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient

from agent.llm_generator import LLMConfig, LLMGenerator, create_llm_generator
from backend.main import create_app
from contracts import ExecutionResult, GenerationResult, Task, TestCase
from evaluator.benchmark import measure_gpu
from executor.docker_gpu import DockerGPUExecutor, GPUConfig
from storage import SQLiteTaskRepository
from storage.knowledge_repository import SQLiteKnowledgeRepository

SOURCE = "import triton\n@triton.jit\ndef kernel(): pass\ndef launch(a,b): return a+b"
GPU_RESPONSE = "KERNEL_AGENT_RESULT=" + json.dumps({
    "output": [1, 3, 5], "latency_ms": 0.2,
    "environment": {
        "device_name": "Test GPU", "compute_capability": "8.9",
        "torch_version": "2.8.0", "triton_version": "3.4.0", "cuda_version": "12.9",
    },
})


def task():
    return Task(task_id="test", operator="vector_add", dtype="float32", shape=[3])


def case():
    return TestCase(case_id="test", inputs={"a": [0., 1., 2.], "b": [1., 2., 3.]},
                    expected_output=[1., 3., 5.])


def test_configuration_requires_explicit_resources(monkeypatch):
    for key in ("KERNEL_AGENT_LLM_BASE_URL", "KERNEL_AGENT_LLM_MODEL",
                "KERNEL_AGENT_LLM_API_KEY", "KERNEL_AGENT_GPU_IMAGE", "KERNEL_AGENT_GPU_DEVICE"):
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(ValueError):
        LLMConfig.from_env()
    with pytest.raises(ValueError):
        GPUConfig.from_env()
    monkeypatch.setenv("KERNEL_AGENT_LLM_BASE_URL", "http://example.com/v1")
    monkeypatch.setenv("KERNEL_AGENT_LLM_MODEL", "test")
    monkeypatch.setenv("KERNEL_AGENT_LLM_API_KEY", "secret")
    with pytest.raises(ValueError):
        LLMConfig.from_env()
    monkeypatch.setenv("KERNEL_AGENT_LLM_BASE_URL", "https://example.com/v1")
    assert "secret" not in repr(LLMConfig.from_env())


def test_llm_request_and_error_sanitization(monkeypatch):
    def fake_open(request, timeout):
        assert request.full_url == "https://example.com/v1/chat/completions"
        assert request.get_header("Authorization") == "Bearer secret"
        assert json.loads(request.data)["model"] == "test"
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": "```python\n" + SOURCE + "\n```"}}]}).encode())
    monkeypatch.setattr("agent.llm_generator.urlopen", fake_open)
    generator = LLMGenerator(LLMConfig("https://example.com/v1", "test", "secret"))
    result = generator(task())
    assert result.success and result.code == SOURCE
    def fail(*args, **kwargs):
        raise HTTPError("secret", 429, "secret", {}, None)
    monkeypatch.setattr("agent.llm_generator.urlopen", fail)
    result = generator(task())
    assert not result.success and "429" in result.error.message
    assert "secret" not in result.error.message


def test_codex_provider_uses_launcher_and_extracts_final_message(monkeypatch):
    monkeypatch.setenv("KERNEL_AGENT_LLM_PROVIDER", "codex")
    monkeypatch.setenv("CODEX_REFRESH_TOKEN_URL_OVERRIDE", "test-renewal-url")
    monkeypatch.delenv("KERNEL_AGENT_LLM_API_KEY", raising=False)

    def fake_run(command, **kwargs):
        assert "codex -a never exec" in " ".join(command)
        assert b"shape: [3]" in kwargs["input"]
        assert "env" not in kwargs
        event = {"type": "item.completed",
                 "item": {"type": "agent_message", "text": SOURCE}}
        return subprocess.CompletedProcess(command, 0, json.dumps(event).encode())

    monkeypatch.setattr("agent.llm_generator.subprocess.run", fake_run)
    assert create_llm_generator()(task()).code == SOURCE


def test_ssh_gpu_timeout_cleans_up_on_same_host(monkeypatch):
    config = GPUConfig("approved-image", "0", ssh_host="wz6")
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        assert command[0] == "ssh" and command[-2] == "wz6"
        if "input" in kwargs:
            size = len(kwargs["input"].encode("utf-8"))
            assert command[-1].startswith(f"head -c {size} | docker run ")
            raise subprocess.TimeoutExpired(command, 10)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr("executor.docker_gpu.subprocess.run", fake_run)
    source = GenerationResult(success=True, code=SOURCE, language="triton")
    assert not DockerGPUExecutor(config)(task(), source, case()).success
    name = calls[0][-1].split("--name ")[1].split()[0]
    assert calls[1][-1] == f"docker rm -f {name}"


def test_gpu_worker_protocol_and_timeout(monkeypatch):
    executor = DockerGPUExecutor(GPUConfig("approved-image", "0"))
    generation = GenerationResult(success=True, code="source", language="triton")
    started = []

    def fake_run(command, **kwargs):
        if command[1:3] == ["rm", "-f"]:
            assert command[-1] == started[0]
            raise subprocess.TimeoutExpired(command, 15)
        assert "--network" in command and "none" in command
        assert "--rm" not in command
        started.append(command[command.index("--name") + 1])
        assert json.loads(kwargs["input"])["code"] == "source"
        return subprocess.CompletedProcess(command, 0, GPU_RESPONSE, "")
    monkeypatch.setattr("executor.docker_gpu.subprocess.run", fake_run)
    result = executor(task(), generation, case())
    assert result.success and result.output == [1, 3, 5]
    assert measure_gpu(task(), result).is_simulated is False
    def timeout(command, **kwargs):
        if command[1] == "run":
            raise subprocess.TimeoutExpired(command, 10)
        assert command[1:3] == ["rm", "-f"]
        return subprocess.CompletedProcess(command, 0)
    monkeypatch.setattr("executor.docker_gpu.subprocess.run", timeout)
    assert not executor(task(), generation, case()).success
    with pytest.raises(ValueError):
        measure_gpu(task(), ExecutionResult(success=True, output=[1]))


def test_real_mode_composes_pipeline_with_stubbed_resources(monkeypatch, tmp_path):
    for key, value in {
        "KERNEL_AGENT_MODE": "real", "KERNEL_AGENT_LLM_BASE_URL": "https://example.com/v1",
        "KERNEL_AGENT_LLM_MODEL": "test", "KERNEL_AGENT_LLM_API_KEY": "secret",
        "KERNEL_AGENT_GPU_IMAGE": "approved-image", "KERNEL_AGENT_GPU_DEVICE": "0",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr("agent.llm_generator.urlopen", lambda *a, **kw: io.BytesIO(
        json.dumps({"choices": [{"message": {"content": SOURCE}}]}).encode()))
    monkeypatch.setattr("executor.docker_gpu.subprocess.run", lambda *a, **kw:
        subprocess.CompletedProcess(a[0], 0, GPU_RESPONSE, ""))
    path = tmp_path / "test.sqlite3"
    client = TestClient(create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path)))
    response = client.post("/api/tasks", json={"operator": "vector_add", "shape": [3]})
    assert response.status_code == 201
    data = response.json()
    assert data["task"]["status"] == "completed"
    assert data["benchmark"]["is_simulated"] is False
    assert data["benchmark"]["measurement_method"] == "cuda_events"
    assert data["benchmark"]["gpu_environment"]["device_name"] == "Test GPU"
    assert data["benchmark"]["gpu_environment"]["image"] == "approved-image"
    with TestClient(create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path))) as reopened:
        assert reopened.get(f"/api/tasks/{data['task']['task_id']}").json() == data


def test_background_submission_persists_progress_visible_during_execution(tmp_path):
    path = tmp_path / "progress.sqlite3"
    app = create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path))
    manager = app.state.task_manager
    original = manager.executor

    def execute(task, source, test_case):
        snapshot = SQLiteTaskRepository(path).get_task_result(task.task_id)
        assert snapshot.task.status == "running"
        assert snapshot.generation == source
        assert [step.status.value for step in snapshot.task.progress] == [
            "pending", "generating", "generated", "running",
        ]
        return original(task, source, test_case)

    manager.executor = execute
    with TestClient(app) as client:
        response = client.post("/api/tasks/submit", json={"operator": "vector_add", "shape": [3]})
        assert response.status_code == 202
        result = client.get(f"/api/tasks/{response.json()['task_id']}").json()
    assert [step["status"] for step in result["task"]["progress"]] == [
        "pending", "generating", "generated", "running", "evaluating", "completed",
    ]
