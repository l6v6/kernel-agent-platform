"""Tests for Phase 2 Hardware Knowledge service and catalog."""

from copy import deepcopy
import json

import pytest
from pydantic import ValidationError

from contracts.knowledge import (
    HardwareKnowledge,
    HardwareKnowledgeCreate,
    HardwareKnowledgeUpdate,
    KnowledgeStatus,
)
from knowledge.hardware_catalog import (
    get_hardware_catalog,
    seed_hardware_catalog,
)
from knowledge.hardware_service import (
    HardwareConflictError,
    HardwareNotFoundError,
    HardwareService,
)


class MemoryRepository:
    """Test double implementing the shared Storage repository contract."""

    def __init__(self):
        self.rows: dict[tuple[str, str], dict] = {}

    def create_knowledge(self, kind, record):
        key = (kind, record["id"])
        if key in self.rows:
            raise ValueError("duplicate id")
        self.rows[key] = json.loads(json.dumps(record))
        return deepcopy(self.rows[key])

    def list_knowledge(self, kind, filters, limit, offset):
        rows = [
            deepcopy(record)
            for (record_kind, _), record in self.rows.items()
            if record_kind == kind
        ]
        for key, value in filters.items():
            if key == "keyword":
                rows = [
                    row for row in rows
                    if value.lower() in row["name"].lower()
                    or value.lower() in (row.get("description") or "").lower()
                ]
            elif key == "tags":
                rows = [
                    row for row in rows
                    if set(value).issubset(set(row.get("tags", [])))
                ]
            else:
                rows = [row for row in rows if row.get(key) == value]
        rows.sort(key=lambda row: row["id"])
        return deepcopy(rows[offset : offset + limit]), len(rows)

    def get_knowledge(self, kind, record_id):
        return deepcopy(self.rows.get((kind, record_id)))

    def update_knowledge(self, kind, record_id, updates):
        row = self.rows.get((kind, record_id))
        if row is None:
            return None
        row.update(json.loads(json.dumps(updates)))
        return deepcopy(row)

    def delete_knowledge(self, kind, record_id):
        return self.rows.pop((kind, record_id), None) is not None

    def has_references(self, kind, record_id):
        if kind != "hardware":
            return False
        for (record_kind, _), row in self.rows.items():
            if record_kind == "kernel" and record_id in row.get("hardware_ids", []):
                return True
            if record_kind in {"experience", "failure"}:
                if row.get("hardware_id") == record_id:
                    return True
        return False


@pytest.fixture
def repository():
    return MemoryRepository()


@pytest.fixture
def service(repository):
    return HardwareService(repository)


@pytest.fixture
def hardware_payload():
    return {
        "name": "NVIDIA GeForce RTX 4090",
        "description": "Ada Lovelace GPU",
        "tags": ["nvidia", "gpu", "ada"],
        "source": "NVIDIA official product specification",
        "vendor": "NVIDIA",
        "model": "GeForce RTX 4090",
        "device_type": "GPU",
        "architecture": "Ada Lovelace",
        "memory_capacity_gb": 24,
        "compute_capability": "8.9",
        "software_stack": {},
        "specification_source": "https://example.com/rtx4090",
    }


def test_create_and_get_hardware(service, hardware_payload):
    created = service.create(hardware_payload)

    assert isinstance(created, HardwareKnowledge)
    assert created.id.startswith("hardware_")
    assert created.vendor == "NVIDIA"
    assert created.model == "GeForce RTX 4090"
    assert created.memory_capacity_gb == 24
    assert created.compute_capability == "8.9"
    assert created.validation_status == KnowledgeStatus.UNVERIFIED
    assert created.created_at == created.updated_at
    assert service.get(created.id) == created


def test_create_accepts_shared_contract_model(service, hardware_payload):
    request = HardwareKnowledgeCreate.model_validate(hardware_payload)
    created = service.create(request)
    assert created.vendor == request.vendor
    assert created.model == request.model


@pytest.mark.parametrize(
    "patch",
    [
        {"name": "   "},
        {"vendor": " "},
        {"model": "\t"},
        {"device_type": "\n"},
    ],
)
def test_create_rejects_blank_required_text(service, hardware_payload, patch):
    with pytest.raises(ValueError):
        service.create(hardware_payload | patch)


def test_update_is_partial_and_preserves_unset_fields(service, hardware_payload):
    created = service.create(hardware_payload)
    updated = service.update(created.id, {"description": "Updated description"})

    assert updated.description == "Updated description"
    assert updated.vendor == created.vendor
    assert updated.model == created.model
    assert updated.memory_capacity_gb == created.memory_capacity_gb
    assert updated.specification_source == created.specification_source
    assert updated.updated_at >= created.updated_at


def test_update_can_clear_nullable_fields(service, hardware_payload):
    created = service.create(hardware_payload)
    updated = service.update(
        created.id,
        {
            "architecture": None,
            "memory_capacity_gb": None,
            "compute_capability": None,
            "specification_source": None,
        },
    )

    assert updated.architecture is None
    assert updated.memory_capacity_gb is None
    assert updated.compute_capability is None
    assert updated.specification_source is None
    assert updated.vendor == "NVIDIA"


@pytest.mark.parametrize(
    "patch",
    [
        {"name": None},
        {"vendor": None},
        {"model": None},
        {"device_type": None},
        {"software_stack": None},
        {"tags": None},
    ],
)
def test_update_rejects_null_for_non_nullable_fields(
    service, hardware_payload, patch
):
    created = service.create(hardware_payload)
    with pytest.raises(ValidationError):
        service.update(created.id, patch)
    assert service.get(created.id) == created


