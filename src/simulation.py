"""Dynamic re-optimisation: executed decisions are frozen, consumed resources are
deducted, deferred tasks stay in the queue, only the remaining tasks are re-solved."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import pandas as pd

from .data_loader import Catalog, ENV_KEYS
from .optimizer import Config, Plan, Task, optimize


@dataclass
class Session:
    catalog: Catalog
    config: Config                       # budgets are the ORIGINAL (total) budgets
    tasks: list[Task]                    # every task known so far (done or not)
    done: dict = field(default_factory=dict)       # name -> executed row (frozen)
    plan: Plan | None = None
    history: list = field(default_factory=list)    # list of (label, Plan)
    events: list = field(default_factory=list)

    # -- state -------------------------------------------------------------
    @property
    def consumed(self) -> dict:
        return {k: sum(r[k] for r in self.done.values()) for k in ENV_KEYS}

    @property
    def consumed_mean(self) -> dict:
        return {k: sum(r[f"{k}_mean"] for r in self.done.values()) for k in ENV_KEYS}

    @property
    def elapsed(self) -> float:
        return sum(r["time"] for r in self.done.values())

    def remaining_tasks(self) -> list[Task]:
        return [t for t in self.tasks if t.name not in self.done]

    def effective_config(self) -> Config:
        c = copy.deepcopy(self.config)
        c.consumed = self.consumed
        c.start_time_s = self.elapsed
        return c

    # -- actions -----------------------------------------------------------
    def start(self) -> Plan:
        self.plan = optimize(self.remaining_tasks(), self.catalog, self.effective_config())
        self.history.append(("Plan initial", self.plan))
        self.events.append("Optimisation initiale")
        return self.plan

    def complete(self, names: list[str]) -> list[str]:
        """Mark tasks as executed with the model of the current plan (frozen)."""
        if self.plan is None or self.plan.table.empty:
            raise RuntimeError("Aucun plan courant")
        ok = []
        tab = self.plan.table.set_index("task")
        for n in names:
            if n in self.done or n not in tab.index or tab.at[n, "status"] != "Exécutée":
                continue
            r = tab.loc[n]
            self.done[n] = {"task": n, "model": r["model"], "time": float(r["time"]),
                            **{k: float(r[k]) for k in ENV_KEYS},
                            **{f"{k}_mean": float(r[f"{k}_mean"]) for k in ENV_KEYS}}
            ok.append(n)
        if ok:
            self.events.append(f"Terminée(s): {', '.join(ok)}")
        return ok

    def add_task(self, task: Task):
        if any(t.name == task.name for t in self.tasks):
            raise ValueError(f"Une tâche nommée « {task.name} » existe déjà")
        self.tasks.append(task)
        self.events.append(f"Nouvelle tâche: {task.name}")

    def set_budgets(self, **kw):
        for k, v in kw.items():
            setattr(self.config, k, v)
        self.events.append("Budget modifié: " + ", ".join(f"{k}={v}" for k, v in kw.items()))

    def reoptimize(self, label: str = "Réoptimisation") -> Plan:
        self.plan = optimize(self.remaining_tasks(), self.catalog, self.effective_config())
        self.history.append((label, self.plan))
        self.events.append(label)
        return self.plan


def diff_plans(old: Plan | None, new: Plan | None, done: dict | None = None) -> pd.DataFrame:
    """Task-level comparison of two plans (model and status changes)."""
    def as_map(p):
        if p is None or p.table.empty:
            return {}
        return {r.task: (r.model, r.status) for r in p.table.itertuples()}
    a, b, done = as_map(old), as_map(new), done or {}
    rows = []
    for name in list(dict.fromkeys(list(a) + list(b))):
        if name in done:
            rows.append({"task": name, "ancien": a.get(name, ("—", ""))[0], "nouveau": done[name]["model"],
                         "changement": "Terminée (décision conservée)"})
            continue
        o, n = a.get(name), b.get(name)
        if o is None:
            ch = "Nouvelle tâche"
        elif n is None:
            ch = "Retirée"
        elif o == n:
            ch = "Inchangée"
        elif o[1] != n[1]:
            ch = f"{o[1]} → {n[1]}"
        else:
            ch = "LLM modifié"
        rows.append({"task": name, "ancien": f"{o[0]} ({o[1]})" if o else "—",
                     "nouveau": f"{n[0]} ({n[1]})" if n else "—", "changement": ch})
    return pd.DataFrame(rows)
