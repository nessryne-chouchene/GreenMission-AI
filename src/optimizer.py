"""Exact global optimiser (lexicographic MILP solved with SciPy / HiGHS).

Decision variables
    x[i,j] = 1 if task i is executed by LLM j (only eligible pairs are created)
    y[i]   = 1 if a *reportable* task i is deferred

Lexicographic objective (no sum of quantities with different units)
    1. maximise the priority-weighted number of executed tasks
       (weights (n+1)^(p-1) make priorities strictly dominant)
    2. minimise the chosen environmental objective (energy | carbon | water | time)
    3. tie-break: minimise total execution time (or energy if 2. was time)

Constraints
    * exactly one LLM per executed task, mandatory tasks cannot be deferred
    * quality proxy >= threshold, length inside the observed range (eligibility)
    * energy / carbon / water budgets (nominal or robust estimate), net of what
      was already consumed in a dynamic session
    * sequential queue in Earliest-Deadline-First order: completion time of
      every executed task <= its deadline; total time <= max processing time.
      For a fixed assignment, EDF minimises the maximum lateness on a single
      machine (Jackson's rule), so fixing the EDF order loses no feasible
      solution.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field, asdict

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import lil_matrix

from .data_loader import Catalog, ENV_KEYS, UNITS
from .mathematical_models import TASK_TYPES, benchmark_label, estimate, quality

PRIORITY_LABELS = {1: "Basse", 2: "Moyenne", 3: "Haute"}
OBJECTIVES = {"energy": "Énergie (Wh)", "carbon": "Carbone (gCO2e)", "water": "Eau (mL)", "time": "Temps (s)"}
BUDGET_FIELDS = {"energy": "energy_budget_wh", "carbon": "carbon_budget_g", "water": "water_budget_ml"}
EPS = 1e-6


@dataclass
class Task:
    name: str
    type: str
    tokens: int
    min_quality: float = 0.0
    deadline_s: float | None = None     # absolute, from the start of the session
    priority: int = 2                   # 1 = Basse, 2 = Moyenne, 3 = Haute
    mandatory: bool = True

    def to_dict(self):
        return asdict(self)


@dataclass
class Config:
    energy_budget_wh: float | None = None
    carbon_budget_g: float | None = None
    water_budget_ml: float | None = None
    max_time_s: float | None = None
    mode: str = "nominal"               # "nominal" | "robuste"
    k: float = 1.0                      # robust margin: mean + k * std
    objective: str = "energy"
    available_models: list | None = None
    # dynamic session state
    start_time_s: float = 0.0
    consumed: dict = field(default_factory=lambda: {"energy": 0.0, "carbon": 0.0, "water": 0.0})

    def budget(self, key: str):
        return getattr(self, BUDGET_FIELDS[key])

    def remaining_budget(self, key: str):
        b = self.budget(key)
        return None if b is None else b - self.consumed.get(key, 0.0)


@dataclass
class Plan:
    status: str                         # optimal | infeasible | error | baseline
    strategy: str
    table: pd.DataFrame
    totals: dict
    violations: list
    message: str = ""
    diagnostics: list = field(default_factory=list)
    solve_time_s: float = 0.0
    config: Config | None = None

    @property
    def valid(self) -> bool:
        return self.status in ("optimal", "baseline") and not self.violations

    def assignment(self) -> dict:
        if self.table.empty:
            return {}
        return {r.task: (r.model if r.status == "Exécutée" else None) for r in self.table.itertuples()}


# ------------------------------------------------------------------------------
def _finite(v) -> bool:
    return v is not None and not (isinstance(v, float) and math.isnan(v)) and math.isfinite(v)


def queue_order(tasks: list[Task]) -> list[int]:
    """Earliest-Deadline-First; ties: higher priority, mandatory, then input order."""
    def key(i):
        t = tasks[i]
        d = t.deadline_s if _finite(t.deadline_s) else math.inf
        return (d, -t.priority, not t.mandatory, i)
    return sorted(range(len(tasks)), key=key)


def candidate_models(catalog: Catalog, config: Config) -> list[str]:
    if config.available_models is None:
        return catalog.model_names
    return [m for m in catalog.model_names if m in set(config.available_models)]


def task_options(task: Task, catalog: Catalog, config: Config):
    """Eligible LLMs for a task with their estimates, and exclusion counts."""
    opts, reasons = {}, {"indisponible": 0, "longueur hors plage observée": 0,
                         "qualité insuffisante ou non mesurée": 0, "trop lent pour le délai": 0}
    reasons["indisponible"] = len(catalog.model_names) - len(candidate_models(catalog, config))
    for m in candidate_models(catalog, config):
        mi = catalog.models.loc[m]
        if not (mi.min_tokens - 1e-9 <= task.tokens <= mi.max_tokens + 1e-9):
            reasons["longueur hors plage observée"] += 1
            continue
        q = quality(catalog, m, task.type)
        if math.isnan(q) or q < task.min_quality - 1e-9:
            reasons["qualité insuffisante ou non mesurée"] += 1
            continue
        est = estimate(catalog, m, task.tokens, config.mode, config.k)
        if any(math.isnan(est[k]) for k in ENV_KEYS + ["time"]):
            reasons["longueur hors plage observée"] += 1
            continue
        if _finite(task.deadline_s) and config.start_time_s + est["time"] > task.deadline_s + EPS:
            reasons["trop lent pour le délai"] += 1
            continue
        est["quality"] = q
        opts[m] = est
    return opts, reasons


def _weights(tasks: list[Task]) -> list[int]:
    base = len(tasks) + 1
    return [base ** (max(1, min(3, int(t.priority))) - 1) for t in tasks]


# ------------------------------------------------------------------------------
def evaluate_assignment(tasks: list[Task], catalog: Catalog, config: Config, assignment: dict,
                        strategy: str = "", status: str = "baseline") -> Plan:
    """Compute the full plan table and every constraint violation of an assignment.

    ``assignment`` maps task name -> model name (executed) or None (deferred).
    Used for the optimiser output *and* for the baselines, so that every
    strategy is measured with exactly the same rules.
    """
    rows, violations = [], []
    t = config.start_time_s
    totals = {k: 0.0 for k in ENV_KEYS}
    totals.update({f"{k}_mean": 0.0 for k in ENV_KEYS})
    for pos, i in enumerate(queue_order(tasks)):
        task = tasks[i]
        model = assignment.get(task.name)
        row = {"ordre": pos + 1, "task": task.name, "type": task.type, "tokens": task.tokens,
               "priorité": PRIORITY_LABELS.get(task.priority, task.priority),
               "obligatoire": task.mandatory, "qualité_min": task.min_quality,
               "benchmark": benchmark_label(task.type), "deadline_s": task.deadline_s}
        if model is None:
            row.update(status="Reportée", model="—")
            if task.mandatory:
                violations.append(f"{task.name}: tâche obligatoire non exécutée")
            rows.append(row)
            continue
        est = estimate(catalog, model, task.tokens, config.mode, config.k)
        q = quality(catalog, model, task.type)
        row.update(status="Exécutée", model=model, qualité=q,
                   **{k: est[k] for k in ENV_KEYS}, **{f"{k}_mean": est[f"{k}_mean"] for k in ENV_KEYS},
                   time=est["time"], start_s=t)
        if math.isnan(est["time"]) or any(math.isnan(est[k]) for k in ENV_KEYS):
            violations.append(f"{task.name}: {model} n'a pas de mesure pour {task.tokens} tokens (pas d'extrapolation)")
            row["end_s"] = math.nan
            rows.append(row)
            continue
        t += est["time"]
        row["end_s"] = t
        for k in ENV_KEYS:
            totals[k] += est[k]
            totals[f"{k}_mean"] += est[f"{k}_mean"]
        if math.isnan(q) or q < task.min_quality - 1e-9:
            violations.append(f"{task.name}: qualité {q if q == q else 'non mesurée'} < seuil {task.min_quality} ({model})")
        if _finite(task.deadline_s) and t > task.deadline_s + EPS:
            violations.append(f"{task.name}: fin à {t:.1f}s > délai {task.deadline_s:.0f}s")
        rows.append(row)
    table = pd.DataFrame(rows)
    totals["time"] = t - config.start_time_s
    totals["executed"] = int((table["status"] == "Exécutée").sum()) if len(table) else 0
    totals["deferred"] = int((table["status"] == "Reportée").sum()) if len(table) else 0
    totals["n_tasks"] = len(tasks)
    q = table["qualité"] if "qualité" in table else pd.Series(dtype=float)
    totals["mean_quality"] = float(q.mean()) if q.notna().any() else math.nan
    for k in ENV_KEYS:
        rb = config.remaining_budget(k)
        if rb is not None and totals[k] > rb + EPS * max(1.0, abs(rb)):
            violations.append(f"Budget {k} dépassé: {totals[k]:.3f} > {rb:.3f} {UNITS[k]}")
    if _finite(config.max_time_s) and t > config.max_time_s + EPS:
        violations.append(f"Temps total {t:.1f}s > maximum {config.max_time_s:.0f}s")
    return Plan(status=status, strategy=strategy, table=table, totals=totals,
                violations=violations, config=config)


# ------------------------------------------------------------------------------
def _diagnose(tasks, catalog, config, options, reasons) -> list[str]:
    msgs = []
    for t, (opts, rs) in zip(tasks, zip(options, reasons)):
        if t.mandatory and not opts:
            detail = ", ".join(f"{v} {k}" for k, v in rs.items() if v)
            msgs.append(f"« {t.name} » (obligatoire) n'a aucun LLM éligible ({detail}).")
    if msgs:
        return msgs
    mand = [i for i, t in enumerate(tasks) if t.mandatory]
    for k in ENV_KEYS:
        rb = config.remaining_budget(k)
        if rb is None:
            continue
        lb = sum(min(o[k] for o in options[i].values()) for i in mand)
        if lb > rb + EPS:
            msgs.append(f"Budget {k} insuffisant: même avec le LLM le plus sobre pour chaque tâche "
                        f"obligatoire, il faut ≥ {lb:.3f} {UNITS[k]} (reste {rb:.3f}).")
    t = config.start_time_s
    for i in queue_order(tasks):
        if not tasks[i].mandatory:
            continue
        t += min(o["time"] for o in options[i].values())
        if _finite(tasks[i].deadline_s) and t > tasks[i].deadline_s + EPS:
            msgs.append(f"Délai de « {tasks[i].name} » intenable: même avec les LLM les plus rapides, "
                        f"fin au plus tôt à {t:.1f}s > {tasks[i].deadline_s:.0f}s.")
            break
    if _finite(config.max_time_s) and t > config.max_time_s + EPS:
        msgs.append(f"Temps maximal intenable: au moins {t:.1f}s requis pour les tâches obligatoires.")
    if not msgs:
        msgs.append("Aucune affectation ne satisfait simultanément qualité, délais et budgets "
                    "(conflit entre contraintes). Relâchez un budget, un délai ou un seuil.")
    return msgs


def _solve(c, A, lb, ub, integrality, time_limit):
    res = milp(c=c, constraints=LinearConstraint(A.tocsr(), lb, ub), integrality=integrality,
               bounds=Bounds(0, 1), options={"time_limit": time_limit, "mip_rel_gap": 0.0, "presolve": True})
    return res


def optimize(tasks: list[Task], catalog: Catalog, config: Config, time_limit: float = 60.0) -> Plan:
    t0 = time.perf_counter()
    if not tasks:
        p = evaluate_assignment([], catalog, config, {}, "Global Optimization", "optimal")
        p.message = "Aucune tâche à optimiser."
        return p
    options, reasons = zip(*[task_options(t, catalog, config) for t in tasks])
    options, reasons = list(options), list(reasons)
    if any(t.mandatory and not o for t, o in zip(tasks, options)):
        return _infeasible(tasks, catalog, config, options, reasons, t0)

    # --- variables
    pairs = [(i, m) for i, o in enumerate(options) for m in o]
    defer = [i for i, t in enumerate(tasks) if not t.mandatory]
    nx, n = len(pairs), len(pairs) + len(defer)
    didx = {i: nx + k for k, i in enumerate(defer)}
    time_c = np.array([options[i][m]["time"] for i, m in pairs] + [0.0] * len(defer))
    env_c = {k: np.array([options[i][m][k] for i, m in pairs] + [0.0] * len(defer)) for k in ENV_KEYS}
    w = _weights(tasks)
    defer_c = np.zeros(n)
    for i in defer:
        defer_c[didx[i]] = w[i]

    rows_A, lo, hi = [], [], []

    def add(coefs: dict, l, u):
        rows_A.append(coefs); lo.append(l); hi.append(u)

    by_task = {i: [] for i in range(len(tasks))}
    for v, (i, m) in enumerate(pairs):
        by_task[i].append(v)
    for i in range(len(tasks)):
        coefs = {v: 1.0 for v in by_task[i]}
        if i in didx:
            coefs[didx[i]] = 1.0
        add(coefs, 1.0, 1.0)
    big_m = float(time_c.sum()) + 1.0
    order = queue_order(tasks)
    for p, i in enumerate(order):
        if not _finite(tasks[i].deadline_s):
            continue
        coefs = {v: time_c[v] for k in order[:p + 1] for v in by_task[k]}
        if i in didx:
            coefs[didx[i]] = -big_m
        add(coefs, -np.inf, tasks[i].deadline_s - config.start_time_s)
    if _finite(config.max_time_s):
        add({v: time_c[v] for v in range(nx)}, -np.inf, config.max_time_s - config.start_time_s)
    for k in ENV_KEYS:
        rb = config.remaining_budget(k)
        if rb is not None:
            add({v: env_c[k][v] for v in range(nx)}, -np.inf, rb)

    def matrix(extra=()):
        allr = rows_A + [r[0] for r in extra]
        A = lil_matrix((len(allr), n))
        for r, coefs in enumerate(allr):
            for v, a in coefs.items():
                A[r, v] = a
        return A, np.array(lo + [r[1] for r in extra]), np.array(hi + [r[2] for r in extra])

    integrality = np.ones(n)
    obj = env_c[config.objective] if config.objective in ENV_KEYS else time_c
    tie = time_c if config.objective in ENV_KEYS else env_c["energy"]
    extra = []
    # Stage 1: maximise weighted executed tasks <=> minimise weighted deferrals
    if defer:
        A, l, u = matrix()
        r1 = _solve(defer_c, A, l, u, integrality, time_limit)
        if r1.status != 0 or r1.x is None:
            return _infeasible(tasks, catalog, config, options, reasons, t0, r1.message)
        extra.append(({v: defer_c[v] for v in didx.values()}, -np.inf, round(r1.fun) + 0.5))
    # Stage 2: minimise the environmental objective
    A, l, u = matrix(extra)
    r2 = _solve(obj, A, l, u, integrality, time_limit)
    if r2.status != 0 or r2.x is None:
        return _infeasible(tasks, catalog, config, options, reasons, t0, r2.message)
    tol = max(1e-9, 1e-7 * abs(r2.fun))
    extra.append(({v: obj[v] for v in range(nx)}, -np.inf, r2.fun + tol))
    # Stage 3: tie-break
    A, l, u = matrix(extra)
    r3 = _solve(tie, A, l, u, integrality, time_limit)
    x = r3.x if (r3.status == 0 and r3.x is not None) else r2.x

    assignment = {t.name: None for t in tasks}
    for v, (i, m) in enumerate(pairs):
        if x[v] > 0.5:
            assignment[tasks[i].name] = m
    plan = evaluate_assignment(tasks, catalog, config, assignment, "Global Optimization", "optimal")
    plan.solve_time_s = time.perf_counter() - t0
    if plan.violations:   # never present an invalid solution as optimal
        plan.status = "error"
        plan.message = "Le solveur a renvoyé une solution violant des contraintes (rejetée)."
        return plan
    _justify(plan, tasks, catalog, config, options, reasons, assignment)
    n_def = plan.totals["deferred"]
    plan.message = (f"Solution optimale (MILP exact, HiGHS) : {plan.totals['executed']} tâche(s) exécutée(s)"
                    + (f", {n_def} reportée(s)" if n_def else "") + f" en {plan.solve_time_s:.2f}s de calcul.")
    return plan


def _infeasible(tasks, catalog, config, options, reasons, t0, solver_msg=""):
    plan = Plan(status="infeasible", strategy="Global Optimization", table=pd.DataFrame(),
                totals={}, violations=[], config=config)
    plan.diagnostics = _diagnose(tasks, catalog, config, options, reasons)
    plan.message = "Aucune solution valide : le problème est irréalisable."
    plan.solve_time_s = time.perf_counter() - t0
    return plan


def _justify(plan, tasks, catalog, config, options, reasons, assignment):
    metric = config.objective
    unit = UNITS[metric]
    just = []
    by_name = {t.name: (t, o, r) for t, o, r in zip(tasks, options, reasons)}
    for row in plan.table.itertuples():
        task, opts, rs = by_name[row.task]
        bench = benchmark_label(task.type)
        if row.status == "Reportée":
            if not opts:
                just.append("Reportée : aucun LLM éligible (qualité / longueur / délai).")
            else:
                just.append("Reportée : budgets ou délais insuffisants pour l'exécuter sans "
                            "pénaliser des tâches obligatoires ou plus prioritaires (report ≠ économie définitive).")
            continue
        cheapest = min(opts, key=lambda m: (opts[m][metric], opts[m]["time"]))
        chosen = row.model
        txt = (f"{len(opts)} LLM éligibles (≥ {task.min_quality:g} sur {bench}). ")
        if chosen == cheapest or abs(opts[cheapest][metric] - opts[chosen][metric]) <= 1e-12:
            txt += f"Choix le plus sobre en {OBJECTIVES[metric].split(' ')[0].lower()} ({opts[chosen][metric]:.3g} {unit})."
        else:
            alt = dict(assignment)
            alt[task.name] = cheapest
            cf = evaluate_assignment(tasks, catalog, config, alt)
            why = "; ".join(v.split(": ", 1)[-1] for v in cf.violations[:2]) or "contraintes globales"
            txt += (f"Le plus sobre ({cheapest}, {opts[cheapest][metric]:.3g} {unit}) n'est pas retenu car il "
                    f"violerait : {why}.")
        just.append(txt)
    plan.table["justification"] = just
