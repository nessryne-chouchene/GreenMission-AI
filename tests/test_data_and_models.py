import datetime as dt
import math

import numpy as np
import pandas as pd
import pytest

from src.data_loader import _parse_date, _to_number, snapshot_summary
from src.mathematical_models import (conservative, estimate, execution_time, interpolate, quality,
                                     TASK_TYPES)


# --- dataset loading ----------------------------------------------------------
def test_dataset_shape_and_dates(full_df):
    assert len(full_df) == 59926
    assert full_df["date"].nunique() == 402
    assert full_df["date"].min() == pd.Timestamp("2025-09-10")
    assert full_df["date"].max() == pd.Timestamp("2026-11-18")
    assert full_df["company"].nunique() == 8
    assert set(full_df["tokens"].unique()) == {300, 1000, 1500, 2000}


def test_repairs_are_exact():
    # Excel turned "9/10/2025" (M/D) into 9 Oct 2025 -> must come back as 10 Sept 2025
    assert _parse_date(dt.datetime(2025, 10, 9))[0] == pd.Timestamp("2025-09-10")
    assert _parse_date("1/13/2026")[0] == pd.Timestamp("2026-01-13")
    # "8.11" seconds stored as 11 Aug 2026 -> 8.11
    assert _to_number(dt.datetime(2026, 11, 8), True) == (8.11, True)
    assert math.isnan(_to_number("--", False)[0])
    assert _to_number("−11", False)[0] == -11.0


def test_catalog_single_snapshot(catalog, full_df):
    assert catalog.date == pd.Timestamp("2026-11-18")
    assert len(catalog.models) >= 50
    snap = full_df[full_df["date"] == catalog.date]
    # every point comes from the selected snapshot (no silent date mixing)
    m = catalog.points.merge(snap, on=["model", "tokens"], suffixes=("", "_s"))
    assert len(m) == len(catalog.points)
    assert np.allclose(m["energy_mean"], m["energy_mean_s"])


def test_snapshot_summary(full_df):
    s = snapshot_summary(full_df)
    assert len(s) == 402 and (s["usable_rows"] <= s["rows"]).all()


# --- interpolation / estimates ----------------------------------------------------
def test_interpolation_formula():
    xs, ys = [300, 1000, 1500], [1.0, 3.0, 8.0]
    assert interpolate(xs, ys, 300) == 1.0
    assert interpolate(xs, ys, 1000) == 3.0
    assert interpolate(xs, ys, 650) == pytest.approx(1.0 + (650 - 300) / 700 * 2.0)
    assert interpolate(xs, ys, 1250) == pytest.approx(5.5)
    assert math.isnan(interpolate(xs, ys, 2000))      # no extrapolation
    assert math.isnan(interpolate(xs, ys, 100))


def test_environmental_estimate_matches_dataset(catalog):
    m = "GPT-4.1"
    pts = catalog.points_of(m).set_index("tokens")
    e = estimate(catalog, m, 1000)
    assert e["energy"] == pytest.approx(pts.at[1000, "energy_mean"])
    assert e["carbon"] == pytest.approx(pts.at[1000, "carbon_mean"])
    assert e["water"] == pytest.approx(pts.at[1000, "water_mean"])
    e2 = estimate(catalog, m, 1250)
    assert e2["energy"] == pytest.approx((pts.at[1000, "energy_mean"] + pts.at[1500, "energy_mean"]) / 2)
    assert math.isnan(estimate(catalog, m, 2000)["energy"])


def test_time_formula(catalog):
    assert execution_time(2.0, 100.0, 301) == pytest.approx(5.0)
    assert math.isnan(execution_time(1.0, 0.0, 300))
    m = "Llama 4 Maverick"
    p = catalog.points_of(m).set_index("tokens")
    e = estimate(catalog, m, 300)
    assert e["time"] == pytest.approx(p.at[300, "ttft_s"] + 299 / p.at[300, "tps"])


def test_robust_estimate(catalog):
    n = estimate(catalog, "o3", 1000, "nominal")
    r = estimate(catalog, "o3", 1000, "robuste", 1.5)
    assert r["energy"] == pytest.approx(n["energy"] + 1.5 * n["energy_std"])
    assert r["energy"] >= n["energy"] and r["water"] >= n["water"]
    assert conservative(2.0, 0.5, 2.0) == 3.0


def test_quality_proxy(catalog):
    for t in TASK_TYPES:
        q = quality(catalog, "GPT-5 (high)", t)
        assert 0 <= q <= 100
    assert quality(catalog, "GPT-5 (high)", "Programmation") == pytest.approx(85.0)
