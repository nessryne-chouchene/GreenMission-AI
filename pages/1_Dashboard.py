import pandas as pd
import plotly.express as px
import streamlit as st

from src import state
from src.mathematical_models import TASK_TYPES, estimate
from src.ui import BRAND, DISCLAIMER, header

header(st, "Dashboard & LLM Explorer",
       "Catalogue des LLM construit à partir du dataset officiel master_environmental_dataset")
cat, rep, df = state.catalog()
m = cat.models

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("LLM disponibles", len(m))
c2.metric("Fournisseurs", m["company"].nunique())
c3.metric("Date des données", cat.date.strftime("%d/%m/%Y"))
c4.metric("Observations (snapshot)", len(cat.points))
c5.metric("Snapshots dans le dataset", df["date"].nunique())
st.markdown(f"<div class='gm-warn'>{DISCLAIMER} Query Length = tokens <b>générés en sortie</b>.</div>",
            unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs(["🌱 Environnement", "🎯 Qualité (benchmarks)", "⚡ Performances", "🧾 Données & qualité"])

with tab1:
    tokens = st.select_slider("Longueur de réponse (tokens générés)", options=[300, 500, 750, 1000, 1250, 1500, 2000],
                              value=1000, help="Valeurs intermédiaires = interpolation linéaire ; pas d'extrapolation.")
    metric = st.radio("Indicateur", ["energy", "carbon", "water"], horizontal=True,
                      format_func={"energy": "Énergie (Wh)", "carbon": "Carbone (gCO2e)", "water": "Eau site+source (mL)"}.get)
    rows = []
    for name in cat.model_names:
        e = estimate(cat, name, tokens)
        rows.append({"LLM": name, "Fournisseur": m.at[name, "company"], "valeur": e[metric],
                     "std": e[f"{metric}_std"], "Intelligence Index": m.at[name, "q_intelligence"]})
    env = pd.DataFrame(rows).dropna(subset=["valeur"]).sort_values("valeur")
    if env.empty:
        st.warning(f"Aucun LLM n'a de mesure couvrant {tokens} tokens dans ce snapshot.")
    else:
        fig = px.bar(env, x="valeur", y="LLM", color="Fournisseur", error_x="std", orientation="h",
                     height=max(420, 17 * len(env)),
                     labels={"valeur": {"energy": "Énergie (Wh)", "carbon": "Carbone (gCO2e)", "water": "Eau (mL)"}[metric]})
        fig.update_layout(template="plotly_white", yaxis={"categoryorder": "total descending"},
                          margin=dict(l=10, r=10, t=30, b=10), legend_orientation="h")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"{len(env)} LLM couvrent {tokens} tokens. Barres d'erreur = écart-type du dataset (incertitude).")

with tab2:
    bench = {v[0]: v[1] for v in TASK_TYPES.values()}
    q = m[list(bench)].rename(columns=bench)
    st.dataframe(q, width="stretch", height=420,
                 column_config={c: st.column_config.ProgressColumn(c, min_value=0, max_value=100, format="%.0f")
                                for c in q.columns})
    st.caption("Benchmarks en points /100 (fractions du dataset × 100) ; Intelligence Index tel quel. "
               "— = non mesuré : le LLM n'est alors pas éligible aux tâches utilisant ce benchmark.")
    mapping = pd.DataFrame([{"Type de tâche": t, "Benchmark (proxy de qualité)": b} for t, (_, b) in TASK_TYPES.items()])
    st.dataframe(mapping, hide_index=True, width="stretch")

with tab3:
    tok = st.select_slider("Tokens", options=[300, 1000, 1500], value=1000, key="perf_tok")
    rows = []
    for name in cat.model_names:
        e = estimate(cat, name, tok)
        rows.append({"LLM": name, "Fournisseur": m.at[name, "company"], "Temps total (s)": e["time"],
                     "1er token réponse (s)": e["ttft_s"], "Tokens/s": e["tps"], "Énergie (Wh)": e["energy"],
                     "Intelligence Index": m.at[name, "q_intelligence"]})
    perf = pd.DataFrame(rows).dropna(subset=["Temps total (s)"])
    fig = px.scatter(perf, x="Temps total (s)", y="Énergie (Wh)", color="Fournisseur", size=perf["Intelligence Index"].fillna(5),
                     hover_name="LLM", log_x=True, log_y=True, height=520,
                     title=f"Compromis temps / énergie à {tok} tokens (taille = Intelligence Index)")
    fig.update_layout(template="plotly_white")
    st.plotly_chart(fig, width="stretch")
    st.caption("Temps total = délai avant le 1er token de réponse (inclut la réflexion) + (tokens − 1) / débit médian.")

    st.subheader("Comparaison interactive")
    sel = st.multiselect("LLM à comparer", cat.model_names,
                         default=[x for x in ["GPT-5 (high)", "Gemini 2.5 Flash (Vertex)", "Llama 4 Maverick", "o3-mini"] if x in cat.model_names])
    if sel:
        comp = []
        for name in sel:
            for t in [300, 500, 750, 1000, 1250, 1500]:
                e = estimate(cat, name, t)
                comp.append({"LLM": name, "tokens": t, "Énergie (Wh)": e["energy"], "Carbone (g)": e["carbon"],
                             "Eau (mL)": e["water"], "Temps (s)": e["time"]})
        comp = pd.DataFrame(comp)
        y = st.radio("Courbe", ["Énergie (Wh)", "Carbone (g)", "Eau (mL)", "Temps (s)"], horizontal=True)
        f = px.line(comp, x="tokens", y=y, color="LLM", markers=True, height=380)
        f.update_layout(template="plotly_white")
        st.plotly_chart(f, width="stretch")
        st.dataframe(m.loc[sel, ["company", "size", "host", "hardware", "context_window", "min_tokens", "max_tokens",
                                 "pue", "wue_site", "wue_source", "cif"]], width="stretch")

with tab4:
    st.markdown(f"**Fichier source :** `{rep.source_file}` · **Snapshot :** {cat.date.date()}")
    st.markdown(f"- Réparations de dates (inversion jour/mois Excel) : **{rep.date_repairs}** cellules\n"
                f"- Réparations de décimales converties en dates par Excel : "
                + ", ".join(f"{k}: {v}" for k, v in rep.decimal_repairs.items()))
    for n in cat.notes:
        st.markdown(f"- ⚠️ {n}")
    miss = pd.Series(rep.missing_rates, name="taux manquant").sort_values(ascending=False)
    st.dataframe(miss.to_frame(), width="stretch", height=300)
    st.download_button("⬇️ Exporter le catalogue (CSV)", cat.points.merge(m, left_on="model", right_index=True).to_csv(index=False),
                       file_name=f"catalogue_llm_{cat.date.date()}.csv", mime="text/csv")
