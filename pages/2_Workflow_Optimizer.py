import copy

import pandas as pd
import streamlit as st

from src import state
from src.charts import workflow_gantt
from src.evaluation import compare_strategies
from src.mathematical_models import TASK_TYPES
from src.baselines import default_powerful_model
from src.optimizer import OBJECTIVES, PRIORITY_LABELS, optimize
from src.ui import DISCLAIMER, header

header(st, "Workflow Optimizer",
       "Affectation globale et exacte des LLM aux tâches sous contraintes de qualité, délais et budgets")
cat, _, _ = state.catalog()

# ---------------------------------------------------------------- tasks
st.subheader("1 · Tâches de l'entreprise")
st.caption("Ajoutez, modifiez ou supprimez des lignes (icône 🗑 / ligne vide en bas). Délais = temps de fin maximal "
           "depuis le début de la file (s). Tokens = longueur de réponse estimée (tokens générés).")
key = f"editor_{st.session_state.get('editor_version', 0)}"
if key not in st.session_state and "tasks_edited" in st.session_state:
    st.session_state.tasks_df = st.session_state.tasks_edited
edited = st.data_editor(
    st.session_state.tasks_df, key=key, num_rows="dynamic", width="stretch", hide_index=True,
    column_config={
        "Nom": st.column_config.TextColumn(required=True),
        "Type": st.column_config.SelectboxColumn(options=list(TASK_TYPES), required=True),
        "Tokens": st.column_config.NumberColumn(min_value=1, max_value=2000, step=50, required=True),
        "Qualité min": st.column_config.NumberColumn(min_value=0, max_value=100, step=1,
                                                     help="Seuil sur le benchmark associé au type (points /100)"),
        "Délai (s)": st.column_config.NumberColumn(min_value=0, step=5, help="Vide = pas de délai"),
        "Priorité": st.column_config.SelectboxColumn(options=list(PRIORITY_LABELS.values()), required=True),
        "Obligatoire": st.column_config.CheckboxColumn(help="Décoché = tâche reportable"),
    })
st.session_state.tasks_edited = edited
tasks, errors = state.df_to_tasks(edited)
for e in errors:
    st.warning(e)
with st.expander("Benchmark utilisé comme proxy de qualité pour chaque type"):
    st.table(pd.DataFrame([{"Type": t, "Benchmark": b} for t, (_, b) in TASK_TYPES.items()]))

# ---------------------------------------------------------------- config
st.subheader("2 · Budgets et paramètres")
state.restore_widgets()
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.number_input("Budget énergie (Wh)", min_value=0.0, step=1.0, key="cfg_energy", on_change=state.save_widget, args=("cfg_energy",))
    st.number_input("Temps maximal de traitement (s)", min_value=1.0, step=10.0, key="cfg_time", on_change=state.save_widget, args=("cfg_time",))
with c2:
    st.checkbox("Budget carbone", key="cfg_use_c", on_change=state.save_widget, args=("cfg_use_c",))
    st.number_input("gCO2e", min_value=0.0, step=0.5, key="cfg_carbon", on_change=state.save_widget, args=("cfg_carbon",), disabled=not st.session_state.cfg_use_c)
    st.checkbox("Budget eau", key="cfg_use_w", on_change=state.save_widget, args=("cfg_use_w",))
    st.number_input("mL", min_value=0.0, step=5.0, key="cfg_water", on_change=state.save_widget, args=("cfg_water",), disabled=not st.session_state.cfg_use_w)
with c3:
    st.selectbox("Objectif principal", list(OBJECTIVES), format_func=OBJECTIVES.get, key="cfg_obj", on_change=state.save_widget, args=("cfg_obj",))
    st.radio("Mode d'estimation", ["nominal", "robuste"], horizontal=True, key="cfg_mode", on_change=state.save_widget, args=("cfg_mode",),
             help="Robuste : moyenne + k × écart-type (marge prudente, pas un intervalle garanti)")
    st.slider("k (mode robuste)", 0.0, 3.0, step=0.1, key="cfg_k", on_change=state.save_widget, args=("cfg_k",), disabled=st.session_state.cfg_mode == "nominal")
with c4:
    st.multiselect("LLM indisponibles", cat.model_names, key="cfg_excluded", on_change=state.save_widget, args=("cfg_excluded",))
    ref = st.selectbox("LLM de référence (baseline Always Powerful)", cat.model_names,
                       index=cat.model_names.index(default_powerful_model(cat)))
