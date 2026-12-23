"""Business rules shared by the operator and kernel services."""

from typing import Any, Protocol

from contracts.knowledge import KernelKnowledgeCreate, OperatorKnowledgeCreate


class KnowledgeNotFoundError(LookupError):
    """The requested record or one of its dependencies is missing."""


class KnowledgeConflictError(Exception):
    """Another record still references the record being deleted."""


class Repository(Protocol):
    """Subset of the team's JSON repository interface used by these services."""

    def create_knowledge(self, knowledge_type: str, record: dict) -> dict: ...

    def get_knowledge(self, knowledge_type: str, record_id: str) -> dict | None: ...

    def list_knowledge(
        self, knowledge_type: str, filters: dict, limit: int, offset: int
    ) -> tuple[list[dict], int]: ...

    def update_knowledge(
        self, knowledge_type: str, record_id: str, updates: dict
    ) -> dict | None: ...

    def has_references(self, knowledge_type: str, record_id: str) -> bool: ...

    def delete_knowledge(self, knowledge_type: str, record_id: str) -> bool: ...


def require_text(field: str, value: str) -> None:
    # Test stripped text without changing indentation in stored source code.
    if not value.strip():
        raise ValueError(f"{field} 不能全为空白字符")


def require_record(repository: Repository, kind: str, record_id: str) -> dict[str, Any]:
    require_text(f"{kind}_id", record_id)
    record = repository.get_knowledge(kind, record_id)
    if record is None:
        raise KnowledgeNotFoundError(f"{kind} 记录不存在：{record_id}")
    return record


def validate_operator(data: OperatorKnowledgeCreate) -> None:
    require_text("name", data.name)
    for tensor in data.inputs + data.outputs:
        require_text("tensor.name", tensor.name)
        require_text("tensor.dtype", tensor.dtype)


def validate_kernel(data: KernelKnowledgeCreate, repository: Repository) -> None:
    require_text("name", data.name)
    require_text("language", data.language)
    require_text("code", data.code)
    require_record(repository, "operator", data.operator_id)
    for hardware_id in data.hardware_ids:
        require_record(repository, "hardware", hardware_id)
