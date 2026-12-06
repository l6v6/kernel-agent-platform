"""Correctness checks for the first-stage, one-dimensional vector output."""
import math
from numbers import Real

from contracts import EvaluationResult


def evaluate(expected, actual, tolerance=0.0001) -> EvaluationResult:
    """Compare finite numeric vectors using inclusive absolute tolerance.

    Different vector lengths are a failed comparison. Invalid types, non-finite
    numbers and invalid tolerance raise ValueError for the caller to handle.
    """
    if isinstance(tolerance, bool) or not isinstance(tolerance, Real):
        raise ValueError("tolerance must be a finite non-negative number")
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be a finite non-negative number")
    for name, vector in (("expected", expected), ("actual", actual)):
        if not isinstance(vector, (list, tuple)):
            raise ValueError(f"{name} must be a numeric vector")
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
                raise ValueError(f"{name} must contain only finite numbers")
    if len(expected) != len(actual):
        return EvaluationResult(passed=False, expected=expected, actual=actual,
                                max_abs_error=None, tolerance=tolerance,
                                message="向量长度不一致")
    errors = [abs(float(a) - float(b)) for a, b in zip(expected, actual)]
    if any(not math.isfinite(error) for error in errors):
        raise ValueError("absolute error is not finite")
    max_error = max(errors, default=0.0)
    passed = max_error <= tolerance
    return EvaluationResult(passed=passed, expected=expected, actual=actual,
                            max_abs_error=max_error, tolerance=tolerance,
                            message="结果一致" if passed else "结果超出容差")
