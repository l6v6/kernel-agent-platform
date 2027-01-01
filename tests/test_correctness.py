import math
import pytest
from contracts import EvaluationResult
from evaluator.correctness import evaluate


def test_pass_and_inclusive_boundary():
    result = evaluate([1, 2], [1, 2.125], 0.125)
    assert isinstance(result, EvaluationResult)
    assert result.passed and result.max_abs_error == 0.125
    assert evaluate([], [], 0).passed


def test_mismatch_and_lengths():
    assert not evaluate([1], [2], 0.1).passed
    result = evaluate([1, 2], [1], 0.1)
    assert not result.passed and result.max_abs_error is None


@pytest.mark.parametrize("expected,actual,tolerance", [
    ([1], [1], -1), ([1], [1], math.nan), ([1], [1], True),
    ([1], [math.inf], 0.1), ([1], [math.nan], 0.1),
    ([1], [True], 0.1), ([1], [[1]], 0.1), ("1", [1], 0.1),
])
def test_invalid_inputs(expected, actual, tolerance):
    with pytest.raises(ValueError):
        evaluate(expected, actual, tolerance)
