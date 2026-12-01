# Drought indexes per area and month

This folder turns a drought grid into a table with one value per area and per
month. The areas can be:

- the **58 departments** of Cameroon (key column `shapeName`), or
- the **FEWS NET areas** of the benchmark (key column `fnid`). These are the
  areas for which the IPC phases are forecast, so the forecasting work uses them.

The value is an **area-weighted mean**: every grid square counts by the share of
the area that lies inside it. This also works for areas that are smaller than
one grid square, like Mfoundi.

## Files

| File | What it is |
|---|---|
| `grid_to_areas.py` | the functions `make_weights` and `area_means`. This is the file to use in your own code. (Called `grid_to_departments.py` with `department_means` until 01.12.2026.) |
| `all_countries.py` | runs the functions for the benchmark countries: `country_means` (one country: opens its grid files, cuts the grid to the country, all indexes at once), `all_means` (a list of countries, skips countries without files), `check_countries` (the checks, one row per country) |
| `department_means.ipynb` | explains the method step by step for the 58 departments, runs it for SPEI1 and SPI1, checks the result and saves the CSV |
| `area_means.ipynb` | the same for the 96 FEWS NET areas of Cameroon, with checks, and the test of `all_countries.py` (check table and exact comparison with the Cameroon result) |

## How to use the functions

```python
import xarray as xr
import geopandas as gpd
from grid_to_areas import make_weights, area_means

# the grid: one file per month, stacked along time
spei = xr.open_mfdataset("../../data/raw/CM/SPEI1_*.nc", combine="nested", concat_dim="time")

# departments: the shared file in this repo
departments = gpd.read_file("../data/boundaries/cmr_adm2_58.geojson")
weights = make_weights(spei, departments)                     # once per grid
table = area_means(spei, "SPEI1", weights)              # once per index

# FEWS NET areas: Group 2's area file, Cameroon only
areas = gpd.read_file("../../data/task_set/areas_simplified.geojson")
cm = areas[areas["country_code"] == "CM"][["fnid", "geometry"]]
weights = make_weights(spei, cm, key="fnid")
table = area_means(spei, "SPEI1", weights, key="fnid")
```

For the countries of the benchmark, `all_countries.py` does all of this in one call:

```python
from all_countries import country_means, all_means, check_countries

# one country
table, weights = country_means("CM", areas, "../../data/raw", ["SPI1", "SPEI1"])

# all countries; countries without grid files are skipped with a message
countries = ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]
table, weights = all_means(countries, areas, "../../data/raw", ["SPI1", "SPEI1"])

# the checks, one row per country
check_countries(table, weights, areas, ["SPI1", "SPEI1"])
```

`from ... import ...` works when your notebook or script is in this folder.
Otherwise, copy the files next to your code.

| Function | Takes | Returns |
|---|---|---|
| `make_weights(ds, areas, key="shapeName")` | the grid, the table of areas, the name of the key column | one row per piece of a grid square inside an area: `lat`, `lon`, the key column, `area_km2`, `weight` |
| `area_means(ds, var, weights, key="shapeName")` | the grid, the name of its data variable (for example `"SPEI1"`), the weights, the key column | one row per area and month: the key column, `time`, and the index |
| `country_means(cc, areas, grid_dir, indices)` | country code, the area file, the folder above the country folders, list of indexes | one row per FEWS NET area and month: `fnid`, `country_code`, `month` (`YYYY-MM`), one column per index; and the weights. `(None, None)` if the country has no files |
| `all_means(countries, areas, grid_dir, indices)` | list of country codes, otherwise as `country_means` | the tables of all countries with files, joined into one; and their weights, with a column `country_code` |
| `check_countries(table, weights, areas, indices)` | the results of `all_means`, the area file, list of indexes | one row per country: areas expected and found, months per area, duplicates, weight sums, coverage, missing values and values outside -3…3 per index |

The weights depend only on the grid and the borders. If several indexes are on
the same grid (SPI1 and SPEI1 are), compute the weights once and use them for all.

## How it works

1. **Squares:** every grid point is the centre of a square. The size of the
   squares is read from the grid.
2. **Cut:** the squares are cut along the area borders (`overlay`). Each
   piece keeps the `lat` and `lon` of its square.
3. **Weights:** the area of every piece is measured in an equal-area projection
   (EPSG:6933). weight = area of the piece / area of its area, so the
   weights of one area add up to 1.
4. **Mean:** every piece gets the value of its square, values are multiplied by
   the weights and added up per area and month.

**Missing values:** if some squares of an area have no value in a month,
the sum is divided by the weights of the squares that do have one. If none have
a value, the result is `NaN`.

**For other countries** (`all_countries.py`), two more steps come first: the
longitude is converted to −180…180 if a file uses 0…360, and the grid is cut to
the box around the country's areas (plus 0.5°), so the squares stay few.

## How the grid files are stored

| What | Found | What it means for the code |
|---|---|---|
| variable name | `SPEI1`, `SPI1` | the index name is both the file prefix and the variable name |
| latitude | going north → south (13.5, 13.25, …) | cut with `slice(north, south)` |
| longitude | 8.0 to 16.5 for Cameroon | −180…180 or 0…360 still to check on a Guatemala or Haiti file |
| time | one month per file, stamped as the 1st at 06:00 | months are matched as text `YYYY-MM` |

