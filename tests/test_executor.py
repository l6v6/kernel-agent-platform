
"""
Tests for the phase-one Mock Executor.
"""

import math

import pytest

from contracts import (
    ErrorInfo,
    ExecutionResult,
    GenerationResult,
    Task,
    TestCase,
)
from executor import run


@pytest.fixture
def task():
    return Task(
        task_id="task_001",
        operator="vector_add",
        shape=[4],
        dtype="float32",
    )


@pytest.fixture
def generation_result():
    return GenerationResult(
        success=True,
        code=(
            "def vector_add(a, b):\n"
            "    return [x + y for x, y in zip(a, b)]\n"
        ),
        language="python",
        error=None,
    )


@pytest.fixture
def test_case():
    return TestCase(
        case_id="case_001",
        inputs={
            "a": [1, 2, 3, 4],
            "b": [5, 6, 7, 8],
        },
        expected_output=[6, 8, 10, 12],
        tolerance=0.0001,
    )


def assert_failure(result, expected_code=None):
    """
    Check the common failure result structure.
    """

    assert isinstance(result, ExecutionResult)
    assert result.success is False
    assert result.output is None
    assert isinstance(result.error, ErrorInfo)
    assert result.error.message

    if expected_code is not None:
        assert result.error.code == expected_code


def test_vector_add_success(
    task,
    generation_result,
    test_case,
):
    """
    Normal vector_add input should return the correct output.
    """

    result = run(
        task,
        generation_result,
        test_case,
    )

    assert isinstance(result, ExecutionResult)
    assert result.success is True
    assert result.output == [6.0, 8.0, 10.0, 12.0]
    assert result.error is None


def test_result_can_be_serialized(
    task,
    generation_result,
    test_case,
):
    """
    ExecutionResult should support JSON serialization.
    """

    result = run(
        task,
        generation_result,
        test_case,
    )

    serialized = result.model_dump_json()

    restored = ExecutionResult.model_validate_json(
        serialized
    )

    assert restored == result


def test_generation_failure(
    task,
    test_case,
):
    """
    Executor must not continue when generation has failed.
    """

    failed_generation = GenerationResult(
        success=False,
        code=None,
        language="python",
        error=ErrorInfo(
            code="GENERATION_ERROR",
            message="Mock generation failed.",
        ),
    )

    result = run(
        task,
        failed_generation,
        test_case,
    )

    assert_failure(
        result,
        "GENERATION_FAILED",
    )


def test_invalid_task_type(
    generation_result,
    test_case,
):
    result = run(
        None,
        generation_result,
        test_case,
    )

    assert_failure(result, "INVALID_TASK")


def test_invalid_generation_result_type(
    task,
    test_case,
):
    result = run(
        task,
        None,
        test_case,
    )

    assert_failure(
        result,
        "INVALID_GENERATION_RESULT",
    )


def test_invalid_test_case_type(
    task,
    generation_result,
):
    result = run(
        task,
        generation_result,
        None,
    )

    assert_failure(
        result,
        "INVALID_TEST_CASE",
    )


def test_unsupported_operator(
    task,
    generation_result,
    test_case,
):
    unsupported_task = task.model_copy(
        update={"operator": "relu"}
    )

    result = run(
        unsupported_task,
        generation_result,
        test_case,
    )

    assert_failure(
        result,
        "UNSUPPORTED_OPERATOR",
    )


def test_unsupported_dtype(
    task,
    generation_result,
    test_case,
):
    unsupported_task = task.model_copy(
        update={"dtype": "float64"}
    )

    result = run(
        unsupported_task,
        generation_result,
        test_case,
    )

    assert_failure(
        result,
        "UNSUPPORTED_DTYPE",
    )


def test_unsupported_shape(
    task,
    generation_result,
    test_case,
):
    unsupported_task = task.model_copy(
        update={"shape": [2, 2]}
    )

    result = run(
        unsupported_task,
        generation_result,
        test_case,
    )

    assert_failure(
        result,
        "UNSUPPORTED_SHAPE",
    )


def test_vector_length_mismatch(
    task,
    generation_result,
):
    invalid_case = TestCase(
        case_id="case_bad_length",
        inputs={
            "a": [1, 2, 3],
            "b": [4, 5, 6, 7],
        },
        expected_output=[5, 7, 9, 11],
    )

    result = run(
        task,
        generation_result,
        invalid_case,
    )

    assert_failure(result, "INVALID_INPUT")


def test_missing_input(
    task,
    generation_result,
):
    invalid_case = TestCase(
        case_id="case_missing",
        inputs={
            "a": [1, 2, 3, 4],
        },
        expected_output=[1, 2, 3, 4],
    )

    result = run(
        task,
        generation_result,
        invalid_case,
    )

    assert_failure(result, "INVALID_INPUT")


@pytest.mark.parametrize(
    "invalid_value",
    [
        True,
        "not a number",
        None,
        float("inf"),
        float("-inf"),
        float("nan"),
    ],
)
def test_invalid_vector_element(
    task,
    generation_result,
    invalid_value,
):
    invalid_case = TestCase(
        case_id="case_invalid_value",
        inputs={
            "a": [1, 2, invalid_value, 4],
            "b": [5, 6, 7, 8],
        },
        expected_output=[6, 8, 10, 12],
    )

    result = run(
        task,
        generation_result,
        invalid_case,
    )

    assert_failure(result, "INVALID_INPUT")


def test_extra_input_key(
    task,
    generation_result,
):
    invalid_case = TestCase(
        case_id="case_extra",
        inputs={
            "a": [1, 2, 3, 4],
            "b": [5, 6, 7, 8],
            "c": [9, 10, 11, 12],
        },
        expected_output=[6, 8, 10, 12],
    )

    result = run(
        task,
        generation_result,
        invalid_case,
    )

    assert_failure(result, "INVALID_INPUT")


def test_executor_does_not_execute_generated_code(
    task,
    test_case,
):
    """
    The generated source is treated as data in phase one.
    It must not be executed by the Mock Executor.
    """

    harmless_generation = GenerationResult(
        success=True,
        code="raise RuntimeError('This code must not run')",
        language="python",
        error=None,
    )

    result = run(
        task,
        harmless_generation,
        test_case,
    )

    assert result.success is True
    assert result.output == [6.0, 8.0, 10.0, 12.0]


def test_expected_output_is_not_used_as_actual_output(
    task,
    generation_result,
):
    """
    Executor calculates output from inputs.
    Correctness comparison belongs to Evaluator.
    """

    case = TestCase(
        case_id="case_wrong_expected",
        inputs={
            "a": [1, 2, 3, 4],
            "b": [5, 6, 7, 8],
        },
        expected_output=[999, 999, 999, 999],
    )

    result = run(
        task,
        generation_result,
        case,
    )

    assert result.success is True
    assert result.output == [6.0, 8.0, 10.0, 12.0]
    assert result.output != case.expected_output


def test_empty_vectors_are_rejected_by_shape(
    generation_result,
):
    empty_task = Task(
        task_id="task_empty",
        operator="vector_add",
        shape=[1],
        dtype="float32",
    )

    empty_case = TestCase(
        case_id="case_empty",
        inputs={
            "a": [],
            "b": [],
        },
        expected_output=[],
    )

    result = run(
        empty_task,
        generation_result,
        empty_case,
    )

    assert_failure(result, "INVALID_INPUT")


def test_executor_does_not_modify_inputs(
    task,
    generation_result,
    test_case,
):
    task_before = task.model_dump()
    case_before = test_case.model_dump()

    run(task, generation_result, test_case)

    assert task.model_dump() == task_before
    assert test_case.model_dump() == case_before
