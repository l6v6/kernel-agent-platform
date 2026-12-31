"""Run from the project root with python -m scripts.phase3_check."""

import argparse
import json
import math
import shutil
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from agent.llm_generator import create_llm_generator
from backend.task_manager import TaskManager
from contracts import GenerationResult, Task, TaskCreate, TestCase
from contracts.results import TaskResult
from evaluator.benchmark import measure_gpu
from evaluator.correctness import evaluate
from evaluator.ground_truth import compute_expected
from executor.docker_gpu import DockerGPUExecutor, GPUConfig


REFERENCE = """import torch
import triton
import triton.language as tl

@triton.jit
def add_kernel(a, b, out, n, BLOCK: tl.constexpr):
    offsets = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK)
    mask = offsets < n
    x = tl.load(a + offsets, mask=mask, other=0.0)
    y = tl.load(b + offsets, mask=mask, other=0.0)
    tl.store(out + offsets, x + y, mask=mask)

def launch(a, b):
    out = torch.empty_like(a)
    n = a.numel()
    add_kernel[(triton.cdiv(n, 256),)](a, b, out, n, BLOCK=256)
    return out
"""


def check_http(port):
    tasks_url = f"http://127.0.0.1:{port}/api/tasks"
    for size in (1024, 1031):
        request = TaskCreate(operator="vector_add", shape=[size], dtype="float32")
        try:
            with urlopen(Request(tasks_url, data=request.model_dump_json().encode(),
                                 headers={"Content-Type": "application/json"}), timeout=1250) as response:
                result = TaskResult.model_validate(json.load(response))
            if result.task.status != "completed":
                stage = result.task.failure_stage
                error = next((part.error.message for part in (result.generation, result.execution)
                              if part and part.error), "")
                raise SystemExit(f"{size} 任务 {result.task.task_id} 失败，阶段 {stage}。{error}")
            with urlopen(f"{tasks_url}/{result.task.task_id}", timeout=10) as response:
                saved = TaskResult.model_validate(json.load(response))
        except (URLError, OSError, ValueError) as exc:
            raise SystemExit(f"{size} HTTP 验收失败：{type(exc).__name__}") from None
        if saved != result:
            raise SystemExit(f"{size} 任务 {result.task.task_id} 的读回结果有差异")
        check_measurement(size, saved.evaluation, saved.benchmark)
        print(f"任务 {saved.task.task_id} 已从 API 读回")


def check_measurement(size, evaluation, benchmark):
    if not evaluation or not evaluation.passed:
        raise SystemExit(f"{size} 正确性检查失败")
    if (not benchmark or benchmark.is_simulated or benchmark.measurement_method != "cuda_events"
            or not math.isfinite(benchmark.latency_ms) or benchmark.latency_ms <= 0
            or not benchmark.gpu_environment):
        raise SystemExit(f"{size} CUDA 计时或环境记录无效")
    print(f"{size} 正确性通过，平均耗时 {benchmark.latency_ms:.6f} ms")


def check(mode):
    try:
        if mode != "llm":
            executor = DockerGPUExecutor(GPUConfig.from_env())
            program = "ssh" if executor.config.ssh_host else "docker"
            if not shutil.which(program):
                raise SystemExit(f"未找到 {program}，请检查 PATH。")
        if mode != "gpu":
            generator = create_llm_generator()
    except ValueError:
        raise SystemExit("配置缺失或无效，请检查所选模式的环境变量和超时设置。") from None

    for size in (1024, 1031):
        request = TaskCreate(operator="vector_add", shape=[size], dtype="float32")
        task = Task(task_id=uuid4().hex, **request.model_dump())
        if mode == "llm":
            result = generator(task)
            if not result.success:
                raise SystemExit(result.error.message)
            print(f"{size} 模型生成和源码结构检查通过")
            return

        if mode == "gpu":
            inputs = {"a": [float(i) for i in range(size)], "b": [-0.5] * size}
            expected = compute_expected(task, inputs)
            case = TestCase(case_id="gpu-check", inputs=inputs, expected_output=expected)
            source = GenerationResult(success=True, code=REFERENCE, language="triton")
            execution = executor(task, source, case)
            if not execution.success:
                raise SystemExit(execution.error.message)
            evaluation = evaluate(expected, execution.output)
            benchmark = measure_gpu(task, execution) if evaluation.passed else None
        else:
            manager = TaskManager(generator, executor, compute_expected, evaluate, measure_gpu)
            result = manager.create_task(request)
            for stage in (result.generation, result.execution):
                if stage and stage.error:
                    raise SystemExit(stage.error.message)
            if result.task.status != "completed":
                raise SystemExit(f"{size} 任务失败，阶段 {result.task.failure_stage}")
            evaluation, benchmark = result.evaluation, result.benchmark

        check_measurement(size, evaluation, benchmark)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 3 联调")
    parser.add_argument("mode", choices=["llm", "gpu", "full", "http"])
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    if args.mode == "http":
        check_http(args.port)
    else:
        check(args.mode)
