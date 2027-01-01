"""Kernel relationships, partial updates and verification lifecycle."""

import pytest

from contracts.knowledge import (
    KernelKnowledge,
    KernelKnowledgeCreate,
    KernelKnowledgeUpdate,
    KnowledgeStatus,
)
from knowledge.kernel_service import KernelService
from knowledge.operator_kernel_validator import (
    KnowledgeConflictError,
    KnowledgeNotFoundError,
)
from knowledge.operator_service import OperatorService
from tests.test_operator_service import MemoryRepository


@pytest.fixture
def kernels():
    repository = MemoryRepository()
    repository.create_knowledge("hardware", {"id": "gpu"})
    return KernelService(repository)


@pytest.fixture
def payload(kernels):
    op = OperatorService(kernels.repository).create({"name": "add"})
    return {"name": "add_kernel", "code": "  return x + y\n", "operator_id": op.id}


def test_reassign_then_delete(kernels, payload):
    operators = OperatorService(kernels.repository)
    old_id = payload["operator_id"]
    new_id = operators.create({"name": "add_v2"}).id
    kernel = kernels.create(KernelKnowledgeCreate(**payload))
    assert isinstance(kernel, KernelKnowledge)
    assert kernel.code == payload["code"]
    assert kernels.get(kernel.id) == kernel
    with pytest.raises(KnowledgeConflictError):
        operators.delete(old_id)

    updated = kernels.update(kernel.id, KernelKnowledgeUpdate(operator_id=new_id))
    assert updated.operator_id == new_id
    assert kernels.list({"operator_id": old_id}).total == 0
    assert kernels.list({"operator_id": new_id}).total == 1
    operators.delete(old_id)
    with pytest.raises(KnowledgeConflictError):
        operators.delete(new_id)
    assert kernels.delete(kernel.id) == {"message": "删除成功", "id": kernel.id}
    with pytest.raises(KnowledgeNotFoundError):
        kernels.get(kernel.id)
    operators.delete(new_id)


@pytest.mark.parametrize(
    "patch", [{"operator_id": "missing"}, {"hardware_ids": ["gpu", "missing"]}]
)
def test_missing_links_never_written(kernels, payload, patch):
    with pytest.raises(KnowledgeNotFoundError):
        kernels.create(payload | patch)
    assert kernels.list().total == 0
    original = kernels.create(payload)
    with pytest.raises(KnowledgeNotFoundError):
        kernels.update(original.id, patch | {"name": "changed"})
    assert kernels.get(original.id) == original


@pytest.mark.parametrize(
    "patch",
    [
        {"name": " "},
        {"operator_id": " "},
        {"language": "\t"},
        {"code": "\n  "},
        {"code": None},
        {"hardware_ids": [""]},
        {"validation_status": "performance_verified"},
    ],
)
def test_reject_invalid_kernel_fields(kernels, payload, patch):
    with pytest.raises(ValueError):
        kernels.create(payload | patch)
    original = kernels.create(payload)
    with pytest.raises(ValueError):
        kernels.update(original.id, patch)
    assert kernels.get(original.id) == original


def test_kernel_filters(kernels, payload):
    another = OperatorService(kernels.repository).create({"name": "sub"})
    fields = payload | {"tags": ["vector"], "hardware_ids": ["gpu"], "language": "cuda"}
    selected = kernels.create(fields)
    for change in (
        {"operator_id": another.id},
        {"language": "triton"},
        {"hardware_ids": []},
        {"tags": []},
        {"name": "other"},
    ):
        kernels.create(fields | change)
    page = kernels.list(
        {
            "operator_id": payload["operator_id"],
            "language": "cuda",
            "hardware_id": "gpu",
            "tags": ["vector"],
            "keyword": "add",
        }
    )
    assert page.total == 1
    assert page.items == [selected.model_dump(mode="json")]


def test_manual_results_and_nullable_updates(kernels, payload):
    item = kernels.create(
        payload | {"correctness_passed": True, "performance_metrics": {"mock": 1}}
    )
    assert item.validation_status == KnowledgeStatus.UNVERIFIED
    renamed = kernels.update(item.id, KernelKnowledgeUpdate(name="v2"))
    assert renamed.correctness_passed is True
    assert renamed.performance_metrics == {"mock": 1}
    cleared = kernels.update(item.id, KernelKnowledgeUpdate(correctness_passed=None))
    assert cleared.correctness_passed is None
    assert cleared.code == item.code
    with pytest.raises(ValueError):
        kernels.update(item.id, {})


@pytest.mark.parametrize(
    "patch",
    [
        {"code": "new source"},
        {"language": "cuda"},
        {"framework": "new framework"},
        {"launch_config": {"block_size": 128}},
        {"hardware_ids": ["gpu"]},
        {"supported_shapes": [[32]]},
        {"supported_dtypes": ["float16"]},
    ],
)
def test_runtime_changes_clear_old_results(kernels, payload, patch):
    kernel = kernels.create(payload)
    kernels.repository.update_knowledge(
        "kernel",
        kernel.id,
        {
            "validation_status": "mock_verified",
            "correctness_passed": True,
            "performance_metrics": {"mock": 1},
        },
    )
    updated = kernels.update(kernel.id, patch | {"correctness_passed": True})
    assert updated.validation_status == KnowledgeStatus.UNVERIFIED
    assert updated.correctness_passed is None
    assert updated.performance_metrics == {}
    assert kernels.get(kernel.id) == updated
    assert patch.items() <= updated.model_dump().items()


@pytest.mark.parametrize("kind", ["experience", "failure"])
def test_delete_protects_referenced_kernel(kernels, payload, kind):
    kernel = kernels.create(payload)
    kernels.repository.create_knowledge(kind, {"id": "ref", "kernel_id": kernel.id})
    with pytest.raises(KnowledgeConflictError):
        kernels.delete(kernel.id)
    assert kernels.get(kernel.id) == kernel
