
from evaluator.benchmark import measure
from contracts.results import ExecutionResult


def test_measure_returns_simulated_result():
    """测试模拟性能结果是否符合约定。"""

    execution_result = ExecutionResult(
        success=True,
        output=[6, 8, 10, 12],
        error=None,
    )

    result = measure(
        task=None,
        execution_result=execution_result,
    )

    assert result.latency_ms == 0.05
    assert result.is_simulated is True
    assert result.measurement_method == "mock"
    assert "不代表真实 GPU 性能" in result.note
