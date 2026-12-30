"""Coordinate domain services and knowledge retrieval."""
from typing import Any, Literal, Protocol

from knowledge.operator_service import OperatorService
from knowledge.kernel_service import KernelService
from knowledge.hardware_service import HardwareService, HardwareNotFoundError, HardwareConflictError
from knowledge.experience_service import ExperienceService
from knowledge.failure_service import FailureService
from knowledge.operator_kernel_validator import KnowledgeNotFoundError, KnowledgeConflictError
from knowledge.retrieval import KnowledgeRetriever

KnowledgeType = Literal["operator", "kernel", "hardware", "experience", "failure"]


class KnowledgeRepository(Protocol):
    def create_knowledge(self, knowledge_type, record): ...
    def list_knowledge(self, knowledge_type, filters, limit, offset): ...
    def get_knowledge(self, knowledge_type, record_id): ...
    def update_knowledge(self, knowledge_type, record_id, updates): ...
    def delete_knowledge(self, knowledge_type, record_id): ...
    def has_references(self, knowledge_type, record_id): ...
    def search_knowledge(self, query): ...


class KnowledgeManager:
    def __init__(self, repository: KnowledgeRepository):
        if repository is None:
            raise ValueError("KnowledgeRepository 不能为空")
        self.repository = repository
        self.services = {
            "operator": OperatorService(repository),
            "kernel": KernelService(repository),
            "hardware": HardwareService(repository),
            "experience": ExperienceService(repository),
            "failure": FailureService(repository),
        }
        self.retriever = KnowledgeRetriever(repository)

    def _service(self, kind):
        if kind not in self.services:
            raise ValueError("不支持的知识类型")
        return self.services[kind]

    def _call(self, kind, method, *args):
        try:
            return getattr(self._service(kind), method)(*args)
        except HardwareNotFoundError as exc:
            raise KnowledgeNotFoundError(str(exc)) from exc
        except HardwareConflictError as exc:
            raise KnowledgeConflictError(str(exc)) from exc

    def create(self, knowledge_type, data):
        return self._call(knowledge_type, "create", data)

    def list(self, knowledge_type, filters=None, limit=20, offset=0):
        return self._call(knowledge_type, "list", filters, limit, offset)

    def get(self, knowledge_type, record_id):
        return self._call(knowledge_type, "get", record_id)

    def update(self, knowledge_type, record_id, data):
        return self._call(knowledge_type, "update", record_id, data)

    def delete(self, knowledge_type, record_id):
        return self._call(knowledge_type, "delete", record_id)

    def search(self, query):
        return self.retriever.search(query)
