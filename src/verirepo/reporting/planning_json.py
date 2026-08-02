"""Deterministic JSON serialization for repair planning results."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from verirepo.repair.contracts import RepairPlanningResult


def render_repair_plan_json(result: RepairPlanningResult) -> str:
    """Serialize the immutable result as stable, machine-readable JSON."""

    return (
        json.dumps(
            asdict(result),
            ensure_ascii=True,
            indent=2,
            sort_keys=True,
        )
        + "\n"
    )
