import pytest
from contracts import (Task, TaskResult, TaskStatus, FailureStage, GenerationResult,
                       ExecutionResult, EvaluationResult, BenchmarkResult, ErrorInfo)
from storage import SQLiteTaskRepository


def make_result(task_id="one"):
    return TaskResult(task=Task(task_id=task_id, operator="vector_add", shape=[2]))


def test_persistence_update_and_complete_result(tmp_path):
    path = tmp_path / "tasks.sqlite"
    repo = SQLiteTaskRepository(path)
    result = make_result()
    repo.save_task_result(result)
    assert SQLiteTaskRepository(path).get_task_result("one") == result
    result.task.status = TaskStatus.COMPLETED
    result.generation = GenerationResult(success=True, code="example")
    result.execution = ExecutionResult(success=True, output=[2, 4])
    result.evaluation = EvaluationResult(passed=True, expected=[2, 4], actual=[2, 4], max_abs_error=0, message="ok")
    result.benchmark = BenchmarkResult(latency_ms=0.01, is_simulated=True)
    repo.save_task_result(result)
    assert SQLiteTaskRepository(path).get_task_result("one") == result
    assert repo.get_task_result("missing") is None


def test_failure_and_list_filter_pagination(tmp_path):
    repo = SQLiteTaskRepository(tmp_path / "tasks.sqlite")
    result = make_result("failed")
    result.task.status = TaskStatus.FAILED
    result.task.failure_stage = FailureStage.EXECUTION_FAILED
    result.execution = ExecutionResult(success=False, error=ErrorInfo(code="EXECUTION_ERROR", message="failed"))
    repo.save_task_result(result)
    repo.save_task_result(make_result("pending"))
    assert repo.get_task_result("failed") == result
    items, total = repo.list_task_results(status="failed", limit=1)
    assert total == 1 and items == [result]
    assert repo.list_task_results(limit=1, offset=2) == ([], 2)
    with pytest.raises(ValueError):
        repo.list_task_results(limit=101)
    with pytest.raises(ValueError):
        repo.list_task_results(status="unknown")


def test_invalid_storage_input(tmp_path):
    with pytest.raises(ValueError):
        SQLiteTaskRepository(":memory:")
    repo = SQLiteTaskRepository(tmp_path / "tasks.sqlite")
    with pytest.raises(TypeError):
        repo.save_task_result({})


def test_task_manager_with_sqlite_and_controlled_stubs(tmp_path):
    from backend.task_manager import TaskManager
    from contracts import TaskCreate
    from evaluator.correctness import evaluate

    path = tmp_path / "integration.sqlite"
    repo = SQLiteTaskRepository(path)
    manager = TaskManager(
        generator=lambda task: GenerationResult(success=True, code="mock"),
        executor=lambda task, generation, case: ExecutionResult(success=True, output=case.expected_output),
        ground_truth=lambda task, inputs: [a + b for a, b in zip(inputs["a"], inputs["b"])],
        evaluator=evaluate,
        benchmark=lambda task, execution: BenchmarkResult(latency_ms=0.01, is_simulated=True),
        repository=repo,
    )
    result = manager.create_task(TaskCreate(operator="vector_add", shape=[3]))
    assert result.task.status == TaskStatus.COMPLETED
    assert result.evaluation.passed and result.benchmark.is_simulated
    assert SQLiteTaskRepository(path).get_task_result(result.task.task_id) == result


def test_non_finite_values_do_not_silently_replace_saved_snapshot(tmp_path):
    repo = SQLiteTaskRepository(tmp_path / "tasks.sqlite")
    original = make_result()
    repo.save_task_result(original)
    invalid = original.model_copy(deep=True)
    invalid.execution = ExecutionResult(success=True, output=[float("nan")])
    with pytest.raises(ValueError):
        repo.save_task_result(invalid)
    assert repo.get_task_result("one") == original


@pytest.mark.parametrize("scenario", ["success", "mismatch", "execution_failure", "evaluation_exception"])
def test_task_manager_with_team_generator_and_benchmark(tmp_path, scenario):
    from agent.generator import generate
    from backend.task_manager import TaskManager
    from contracts import TaskCreate
    from evaluator.correctness import evaluate
    from evaluator.benchmark import measure

    def executor(task, generation, case):
        assert generation.success and generation.code
        if scenario == "execution_failure":
            return ExecutionResult(success=False, error=ErrorInfo(code="EXECUTION_ERROR", message="mock failure"))
        if scenario == "evaluation_exception":
            return ExecutionResult(success=True, output=["invalid"])
        if scenario == "mismatch":
            return ExecutionResult(success=True, output=[999.0] * len(case.expected_output))
        return ExecutionResult(success=True, output=case.expected_output)

    path = tmp_path / "integration.sqlite"
    repo = SQLiteTaskRepository(path)
    manager = TaskManager(generator=generate, executor=executor,
        ground_truth=lambda task, inputs: [a + b for a, b in zip(inputs["a"], inputs["b"])],
        evaluator=evaluate, benchmark=measure, repository=repo)
    request = TaskCreate(operator="vector_add", shape=[3])
    if scenario == "evaluation_exception":
        with pytest.raises(RuntimeError, match="Evaluator"):
            manager.create_task(request)
        results, total = SQLiteTaskRepository(path).list_task_results()
        assert total == 1
        result = results[0]
    else:
        result = manager.create_task(request)
    saved = SQLiteTaskRepository(path).get_task_result(result.task.task_id)
    assert saved == result
    assert saved.generation.success
    if scenario == "success":
        assert saved.task.status == TaskStatus.COMPLETED
        assert saved.evaluation.passed and saved.benchmark.is_simulated
    else:
        assert saved.task.status == TaskStatus.FAILED and saved.benchmark is None
        if scenario == "execution_failure":
            assert saved.task.failure_stage == FailureStage.EXECUTION_FAILED
            assert saved.execution.error.code == "EXECUTION_ERROR" and saved.evaluation is None
        else:
            assert saved.task.failure_stage == FailureStage.EVALUATION_FAILED
            assert saved.execution.success
            if scenario == "mismatch":
                assert saved.evaluation is not None and not saved.evaluation.passed
            else:
                assert saved.evaluation is None
