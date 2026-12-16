"""Task 5: training table, one row per area x target month x lead time.

Each row holds what a model may know on the forecast date, and the phase it
must predict:

- split: train (targets up to 2021), val (February, June and October rounds of
  2022-2024, the rows the baselines are scored on) or test (every row of
  Group 2's tasks.csv, without a phase);
- fnid, country_code, forecast_date, target_month, lead_months;
- last_phase: the latest phase published before the forecast date (the same
  rule as persistence), and last_phase_age_months: how old it is;
- phase_gap_months: 0 for normal rows. FEWS NET labels end in October 2024, so in
  test the last known phase is 12, 16, 20 or 24 months older than the target
  month; in train and val it is usually only 4. So every train and val row is
  repeated once per gap (12, 16, 20, 24) with the newer phases hidden: last_phase
  is then the latest phase at least that many months before the target month.
  Everything else in the row stays the same. Repeats without any such phase are
  left out. For test the column is 0: nothing is hidden there;
- SPI1_m1 ... SPEI1_m3: drought index of the area 1, 2, 3 months before the
  forecast date (m1 = the last full month before it, e.g. June for 1 July);
- phase: the phase in the target month (empty for test).

Run from the repo:
    python -m benchmark.training_table
    python -m benchmark.training_table --n-lags 6
    python -m benchmark.training_table --gaps        # only the normal rows
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from benchmark.labels import OUT_DIR, TASK_SET, build_labels
from benchmark.run_baselines import LEADS, VAL_ROUNDS, forecast_date

INDICES = ["SPI1", "SPEI1"]
TRAIN_LAST_MONTH = "2021-12"
# Months between the last label (October 2024) and the four test target months.
PHASE_GAPS = [12, 16, 20, 24]


def target_rows(labels: pd.DataFrame, tasks: pd.DataFrame) -> pd.DataFrame:
    """One row per area, target month and lead time, for train, val and test."""
    parts = []
    splits = [
        ("train", labels[labels["target_month"] <= TRAIN_LAST_MONTH]),
        ("val", labels[labels["target_month"].isin(VAL_ROUNDS)]),
    ]
    for split, targets in splits:
        for lead in LEADS:
            rows = targets[["fnid", "country_code", "target_month", "phase"]].copy()
            rows["lead_months"] = lead
            rows["forecast_date"] = forecast_date(rows["target_month"], lead)
            rows["split"] = split
            parts.append(rows)

    test = tasks[["fnid", "country_code", "target_month"]].copy()
    test["lead_months"] = tasks["lead_months"].astype(int)
    test["forecast_date"] = pd.to_datetime(tasks["forecast_date"])
    test["phase"] = np.nan
    test["split"] = "test"
    parts.append(test)
    return pd.concat(parts, ignore_index=True)


def add_old_phase_rows(rows: pd.DataFrame, gaps: list[int]) -> pd.DataFrame:
    """Repeat the train and val rows once per gap, with the newer phases hidden.

    `known_before` is the date before which a phase must be published to be used:
    the forecast date, or for a gap the month after (target month - gap).
    """
    normal = rows.assign(phase_gap_months=0, known_before=rows["forecast_date"])
    parts = [normal]
    known = normal[normal["split"] != "test"]
    target = pd.to_datetime(known["target_month"] + "-01")
    for gap in gaps:
        hidden = target - pd.DateOffset(months=gap - 1)
        # never later than the forecast date, whatever the gap
        parts.append(known.assign(phase_gap_months=gap,
                                  known_before=hidden.where(hidden < known["forecast_date"], known["forecast_date"])))
    return pd.concat(parts, ignore_index=True)


def add_last_phase(rows: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Latest phase published strictly before `known_before`, and its age on the forecast date in months."""
    history = (
        labels[["fnid", "reporting_date", "phase"]]
        .rename(columns={"reporting_date": "last_phase_date", "phase": "last_phase"})
        .sort_values("last_phase_date")
    )
    merged = pd.merge_asof(
        rows.reset_index().sort_values("known_before"),
        history,
        left_on="known_before",
        right_on="last_phase_date",
        by="fnid",
        direction="backward",
        allow_exact_matches=False,  # published on the forecast date = not known yet
    ).set_index("index").sort_index()
    merged.index.name = None

    fd, lp = merged["forecast_date"], merged["last_phase_date"]
    merged["last_phase_age_months"] = (fd.dt.year - lp.dt.year) * 12 + (fd.dt.month - lp.dt.month)
    # a repeated row without an old phase adds nothing new
    merged = merged[(merged["phase_gap_months"] == 0) | merged["last_phase"].notna()]
    return merged.drop(columns=["last_phase_date", "known_before"]).reset_index(drop=True)


