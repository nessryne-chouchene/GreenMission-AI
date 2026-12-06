"""Scenario loading and synthetic task generation (tasks only: LLM data stay official)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .mathematical_models import TASK_TYPES
from .optimizer import Config, Task

SCENARIO_DIR = Path(__file__).resolve().parents[1] / "scenarios"


def load_scenario(name: str = "demo_enterprise") -> tuple[list[Task], Config, dict]:
    data = json.loads((SCENARIO_DIR / f"{name}.json").read_text(encoding="utf-8"))
    tasks = [Task(**t) for t in data["tasks"]]
    return tasks, Config(**data.get("config", {})), data


def random_tasks(n: int, seed: int = 0, lengths=(300, 600, 1000, 1200, 1500)) -> list[Task]:
    """Synthetic workload used for scalability / exactness tests."""
    rng = np.random.default_rng(seed)
    types = list(TASK_TYPES)
    q_range = {"q_intelligence": (10, 35), "q_lcr": (20, 60), "q_ifbench": (30, 60),
               "q_livecodebench": (30, 75), "q_gpqa": (40, 78), "q_aime25": (20, 80)}
    tasks = []
    for i in range(n):
        ty = types[rng.integers(len(types))]
        lo, hi = q_range[TASK_TYPES[ty][0]]
        tasks.append(Task(name=f"T{i + 1:02d}-{ty}", type=ty, tokens=int(rng.choice(lengths)),
                          min_quality=float(rng.integers(lo, hi)),
                          deadline_s=float(rng.integers(60, 60 + 50 * n)),
                          priority=int(rng.integers(1, 4)), mandatory=bool(rng.random() < 0.6)))
    return tasks
