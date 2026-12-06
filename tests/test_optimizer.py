import copy

import pytest

from src.baselines import always_powerful, default_powerful_model, greedy
from src.evaluation import brute_force, compare_strategies, optimizer_key
from src.optimizer import Config, Task, optimize, queue_order
from src.scenarios import load_scenario, random_tasks
from src.simulation import Session, diff_plans

SUBSET = ["Llama 4 Maverick", "Llama 3.3 70B", "GPT-5 mini (minimal)", "Gemini 2.5 Flash (Vertex)",
          "o3-mini", "GPT-4.1", "GPT-5 (low)", "Claude 4.5 Haiku"]


@pytest.fixture
def demo():
    return load_scenario()


def check_plan(plan, tasks, config, catalog):
    """Independent re-check of every constraint of an optimal plan."""
    tab = plan.table.set_index("task")
    assert set(tab.index) == {t.name for t in tasks}           # one row per task
    assert tab.index.is_unique                                  # unique assignment
    for t in tasks:
        r = tab.loc[t.name]
        if t.mandatory:
            assert r["status"] == "Exécutée"
        if r["status"] == "Exécutée":
            assert r["qualité"] >= t.min_quality - 1e-9
            if t.deadline_s is not None:
                assert r["end_s"] <= t.deadline_s + 1e-6
            m = catalog.models.loc[r["model"]]
            assert m.min_tokens <= t.tokens <= m.max_tokens
    ex = tab[tab["status"] == "Exécutée"]
    if config.energy_budget_wh is not None:
        assert ex["energy"].sum() <= config.energy_budget_wh - config.consumed["energy"] + 1e-6
    if config.max_time_s is not None:
        assert ex["time"].sum() + config.start_time_s <= config.max_time_s + 1e-6


def test_demo_optimal_valid(catalog, demo):
    tasks, config, _ = demo
    p = optimize(tasks, catalog, config)
    assert p.status == "optimal" and p.valid
    check_plan(p, tasks, config, catalog)
    assert "justification" in p.table


def test_quality_constraint_binds(catalog, demo):
    tasks, config, _ = demo
    tasks = copy.deepcopy(tasks)
    for t in tasks:
        t.min_quality = 0
    low = optimize(tasks, catalog, config)
    tasks[3].min_quality = 84   # Analyse risques: GPQA >= 84
    high = optimize(tasks, catalog, config)
    assert high.valid
    assert high.table.set_index("task").loc[tasks[3].name, "qualité"] >= 84
    assert high.totals["energy"] >= low.totals["energy"] - 1e-9


def test_budget_respected_and_deferral(catalog, demo):
    tasks, config, _ = demo
    c = copy.deepcopy(config)
    c.energy_budget_wh = 10.0
    p = optimize(tasks, catalog, c)
    assert p.valid and p.totals["energy"] <= 10.0 + 1e-9
    assert p.totals["deferred"] >= 1
    deferred = p.table[p.table["status"] == "Reportée"]["task"]
    assert all(not t.mandatory for t in tasks if t.name in set(deferred))


def test_priority_respected(catalog):
    # two reportable tasks, budget for only one: the high-priority one is executed
    ts = [Task("low", "Résumé", 1000, 30, None, 1, False), Task("high", "Résumé", 1000, 30, None, 3, False)]
    c = Config(available_models=["Llama 4 Maverick"])
    one = optimize(ts[:1], catalog, c).totals["energy"]
    c.energy_budget_wh = one * 1.5
    p = optimize(ts, catalog, c)
    st = p.table.set_index("task")["status"]
    assert st["high"] == "Exécutée" and st["low"] == "Reportée"


def test_deadline_queue(catalog, demo):
    tasks, config, _ = demo
    g = greedy(tasks, catalog, config)
    p = optimize(tasks, catalog, config)
    assert any("délai" in v for v in g.violations)      # greedy misses cumulative deadlines
    assert p.valid                                       # optimiser does not
    order = queue_order(tasks)
    dls = [tasks[i].deadline_s for i in order]
    assert dls == sorted(dls)                            # EDF queue


