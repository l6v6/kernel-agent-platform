"""Unified keyword and structured knowledge retrieval."""
from contracts.knowledge import KnowledgeListResponse, KnowledgeSearchQuery


class KnowledgeRetriever:
    def __init__(self, repository):
        self.repository = repository

    def search(self, query):
        query = KnowledgeSearchQuery.model_validate(query)
        items, total = self.repository.search_knowledge(query)
        return KnowledgeListResponse(items=items, total=total, limit=query.limit, offset=query.offset)
