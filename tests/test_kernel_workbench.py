import pytest
from fastapi.testclient import TestClient

from agent.llm_generator import LLMConfig, LLMGenerator
from backend.main import create_app
from contracts import GenerationResult
from contracts.task import Task
from contracts.workbench import KERNELBENCH_CASE, parse_prompt
from storage import SQLiteTaskRepository
from storage.knowledge_repository import SQLiteKnowledgeRepository


@pytest.mark.parametrize(("prompt", "operator", "shape"), [
    ("生成长度 1031 的 float32 向量加法", "vector_add", [1031]),
    ("做一个 FP32 的 ReLU", "relu", [1031]),
    ("帮我生成一个矩阵乘法", "matmul", [128, 128, 128]),
    ("矩阵乘法 128×64 与 64×96", "matmul", [128, 64, 96]),
    ("生成长度 1031 的向量逐元素乘法", "vector_mul", [1031]),
    ("生成 32×129 的 float32 矩阵按行求和", "row_sum", [32, 129]),
    ("row_sum 16x63 dim=-1", "row_sum", [16, 63]),
    ("对长度 1031 的向量做 Softmax", "softmax", [1031]),
    ("生成长度 1048576 的 FP32 融合 SiLU 乘法", "fused_silu_mul", [1048576]),
    ("fused_silu_mul 16777216", "fused_silu_mul", [16777216]),
    ("对 32×129 的矩阵做 Softmax，沿最后一维", "softmax", [32, 129]),
    ("KernelBench L1 #1", "matmul", [4096, 4096, 4096]),
])
def test_prompt_parsing(prompt, operator, shape):
    assert parse_prompt(prompt)[:2] == (operator, shape)


@pytest.mark.parametrize("prompt", [
    "矩阵乘法 128×64 和 65×96", "矩阵乘法 800×128×96", "浮点数排序", "ReLU int8",
    "KernelBench L1 #2",
    "向量相乘，计算内积",
    "按行求和 129",
    "row_sum 513x129",
    "Softmax 4097",
    "Softmax 8x17 dim=0", "Softmax 8x17 dim=-1.5",
    "matmul 32x-64x64",
    "FP16 BF16 matmul 128x64x96", "KernelBench L1 #1 FP16",
    "fused_silu_mul 16777217",
    "Softmax 8x17x3",
])
def test_prompt_rejects_unsupported_requests(prompt):
    with pytest.raises(ValueError):
        parse_prompt(prompt)


@pytest.mark.parametrize(("operator", "shape", "signature", "expected_operation"), [
    ("vector_mul", [1031], "launch(a, b)", "elementwise product"),
    ("row_sum", [32, 129], "launch(a)", "Sum each row"),
    ("softmax", [32, 129], "launch(a)", "Subtract the corresponding maximum"),
])
def test_new_operators_send_matching_launch_contract(monkeypatch, operator, shape, signature,
                                                     expected_operation):
    generator = LLMGenerator(LLMConfig("https://example.com/v1", "test", "test"))

    def generate(prompt, task_prompt):
        assert signature in prompt
        assert expected_operation in prompt
        assert f"Operator: {operator}" in task_prompt
        return "import triton\n@triton.jit\ndef kernel(): pass\ndef launch(*args): pass"

    monkeypatch.setattr(generator, "_generate_source", generate)
    task = Task(task_id="test", operator=operator, shape=shape, prompt=operator)
    assert generator(task).success


@pytest.mark.parametrize(("prompt", "shape", "dtype"), [
    ("生成FP16矩阵乘法128×64×96", [128, 64, 96], "float16"),
    ("对 32×129 的 BF16 矩阵做 Softmax", [32, 129], "bfloat16"),
    ("float16 向量加法 1031", [1031], "float16"),
    ("用 bfloat16 生成 ReLU", [1031], "bfloat16"),
])
def test_prompt_precision_does_not_change_shape(prompt, shape, dtype):
    assert parse_prompt(prompt)[1:] == (shape, None, dtype)


