"""Scientific evaluation: baselines vs global optimisation, robustness, scalability,
and exactness check against exhaustive search.

Run ``python -m src.evaluation`` to regenerate every file in ``results/``.
"""
from __future__ import annotations

import copy
import itertools
import math
import time
from pathlib import Path

import pandas as pd

from .baselines import always_powerful, greedy
from .data_loader import Catalog, ENV_KEYS, get_catalog
from .optimizer import Config, Plan, Task, _weights, evaluate_assignment, optimize, task_options

RESULTS = Path(__file__).resolve().parents[1] / "results"


def plan_metrics(plan: Plan, label: str | None = None, mode: str | None = None) -> dict:
    t = plan.totals or {}
    v = plan.violations
    feasible = plan.status in ("optimal", "baseline")
    return {
        "stratégie": label or plan.strategy,
        "mode": mode or (plan.config.mode if plan.config else ""),
        "statut": plan.status,
        "valide": bool(feasible and not v),
        "violations": len(v) if feasible else math.nan,
        "violations_qualité": sum("qualité" in x for x in v),
        "violations_délai": sum("délai" in x for x in v),
        "violations_budget": sum("Budget" in x or "Temps total" in x for x in v),
        "tâches_exécutées": t.get("executed", 0),
        "tâches_reportées": t.get("deferred", 0),
        "énergie_Wh": t.get("energy_mean", math.nan),
        "carbone_g": t.get("carbon_mean", math.nan),
        "eau_mL": t.get("water_mean", math.nan),
        "énergie_prudente_Wh": t.get("energy", math.nan),
        "temps_s": t.get("time", math.nan),
        "qualité_moyenne": t.get("mean_quality", math.nan),
        "temps_calcul_s": plan.solve_time_s,
    }


def compare_strategies(tasks: list[Task], catalog: Catalog, config: Config,
                       powerful_model: str | None = None, robust_k: float | None = None):
    """Same tasks, same constraints, same rules for every strategy.

    Environmental totals are the *expected* (mean) values so that nominal and
    robust plans are compared on the same scale. Reductions are only computed
    against plans executing the same number of tasks (comparable workload).
    """
    nom = copy.deepcopy(config)
    nom.mode = "nominal"
    rob = copy.deepcopy(config)
    rob.mode = "robuste"
    if robust_k is not None:
        rob.k = robust_k
    plans = [
        (always_powerful(tasks, catalog, nom, powerful_model), "Always Powerful", "nominal"),
        (greedy(tasks, catalog, nom), "Greedy", "nominal"),
        (optimize(tasks, catalog, nom), "Global Optimization", "nominal"),
        (optimize(tasks, catalog, rob), "Global Optimization", f"robuste (k={rob.k:g})"),
    ]
    df = pd.DataFrame([plan_metrics(p, lab, mode) for p, lab, mode in plans])
    ref = df.iloc[0]
    for k, col in [("énergie", "énergie_Wh"), ("carbone", "carbone_g"), ("eau", "eau_mL")]:
        same = df["tâches_exécutées"] == ref["tâches_exécutées"]
        df[f"réduction_{k}_vs_AP_%"] = ((1 - df[col] / ref[col]) * 100).where(same)
    return df, [p for p, _, _ in plans]


# --- exhaustive search (verification) --------------------------------------------
def brute_force(tasks: list[Task], catalog: Catalog, config: Config, max_combinations: int = 2_000_000):
    """Enumerate every assignment (eligible LLM or deferral) and return the best
    lexicographic key (weighted deferrals, objective) among feasible ones."""
    opts = []
    for t in tasks:
        o, _ = task_options(t, catalog, config)
        choices = list(o) + ([None] if not t.mandatory else [])
        if not choices:
            return None
        opts.append(choices)
    total = math.prod(len(c) for c in opts)
    if total > max_combinations:
        raise ValueError(f"{total} combinaisons: instance trop grande pour la recherche exhaustive")
    w = _weights(tasks)
    best = None
    for combo in itertools.product(*opts):
        assignment = {t.name: m for t, m in zip(tasks, combo)}
        p = evaluate_assignment(tasks, catalog, config, assignment)
        if p.violations:
            continue
        key = (sum(wi for wi, m in zip(w, combo) if m is None),
               p.totals[config.objective])
        if best is None or key[0] < best[0][0] or (key[0] == best[0][0] and key[1] < best[0][1] - 1e-9):
            best = (key, assignment)
    return best


def optimizer_key(plan: Plan, tasks: list[Task], objective: str):
    if plan.status != "optimal":
        return None
    w = _weights(tasks)
    a = plan.assignment()
    return (sum(wi for wi, t in zip(w, tasks) if a.get(t.name) is None), plan.totals[objective])


