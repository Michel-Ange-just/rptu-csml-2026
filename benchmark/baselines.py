"""The two baselines of Group 2's benchmark, as phase probabilities p1..p5.

- Persistence: the latest phase published before the forecast date, as 0.8 on
  that phase and 0.1 on each neighbouring phase.
- Climatology: each area's historical share of each phase (all areas of the
  data together for areas without history).
"""

import numpy as np
import pandas as pd

PHASE_COLS = ["p1", "p2", "p3", "p4", "p5"]


def persistence_probs(last_phase: pd.Series | np.ndarray) -> np.ndarray:
    """One row of p1..p5 per phase; NaN rows where the phase is unknown."""
    last = np.asarray(last_phase, dtype=float)
    out = np.full((len(last), 5), np.nan)
    valid = ~np.isnan(last)
    k = np.clip(np.rint(last[valid]).astype(int), 1, 5)

    p = np.zeros((len(k), 5))
    rows = np.arange(len(k))
    p[rows, k - 1] = 0.8
    p[rows[k > 1], k[k > 1] - 2] += 0.1
    p[rows[k < 5], k[k < 5]] += 0.1
    out[valid] = p / p.sum(axis=1, keepdims=True)
    return out


def latest_phase_before(labels: pd.DataFrame, fnids: pd.Series, forecast_dates: pd.Series) -> np.ndarray:
    """Latest phase of each area published strictly before its forecast date (NaN if none).

    "Published" is `reporting_date`. FEWS NET publishes a current situation on the
    first day of the month it describes, so a forecast made on 1 February cannot
    use the February phase.
    """
    history = {
        fnid: (g["reporting_date"].to_numpy(dtype="datetime64[ns]"), g["phase"].to_numpy(dtype=float))
        for fnid, g in labels.sort_values("reporting_date").groupby("fnid", sort=False)
    }
    dates = pd.to_datetime(forecast_dates).to_numpy(dtype="datetime64[ns]")
    out = np.full(len(dates), np.nan)
    for i, (fnid, date) in enumerate(zip(fnids, dates)):
        if fnid not in history:
            continue
        published, phases = history[fnid]
        pos = np.searchsorted(published, date, side="left") - 1
        if pos >= 0:
            out[i] = phases[pos]
    return out


def fit_climatology(labels: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Share of each phase per area, and over all areas (for areas without history)."""
    counts = (
        labels.groupby(["fnid", "phase"]).size()
        .unstack(fill_value=0)
        .reindex(columns=[1, 2, 3, 4, 5], fill_value=0)
    )
    overall = counts.sum(axis=0).to_numpy(dtype=float)
    overall = overall / overall.sum() if overall.sum() > 0 else np.full(5, 0.2)
    shares = counts.to_numpy(dtype=float) / counts.sum(axis=1).to_numpy(dtype=float)[:, None]
    return pd.DataFrame(shares, index=counts.index, columns=PHASE_COLS), overall


def climatology_probs(climatology: pd.DataFrame, overall: np.ndarray, fnids: pd.Series) -> np.ndarray:
    """p1..p5 for each area; the overall shares for areas without history."""
    probs = climatology.reindex(fnids).to_numpy(dtype=float, copy=True)
    probs[np.isnan(probs).any(axis=1)] = overall
    return probs


def floor_probs(probs: np.ndarray, floor: float = 0.001) -> np.ndarray:
    """At least `floor` on every phase and rows summing to 1, as the submission rules ask.

    Every phase gets `floor`, the rest (1 - 5 * floor) is shared like `probs`.
    """
    p = np.asarray(probs, dtype=float)
    p = p / p.sum(axis=1, keepdims=True)
    return floor + (1 - 5 * floor) * p
