from pathlib import Path
import geopandas as gpd
from all_countries import all_means, check_countries

COUNTRIES = ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]
INDICES = ["SPI1", "SPEI1"]

# Replace with ../data/areas.geojson once the exact non-simplified file is available
AREAS_PATH = Path("../data/areas_simplified.geojson")
GRID_DIR = Path("../data/raw")
OUT_DIR = Path("../data/processed")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    areas = gpd.read_file(AREAS_PATH)
    table, weights = all_means(COUNTRIES, areas, str(GRID_DIR), INDICES)

    if table is None or weights is None:
        raise RuntimeError(
            "No aggregated data produced; verify that .nc files are present in GRID_DIR."
        )

    checks = check_countries(table, weights, areas, INDICES)

    drought_csv = OUT_DIR / "drought_by_fnid.csv"
    checks_csv = OUT_DIR / "country_checks.csv"

    table.to_csv(drought_csv, index=False)
    checks.to_csv(checks_csv, index=False)

    print(f"Saved table: {drought_csv} ({len(table)} rows)")
    print(f"Saved checks: {checks_csv}")
    print("\nCountry quality control summary:")
    print(checks.to_string(index=False))


if __name__ == "__main__":
    main()