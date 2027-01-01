"""Failure case management using shared contracts."""
from contracts.knowledge import FailureCase, FailureCaseCreate, FailureCaseUpdate
from knowledge.experience_service import _RecordService


class FailureService(_RecordService):
    kind = "failure"
    model = FailureCase
    create_model = FailureCaseCreate
    update_model = FailureCaseUpdate
