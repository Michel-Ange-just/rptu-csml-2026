"""Task 3: score the persistence and climatology baselines, and write them in submission format.

1. Validation inside the training period: climatology learned from the rounds up
   to 2021, both baselines scored on the February, June and October rounds of
   2022-2024 at lead times 1-4 (forecast date = first day of target month - lead).
   Persistence uses the latest phase published before the forecast date; areas
   without one fall back to climatology, so both baselines are scored on the
   same rows. Output: baseline_scores.csv (baseline x country x lead, plus ALL).
2. Forecasts for every row of Group 2's tasks.csv, learned from all labels (up
   to October 2024, inside the training cutoff), probabilities floored at 0.001:
   baseline_forecasts_persistence.csv and baseline_forecasts_climatology.csv.

Run from the repo:
    python -m benchmark.run_baselines
    python -m benchmark.run_baselines --task-set ../data/task_set --out-dir ../data/processed
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from benchmark.baselines import (
    PHASE_COLS,
    climatology_probs,
    fit_climatology,
    floor_probs,
    latest_phase_before,
    persistence_probs,
)
from benchmark.labels import OUT_DIR, TASK_SET, build_labels
from benchmark.scoring import log_score, phase3_plus_brier_score, ranked_probability_score

VAL_YEARS = [2022, 2023, 2024]
VAL_MONTHS = ["02", "06", "10"]
VAL_ROUNDS = [f"{y}-{m}" for y in VAL_YEARS for m in VAL_MONTHS]
CLIMATOLOGY_LAST_MONTH = "2021-12"
LEADS = [1, 2, 3, 4]


def forecast_date(target_month: pd.Series, lead: int) -> pd.Series:
    """First day of the month `lead` months before the target month."""
    return pd.to_datetime(target_month + "-01") - pd.DateOffset(months=lead)


def baseline_probs(labels: pd.DataFrame, climatology, overall, rows: pd.DataFrame) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """p1..p5 of both baselines for rows with fnid and forecast_date; also which rows fell back to climatology."""
    p_clim = climatology_probs(climatology, overall, rows["fnid"])
    last = latest_phase_before(labels, rows["fnid"], rows["forecast_date"])
    p_pers = persistence_probs(last)
    fallback = np.isnan(last)
    p_pers[fallback] = p_clim[fallback]
    return {
        "persistence": (p_pers, fallback),
        "climatology": (p_clim, np.zeros(len(rows), dtype=bool)),
    }


def evaluate_baselines(labels: pd.DataFrame) -> pd.DataFrame:
    """Mean scores per baseline, country and lead time on the validation rounds."""
    climatology, overall = fit_climatology(labels[labels["target_month"] <= CLIMATOLOGY_LAST_MONTH])
    targets = labels[labels["target_month"].isin(VAL_ROUNDS)]

    scored = []
    for lead in LEADS:
        rows = targets[["fnid", "country_code", "target_month", "phase"]].copy()
        rows["lead_months"] = lead
        rows["forecast_date"] = forecast_date(rows["target_month"], lead)
        y = rows["phase"].to_numpy(dtype=int)

        for name, (probs, fallback) in baseline_probs(labels, climatology, overall, rows).items():
            s = rows[["country_code", "lead_months"]].copy()
            s["baseline"] = name
            s["fallback"] = fallback
            s["rps"] = ranked_probability_score(probs, y)
            s["log_score"] = log_score(probs, y, floor=0.001)
            s["brier_phase3_plus"] = phase3_plus_brier_score(probs, y)
            scored.append(s)

    scored = pd.concat(scored, ignore_index=True)
    scored = pd.concat([scored, scored.assign(country_code="ALL")], ignore_index=True)
    summary = (
        scored.groupby(["baseline", "country_code", "lead_months"], as_index=False)
        .agg(
            n=("rps", "size"),
            n_fallback=("fallback", "sum"),
            rps=("rps", "mean"),
            log_score=("log_score", "mean"),
            brier_phase3_plus=("brier_phase3_plus", "mean"),
        )
        .sort_values(["baseline", "lead_months", "country_code"])
        .reset_index(drop=True)
    )
    return summary


def task_forecasts(labels: pd.DataFrame, tasks: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Both baselines for every row of tasks.csv, in submission format."""
    climatology, overall = fit_climatology(labels)
    rows = tasks[["forecast_date", "fnid", "target_month"]].copy()
    out = {}
    for name, (probs, fallback) in baseline_probs(labels, climatology, overall, rows).items():
        sub = rows.copy()
        sub[PHASE_COLS] = floor_probs(probs)
        out[name] = sub
        if fallback.any():
            print(f"{name}: {fallback.sum()} of {len(rows)} tasks without a published phase, climatology used")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the baselines and write them in submission format")
    parser.add_argument("--task-set", type=Path, default=TASK_SET,
                        help="folder with Group 2's truth_train.csv and tasks.csv (default: data/task_set next to the repo)")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR,
                        help="folder for the CSV files (default: data/processed next to the repo)")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    labels = build_labels(args.task_set / "truth_train.csv")
    labels.to_csv(args.out_dir / "labels.csv", index=False)
    print(f"Saved labels -> {args.out_dir / 'labels.csv'} ({len(labels)} rows)")

    summary = evaluate_baselines(labels)
    summary.to_csv(args.out_dir / "baseline_scores.csv", index=False)
    print(f"Saved baseline scores -> {args.out_dir / 'baseline_scores.csv'} ({len(summary)} rows)")

    tasks = pd.read_csv(args.task_set / "tasks.csv", dtype=str)
    for name, sub in task_forecasts(labels, tasks).items():
        path = args.out_dir / f"baseline_forecasts_{name}.csv"
        sub.to_csv(path, index=False)
        print(f"Saved {name} forecasts -> {path} ({len(sub)} rows)")

    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
