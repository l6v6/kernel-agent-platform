
"""
Backend 任务管理模块。

负责：
1. 创建任务
2. 管理任务状态
3. 调度 Generator、Executor、Evaluator、Benchmark
4. 汇总任务结果
5. 调用 Storage 保存结果

注意：
本模块不实现算子生成、GPU 执行、正确性算法和数据库细节。
"""

from uuid import uuid4
from typing import Callable
from datetime import datetime, timezone

from contracts.task import Task, TaskCreate, TaskProgress, TestCase
from contracts.common import TaskStatus, FailureStage
from contracts.results import (
    GenerationResult,
    ExecutionResult,
    EvaluationResult,
    BenchmarkResult,
    TaskResult,
)


class InMemoryTaskRepository:
    """
    临时内存存储。

    用于 Storage 模块尚未完成时进行 Backend 开发和测试。
    程序关闭后数据会消失。

    后续正式运行时，替换为 SQLite Repository。
    """

    def __init__(self):
        self._results = {}

    def save_task_result(self, result: TaskResult):
        """保存任务结果。"""
        self._results[result.task.task_id] = result.model_copy(deep=True)

    def get_task_result(self, task_id: str):
        """根据任务 ID 获取结果。"""
        return self._results.get(task_id)

    
    def list_task_results(self, status=None, limit=20, offset=0):
        """返回 (当前页结果, 符合条件的总数)。"""
        results = list(self._results.values())

        if status is not None:
            status_value = getattr(status, "value", status)
            results = [
                item for item in results
                if item.task.status.value == status_value
            ]

        results.sort(
            key=lambda item: (
                item.task.created_at,
                item.task.task_id
            ),
            reverse=True,
        )

        total = len(results)
        return results[offset:offset + limit], total