def add_drought(rows: pd.DataFrame, drought: pd.DataFrame, n_lags: int) -> pd.DataFrame:
    """SPI1 and SPEI1 of the area 1 ... n_lags months before the forecast date."""
    values = drought.set_index(["fnid", "month"])[INDICES]
    dates = rows["forecast_date"]
    for k in range(1, n_lags + 1):
        month_of = {d: (d - pd.DateOffset(months=k)).strftime("%Y-%m") for d in dates.unique()}
        keys = pd.MultiIndex.from_arrays([rows["fnid"], dates.map(month_of)])
        lagged = values.reindex(keys)
        for index in INDICES:
            rows[f"{index}_m{k}"] = lagged[index].to_numpy()
    return rows


def build_training_table(labels: pd.DataFrame, drought: pd.DataFrame, tasks: pd.DataFrame,
                         n_lags: int = 3, gaps: list[int] = PHASE_GAPS) -> pd.DataFrame:
    rows = target_rows(labels, tasks)
    rows = add_old_phase_rows(rows, gaps)
    rows = add_last_phase(rows, labels)
    rows = add_drought(rows, drought, n_lags)

    drought_cols = [f"{index}_m{k}" for index in INDICES for k in range(1, n_lags + 1)]
    rows["forecast_date"] = rows["forecast_date"].dt.strftime("%Y-%m-%d")
    rows["phase"] = rows["phase"].astype("Int64")
    rows["last_phase"] = rows["last_phase"].astype("Int64")
    rows["last_phase_age_months"] = rows["last_phase_age_months"].astype("Int64")
    cols = ["split", "country_code", "fnid", "forecast_date", "target_month", "lead_months",
            "phase_gap_months", "last_phase", "last_phase_age_months", *drought_cols, "phase"]
    return rows[cols]


def summary(table: pd.DataFrame) -> pd.DataFrame:
    """Rows, age of the last phase and share of missing values per split and gap."""
    keys = ["split", "phase_gap_months"]
    out = table.groupby(keys, sort=False).agg(
        rows=("fnid", "size"),
        areas=("fnid", "nunique"),
        first_target=("target_month", "min"),
        last_target=("target_month", "max"),
        median_phase_age=("last_phase_age_months", "median"),
    )
    feature_cols = [c for c in table.columns if c.startswith(("last_phase", *INDICES))]
    missing = table[feature_cols].isna().groupby([table[k] for k in keys], sort=False).mean().round(3)
    return out.join(missing.add_prefix("missing_"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Training table for Task 5")
    parser.add_argument("--task-set", type=Path, default=TASK_SET,
                        help="folder with Group 2's truth_train.csv and tasks.csv (default: data/task_set next to the repo)")
    parser.add_argument("--drought", type=Path, default=OUT_DIR / "drought_by_fnid.csv",
                        help="drought table from drought/benchmark_means.py")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--n-lags", type=int, default=3, help="months of drought data before the forecast date")
    parser.add_argument("--gaps", type=int, nargs="*", default=PHASE_GAPS,
                        help="repeat train and val rows with phases hidden for this many months before the target")
    args = parser.parse_args()

    labels = build_labels(args.task_set / "truth_train.csv")
    drought = pd.read_csv(args.drought, dtype={"fnid": str, "month": str})
    tasks = pd.read_csv(args.task_set / "tasks.csv", dtype=str)

    table = build_training_table(labels, drought, tasks, n_lags=args.n_lags, gaps=args.gaps)
    if (table["split"] == "test").sum() != len(tasks):
        raise RuntimeError("test rows do not match tasks.csv")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / "training_table.csv"
    table.to_csv(out_path, index=False)
    print(f"Saved {out_path} ({len(table)} rows, {table.shape[1]} columns)")
    print(summary(table).to_string())


if __name__ == "__main__":
    main()