def test_prompt_to_compare_publish_retrieve_and_kernelbench(monkeypatch, tmp_path):
    for key, value in {
        "KERNEL_AGENT_MODE": "real", "KERNEL_AGENT_LLM_PROVIDER": "openai-compatible",
        "KERNEL_AGENT_LLM_BASE_URL": "https://example.com/v1", "KERNEL_AGENT_LLM_MODEL": "test",
        "KERNEL_AGENT_LLM_API_KEY": "test", "KERNEL_AGENT_GPU_IMAGE": "test-image",
        "KERNEL_AGENT_GPU_DEVICE": "0", "KERNELBENCH_DIR": str(tmp_path),
    }.items():
        monkeypatch.setenv(key, value)
    (tmp_path / KERNELBENCH_CASE).write_text("# reference fixture", encoding="utf-8")
    revision = "423217d9fda91e0c2d67e4a43bf62f96f6d104f1"
    (tmp_path / "revision.txt").write_text(revision, encoding="ascii")
    generated = []
    evaluations = []

    def generate(self, task, guidance):
        generated.append((task.operator, guidance, task.dtype))
        code = "import triton\n@triton.jit\ndef kernel(): pass\ndef launch(*x): pass"
        return GenerationResult(success=True, language="triton", code=code)

    def evaluate(self, task, code, reference):
        evaluations.append(reference)
        environment = {"device_name": "Test GPU", "compute_capability": "8.9",
                       "torch_version": "2.8", "triton_version": "3.4", "cuda_version": "12.9"}
        if len(evaluations) == 1:
            return {"passed": False, "trials": 1, "error": "Mismatch", "environment": environment}
        return {"passed": True, "trials": 5, "max_abs_error": 0, "latency_ms": 0.1,
                "baseline_ms": 0.2, "speedup": 2, "environment": environment}

    monkeypatch.setattr("agent.llm_generator.LLMGenerator.__call__", generate)
    monkeypatch.setattr("executor.docker_gpu.DockerGPUExecutor.evaluate_candidate", evaluate)
    path = tmp_path / "tasks.sqlite3"
    app = create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path))
    prompt = "生成尺寸 17×32×25 的 float32 矩阵乘法"
    with TestClient(app) as client:
        assert 'id="prompt-form"' in client.get("/").text
        def run(text):
            response = client.post("/api/workbench/submit", json={"prompt": text})
            assert response.status_code == 202
            return client.get(f"/api/tasks/{response.json()['task_id']}").json()

        first = run(prompt)
        outcome = first["workbench"]
        assert first["task"]["status"] == "completed"
        assert outcome["winner"] == 2
        assert outcome["failure_ids"] and outcome["experience_id"]
        assert [event["status"] for event in outcome["events"]] == [
            "retrieving", "generating", "running", "evaluating", "optimizing",
            "running", "evaluating", "publishing", "completed",
        ]
        assert "修复" in outcome["events"][4]["message"]
        kernel = client.get(f"/api/knowledge/kernels/{outcome['knowledge_id']}").json()
        assert kernel["validation_status"] == "performance_verified"
        assert kernel["performance_metrics"]["speedup"] == 2
        assert "Mismatch" in generated[1][1]

        second = run(prompt)
        assert outcome["knowledge_id"] in second["workbench"]["references"]
        assert outcome["knowledge_id"] in generated[2][1]
        assert any(reference["id"] == outcome["knowledge_id"] and reference["type"] == "kernel"
                   for reference in second["workbench"]["reference_details"])
        official = run("KernelBench L1 #1")
        assert official["task"]["kernelbench_case"] == KERNELBENCH_CASE
        assert official["task"]["kernelbench_revision"] == revision
        assert evaluations[-2:] == ["# reference fixture", "# reference fixture"]
        fp16 = run("FP16 " + prompt.replace("float32", ""))
        assert fp16["task"]["dtype"] == "float16" and generated[-1][2] == "float16"
        assert fp16["workbench"]["references"] == []
        fp16_kernel = client.get(f"/api/knowledge/kernels/{fp16['workbench']['knowledge_id']}").json()
        assert fp16_kernel["supported_dtypes"] == ["float16"]
        edited = client.put(f"/api/knowledge/kernels/{outcome['knowledge_id']}", json={
            "code": "def launch(a, b): return a",
        }).json()
        assert edited["validation_status"] == "unverified"
        assert edited["performance_metrics"] == {}

    with TestClient(create_app(SQLiteTaskRepository(path), SQLiteKnowledgeRepository(path))) as restarted:
        assert restarted.get(f"/api/tasks/{first['task']['task_id']}").json() == first