def test_empty_update_is_rejected(service, hardware_payload):
    created = service.create(hardware_payload)
    with pytest.raises(ValueError, match="不能为空"):
        service.update(created.id, {})
    assert service.get(created.id) == created


@pytest.mark.parametrize(
    "patch",
    [
        {"name": "  "},
        {"vendor": "\t"},
        {"model": "\n"},
        {"device_type": " "},
    ],
)
def test_update_rejects_blank_required_text(service, hardware_payload, patch):
    created = service.create(hardware_payload)
    with pytest.raises(ValueError):
        service.update(created.id, patch)
    assert service.get(created.id) == created


def test_specification_update_resets_verification_status(
    service, repository, hardware_payload
):
    created = service.create(hardware_payload)
    repository.update_knowledge(
        "hardware",
        created.id,
        {"validation_status": KnowledgeStatus.CORRECTNESS_VERIFIED.value},
    )

    updated = service.update(created.id, {"memory_capacity_gb": 48})
    assert updated.validation_status == KnowledgeStatus.UNVERIFIED


def test_metadata_only_update_keeps_verification_status(
    service, repository, hardware_payload
):
    created = service.create(hardware_payload)
    repository.update_knowledge(
        "hardware",
        created.id,
        {"validation_status": KnowledgeStatus.CORRECTNESS_VERIFIED.value},
    )

    updated = service.update(created.id, {"tags": ["gpu", "server"]})
    assert updated.validation_status == KnowledgeStatus.CORRECTNESS_VERIFIED


def test_list_filters_and_pagination(service, hardware_payload):
    service.create(hardware_payload)
    service.create(
        hardware_payload
        | {
            "name": "NVIDIA GeForce RTX 3090",
            "model": "GeForce RTX 3090",
            "architecture": "Ampere",
            "compute_capability": "8.6",
            "tags": ["nvidia", "gpu", "ampere"],
        }
    )

    page = service.list(
        {"vendor": "NVIDIA", "device_type": "GPU", "tags": ["gpu"]},
        limit=1,
        offset=1,
    )
    assert page.total == 2
    assert len(page.items) == 1
    assert page.limit == 1
    assert page.offset == 1

    keyword = service.list({"keyword": "4090"})
    assert keyword.total == 1
    assert keyword.items[0]["model"] == "GeForce RTX 4090"


def test_list_rejects_unknown_filter(service):
    with pytest.raises(ValueError, match="不支持"):
        service.list({"sql": "anything"})


@pytest.mark.parametrize(
    ("limit", "offset"),
    [(0, 0), (101, 0), (20, -1)],
)
def test_list_rejects_invalid_pagination(service, limit, offset):
    with pytest.raises(ValidationError):
        service.list(limit=limit, offset=offset)


def test_missing_record_errors(service):
    with pytest.raises(HardwareNotFoundError):
        service.get("missing")
    with pytest.raises(HardwareNotFoundError):
        service.delete("missing")


@pytest.mark.parametrize("reference_kind", ["kernel", "experience", "failure"])
def test_delete_is_blocked_when_referenced(
    service, repository, hardware_payload, reference_kind
):
    created = service.create(hardware_payload)
    if reference_kind == "kernel":
        repository.create_knowledge(
            "kernel", {"id": "kernel_1", "hardware_ids": [created.id]}
        )
    else:
        repository.create_knowledge(
            reference_kind, {"id": "ref_1", "hardware_id": created.id}
        )

    with pytest.raises(HardwareConflictError):
        service.delete(created.id)
    assert service.get(created.id) == created


def test_delete_unreferenced_hardware(service, hardware_payload):
    created = service.create(hardware_payload)
    assert service.delete(created.id) == {
        "message": "删除成功",
        "id": created.id,
    }
    with pytest.raises(HardwareNotFoundError):
        service.get(created.id)


def test_catalog_contains_project_gpu_models():
    catalog = get_hardware_catalog()
    by_model = {item.model: item for item in catalog}

    assert set(by_model) == {"GeForce RTX 4090", "GeForce RTX 3090"}
    assert by_model["GeForce RTX 4090"].compute_capability == "8.9"
    assert by_model["GeForce RTX 3090"].compute_capability == "8.6"
    assert by_model["GeForce RTX 4090"].software_stack == {}
    assert by_model["GeForce RTX 3090"].software_stack == {}


def test_catalog_seeding_is_idempotent(service):
    first = seed_hardware_catalog(service)
    second = seed_hardware_catalog(service)

    assert first["created_count"] == 2
    assert first["skipped_count"] == 0
    assert second["created_count"] == 0
    assert second["skipped_count"] == 2
    assert service.list(limit=100).total == 2


def test_catalog_does_not_overwrite_existing_machine_details(service):
    existing = service.create(
        {
            "name": "NVIDIA GeForce RTX 4090 (Lab host A)",
            "vendor": "NVIDIA",
            "model": "GeForce RTX 4090",
            "device_type": "GPU",
            "software_stack": {"cuda": "locally-recorded"},
        }
    )

    result = seed_hardware_catalog(service)
    stored = service.find_by_vendor_model("NVIDIA", "GeForce RTX 4090")

    assert result["created_count"] == 1
    assert result["skipped_count"] == 1
    assert stored.id == existing.id
    assert stored.name == existing.name
    assert stored.software_stack == {"cuda": "locally-recorded"}
