
"""
模拟性能评估模块。

第一阶段：
1. 不进行真实 GPU 性能测试。
2. 返回明确标记为模拟数据的 BenchmarkResult。
3. 为后续真实 GPU Benchmark 保留统一接口。
"""

from contracts.results import BenchmarkResult


# 第一阶段使用的模拟耗时。
# 这个数值只是演示数据，不代表真实算子性能。
MOCK_LATENCY_MS = 0.05


def measure(task, execution_result=None) -> BenchmarkResult:
    """
    生成一条模拟性能测试结果。

    参数：
        task:
            当前任务对象。

        execution_result:
            执行模块返回的结果。
            当前阶段只用于确认执行是否成功。

    返回：
        BenchmarkResult:
            统一的性能结果模型。
    """

    # 执行失败时，不应该生成看似正常的性能结果。
    if execution_result is not None and not execution_result.success:
        raise ValueError("执行失败，不能生成有效的性能记录。")

    return BenchmarkResult(
        latency_ms=MOCK_LATENCY_MS,
        is_simulated=True,
        measurement_method="mock",
        note="当前为模拟性能数据，不代表真实 GPU 性能。"
    )


def measure_gpu(task, execution_result=None) -> BenchmarkResult:
    """Use CUDA event timing only after successful GPU execution."""
    if (execution_result is None or not execution_result.success
            or execution_result.gpu_latency_ms is None):
        raise ValueError("A successful GPU measurement is required.")
    return BenchmarkResult(
        latency_ms=execution_result.gpu_latency_ms,
        is_simulated=False,
        measurement_method="cuda_events",
        note="Mean of 20 launches after 5 warmup launches.",
        gpu_environment=execution_result.gpu_environment,
    )
