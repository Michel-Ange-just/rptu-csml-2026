"""Label table for Task 3: one observed IPC phase per current FEWS NET area and month.

Built from Group 2's truth_train.csv. Only rows with `fnid_current` filled are
kept: they link the historical area to one of today's task areas.
"""

import argparse
from pathlib import Path

import pandas as pd

COUNTRIES = ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]

# Group 2's task set lives in data/task_set/ next to the repo (see drought/README.md).
REPO_DIR = Path(__file__).resolve().parent.parent
TASK_SET = REPO_DIR.parent / "data" / "task_set"
OUT_DIR = REPO_DIR.parent / "data" / "processed"


def build_labels(truth_path: str | Path, countries: list[str] | None = COUNTRIES) -> pd.DataFrame:
    """Columns fnid (= fnid_current), country_code, target_month (YYYY-MM), phase (1-5), reporting_date."""
    df = pd.read_csv(truth_path)
    df = df[df["fnid_current"].notna()].copy()
    df["fnid"] = df["fnid_current"].astype(str).str.strip()
    df["country_code"] = df["country_code"].astype(str).str.strip()
    df["target_month"] = df["target_month"].astype(str).str.strip().str.slice(0, 7)
    df["reporting_date"] = pd.to_datetime(df["reporting_date"])
    df["phase"] = pd.to_numeric(df["phase"], errors="coerce")

    out = df[df["phase"].between(1, 5)].copy()
    out["phase"] = out["phase"].astype(int)

    if countries is not None:
        out = out[out["country_code"].isin(countries)]

    return (
        out[["fnid", "country_code", "target_month", "phase", "reporting_date"]]
        .drop_duplicates(subset=["fnid", "target_month"], keep="last")
        .sort_values(["country_code", "target_month", "fnid"])
        .reset_index(drop=True)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Label table from Group 2's truth_train.csv")
    parser.add_argument("--truth", type=Path, default=TASK_SET / "truth_train.csv")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    labels = build_labels(args.truth)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / "labels.csv"
    labels.to_csv(out_path, index=False)
    print(f"Saved {len(labels)} label rows to {out_path}")
    print(labels.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