## Data needed

None of the data files are in the repo.

**Grids:** monthly files from ERA5–Drought, on a 0.25 degree grid, one folder
per country: `data/raw/<country code>/`, e.g. `data/raw/CM/`.

- dataset: https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly
- reference period of the indexes: 1991 to 2020
- Cameroon: box 13.5 N, 1.25 N, 8 E, 16.5 E; SPEI1 and SPI1, January 1996 to
  December 2025 (360 files each)

**FEWS NET areas:** `areas_simplified.geojson` from Group 2
(https://github.com/Asim-2000/rptu-csml-2026/tree/main/Asim), saved in
`data/task_set/`.

Before you run a notebook, set the paths in its first code cell:

| Path | What it is | Default |
|---|---|---|
| `GRID_DIR` | folder with the grid files of Cameroon | `../../data/raw/CM` |
| `BOUNDARIES_FILE` | the department borders in this repo (`department_means.ipynb`) | `../data/boundaries/cmr_adm2_58.geojson` (no need to change) |
| `AREAS_FILE` | Group 2's FEWS NET areas (`area_means.ipynb`) | `../../data/task_set/areas_simplified.geojson` |
| `OUTPUT_DIR` | folder for the final CSV, outside the repo | `../../data/processed` |

The paths are relative to the notebook. `..` means one folder up.

The department borders are in `../data/boundaries/` (see the README there).

## Results

The CSVs are not in the repo, because the repo ignores `*.csv`.

**Departments** (`department_means.ipynb`): `drought_departments.csv`, one row
per department and month, columns `shapeName`, `time`, `SPEI1`, `SPI1`:
58 departments x 360 months = 20,880 rows.

Checks: 58 departments, 360 months for every department and no month twice,
weights of every department add up to 1, the functions give the same numbers as
the step-by-step version, and a plot of one department over time.

**FEWS NET areas** (`area_means.ipynb`): `drought_by_fnid_CM.csv`, one row per
area and month, columns `fnid`, `month`, `SPI1`, `SPEI1`: 96 areas x 360 months
= 34,560 rows.

Checks: completeness, weights add up to 1, the grid covers every area, missing
values, small areas, range of the values, and a map of one month.

## Known limits

- **EDDI is not included yet**, because the data is not there yet.
- **Only Cameroon so far.** `all_countries.py` is written for all 10 benchmark
  countries, but only the Cameroon grids are downloaded.
- **Simplified area borders:** the FEWS NET areas come from
  `areas_simplified.geojson` (borders moved by up to about 100 m). Group 2's
  exact `areas.geojson` is not available yet.
- **SPI1 has missing values.** Departments: 8 (February 2019 in seven northern
  departments, December 2008 in Faro). FEWS NET areas: 18, mostly February 2019
  in the north, but also single months in 1999, 2008, 2013, 2017 and 2025; one
  small area (`CM2020C3010206`) has 4 of them. In those months no square of the
  area had a value.
- **Little data:** a mean is given as long as at least one square of the
  area has a value. 66 SPI1 department results are based on less than half of
  their department, all in the north.
- **Extreme values** are kept as they are in the files. Some means are far
  outside the usual range of -3 to 3 (down to -8.2).

## Credits

### Drought data

**Data:** ERA5–Drought, produced by the European Centre for Medium-Range Weather
Forecasts (ECMWF) for the Copernicus Climate Change Service, from the Climate
Data Store:
https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly

> Keune, J., Di Giuseppe, F., Barnard, C., Damasio da Costa, E., and Wetterhall, F.
> (2025): ERA5–Drought: Global drought indices based on ECMWF reanalysis.
> Scientific Data 12, 616. https://doi.org/10.1038/s41597-025-04896-y

Contains modified Copernicus Climate Change Service information (2026).

**Licence:** Creative Commons Attribution 4.0 International (CC BY 4.0),
https://creativecommons.org/licenses/by/4.0/, as stated in the grid files.

**Changes:** the grid values are not used as they are. They were turned into
area-weighted means per area and month, and SPEI1 and SPI1 were merged
into one table. The CSVs made by the notebooks therefore contain modified data.

### Department borders

geoBoundaries (Runfola et al., 2020), CC BY 4.0. Modified: two departments
merged. Full credit in `../data/boundaries/README.md`.

### FEWS NET area borders

FEWS NET (Famine Early Warning Systems Network) boundary packages from the
FEWS NET Data Warehouse (https://fdw.fews.net), combined and simplified by
Group 2 into `areas_simplified.geojson`.

### When you share or use the results

Give this credit wherever a CSV or anything made from it is shared or shown:

- **With the CSV:** name the sources, the licence, and that the values are
  area means computed from the original grids.
- **In a report:** cite the papers and say in the data section what was done.
- **Under a map or plot:** "Data: ERA5–Drought (Keune et al., 2025);
  boundaries: geoBoundaries (Runfola et al., 2020)" for departments, or
  "boundaries: FEWS NET" for FEWS NET areas.
