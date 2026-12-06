import copy

import pandas as pd
import streamlit as st

from src import state
from src.charts import budget_bar, workflow_gantt
from src.mathematical_models import TASK_TYPES
from src.optimizer import PRIORITY_LABELS, Task
from src.simulation import Session, diff_plans
from src.ui import BRAND, header

header(st, "Dynamic Simulation",
       "Les conditions changent : les décisions exécutées sont conservées, seules les tâches restantes sont réoptimisées")
cat, _, _ = state.catalog()

sess: Session | None = st.session_state.get("session")
c1, c2 = st.columns([3, 1])
with c1:
    st.caption("Étape 1 : démarrer la session à partir des tâches et budgets définis dans *Workflow Optimizer*.")
with c2:
    if st.button("▶️ Démarrer / redémarrer la session", type="primary", width="stretch"):
        sess = Session(catalog=cat, config=state.current_config(), tasks=copy.deepcopy(state.current_tasks()))
        sess.start()
        st.session_state.session = sess
        st.session_state.prev_plan = None
        st.rerun()

if sess is None:
    st.info("Aucune session en cours. Cliquez sur **Démarrer**.")
    st.stop()

plan = sess.plan
cfg = sess.config

# ---------------------------------------------------------------- actions
st.subheader("Événements")
a1, a2, a3 = st.columns(3)
with a1:
    st.markdown("**✅ Marquer des tâches terminées**")
    runnable = [] if plan is None or plan.table.empty else \
        plan.table[plan.table["status"] == "Exécutée"]["task"].tolist()
    sel = st.multiselect("Tâches exécutées (dans l'ordre de la file)", runnable, default=runnable[:3] if not sess.done else [])
    if st.button("Marquer comme terminées", disabled=not sel, width="stretch"):
        st.session_state.prev_plan = plan
        st.session_state.prev_consumed = sess.consumed["energy"]
        sess.complete(sel)
        sess.reoptimize("Réoptimisation après exécution")
        st.rerun()
with a2:
    st.markdown("**🆕 Nouvelle tâche prioritaire**")
    nt = st.session_state.get("scenario", {}).get("new_priority_task", {})
    with st.form("new_task"):
        name = st.text_input("Nom", nt.get("name", "Nouvelle tâche"))
        ty = st.selectbox("Type", list(TASK_TYPES), index=list(TASK_TYPES).index(nt.get("type", "Analyse complexe")))
        cc1, cc2 = st.columns(2)
        tok = cc1.number_input("Tokens", 1, 2000, int(nt.get("tokens", 1000)), 50)
        q = cc2.number_input("Qualité min", 0.0, 100.0, float(nt.get("min_quality", 80)), 1.0)
        dl = cc1.number_input("Délai (s, absolu)", 0.0, 10000.0, float(nt.get("deadline_s", 110)), 5.0)
        pr = cc2.selectbox("Priorité", list(PRIORITY_LABELS.values()), index=nt.get("priority", 3) - 1)
        mand = st.checkbox("Obligatoire", value=nt.get("mandatory", True))
        if st.form_submit_button("Ajouter et réoptimiser", width="stretch"):
            try:
                sess.add_task(Task(name, ty, int(tok), q, dl, state.PRIO_FROM_LABEL[pr], mand))
                st.session_state.prev_plan = plan
                st.session_state.prev_consumed = sess.consumed["energy"]
                sess.reoptimize("Réoptimisation (nouvelle tâche)")
                st.rerun()
            except ValueError as e:
                st.error(str(e))
with a3:
    st.markdown("**💰 Modifier le budget**")
    nb = st.number_input("Budget énergie total (Wh)", 0.0, 1000.0, float(cfg.energy_budget_wh or 0), 0.5)
    st.caption(f"Déjà consommé : {sess.consumed['energy']:.2f} Wh (estimé, mode {cfg.mode})")
    if st.button("Appliquer et réoptimiser", width="stretch"):
        sess.set_budgets(energy_budget_wh=nb)
        st.session_state.prev_plan = plan
        st.session_state.prev_consumed = sess.consumed["energy"]
        sess.reoptimize("Réoptimisation (budget modifié)")
        st.rerun()
    if st.button("🔁 Réoptimiser les tâches restantes", width="stretch"):
        st.session_state.prev_plan = plan
        st.session_state.prev_consumed = sess.consumed["energy"]
        sess.reoptimize("Réoptimisation manuelle")
        st.rerun()

# ---------------------------------------------------------------- state
st.subheader("État courant")
planned = plan.totals.get("energy", 0.0) if plan is not None and plan.status == "optimal" else 0.0
st.plotly_chart(budget_bar(sess.consumed["energy"], planned, cfg.energy_budget_wh,
                           title=f"Consommation du budget énergétique (estimation {cfg.mode})"), width="stretch")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Tâches terminées", len(sess.done))
m2.metric("Tâches restantes", len(sess.remaining_tasks()))
m3.metric("Temps écoulé (s)", f"{sess.elapsed:.1f}")
m4.metric("Reportées (file d'attente)", 0 if plan is None or plan.table.empty else plan.totals.get("deferred", 0))

if plan is not None and plan.status != "optimal":
    st.error(plan.message)
    for d in plan.diagnostics:
        st.markdown(f"- {d}")
else:
    st.plotly_chart(workflow_gantt(plan.table, title="Chronologie : terminées (gris) puis plan courant (vert)",
                                   done=sess.done), width="stretch")
    st.markdown("<div class='gm-warn'>Une tâche <b>reportée</b> reste dans la file d'attente et sera reconsidérée à "
                "chaque réoptimisation : le report n'est pas une économie environnementale définitive.</div>",
                unsafe_allow_html=True)

prev = st.session_state.get("prev_plan")
if prev is not None:
    st.subheader("Différences entre l'ancien et le nouveau plan")
    d = diff_plans(prev, plan, sess.done)

    def color(v):
        c = {"Inchangée": "", "Terminée (décision conservée)": BRAND["grey_light"], "Nouvelle tâche": "#D9F2E4"}.get(v, "#FFF0D6")
        return f"background-color: {c}"
    st.dataframe(d.style.map(color, subset=["changement"]), hide_index=True, width="stretch")
    if plan.status == "optimal" and prev.status == "optimal":
        e0 = prev.totals["energy"] + st.session_state.get("prev_consumed", 0.0)
        e1 = plan.totals["energy"] + sess.consumed["energy"]
        st.caption(f"Énergie totale de la journée (terminées + planifiées, estimation {cfg.mode}) : "
                   f"{e0:.2f} Wh → {e1:.2f} Wh · tâches exécutées ou planifiées : "
                   f"{len(sess.done) + plan.totals['executed']} / {len(sess.tasks)}.")

with st.expander("Journal des événements"):
    for i, (lab, p) in enumerate(sess.history):
        st.markdown(f"{i + 1}. **{lab}** — {p.message}")