def test_infeasible_detected(catalog, demo):
    tasks, config, _ = demo
    c = copy.deepcopy(config)
    c.energy_budget_wh = 1.0
    p = optimize(tasks, catalog, c)
    assert p.status == "infeasible" and not p.valid
    assert any("Budget energy insuffisant" in d for d in p.diagnostics)
    t = copy.deepcopy(tasks)
    t[0].min_quality = 101
    p2 = optimize(t, catalog, config)
    assert p2.status == "infeasible" and "aucun LLM éligible" in p2.diagnostics[0]
    t = copy.deepcopy(tasks)
    t[0].deadline_s = 0.1
    assert optimize(t, catalog, config).status == "infeasible"


def test_no_extrapolation(catalog):
    t = [Task("long", "Programmation", 2000, 10, None, 2, True)]
    p = optimize(t, catalog, Config())
    assert p.status == "infeasible"        # no model observed at 2000 tokens in this snapshot


def test_robust_mode(catalog, demo):
    tasks, config, _ = demo
    r = copy.deepcopy(config)
    r.mode, r.k = "robuste", 1.0
    p = optimize(tasks, catalog, r)
    assert p.valid
    ex = p.table[p.table["status"] == "Exécutée"]
    assert (ex["energy"] >= ex["energy_mean"] - 1e-12).all()
    assert ex["energy"].sum() <= r.energy_budget_wh + 1e-9


def test_baselines(catalog, demo):
    tasks, config, _ = demo
    ap = always_powerful(tasks, catalog, config)
    assert set(ap.table["model"]) == {default_powerful_model(catalog)}
    df, plans = compare_strategies(tasks, catalog, config)
    assert list(df["stratégie"]) == ["Always Powerful", "Greedy", "Global Optimization", "Global Optimization"]
    opt = df.iloc[2]
    assert opt["valide"] and opt["énergie_Wh"] < df.iloc[0]["énergie_Wh"]
    # reductions only reported for comparable workloads
    assert df["réduction_énergie_vs_AP_%"].isna().sum() == (df["tâches_exécutées"] != df.iloc[0]["tâches_exécutées"]).sum()


@pytest.mark.parametrize("seed", range(8))
@pytest.mark.parametrize("objective", ["energy", "water"])
def test_exact_vs_bruteforce(catalog, seed, objective):
    ts = random_tasks(4, seed=200 + seed)
    c = Config(energy_budget_wh=8.0, max_time_s=400, objective=objective, available_models=SUBSET)
    bf = brute_force(ts, catalog, c)
    p = optimize(ts, catalog, c)
    k = optimizer_key(p, ts, objective)
    if bf is None:
        assert p.status == "infeasible"
    else:
        assert k is not None and k[0] == bf[0][0]
        assert k[1] == pytest.approx(bf[0][1], rel=1e-6, abs=1e-9)


@pytest.mark.parametrize("n", [5, 10, 25])
def test_scalability(catalog, n):
    ts = random_tasks(n, seed=1)
    c = Config(energy_budget_wh=1.2 * n, max_time_s=60 + 50 * n)
    p = optimize(ts, catalog, c)
    assert p.status in ("optimal", "infeasible")
    if p.status == "optimal":
        check_plan(p, ts, c, catalog)
    assert p.solve_time_s < 30


def test_dynamic_session(catalog, demo):
    tasks, config, scen = demo
    s = Session(catalog=catalog, config=copy.deepcopy(config), tasks=copy.deepcopy(tasks))
    p0 = s.start()
    first = list(p0.table["task"][:3])
    frozen = {n: p0.table.set_index("task").at[n, "model"] for n in first}
    s.complete(first)
    s.add_task(Task(**scen["new_priority_task"]))
    p1 = s.reoptimize()
    assert p1.valid
    # executed decisions are kept and resources deducted
    assert {n: s.done[n]["model"] for n in first} == frozen
    assert set(p1.table["task"]).isdisjoint(first)
    total = s.consumed["energy"] + p1.totals["energy"]
    assert total <= config.energy_budget_wh + 1e-9
    assert p1.table["start_s"].min() == pytest.approx(s.elapsed)
    new = p1.table.set_index("task").loc[scen["new_priority_task"]["name"]]
    assert new["status"] == "Exécutée"
    d = diff_plans(p0, p1, s.done)
    assert "Nouvelle tâche" in set(d["changement"])
    assert (d["changement"] == "Terminée (décision conservée)").sum() == 3
    # deferred tasks stay in the queue and come back when the budget is raised
    s.set_budgets(energy_budget_wh=40.0)
    p2 = s.reoptimize()
    assert p2.totals["deferred"] == 0
