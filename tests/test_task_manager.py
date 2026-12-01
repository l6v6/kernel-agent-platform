
from contracts.task import TaskCreate
from contracts.results import (
    GenerationResult,
    ExecutionResult,
    EvaluationResult,
    BenchmarkResult,
)

from backend.task_manager import TaskManager


def mock_generator(task):
    """模拟代码生成成功。"""
    return GenerationResult(
        success=True,
        code="mock vector_add kernel",
        language="python",
        error=None,
    )


def mock_executor(task, generation_result, test_case):
    """模拟算子执行成功。"""
    a = test_case.inputs["a"]
    b = test_case.inputs["b"]

    output = [
        a[i] + b[i]
        for i in range(len(a))
    ]

    return ExecutionResult(
        success=True,
        output=output,
        error=None,
    )


def mock_ground_truth(task, inputs):
    """模拟可信参考计算。"""
    a = inputs["a"]
    b = inputs["b"]

    return [
        a[i] + b[i]
        for i in range(len(a))
    ]


def mock_evaluator(expected, actual, tolerance):
    """模拟正确性评估。"""
    passed = (
        len(expected) == len(actual)
        and all(
            abs(expected[i] - actual[i]) <= tolerance
            for i in range(len(expected))
        )
    )

    return EvaluationResult(
        passed=passed,
        expected=expected,
        actual=actual,
        max_abs_error=0.0 if passed else 1.0,
        tolerance=tolerance,
        message="结果一致" if passed else "结果不一致",
    )


def mock_benchmark(task, execution_result):
    """模拟性能评估。"""
    return BenchmarkResult(
        latency_ms=0.05,
        is_simulated=True,
        measurement_method="mock",
        note="模拟记录，不代表真实 GPU 性能",
    )


def test_task_manager_success():
    """测试完整任务流程是否成功。"""

    manager = TaskManager(
        generator=mock_generator,
        executor=mock_executor,
        ground_truth=mock_ground_truth,
        evaluator=mock_evaluator,
        benchmark=mock_benchmark,
    )

    request = TaskCreate(
        operator="vector_add",
        shape=[4],
        dtype="float32",
    )

    result = manager.create_task(request)

    assert result.task.status.value == "completed"
    assert result.generation.success is True
    assert result.execution.success is True
    assert result.evaluation.passed is True
    assert result.benchmark.is_simulated is True

    # 检查任务是否已经保存
    saved_result = manager.get_task(
        result.task.task_id
    )

    assert saved_result is not None
    assert saved_result.task.task_id == result.task.task_id
