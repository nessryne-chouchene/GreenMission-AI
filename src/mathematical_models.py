"""Mathematical models: interpolation, environmental / time estimates, quality proxies.

All estimates are derived from the official dataset only. Nothing is
extrapolated: a length outside the observed range of a model makes that model
ineligible for the task (NaN estimate).
"""
from __future__ import annotations

import math

import numpy as np

from .data_loader import Catalog, ENV_KEYS

# Task type -> (quality column, benchmark label). One explicit benchmark per type.
TASK_TYPES: dict[str, tuple[str, str]] = {
    "Extraction": ("q_ifbench", "IFBench (Instruction Following)"),
    "Traduction": ("q_intelligence", "Artificial Analysis Intelligence Index"),
    "Résumé": ("q_lcr", "AA-LCR (Long Context Reasoning)"),
    "Rédaction": ("q_intelligence", "Artificial Analysis Intelligence Index"),
    "Programmation": ("q_livecodebench", "LiveCodeBench (Coding)"),
    "Analyse complexe": ("q_gpqa", "GPQA Diamond (Scientific Reasoning)"),
    "Mathématiques": ("q_aime25", "AIME 2025 (Competition Math)"),
}
MODES = ("nominal", "robuste")


def interpolate(xs, ys, x: float) -> float:
    """Piecewise-linear interpolation E(x) = E1 + (x-x1)/(x2-x1) * (E2-E1).

    Exact value at an observed point, NaN outside [min(xs), max(xs)]
    (no silent extrapolation).
    """
    xs = np.asarray(xs, dtype=float)
    ys = np.asarray(ys, dtype=float)
    if xs.size == 0 or np.isnan(x):
        return math.nan
    order = np.argsort(xs)
    xs, ys = xs[order], ys[order]
    if x < xs[0] - 1e-9 or x > xs[-1] + 1e-9:
        return math.nan
    for k in range(xs.size):
        if abs(x - xs[k]) < 1e-9:
            return float(ys[k])
    k = int(np.searchsorted(xs, x)) - 1
    x1, x2, y1, y2 = xs[k], xs[k + 1], ys[k], ys[k + 1]
    return float(y1 + (x - x1) / (x2 - x1) * (y2 - y1))


def execution_time(ttft_s: float, tps: float, tokens: float) -> float:
    """Total time = time to first answer token + remaining tokens / throughput.

    ``First AnswerToken (s)`` already contains the reasoning ("thinking") phase,
    and ``MedianTokens/s`` is the output throughput after the first token, so
    the first token is not counted twice (tokens - 1 remaining).
    """
    if not (tps > 0) or np.isnan(ttft_s):
        return math.nan
    return float(ttft_s + max(tokens - 1, 0) / tps)


def conservative(mean: float, std: float, k: float) -> float:
    """Prudent estimate = mean + k * std (a margin, NOT a guaranteed interval)."""
    return float(mean + k * std)


def estimate(catalog: Catalog, model: str, tokens: float, mode: str = "nominal", k: float = 1.0) -> dict:
    """Estimate energy (Wh), carbon (gCO2e), water (mL) and time (s) of one request."""
    cache = catalog.__dict__.setdefault("_est_cache", {})
    ckey = (model, float(tokens), mode, float(k))
    if ckey in cache:
        return dict(cache[ckey])
    pts = catalog.points_of(model)
    xs = pts["tokens"].to_numpy(float)
    out = {}
    for key in ENV_KEYS:
        mean = interpolate(xs, pts[f"{key}_mean"], tokens)
        std = interpolate(xs, pts[f"{key}_std"], tokens)
        out[f"{key}_mean"] = mean
        out[f"{key}_std"] = std
        out[key] = mean if mode == "nominal" else conservative(mean, std, k)
    ttft = interpolate(xs, pts["ttft_s"], tokens)
    tps = interpolate(xs, pts["tps"], tokens)
    out["ttft_s"], out["tps"] = ttft, tps
    out["time"] = execution_time(ttft, tps, tokens)
    cache[ckey] = dict(out)
    return out


def quality(catalog: Catalog, model: str, task_type: str) -> float:
    """Benchmark-based capability proxy (points /100). NOT a success probability."""
    col, _ = TASK_TYPES[task_type]
    v = catalog.models.at[model, col] if model in catalog.models.index else math.nan
    return float(v) if v == v else math.nan


def benchmark_label(task_type: str) -> str:
    return TASK_TYPES[task_type][1]