class TaskManager:
    """
    任务管理器。

    通过函数参数接收其他模块的功能，
    不直接把 Generator、Executor 等模块的内部实现写在这里。
    """

    def __init__(
        self,
        generator: Callable,
        executor: Callable,
        ground_truth: Callable,
        evaluator: Callable,
        benchmark: Callable,
        repository=None,
    ):
        self.generator = generator
        self.executor = executor
        self.ground_truth = ground_truth
        self.evaluator = evaluator
        self.benchmark = benchmark

        # 如果没有传入 Repository，就使用临时内存存储。
        self.repository = (
            repository
            if repository is not None
            else InMemoryTaskRepository()
        )

    
    def _save(self, result: TaskResult):
        """更新任务时间，并统一保存任务结果。"""
        result.task.updated_at = datetime.now(timezone.utc)
        progress = result.task.progress
        if not progress or progress[-1].status != result.task.status:
            progress.append(TaskProgress(status=result.task.status, recorded_at=result.task.updated_at))
        self.repository.save_task_result(result)


    def get_task(self, task_id: str):
        """根据任务 ID 查询任务结果。"""
        return self.repository.get_task_result(task_id)

    
    def list_tasks(self, status=None, limit=20, offset=0):
        """分页查询任务结果。"""
        return self.repository.list_task_results(
            status=status,
            limit=limit,
            offset=offset,
        )


    def _build_test_case(self, task: Task) -> TestCase:
        """
        为当前 vector_add 任务构造测试输入。

        第一阶段只支持一维 vector_add。
        使用固定、可复现的测试数据。
        """

        if task.operator != "vector_add":
            raise ValueError(
                f"当前暂不支持算子：{task.operator}"
            )

        if len(task.shape) != 1:
            raise ValueError(
                "第一阶段 vector_add 只支持一维输入。"
            )

        size = task.shape[0]

        a = [float(i) for i in range(size)]
        b = [float(i + 1) for i in range(size)]

        inputs = {
            "a": a,
            "b": b,
        }

        # 调用 Ground Truth 参考实现。
        expected_output = self.ground_truth(task, inputs)

        return TestCase(
            case_id="case_001",
            inputs=inputs,
            expected_output=expected_output,
            tolerance=0.0001,
        )

    def _make_result(
        self,
        task: Task,
        generation: GenerationResult = None,
        execution: ExecutionResult = None,
        evaluation: EvaluationResult = None,
        benchmark: BenchmarkResult = None,
        failure_stage: FailureStage = None,
    ) -> TaskResult:
        """
        统一构造 TaskResult。

        failure_stage 属于 Task 模型，
        不属于 TaskResult 模型。
        """

        if failure_stage is not None:
            task.failure_stage = failure_stage

        return TaskResult(
            task=task,
            generation=generation,
            execution=execution,
            evaluation=evaluation,
            benchmark=benchmark,
        )

    def create_task(self, request: TaskCreate) -> TaskResult:
        return self.run_task(self.queue_task(request))

    def queue_task(self, request: TaskCreate, *, prompt=None, kernelbench_case=None,
                   kernelbench_revision=None) -> Task:
        """Save the task before scheduling its execution."""
        task_data = request.model_dump()

        task_data["task_id"] = str(uuid4())
        task_data["status"] = TaskStatus.PENDING

        task = Task.model_validate({
            **task_data, "prompt": prompt, "kernelbench_case": kernelbench_case,
            "kernelbench_revision": kernelbench_revision,
        })

        self._save(self._make_result(task))
        return task

    def run_task(self, task: Task) -> TaskResult:
        # 2. 调用 Generator
        task.status = TaskStatus.GENERATING
        self._save(self._make_result(task))

        try:
            generation_result = self.generator(task)

        except Exception as exc:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                failure_stage=FailureStage.GENERATION_FAILED,
            )
            self._save(result)

            raise RuntimeError(
                f"Generator 模块调用异常：{exc}"
            ) from exc

        if not generation_result.success:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                failure_stage=FailureStage.GENERATION_FAILED,
            )
            self._save(result)
            return result

        task.status = TaskStatus.GENERATED
        self._save(self._make_result(task, generation=generation_result))

        # 3. 构造测试数据并获取 Ground Truth
        try:
            test_case = self._build_test_case(task)

        except ValueError:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                failure_stage=FailureStage.EVALUATION_FAILED,
            )
            self._save(result)

            raise

        except Exception as exc:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                failure_stage=FailureStage.EVALUATION_FAILED,
            )
            self._save(result)

            raise RuntimeError(
                f"Ground Truth 或测试数据构造异常：{exc}"
            ) from exc

        # 4. 调用 Executor
        task.status = TaskStatus.RUNNING
        self._save(self._make_result(task, generation=generation_result))

        try:
            execution_result = self.executor(
                task,
                generation_result,
                test_case,
            )

        except Exception as exc:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                failure_stage=FailureStage.EXECUTION_FAILED,
            )
            self._save(result)

            raise RuntimeError(
                f"Executor 模块调用异常：{exc}"
            ) from exc

        if not execution_result.success:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                execution=execution_result,
                failure_stage=FailureStage.EXECUTION_FAILED,
            )
            self._save(result)
            return result

        # 5. 调用 Correctness Evaluator
        task.status = TaskStatus.EVALUATING
        self._save(self._make_result(task, generation=generation_result, execution=execution_result))

        try:
            evaluation_result = self.evaluator(
                test_case.expected_output,
                execution_result.output,
                test_case.tolerance,
            )

        except Exception as exc:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                execution=execution_result,
                failure_stage=FailureStage.EVALUATION_FAILED,
            )
            self._save(result)

            raise RuntimeError(
                f"Evaluator 模块调用异常：{exc}"
            ) from exc

        if not evaluation_result.passed:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                execution=execution_result,
                evaluation=evaluation_result,
                failure_stage=FailureStage.EVALUATION_FAILED,
            )
            self._save(result)
            return result

        # 6. 正确性通过后，记录性能结果。
        try:
            benchmark_result = self.benchmark(
                task,
                execution_result,
            )

        except Exception as exc:
            task.status = TaskStatus.FAILED

            result = self._make_result(
                task,
                generation=generation_result,
                execution=execution_result,
                evaluation=evaluation_result,
            )
            self._save(result)

            raise RuntimeError(
                f"Benchmark 模块调用异常：{exc}"
            ) from exc

        # 7. 任务完成
        task.status = TaskStatus.COMPLETED

        result = self._make_result(
            task,
            generation=generation_result,
            execution=execution_result,
            evaluation=evaluation_result,
            benchmark=benchmark_result,
        )

        # 8. 保存最终结果
        self._save(result)

        return result
