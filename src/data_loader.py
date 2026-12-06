"""Loading, cleaning and cataloguing of the official MindShift 3.0 dataset.

The official file is ``master_environmental_dataset.csv``. A ``.xlsx`` export is
also accepted. The xlsx copy distributed to some teams was opened by Excel with
a locale using "." as a date separator, which silently corrupted some cells:

* ``SnapshotDate``: dates whose day and month are both <= 12 were parsed in
  D/M order (e.g. 10 Sept 2025 stored as 9 Oct 2025); the others stayed text
  in M/D/YYYY format.
* Decimal numbers such as ``8.11`` (seconds) or ``1.12`` (PUE) became dates
  (11 Aug 2026 / 1 Dec 2026). All such cells carry the year 2026 and midnight,
  so the original number is recovered exactly as ``day.month``.

Both repairs are deterministic, are counted in a data-quality report and are
no-ops on a clean CSV. No value is invented: missing markers (``--``) stay
missing.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CACHE_FILE = DATA_DIR / "processed" / "clean_dataset.csv.gz"
DATASET_NAMES = ["master_environmental_dataset.csv", "master_environmental_dataset.xlsx"]

# --- Real column names of the official dataset --------------------------------
ID_COLS = {
    "SnapshotDate": "date", "Model": "model", "API ID": "api_id", "Company": "company",
    "Size": "size", "Hardware": "hardware", "Host": "host", "ContextWindow": "context_window",
    "length": "length_cat", "Query Length": "tokens",
}
ENV_COLS = {
    "Mean Combined Energy (Wh)": "energy_mean", "Std Combined Energy (Wh)": "energy_std",
    "Mean Combined Carbon (gCO2e)": "carbon_mean", "Std Combined Carbon (gCO2e)": "carbon_std",
    "Mean Combined Water (Site & Source, mL)": "water_mean",
    "Std Combined Water (Site & Source, mL)": "water_std",
}
PERF_COLS = {
    "First AnswerToken (s)": "ttft_s",          # includes the reasoning phase
    "MedianFirst Chunk (s)": "first_chunk_s",
    "MedianTokens/s": "tps",
    "P5Tokens/s": "tps_p5", "P95First Chunk (s)": "first_chunk_p95_s",
}
INFRA_COLS = {"PUE": "pue", "WUE (Site)": "wue_site", "WUE (Source)": "wue_source", "CIF": "cif"}
QUALITY_COLS = {
    "Artificial Analysis Intelligence Index": "q_intelligence",
    "LiveCodeBench (Coding)": "q_livecodebench",
    "SciCode (Coding)": "q_scicode",
    "GPQA Diamond (Scientific Reasoning)": "q_gpqa",
    "Humanity's Last Exam (Reasoning & Knowledge)": "q_hle",
    "IFBench (Instruction Following)": "q_ifbench",
    "AA-LCR (Long Context Reasoning)": "q_lcr",
    "AIME 2025 (Competition Math)": "q_aime25",
    "𝜏²-Bench Telecom (Agentic Tool Use)": "q_tau2",
    "Terminal-Bench Hard (Agentic Coding & Terminal Use)": "q_terminal",
}
# Benchmarks given as fractions (0-1) -> converted to points /100.
FRACTION_QUALITY = [v for k, v in QUALITY_COLS.items() if v != "q_intelligence"]
DECIMAL_REPAIR_COLS = list(PERF_COLS) + list(INFRA_COLS)
ALL_COLS = {**ID_COLS, **ENV_COLS, **PERF_COLS, **INFRA_COLS, **QUALITY_COLS}
ENV_KEYS = ["energy", "carbon", "water"]
UNITS = {"energy": "Wh", "carbon": "gCO2e", "water": "mL", "time": "s"}


@dataclass
class QualityReport:
    source_file: str = ""
    n_rows: int = 0
    n_cols: int = 0
    date_repairs: int = 0
    decimal_repairs: dict = field(default_factory=dict)
    missing_rates: dict = field(default_factory=dict)
    notes: list = field(default_factory=list)


def find_dataset(data_dir: Path = DATA_DIR) -> Path | None:
    for base in (data_dir, data_dir / "raw", ROOT):
        for name in DATASET_NAMES:
            p = base / name
            if p.exists():
                return p
    return None


def _parse_date(v):
    if isinstance(v, (dt.datetime, pd.Timestamp)):
        # Excel parsed M/D as D/M: swap back.
        return pd.Timestamp(v.year, v.day, v.month), True
    if isinstance(v, str):
        for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return pd.Timestamp(dt.datetime.strptime(v.strip(), fmt)), False
            except ValueError:
                pass
    return pd.NaT, False


def _to_number(v, allow_date_repair: bool):
    """Return (float, repaired_flag)."""
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return np.nan, False
    if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool):
        return float(v), False
    if isinstance(v, (dt.datetime, pd.Timestamp)):
        if allow_date_repair and v.hour == 0 and v.minute == 0:
            return float(f"{v.day}.{v.month}"), True
        return np.nan, False
    if isinstance(v, str):
        s = v.strip().replace("−", "-").replace(",", ".")
        if s in ("", "--", "-", "nan", "NaN"):
            return np.nan, False
        try:
            return float(s), False
        except ValueError:
            return np.nan, False
    return np.nan, False


def clean_dataset(raw: pd.DataFrame, report: QualityReport | None = None) -> pd.DataFrame:
    """Select the useful columns, rename them and repair type corruption."""
    report = report or QualityReport()
    missing = [c for c in ALL_COLS if c not in raw.columns]
    if missing:
        raise ValueError(f"Colonnes attendues absentes du dataset: {missing}")
    out = pd.DataFrame(index=raw.index)
    parsed = raw["SnapshotDate"].map(_parse_date)
    out["date"] = pd.to_datetime(parsed.map(lambda t: t[0]))
    report.date_repairs = int(parsed.map(lambda t: t[1]).sum())
    for src, dst in ID_COLS.items():
        if dst != "date":
            out[dst] = raw[src]
    out["tokens"] = pd.to_numeric(out["tokens"], errors="coerce")
    for src, dst in {**ENV_COLS, **PERF_COLS, **INFRA_COLS, **QUALITY_COLS}.items():
        allow = src in DECIMAL_REPAIR_COLS
        conv = raw[src].map(lambda v: _to_number(v, allow))
        out[dst] = conv.map(lambda t: t[0]).astype(float)
        n_rep = int(conv.map(lambda t: t[1]).sum())
        if n_rep:
            report.decimal_repairs[src] = n_rep
    for c in FRACTION_QUALITY:
        out[c] = out[c] * 100.0
    report.missing_rates = {k: round(float(out[v].isna().mean()), 3) for k, v in ALL_COLS.items()}
    return out


def load_dataset(path: Path | None = None, use_cache: bool = True) -> tuple[pd.DataFrame, QualityReport]:
    """Load the official dataset (CSV or XLSX), clean it and cache the result."""
    path = Path(path) if path else find_dataset()
    if path is None:
        raise FileNotFoundError(
            "Dataset officiel introuvable. Placez 'master_environmental_dataset.csv' "
            "(ou .xlsx) dans le dossier data/ (voir README)."
        )
    report = QualityReport(source_file=path.name)
    meta = CACHE_FILE.with_suffix(".meta.json")
    stamp = f"{path.name}|{path.stat().st_size}|{int(path.stat().st_mtime)}"
    if use_cache and CACHE_FILE.exists() and meta.exists():
        import json
        m = json.loads(meta.read_text(encoding="utf-8"))
        if m.get("stamp") == stamp:
            df = pd.read_csv(CACHE_FILE, parse_dates=["date"])
            report.__dict__.update(m["report"])
            return df, report
    if path.suffix.lower() == ".csv":
        raw = pd.read_csv(path, low_memory=False)
    else:
        raw = pd.read_excel(path)
    report.n_rows, report.n_cols = raw.shape
    df = clean_dataset(raw, report)
    if use_cache:
        import json
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(CACHE_FILE, index=False)
        meta.write_text(json.dumps({"stamp": stamp, "report": report.__dict__}, ensure_ascii=False), encoding="utf-8")
    return df, report


# --- Snapshot selection --------------------------------------------------------
REQUIRED_POINT_FIELDS = ["energy_mean", "energy_std", "carbon_mean", "carbon_std",
                         "water_mean", "water_std", "ttft_s", "tps"]


def usable_points(df: pd.DataFrame) -> pd.Series:
    return df[REQUIRED_POINT_FIELDS].notna().all(axis=1) & (df["tps"] > 0)


def snapshot_summary(df: pd.DataFrame) -> pd.DataFrame:
    d = df.assign(usable=usable_points(df))
    g = d.groupby("date").agg(rows=("model", "size"), models=("model", "nunique"),
                              usable_rows=("usable", "sum"),
                              lengths=("tokens", lambda s: ",".join(str(int(x)) for x in sorted(s.unique()))))
    return g.sort_index()


def default_snapshot(df: pd.DataFrame, ratio: float = 0.9, window_days: int = 60) -> pd.Timestamp:
    """Most recent snapshot whose number of usable rows is >= ratio x the best
    of the last ``window_days`` days (recent *and* sufficiently complete)."""
    s = snapshot_summary(df)
    recent = s[s.index >= s.index.max() - pd.Timedelta(days=window_days)]
    ok = recent[recent["usable_rows"] >= ratio * recent["usable_rows"].max()]
    return ok.index.max()


# --- Catalog -------------------------------------------------------------------
@dataclass
class Catalog:
    date: pd.Timestamp
    models: pd.DataFrame          # one row per model (index = model name)
    points: pd.DataFrame          # one row per (model, tokens) observation
    notes: list = field(default_factory=list)

    @property
    def model_names(self) -> list[str]:
        return list(self.models.index)

    def points_of(self, model: str) -> pd.DataFrame:
        return self.points[self.points["model"] == model].sort_values("tokens")


def build_catalog(df: pd.DataFrame, date=None) -> Catalog:
    """Build the optimisation catalog from ONE snapshot (no silent date mixing)."""
    date = pd.Timestamp(date) if date is not None else default_snapshot(df)
    snap = df[df["date"] == date].copy()
    if snap.empty:
        raise ValueError(f"Aucune observation pour la date {date.date()}")
    notes = []
    # Ambiguous duplicates: same (model, tokens) with different values -> excluded.
    dup = snap.duplicated(["model", "tokens"], keep=False)
    if dup.any():
        for m in sorted(snap.loc[dup, "model"].unique()):
            notes.append(f"{m}: observations dupliquées contradictoires au {date.date()} -> modèle exclu")
        snap = snap[~snap["model"].isin(snap.loc[dup, "model"].unique())]
    pts = snap[usable_points(snap)]
    dropped = sorted(set(snap["model"]) - set(pts["model"]))
    for m in dropped:
        notes.append(f"{m}: données environnementales/performance incomplètes -> exclu")
    keep_cols = ["model", "tokens", "length_cat"] + REQUIRED_POINT_FIELDS + ["first_chunk_s"]
    points = pts[keep_cols].sort_values(["model", "tokens"]).reset_index(drop=True)
    qcols = list(QUALITY_COLS.values())
    info = (snap[snap["model"].isin(points["model"])]
            .groupby("model")
            .agg(company=("company", "first"), api_id=("api_id", "first"), size=("size", "first"),
                 hardware=("hardware", "first"), host=("host", "first"),
                 context_window=("context_window", "first"), pue=("pue", "median"),
                 wue_site=("wue_site", "median"), wue_source=("wue_source", "median"),
                 cif=("cif", "median"),
                 **{c: (c, "median") for c in qcols}))
    lens = points.groupby("model")["tokens"].agg(min_tokens="min", max_tokens="max", n_points="count")
    models = info.join(lens)
    return Catalog(date=date, models=models, points=points, notes=notes)


_CATALOG_CACHE: dict = {}


def get_catalog(date=None) -> tuple[Catalog, QualityReport, pd.DataFrame]:
    """Convenience loader used by the app (memoised in-process)."""
    key = str(date)
    if key not in _CATALOG_CACHE:
        df, rep = load_dataset()
        _CATALOG_CACHE[key] = (build_catalog(df, date), rep, df)
    return _CATALOG_CACHE[key]