# --- experiments -------------------------------------------------------------------
def run_all(out: Path = RESULTS, seeds=range(5)) -> dict:
    from .scenarios import load_scenario, random_tasks
    out.mkdir(parents=True, exist_ok=True)
    catalog, report, _ = get_catalog()
    tasks, config, scen = load_scenario()
    res = {}

    # 1. Demo scenario comparison
    comp, plans = compare_strategies(tasks, catalog, config)
    comp.to_csv(out / "demo_comparison.csv", index=False)
    for p in plans:
        tag = (p.strategy.split(" (")[0] + "_" + (p.config.mode if p.config else "")).replace(" ", "_")
        if not p.table.empty:
            p.table.to_csv(out / f"demo_plan_{tag}.csv", index=False)
    res["demo"] = comp

    # 2. Robust sensitivity (k)
    rows = []
    for k in [0.0, 0.5, 1.0, 1.5, 2.0]:
        c = copy.deepcopy(config)
        c.mode, c.k = "robuste", k
        p = optimize(tasks, catalog, c)
        m = plan_metrics(p, "Global Optimization", f"robuste k={k}")
        m["k"] = k
        rows.append(m)
    sens = pd.DataFrame(rows)
    sens.to_csv(out / "robust_sensitivity.csv", index=False)
    res["robust"] = sens

    # 3. Scalability 5 / 10 / 25 tasks
    rows = []
    for n in (5, 10, 25):
        for s in seeds:
            ts = random_tasks(n, seed=s)
            c = Config(energy_budget_wh=1.2 * n, max_time_s=60 + 50 * n, objective="energy")
            df, _ = compare_strategies(ts, catalog, c)
            df.insert(0, "n_tâches", n)
            df.insert(1, "seed", s)
            rows.append(df)
    scal = pd.concat(rows, ignore_index=True)
    scal.to_csv(out / "scalability.csv", index=False)
    res["scalability"] = scal

    # 4. Exactness vs exhaustive search (small instances, 8 available models)
    subset = ["Llama 4 Maverick", "Llama 3.3 70B", "GPT-5 mini (minimal)", "Gemini 2.5 Flash (Vertex)",
              "o3-mini", "GPT-4.1", "GPT-5 (low)", "Claude 4.5 Haiku"]
    rows = []
    for s in range(12):
        ts = random_tasks(4 + s % 2, seed=100 + s)
        for objective in ("energy", "carbon"):
            c = Config(energy_budget_wh=8.0, max_time_s=400, objective=objective,
                       available_models=[m for m in subset if m in catalog.models.index])
            t0 = time.perf_counter()
            bf = brute_force(ts, catalog, c)
            t_bf = time.perf_counter() - t0
            p = optimize(ts, catalog, c)
            ok = optimizer_key(p, ts, objective)
            agree = (bf is None and ok is None) or (
                bf is not None and ok is not None and ok[0] == bf[0][0] and abs(ok[1] - bf[0][1]) <= 1e-6 * max(1, bf[0][1]))
            rows.append({"seed": 100 + s, "n_tâches": len(ts), "objectif": objective,
                         "statut_milp": p.status, "obj_milp": ok[1] if ok else None,
                         "obj_exhaustif": bf[0][1] if bf else None, "accord": agree,
                         "temps_milp_s": p.solve_time_s, "temps_exhaustif_s": t_bf})
    exact = pd.DataFrame(rows)
    exact.to_csv(out / "exactness_vs_bruteforce.csv", index=False)
    res["exactness"] = exact

    # 5. Dynamic scenario
    from .simulation import Session, diff_plans
    sess = Session(catalog=catalog, config=copy.deepcopy(config), tasks=copy.deepcopy(tasks))
    p0 = sess.start()
    first = [r.task for r in p0.table.itertuples() if r.status == "Exécutée"][:3]
    sess.complete(first)
    sess.add_task(Task(**scen["new_priority_task"]))
    p1 = sess.reoptimize("Nouvelle tâche prioritaire")
    d = diff_plans(p0, p1, sess.done)
    d.to_csv(out / "dynamic_diff.csv", index=False)
    res["dynamic"] = d
    pd.DataFrame([plan_metrics(p0, "Plan initial"), plan_metrics(p1, "Après réoptimisation")]).assign(
        consommé_énergie_Wh=[0, sess.consumed_mean["energy"]]).to_csv(out / "dynamic_summary.csv", index=False)

    (out / "dataset_snapshot.txt").write_text(
        f"Snapshot utilisé: {catalog.date.date()}\nLLM du catalogue: {len(catalog.models)}\n"
        f"Fichier source: {report.source_file}\nRéparations de dates: {report.date_repairs}\n"
        f"Réparations décimales: {report.decimal_repairs}\nNotes: {catalog.notes}\n", encoding="utf-8")
    return res


