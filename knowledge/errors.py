"""Shared knowledge business errors."""
class KnowledgeNotFoundError(LookupError):
    pass


class KnowledgeConflictError(Exception):
    pass
