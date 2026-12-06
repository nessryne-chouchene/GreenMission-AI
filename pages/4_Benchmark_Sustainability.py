import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import state
from src.evaluation import compare_strategies
from src.ui import BRAND, DISCLAIMER, header

header(st, "Benchmark & Sustainability",
       "Mêmes tâches, mêmes contraintes : Always Powerful vs Greedy vs Optimisation globale (nominale et robuste)")
cat, _, _ = state.catalog()

res = st.session_state.get("plans") or {}
if "comparison" not in res:
    st.info("Aucun résultat : lancez l'optimisation dans **Workflow Optimizer**, ou calculez directement :")
    if st.button("Calculer avec les tâches et budgets actuels", type="primary"):
        tasks, cfg = state.current_tasks(), state.current_config()
        with st.spinner("Calcul…"):
            comp, plans = compare_strategies(tasks, cat, cfg)
        from src.optimizer import optimize
        st.session_state.plans = {"main": optimize(tasks, cat, cfg), "comparison": comp, "all": plans,
                                  "tasks": tasks, "config": cfg}
        st.rerun()
    st.stop()

comp: pd.DataFrame = res["comparison"].copy()
plans = res["all"]
comp["label"] = comp["stratégie"] + " · " + comp["mode"]
ref, glob = comp.iloc[0], comp.iloc[2]

st.markdown(f"<div class='gm-warn'>{DISCLAIMER} Les totaux affichés sont les valeurs <b>moyennes attendues</b> "
            "(y compris pour le mode robuste) afin de comparer à la même échelle. Une réduction n'est calculée "
            "que si le même nombre de tâches est exécuté.</div>", unsafe_allow_html=True)

st.subheader("Impact de l'optimisation globale (mode nominal)")
k1, k2, k3, k4 = st.columns(4)
same = glob["tâches_exécutées"] == ref["tâches_exécutées"]
for col, (lab, c) in zip([k1, k2, k3], [("Énergie", "énergie_Wh"), ("Carbone", "carbone_g"), ("Eau", "eau_mL")]):
    if same:
        col.metric(f"Réduction {lab.lower()} vs Always Powerful", f"{(1 - glob[c] / ref[c]) * 100:.1f} %",
                   f"{glob[c]:.2f} vs {ref[c]:.2f}", delta_color="off")
    else:
        col.metric(f"Réduction {lab.lower()}", "n/c", "charges différentes", delta_color="off")
k4.metric("Contraintes respectées", "Oui ✅" if glob["valide"] else "Non ❌",
          f"Greedy : {int(comp.iloc[1]['violations'])} violation(s)", delta_color="off")

st.subheader("Comparaison des stratégies")
show = comp[["stratégie", "mode", "valide", "violations", "violations_qualité", "violations_délai", "violations_budget",
             "tâches_exécutées", "tâches_reportées", "énergie_Wh", "carbone_g", "eau_mL", "énergie_prudente_Wh",
             "temps_s", "qualité_moyenne", "temps_calcul_s", "réduction_énergie_vs_AP_%", "réduction_carbone_vs_AP_%",
             "réduction_eau_vs_AP_%"]]
st.dataframe(show, hide_index=True, width="stretch",
             column_config={c: st.column_config.NumberColumn(format="%.3f") for c in show.columns
                            if show[c].dtype.kind == "f"})
st.download_button("⬇️ Exporter la comparaison (CSV)", show.to_csv(index=False), "comparaison_strategies.csv", "text/csv")

colors = {True: BRAND["green"], False: BRAND["red"]}
c1, c2, c3 = st.columns(3)
for col, (c, t) in zip([c1, c2, c3], [("énergie_Wh", "Énergie (Wh)"), ("carbone_g", "Carbone (gCO2e)"), ("eau_mL", "Eau (mL)")]):
    f = px.bar(comp, x="label", y=c, color=comp["valide"].map({True: "Plan valide", False: "Plan invalide"}),
               color_discrete_map={"Plan valide": BRAND["green"], "Plan invalide": BRAND["red"]},
               text_auto=".2f", title=t, log_y=True, labels={c: t})
    f.update_layout(template="plotly_white", xaxis_title="", legend_title="", height=400, legend_orientation="h")
    col.plotly_chart(f, width="stretch")
st.caption("Échelle logarithmique. Rouge = au moins une contrainte (délai, budget, qualité) violée.")

c1, c2 = st.columns(2)
with c1:
    f = go.Figure()
    for lab, c, color in [("Exécutées", "tâches_exécutées", BRAND["green"]), ("Reportées", "tâches_reportées", BRAND["amber"])]:
        f.add_bar(x=comp["label"], y=comp[c], name=lab, marker_color=color)
    f.update_layout(barmode="stack", template="plotly_white", title="Tâches exécutées / reportées", height=380)
    st.plotly_chart(f, width="stretch")
with c2:
    f = px.bar(comp, x="label", y=["violations_qualité", "violations_délai", "violations_budget"],
               title="Violations de contraintes", height=380, labels={"value": "violations", "variable": ""},
               color_discrete_sequence=[BRAND["grey"], BRAND["red"], BRAND["amber"]])
    f.update_layout(template="plotly_white", xaxis_title="", legend_title="")
    st.plotly_chart(f, width="stretch")

st.subheader("Nominal vs robuste")
nom, rob = comp.iloc[2], comp.iloc[3]
st.markdown(
    f"- **Nominal** : {int(nom['tâches_exécutées'])} tâches, énergie attendue {nom['énergie_Wh']:.2f} Wh.\n"
    f"- **Robuste** ({rob['mode']}) : {int(rob['tâches_exécutées'])} tâches, énergie attendue {rob['énergie_Wh']:.2f} Wh, "
    f"énergie prudente garantie sous le budget : {rob['énergie_prudente_Wh']:.2f} Wh.\n"
    "- Le mode robuste réserve une marge (moyenne + k·σ) : il protège le budget face à l'incertitude des estimations, "
    "quitte à reporter des tâches reportables ou choisir des LLM à variance plus faible.")

st.subheader("Détail des plans")
tab_names = [f"{r['stratégie']} · {r['mode']}" for _, r in comp.iterrows()]
for tab, p in zip(st.tabs(tab_names), plans):
    with tab:
        if p.status == "infeasible":
            st.error(p.message)
            for d in p.diagnostics:
                st.markdown(f"- {d}")
            continue
        if p.violations:
            st.error("Violations : " + " · ".join(p.violations))
        cols = [c for c in ["ordre", "task", "model", "qualité", "qualité_min", "energy_mean", "carbon_mean", "water_mean",
                            "time", "end_s", "deadline_s", "status"] if c in p.table]
        st.dataframe(p.table[cols], hide_index=True, width="stretch")
