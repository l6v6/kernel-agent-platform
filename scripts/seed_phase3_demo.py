"""Import documented Phase 3 evidence without overwriting existing records."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path

from contracts.knowledge import (
    FailureCase,
    HardwareKnowledge,
    KernelKnowledge,
    OperatorKnowledge,
    OptimizationExperience,
)
from storage.knowledge_repository import SQLiteKnowledgeRepository


ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "operator": OperatorKnowledge,
    "hardware": HardwareKnowledge,
    "kernel": KernelKnowledge,
    "experience": OptimizationExperience,
    "failure": FailureCase,
}


def seed(db_path: Path) -> Counter:
    fixture = ROOT / "examples" / "phase3_demo_knowledge.json"
    records = []
    for item in json.loads(fixture.read_text(encoding="utf-8")):
        kind = item["type"]
        records.append((kind, MODELS[kind].model_validate(item["record"]).model_dump(mode="json")))
    db_path.parent.mkdir(parents=True, exist_ok=True)
    SQLiteKnowledgeRepository(db_path).save_experiment(records)
    return Counter(kind for kind, _ in records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path(os.getenv("KERNEL_AGENT_DB_PATH", ROOT / "data" / "tasks.sqlite3")))
    args = parser.parse_args()
    counts = seed(args.db)
    print(args.db.resolve())
    print(", ".join(f"{kind}: {counts[kind]}" for kind in MODELS))
