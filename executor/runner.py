
"""
Mock Executor for phase one.

Responsibilities:
1. Validate the task, generation result and test case.
2. Support the vector_add operator in phase one.
3. Produce a controlled simulated output.
4. Return the shared ExecutionResult model.

Important:
This module does NOT execute generated source code.
It simulates the operator result using the operator definition
and the supplied test inputs.
"""

import math
from numbers import Real

from pydantic import ValidationError

from contracts import (
    ErrorInfo,
    ExecutionResult,
    GenerationResult,
    Task,
    TestCase,
)


def _failure(
    message: str,
    code: str = "EXECUTION_ERROR",
) -> ExecutionResult:
    """
    Build a unified execution failure result.
    """

    return ExecutionResult(
        success=False,
        output=None,
        error=ErrorInfo(
            code=code,
            message=message,
        ),
    )


def _validate_vector(
    values,
    expected_size: int,
    input_name: str,
) -> list[float] | None:
    """
    Validate one vector and convert its elements to float.

    Return None if the input is invalid.
    """

    if not isinstance(values, (list, tuple)):
        return None

    if len(values) != expected_size:
        return None

    validated_values = []

    for value in values:
        # bool is a subclass of int in Python.
        # It should not be accepted as a numeric tensor value.
        if isinstance(value, bool) or not isinstance(value, Real):
            return None

        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            return None

        if not math.isfinite(number):
            return None

        validated_values.append(number)

    return validated_values


def _simulate_vector_add(
    task: Task,
    test_case: TestCase,
) -> list[float] | None:
    """
    Simulate one-dimensional vector_add.

    This function calculates the result from test inputs.
    It does not execute generation_result.code.
    """

    if task.operator != "vector_add":
        return None

    if task.dtype != "float32":
        return None

    # Phase one only supports one-dimensional vector_add.
    if len(task.shape) != 1:
        return None

    expected_size = task.shape[0]

    # Inputs must contain exactly a and b.
    if set(test_case.inputs.keys()) != {"a", "b"}:
        return None

    a = _validate_vector(
        test_case.inputs["a"],
        expected_size,
        "a",
    )

    b = _validate_vector(
        test_case.inputs["b"],
        expected_size,
        "b",
    )

    if a is None or b is None:
        return None

    output = []

    for x, y in zip(a, b):
        result = x + y

        if not math.isfinite(result):
            return None

        output.append(result)

    return output


def run(
    task: Task,
    generation_result: GenerationResult,
    test_case: TestCase,
) -> ExecutionResult:
    """
    Execute a task using the phase-one Mock Executor.

    Args:
        task:
            The task to execute.

        generation_result:
            The result returned by the Generator.

        test_case:
            The test inputs and expected output.

    Returns:
        ExecutionResult:
            A shared result model containing the simulated output
            or an error.
    """

    # 1. Validate input object types.
    if not isinstance(task, Task):
        return _failure(
            "Invalid task: expected a contracts.Task instance.",
            "INVALID_TASK",
        )

    if not isinstance(generation_result, GenerationResult):
        return _failure(
            "Invalid generation result.",
            "INVALID_GENERATION_RESULT",
        )

    if not isinstance(test_case, TestCase):
        return _failure(
            "Invalid test case.",
            "INVALID_TEST_CASE",
        )

    # 2. Revalidate models defensively.
    # This also catches invalid models created with model_construct
    # or model_copy(update=...).
    try:
        checked_task = Task.model_validate(
            task.model_dump()
        )

        checked_generation = GenerationResult.model_validate(
            generation_result.model_dump()
        )

        checked_test_case = TestCase.model_validate(
            test_case.model_dump()
        )

    except ValidationError:
        return _failure(
            "Input data does not satisfy the shared contracts.",
            "INVALID_INPUT",
        )

    # 3. The Generator must have succeeded.
    if not checked_generation.success:
        return _failure(
            "Code generation failed; execution was skipped.",
            "GENERATION_FAILED",
        )

    # 4. Check the supported operator and data type.
    if checked_task.operator != "vector_add":
        return _failure(
            "Only vector_add is supported in phase one.",
            "UNSUPPORTED_OPERATOR",
        )

    if checked_task.dtype != "float32":
        return _failure(
            "Only float32 is supported in phase one.",
            "UNSUPPORTED_DTYPE",
        )

    if len(checked_task.shape) != 1:
        return _failure(
            "Phase one only supports one-dimensional vector_add.",
            "UNSUPPORTED_SHAPE",
        )

    # 5. Simulate execution.
    try:
        output = _simulate_vector_add(
            checked_task,
            checked_test_case,
        )

    except Exception:
        return _failure(
            "Mock execution failed unexpectedly.",
            "EXECUTION_ERROR",
        )

    if output is None:
        return _failure(
            "Invalid vector_add input data.",
            "INVALID_INPUT",
        )

    # 6. Return the shared ExecutionResult model.
    return ExecutionResult(
        success=True,
        output=output,
        error=None,
    )
