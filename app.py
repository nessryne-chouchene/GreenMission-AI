"""GreenMission AI — Intelligent LLM Resource Optimizer (MindShift 3.0).

Run:  streamlit run app.py
"""
import streamlit as st

st.set_page_config(page_title="GreenMission AI", page_icon="🌿", layout="wide")

from src import state  # noqa: E402
from src.data_loader import snapshot_summary  # noqa: E402

state.init_state()

pages = [
    st.Page("pages/1_Dashboard.py", title="Dashboard & LLM Explorer", icon="📊", default=True),
    st.Page("pages/2_Workflow_Optimizer.py", title="Workflow Optimizer", icon="⚙️"),
    st.Page("pages/3_Dynamic_Simulation.py", title="Dynamic Simulation", icon="🔄"),
    st.Page("pages/4_Benchmark_Sustainability.py", title="Benchmark & Sustainability", icon="🌍"),
]
nav = st.navigation(pages)

with st.sidebar:
    st.markdown("### 🌿 GreenMission AI")
    st.caption("Intelligent LLM Resource Optimizer — MILP exact, sans ML, 100 % local.")
    cat, rep, df = state.catalog()
    summ = snapshot_summary(df)
    dates = [d.date().isoformat() for d in summ.index[::-1]]
    default = cat.date.date().isoformat() if "snapshot_date" not in st.session_state else st.session_state.snapshot_date
    chosen = st.selectbox("Snapshot du dataset", dates, index=dates.index(default),
                          help="Une seule date est utilisée à la fois (pas de mélange silencieux). "
                               "Par défaut : snapshot récent et complet.")
    if chosen != default:
        st.session_state.snapshot_date = chosen
        st.session_state.plans = {}
        st.session_state.session = None
        st.rerun()
    st.caption(f"Snapshot actif : **{cat.date.date()}** · {len(cat.models)} LLM · "
               f"longueurs {sorted(cat.points['tokens'].unique().tolist())} tokens")
    if st.button("↺ Recharger le scénario de démo", width="stretch"):
        state.reset_demo()
        st.rerun()

nav.run()
