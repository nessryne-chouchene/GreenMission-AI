"""Reference strategies, evaluated with exactly the same rules as the optimiser."""
from __future__ import annotations

import math
import time

from .data_loader import Catalog
from .optimizer import Config, Plan, Task, candidate_models, evaluate_assignment, task_options


def default_powerful_model(catalog: Catalog) -> str:
    """Model with the highest Intelligence Index covering the widest length range."""
    m = catalog.models.copy()
    m = m[m["q_intelligence"].notna()]
    span = m["max_tokens"] - m["min_tokens"]
    m = m[span == span.max()]
    return m["q_intelligence"].idxmax()


def always_powerful(tasks: list[Task], catalog: Catalog, config: Config, model: str | None = None) -> Plan:
    """Baseline 1: every task goes to the same powerful reference LLM."""
    t0 = time.perf_counter()
    model = model or default_powerful_model(catalog)
    plan = evaluate_assignment(tasks, catalog, config, {t.name: model for t in tasks},
                               f"Always Powerful ({model})")
    plan.solve_time_s = time.perf_counter() - t0
    plan.message = f"Toutes les tâches sont envoyées à {model}."
    return plan


def greedy(tasks: list[Task], catalog: Catalog, config: Config) -> Plan:
    """Baseline 2: each task independently takes the least-consuming compatible LLM
    (quality threshold, observed length range, its own deadline taken alone).
    It ignores the shared queue and the global budgets."""
    t0 = time.perf_counter()
    assignment = {}
    metric = config.objective
    for t in tasks:
        opts, _ = task_options(t, catalog, config)
        assignment[t.name] = min(opts, key=lambda m: (opts[m][metric], opts[m]["time"])) if opts else None
    plan = evaluate_assignment(tasks, catalog, config, assignment, "Greedy")
    plan.solve_time_s = time.perf_counter() - t0
    missing = [n for n, m in assignment.items() if m is None]
    plan.message = "Choix indépendant du LLM le plus sobre compatible par tâche." + (
        f" Sans LLM compatible: {', '.join(missing)}." if missing else "")
    return plan
