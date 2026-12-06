"""Streamlit session state shared by the four pages."""
from __future__ import annotations

import copy

import pandas as pd
import streamlit as st

from .data_loader import find_dataset, get_catalog
from .mathematical_models import TASK_TYPES
from .optimizer import PRIORITY_LABELS, Config, Task
from .scenarios import load_scenario

PRIO_FROM_LABEL = {v: k for k, v in PRIORITY_LABELS.items()}
TASK_COLUMNS = ["Nom", "Type", "Tokens", "Qualité min", "Délai (s)", "Priorité", "Obligatoire"]


@st.cache_resource(show_spinner="Chargement du dataset officiel…")
def _catalog_cached(date: str | None):
    return get_catalog(date)


def catalog(date: str | None = None):
    if find_dataset() is None:
        st.error("**Dataset officiel introuvable.** Placez `master_environmental_dataset.csv` "
                 "(ou `.xlsx`) dans le dossier `data/` puis relancez l'application.")
        st.stop()
    return _catalog_cached(st.session_state.get("snapshot_date", date))


def tasks_to_df(tasks: list[Task]) -> pd.DataFrame:
    return pd.DataFrame([{"Nom": t.name, "Type": t.type, "Tokens": int(t.tokens), "Qualité min": float(t.min_quality),
                          "Délai (s)": t.deadline_s, "Priorité": PRIORITY_LABELS[t.priority],
                          "Obligatoire": bool(t.mandatory)} for t in tasks], columns=TASK_COLUMNS)


def df_to_tasks(df: pd.DataFrame) -> tuple[list[Task], list[str]]:
    tasks, errors, seen = [], [], set()
    for i, r in df.reset_index(drop=True).iterrows():
        name = str(r["Nom"]).strip() if pd.notna(r["Nom"]) else ""
        if not name:
            continue
        if name in seen:
            errors.append(f"Nom dupliqué: {name}")
            continue
        seen.add(name)
        if r["Type"] not in TASK_TYPES:
            errors.append(f"{name}: type invalide")
            continue
        try:
            tasks.append(Task(name=name, type=r["Type"], tokens=int(r["Tokens"]),
                              min_quality=float(r["Qualité min"] if pd.notna(r["Qualité min"]) else 0),
                              deadline_s=float(r["Délai (s)"]) if pd.notna(r["Délai (s)"]) else None,
                              priority=PRIO_FROM_LABEL.get(r["Priorité"], 2),
                              mandatory=bool(r["Obligatoire"]) if pd.notna(r["Obligatoire"]) else True))
        except (TypeError, ValueError) as e:
            errors.append(f"{name}: valeur invalide ({e})")
    return tasks, errors


CFG_KEYS = ["cfg_energy", "cfg_time", "cfg_use_c", "cfg_carbon", "cfg_use_w", "cfg_water", "cfg_obj",
            "cfg_mode", "cfg_k", "cfg_excluded"]


def _config_to_widgets(c: Config):
    """Persistent (non-widget) store of the configuration widgets' values."""
    st.session_state.cfg_store = {
        "cfg_energy": float(c.energy_budget_wh if c.energy_budget_wh is not None else 16.0),
        "cfg_time": float(c.max_time_s if c.max_time_s is not None else 600.0),
        "cfg_use_c": c.carbon_budget_g is not None, "cfg_carbon": float(c.carbon_budget_g or 5.0),
        "cfg_use_w": c.water_budget_ml is not None, "cfg_water": float(c.water_budget_ml or 60.0),
        "cfg_obj": c.objective, "cfg_mode": c.mode, "cfg_k": float(c.k), "cfg_excluded": []}


def restore_widgets():
    """Call at the top of the page, before the widgets: re-seed them from the store
    (widget state is discarded by Streamlit when another page is displayed)."""
    for k, v in st.session_state.cfg_store.items():
        st.session_state[k] = v


def save_widget(k: str):
    st.session_state.cfg_store[k] = st.session_state[k]


def config_from_widgets(model_names) -> Config:
    ss = st.session_state
    excluded = ss.get("cfg_excluded", [])
    return Config(energy_budget_wh=ss.cfg_energy, max_time_s=ss.cfg_time,
                  carbon_budget_g=ss.cfg_carbon if ss.cfg_use_c else None,
                  water_budget_ml=ss.cfg_water if ss.cfg_use_w else None,
                  objective=ss.cfg_obj, mode=ss.cfg_mode, k=ss.cfg_k,
                  available_models=None if not excluded else [m for m in model_names if m not in excluded])


def init_state():
    if "tasks_df" not in st.session_state:
        tasks, config, scen = load_scenario()
        st.session_state.tasks_df = tasks_to_df(tasks)
        st.session_state.config = config
        _config_to_widgets(config)
        st.session_state.scenario = scen
        st.session_state.plans = {}
        st.session_state.session = None
        st.session_state.editor_version = st.session_state.get("editor_version", 0) + 1


def reset_demo():
    for k in ["tasks_df", "tasks_edited", "config", "scenario", "plans", "session", "prev_plan", "cfg_store"] + CFG_KEYS:
        st.session_state.pop(k, None)
    init_state()


def current_tasks_df() -> pd.DataFrame:
    return st.session_state.get("tasks_edited", st.session_state.tasks_df)


def current_tasks() -> list[Task]:
    tasks, _ = df_to_tasks(current_tasks_df())
    return tasks


def current_config() -> Config:
    return copy.deepcopy(st.session_state.config)
