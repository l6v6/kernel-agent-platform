"""Retrieve compatible evidence and publish verified experiments."""

import re

from contracts.knowledge import (
    FailureCase, HardwareKnowledge, KernelKnowledge, KnowledgeStatus,
    OperatorKnowledge, OptimizationExperience,
)
from contracts.results import ExperimentReference
from contracts.workbench import OPERATIONS


def retrieve_experiment(manager, task):
    operators = manager.search({"type": "operator", "keyword": task.operator, "limit": 8}).items
    operator_ids = {f"operator_workbench_{task.operator}"}
    operator_ids.update(row["id"] for row in operators if row["name"].casefold() == task.operator)
    references, context = [], []
    for operator_id in sorted(operator_ids):
        items = manager.search({"operator_id": operator_id, "limit": 20}).items
        for record in sorted(items, key=lambda row: {"kernel": 0, "experience": 1, "failure": 2}.get(row["type"], 3)):
            if len(references) == 6:
                return references, "\n".join(context)
            kind = record["type"]
            if kind == "kernel":
                if (record.get("validation_status") != KnowledgeStatus.PERFORMANCE_VERIFIED
                        or task.dtype not in record.get("supported_dtypes", [])
                        or task.shape not in record.get("supported_shapes", [])):
                    continue
                detail = record.get("code", "")[:7000]
                hardware = record.get("performance_metrics", {}).get("environment", {})
                detail = f"Previously measured environment: {hardware}\n{detail}"
            elif kind in {"experience", "failure"}:
                conditions = record.get("conditions", record.get("context", {}))
                if conditions.get("shape") != task.shape or conditions.get("dtype") != task.dtype:
                    continue
                detail = (record.get("conclusion") or record.get("error_message") or "")[:500]
            else:
                continue
            references.append(ExperimentReference(id=record["id"], type=kind, name=record["name"]))
            context.append(f"{kind} {record['id']}:\n{detail}")
    return references, "\n".join(context)


def publish_experiment(repository, task, workbench, environment):
    operator_id = f"operator_workbench_{task.operator}"
    source = f"task:{task.task_id}"
    operator = OperatorKnowledge(id=operator_id, name=task.operator, description=OPERATIONS[task.operator])
    records = [("operator", operator)]
    kernel_id = experience_id = hardware_id = None
    failure_ids = []
    if workbench.winner is not None:
        candidate = next(item for item in workbench.candidates if item.round == workbench.winner)
        suffix = re.sub(r"[^a-z0-9]+", "-", environment.device_name.lower()).strip("-")
        hardware_id = f"hardware_workbench_{suffix}_{environment.compute_capability}"
        hardware = HardwareKnowledge(
            id=hardware_id, name=environment.device_name, vendor="NVIDIA", model=environment.device_name,
            compute_capability=environment.compute_capability, specification_source="GPU worker",
        )
        kernel_id = f"kernel_workbench_{task.task_id}"
        experience_id = f"experience_workbench_{task.task_id}"
        metrics = {
            "latency_ms": candidate.latency_ms, "baseline_ms": candidate.baseline_ms,
            "speedup": candidate.speedup, "trials": candidate.trials,
            "throughput": candidate.throughput, "throughput_unit": candidate.throughput_unit,
            "peak_allocated_bytes": candidate.peak_allocated_bytes,
            "baseline_peak_allocated_bytes": candidate.baseline_peak_allocated_bytes,
            "max_abs_error": candidate.max_abs_error, "measurement_method": "cuda_events",
            "atol": candidate.atol, "rtol": candidate.rtol,
            "warmup_launches": 5, "timed_batches": 5, "launches_per_batch": 20,
            "includes_compile_or_transfer": False,
            "environment": environment.model_dump(mode="json"), "kernelbench_case": task.kernelbench_case,
            "kernelbench_revision": task.kernelbench_revision,
        }
        records.extend([
            ("hardware", hardware),
            ("kernel", KernelKnowledge(
                id=kernel_id, name=f"{task.operator} · {task.task_id[:8]}", source=source,
                operator_id=operator_id, code=candidate.code, framework="PyTorch",
                supported_dtypes=[task.dtype], supported_shapes=[task.shape],
                hardware_ids=[hardware_id], validation_status=KnowledgeStatus.PERFORMANCE_VERIFIED,
                correctness_passed=True, performance_metrics=metrics,
            )),
            ("experience", OptimizationExperience(
                id=experience_id, name=f"{task.operator} 候选对比", source=source,
                operator_id=operator_id, kernel_id=kernel_id, hardware_id=hardware_id,
                optimization_method="基于正确性和实测性能反馈再次生成",
                conditions={"shape": task.shape, "dtype": task.dtype},
                before_metrics=workbench.candidates[0].model_dump(exclude={"code"}),
                after_metrics=metrics,
                conclusion=f"采用第 {candidate.round} 轮，实测相对 PyTorch 为 {candidate.speedup:.3f}×。",
                evidence=source,
            )),
        ])
    for candidate in workbench.candidates:
        if candidate.passed:
            continue
        failure_id = f"failure_workbench_{task.task_id}_{candidate.round}"
        failure_ids.append(failure_id)
        stage = "generation" if not candidate.code else "correctness" if candidate.trials else "execution"
        records.append(("failure", FailureCase(
            id=failure_id, name=f"{task.operator} 第 {candidate.round} 轮失败", source=source,
            operator_id=operator_id, hardware_id=hardware_id, failure_stage=stage,
            error_message=candidate.error or "未通过评测", context={"shape": task.shape, "dtype": task.dtype},
        )))
    repository.save_experiment([(kind, record.model_dump(mode="json")) for kind, record in records])
    return kernel_id, experience_id, failure_ids
