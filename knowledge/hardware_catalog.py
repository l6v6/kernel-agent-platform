"""Curated hardware specification catalog for Phase 2.

Catalog data describes public manufacturer specifications only. Runtime
software versions, device availability, and benchmark measurements must be
collected from the actual machine and must not be inferred from this catalog.
"""

from typing import TYPE_CHECKING

from contracts.knowledge import HardwareKnowledgeCreate

if TYPE_CHECKING:
    from knowledge.hardware_service import HardwareService


# Official public specifications for two GPUs relevant to the project:
# - RTX 4090: intended target GPU for the later real-GPU phase.
# - RTX 3090: included because the lab's previously described server used it.
#
# Compute capability values are sourced from NVIDIA's CUDA GPU list.
_CATALOG: tuple[dict, ...] = (
    {
        "name": "NVIDIA GeForce RTX 4090",
        "description": (
            "Ada Lovelace GPU with 24 GB GDDR6X memory and 16,384 CUDA cores. "
            "This entry records manufacturer specifications only; it does "
            "not assert that a project server has this device installed."
        ),
        "tags": ["nvidia", "gpu", "geforce", "ada-lovelace", "cuda"],
        "source": "NVIDIA official product specification",
        "vendor": "NVIDIA",
        "model": "GeForce RTX 4090",
        "device_type": "GPU",
        "architecture": "Ada Lovelace",
        "memory_capacity_gb": 24.0,
        "compute_capability": "8.9",
        "software_stack": {},
        "specification_source": (
            "https://www.nvidia.com/en-us/geforce/graphics-cards/40-series/rtx-4090.html"
        ),
    },
    {
        "name": "NVIDIA GeForce RTX 3090",
        "description": (
            "Ampere GPU with 24 GB GDDR6X memory and 10,496 CUDA cores. "
            "This entry records manufacturer specifications only; actual "
            "driver, CUDA, and framework versions must be recorded separately."
        ),
        "tags": ["nvidia", "gpu", "geforce", "ampere", "cuda"],
        "source": "NVIDIA official product specification",
        "vendor": "NVIDIA",
        "model": "GeForce RTX 3090",
        "device_type": "GPU",
        "architecture": "Ampere",
        "memory_capacity_gb": 24.0,
        "compute_capability": "8.6",
        "software_stack": {},
        "specification_source": (
            "https://www.nvidia.com/en-us/geforce/graphics-cards/30-series/rtx-3090-3090ti/"
        ),
    },
)


def get_hardware_catalog() -> list[HardwareKnowledgeCreate]:
    """Return fresh validated catalog models; callers may safely modify them."""
    return [
        HardwareKnowledgeCreate.model_validate(item)
        for item in _CATALOG
    ]


def seed_hardware_catalog(
    service: "HardwareService",
) -> dict[str, object]:
    """Insert missing catalog entries; repeated calls do not create duplicates.

    Existing records are left untouched so a lab administrator's actual
    software-stack and machine-specific information is never overwritten.
    """
    created = []
    skipped = []

    for item in get_hardware_catalog():
        existing = service.find_by_vendor_model(item.vendor, item.model)
        if existing is not None:
            skipped.append(existing)
            continue
        created.append(service.create(item))

    return {
        "created_count": len(created),
        "skipped_count": len(skipped),
        "created": created,
        "skipped": skipped,
    }