cfg = state.config_from_widgets(cat.model_names)
st.session_state.config = copy.deepcopy(cfg)

# ---------------------------------------------------------------- run
run = st.button("🚀 Lancer l'optimisation", type="primary", width="stretch", disabled=not tasks)
if run:
    with st.spinner("Résolution du MILP et évaluation des baselines…"):
        comp, plans = compare_strategies(tasks, cat, cfg, powerful_model=ref, robust_k=cfg.k)
        main = optimize(tasks, cat, cfg)
    st.session_state.plans = {"main": main, "comparison": comp, "all": plans, "tasks": tasks, "config": cfg}
    st.session_state.session = None

res = st.session_state.get("plans") or {}
plan = res.get("main")
if plan is None:
    st.info("Configurez les tâches puis lancez l'optimisation.")
    st.stop()

st.subheader("3 · Résultat")
if plan.status != "optimal":
    st.error(f"**{plan.message}**")
    for d in plan.diagnostics:
        st.markdown(f"- {d}")
    st.stop()

st.success(plan.message)
ap = res["all"][0]
t = plan.totals
k1, k2, k3, k4, k5, k6 = st.columns(6)


def delta(v, ref_v):
    return f"{(v / ref_v - 1) * 100:+.1f}% vs Always Powerful" if ref_v and ap.totals["executed"] == t["executed"] else None


k1.metric("Tâches exécutées", f"{t['executed']}/{t['n_tasks']}", f"{t['deferred']} reportée(s)" if t["deferred"] else None,
          delta_color="off")
k2.metric("Énergie (Wh)", f"{t['energy_mean']:.2f}", delta(t["energy_mean"], ap.totals["energy_mean"]), delta_color="inverse")
k3.metric("Carbone (gCO2e)", f"{t['carbon_mean']:.2f}", delta(t["carbon_mean"], ap.totals["carbon_mean"]), delta_color="inverse")
k4.metric("Eau (mL)", f"{t['water_mean']:.1f}", delta(t["water_mean"], ap.totals["water_mean"]), delta_color="inverse")
k5.metric("Temps total (s)", f"{t['time']:.1f}")
k6.metric("Calcul (s)", f"{plan.solve_time_s:.2f}")
if cfg.mode == "robuste":
    st.caption(f"Mode robuste : budgets vérifiés sur l'estimation prudente (énergie prudente = {t['energy']:.2f} Wh). "
               "Les KPI affichent les valeurs moyennes attendues.")
st.markdown(f"<div class='gm-warn'>{DISCLAIMER}</div>", unsafe_allow_html=True)

show = plan.table.rename(columns={"task": "Tâche", "model": "LLM sélectionné", "qualité": "Qualité (proxy)",
                                  "energy_mean": "Énergie (Wh)", "carbon_mean": "Carbone (g)", "water_mean": "Eau (mL)",
                                  "time": "Temps (s)", "end_s": "Fin (s)", "deadline_s": "Délai (s)", "status": "Statut",
                                  "justification": "Justification"})
cols = ["ordre", "Tâche", "type", "LLM sélectionné", "Qualité (proxy)", "benchmark", "Énergie (Wh)", "Carbone (g)",
        "Eau (mL)", "Temps (s)", "Fin (s)", "Délai (s)", "Statut", "Justification"]
st.dataframe(show[[c for c in cols if c in show]], hide_index=True, width="stretch",
             column_config={"Justification": st.column_config.TextColumn(width="large"),
                            "Énergie (Wh)": st.column_config.NumberColumn(format="%.3f"),
                            "Carbone (g)": st.column_config.NumberColumn(format="%.3f"),
                            "Eau (mL)": st.column_config.NumberColumn(format="%.2f"),
                            "Temps (s)": st.column_config.NumberColumn(format="%.1f"),
                            "Fin (s)": st.column_config.NumberColumn(format="%.1f")})
st.plotly_chart(workflow_gantt(plan.table), width="stretch")
st.download_button("⬇️ Exporter le plan (CSV)", plan.table.to_csv(index=False), "plan_optimise.csv", "text/csv")

with st.expander("Comparer avec les baselines (détails page Benchmark & Sustainability)"):
    st.dataframe(res["comparison"][["stratégie", "mode", "valide", "violations", "tâches_exécutées", "énergie_Wh",
                                    "carbone_g", "eau_mL", "temps_s", "qualité_moyenne"]], hide_index=True,
                 width="stretch")
