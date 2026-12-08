import argparse
from pathlib import Path
import geopandas as gpd
from all_countries import all_means, check_countries

COUNTRIES = ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]
INDICES = ["SPI1", "SPEI1"]

# Paths are built from the location of this file, not from the folder the
# script is started from. So `python drought/benchmark_means.py` (from the repo)
# and `python benchmark_means.py` (from drought/) both work.
REPO_DIR = Path(__file__).resolve().parent.parent

# Replace with data/areas.geojson once the exact non-simplified file is available
AREAS_PATH = REPO_DIR / "data" / "areas_simplified.geojson"
GRID_DIR = REPO_DIR / "data" / "raw"
OUT_DIR = REPO_DIR / "data" / "processed"


def main() -> None:
    # The grids and the results can also live outside the repo:
    # python drought/benchmark_means.py --grid-dir ../data/raw --out-dir ../data/processed
    parser = argparse.ArgumentParser(description="Drought means per FEWS NET area and month")
    parser.add_argument("--grid-dir", type=Path, default=GRID_DIR,
                        help="folder with one subfolder of .nc files per country (default: data/raw in the repo)")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR,
                        help="folder for the CSV files (default: data/processed in the repo)")
    args = parser.parse_args()
    grid_dir = args.grid_dir.resolve()
    out_dir = args.out_dir.resolve()

    out_dir.mkdir(parents=True, exist_ok=True)

    areas = gpd.read_file(AREAS_PATH)
    table, weights = all_means(COUNTRIES, areas, str(grid_dir), INDICES)

    if table is None or weights is None:
        raise RuntimeError(
            f"No aggregated data produced; verify that .nc files are present in {grid_dir}."
        )

    checks = check_countries(table, weights, areas, INDICES)

    drought_csv = out_dir / "drought_by_fnid.csv"
    checks_csv = out_dir / "country_checks.csv"

    table.to_csv(drought_csv, index=False)
    checks.to_csv(checks_csv, index=False)

    print(f"Saved table: {drought_csv} ({len(table)} rows)")
    print(f"Saved checks: {checks_csv}")
    print("\nCountry quality control summary:")
    print(checks.to_string(index=False))


if __name__ == "__main__":
    main()