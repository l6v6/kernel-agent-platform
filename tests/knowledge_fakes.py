"""In-memory KnowledgeRepository test double used by API/integration tests."""

from copy import deepcopy
from typing import Any


class MemoryKnowledgeRepository:
    """Small repository fake implementing the production repository contract."""

    def __init__(self):
        self.records: dict[str, dict[str, dict[str, Any]]] = {
            "operator": {},
            "kernel": {},
            "hardware": {},
            "experience": {},
            "failure": {},
        }

    def create_knowledge(self, knowledge_type, record):
        item = deepcopy(record)
        self.records[knowledge_type][item["id"]] = item
        return deepcopy(item)

    def get_knowledge(self, knowledge_type, record_id):
        item = self.records[knowledge_type].get(record_id)
        return deepcopy(item) if item is not None else None

    def update_knowledge(self, knowledge_type, record_id, updates):
        item = self.records[knowledge_type].get(record_id)
        if item is None:
            return None
        item.update(deepcopy(updates))
        return deepcopy(item)

    def delete_knowledge(self, knowledge_type, record_id):
        return self.records[knowledge_type].pop(record_id, None) is not None

    def has_references(self, knowledge_type, record_id):
        if knowledge_type == "operator":
            return any(
                row.get("operator_id") == record_id
                for kind in ("kernel", "experience", "failure")
                for row in self.records[kind].values()
            )

        if knowledge_type == "kernel":
            return any(
                row.get("kernel_id") == record_id
                for kind in ("experience", "failure")
                for row in self.records[kind].values()
            )

        if knowledge_type == "hardware":
            kernel_reference = any(
                record_id in row.get("hardware_ids", [])
                for row in self.records["kernel"].values()
            )
            scalar_reference = any(
                row.get("hardware_id") == record_id
                for kind in ("experience", "failure")
                for row in self.records[kind].values()
            )
            return kernel_reference or scalar_reference

        return False

    @staticmethod
    def _matches(item, filters):
        keyword = filters.get("keyword")
        if keyword:
            searchable = (
                f'{item.get("name", "")} {item.get("description") or ""}'
            ).lower()
            if keyword.lower() not in searchable:
                return False

        tags = filters.get("tags") or []
        if tags and not set(tags).issubset(set(item.get("tags") or [])):
            return False

        for field, value in filters.items():
            if field in {"keyword", "tags"} or value is None:
                continue
            if field == "hardware_id" and "hardware_ids" in item:
                if value not in item.get("hardware_ids", []):
                    return False
            elif hasattr(value, "value"):
                if item.get(field) != value.value:
                    return False
            elif item.get(field) != value:
                return False
        return True

    def list_knowledge(self, knowledge_type, filters, limit, offset):
        rows = [
            item for item in self.records[knowledge_type].values()
            if self._matches(item, filters)
        ]
        rows.sort(
            key=lambda item: (item["created_at"], item["id"]),
            reverse=True,
        )
        return deepcopy(rows[offset:offset + limit]), len(rows)

    def search_knowledge(self, query):
        query_data = query.model_dump(mode="python")
        requested_type = query_data.pop("type")
        limit = query_data.pop("limit")
        offset = query_data.pop("offset")
        filters = {
            key: value for key, value in query_data.items()
            if value is not None
        }

        items = []
        kinds = (
            self.records
            if requested_type == "all"
            else {requested_type: self.records[requested_type]}
        )
        for kind, records in kinds.items():
            for row in records.values():
                if self._matches(row, filters):
                    result = deepcopy(row)
                    result["type"] = kind
                    items.append(result)

        items.sort(
            key=lambda item: (item["created_at"], item["id"]),
            reverse=True,
        )
        return items[offset:offset + limit], len(items)