def make_figures(res: dict, out: Path = RESULTS):
    """Static PNG charts for the slides (requires kaleido)."""
    import plotly.express as px
    from .ui import BRAND
    demo = res["demo"].copy()
    demo["label"] = demo["stratégie"] + "<br>" + demo["mode"]
    figs = {}
    demo["Plan"] = demo["valide"].map({True: "valide", False: "invalide (contraintes violées)"})
    for col, name, title in [("énergie_Wh", "energy", "Énergie estimée (Wh) — échelle log"),
                             ("carbone_g", "carbon", "Carbone estimé (gCO2e) — échelle log"),
                             ("eau_mL", "water", "Eau estimée (mL) — échelle log")]:
        f = px.bar(demo, x="label", y=col, color="Plan", text_auto=".2f", title=title, log_y=True,
                   labels={col: title.split(" —")[0]},
                   color_discrete_map={"valide": BRAND["green"], "invalide (contraintes violées)": BRAND["red"]})
        f.update_layout(template="plotly_white", xaxis_title="", height=440, width=820, legend_title="",
                        legend_orientation="h", legend_y=-0.3, yaxis=dict(dtick=1))
        figs[f"fig_{name}"] = f
    rob = res["robust"].rename(columns={"énergie_Wh": "Énergie attendue (moyenne)",
                                        "énergie_prudente_Wh": "Énergie prudente (moyenne + k·σ)"})
    f = px.bar(rob, x="k", y=["Énergie attendue (moyenne)", "Énergie prudente (moyenne + k·σ)"], barmode="group",
               title="Mode robuste : énergie attendue vs prudente (budget 16 Wh)",
               color_discrete_sequence=[BRAND["green"], BRAND["grey"]], labels={"value": "Wh", "variable": ""})
    f.add_scatter(x=rob["k"], y=rob["tâches_exécutées"], name="tâches exécutées", yaxis="y2",
                  mode="lines+markers", line_color=BRAND["amber"])
    f.add_hline(y=16, line_dash="dash", line_color=BRAND["red"], annotation_text="budget 16 Wh")
    f.update_layout(template="plotly_white", height=440, width=820, legend_orientation="h", legend_y=-0.25,
                    yaxis=dict(range=[0, 20]),
                    yaxis2=dict(overlaying="y", side="right", title="tâches exécutées", range=[0, 12.5], dtick=2))
    figs["fig_robust"] = f
    scal = res["scalability"]
    g = scal.groupby(["n_tâches", "stratégie", "mode"], as_index=False).agg(
        valides=("valide", "mean"), calcul=("temps_calcul_s", "mean"))
    g["n"] = g["n_tâches"].astype(str) + " tâches"
    g["Stratégie"] = g["stratégie"] + " · " + g["mode"]
    cmap = {"Always Powerful · nominal": BRAND["grey"], "Greedy · nominal": BRAND["amber"],
            "Global Optimization · nominal": BRAND["green"],
            "Global Optimization · robuste (k=1)": BRAND["green_light"]}
    f = px.bar(g, x="n", y="valides", color="Stratégie", barmode="group", color_discrete_map=cmap,
               category_orders={"Stratégie": list(cmap)}, text_auto=".0%",
               title="Part des plans valides (toutes contraintes respectées) — 5 tirages par taille",
               labels={"valides": "plans valides", "n": ""})
    f.update_layout(template="plotly_white", height=440, width=820, yaxis_tickformat=".0%",
                    legend_orientation="h", legend_y=-0.2, legend_title="")
    figs["fig_validity"] = f
    for name, f in figs.items():
        try:
            f.write_image(out / f"{name}.png", scale=2)
        except Exception as e:  # kaleido/Chrome unavailable
            print(f"[figures] export PNG impossible ({name}): {e}")
            break
    return figs


if __name__ == "__main__":
    pd.set_option("display.width", 220)
    r = run_all()
    print(r["demo"].round(3).to_string())
    print(r["robust"].round(3).to_string())
    print(r["exactness"].to_string())
    print(r["scalability"].groupby(["n_tâches", "stratégie", "mode"])[["valide", "énergie_Wh", "temps_calcul_s"]].mean().round(3))
    print(r["dynamic"].to_string())
    make_figures(r)
