"""Run from the project root with python -m scripts.phase3_check."""

import argparse
import math
import shutil
from uuid import uuid4

from agent.llm_generator import create_llm_generator
from backend.task_manager import TaskManager
from contracts import GenerationResult, Task, TaskCreate, TestCase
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

        if not evaluation or not evaluation.passed:
            raise SystemExit(f"{size} 正确性检查失败")
        if (not benchmark or benchmark.is_simulated or benchmark.measurement_method != "cuda_events"
                or not math.isfinite(benchmark.latency_ms) or benchmark.latency_ms <= 0):
            raise SystemExit(f"{size} CUDA 计时无效")
        print(f"{size} 正确性通过，平均耗时 {benchmark.latency_ms:.6f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 3 联调")
    parser.add_argument("mode", choices=["llm", "gpu", "full"])
    check(parser.parse_args().mode)
