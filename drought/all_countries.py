"""Drought means per FEWS NET area and month, for all benchmark countries.

Builds on grid_to_areas.py: for each country it opens the grid files,
cuts the grid to the country, computes the weights once and the
area-weighted mean of every index.

Functions:

    country_means    - one country
    all_means        - a list of countries; countries without files are skipped
    check_countries  - the checks for every country, one row per country

Folder layout it expects (one folder per country, named by its code):

    data/raw/CM/SPI1_*.nc
    data/raw/CM/SPEI1_*.nc
    data/raw/KE/...

How to use it (paths relative to the folder drought/):

    import geopandas as gpd
    from all_countries import country_means, all_means, check_countries

    areas = gpd.read_file("../../data/task_set/areas_simplified.geojson")
    table, weights = country_means("CM", areas, "../../data/raw", ["SPI1", "SPEI1"])

    countries = ["AF", "CM", "ET", "GT", "HT", "KE", "MZ", "NG", "SO", "ZW"]
    table, weights = all_means(countries, areas, "../../data/raw", ["SPI1", "SPEI1"])
    check_countries(table, weights, areas, ["SPI1", "SPEI1"])

The tables have the columns fnid, country_code, month (text YYYY-MM) and one
column per index. If a country has no files yet, country_means returns
(None, None) and all_means skips it.
"""

import glob
import xarray as xr
import pandas as pd
from grid_to_areas import make_weights, area_means


def open_index(grid_dir, cc, index):
    """All monthly files of one index for one country, stacked along time. None if there are none."""
    files = sorted(glob.glob(f"{grid_dir}/{cc}/{index}_*.nc"))
    if not files:
        return None
    return xr.open_mfdataset(files, combine="nested", concat_dim="time")


def fix_lon(ds):
    """Longitude 0…360 → −180…180. Does nothing if it is already −180…180 (like Cameroon)."""
    if float(ds["lon"].max()) > 180:
        ds = ds.assign_coords(lon=((ds["lon"] + 180) % 360) - 180).sortby("lon")
    return ds


def cut(ds, areas, margin=0.5):
    """Keep only the part of the grid around the areas. Latitude goes north → south, so north comes first."""
    w, s, e, n = areas.total_bounds
    return ds.sel(lat=slice(n + margin, s - margin), lon=slice(w - margin, e + margin))


def country_means(cc, areas, grid_dir, indices):
    """Area-weighted mean of every index, per FEWS NET area and month, for one country."""
    a = areas[areas["country_code"] == cc][["fnid", "geometry"]]

    table = None
    weights = None
    for index in indices:
        ds = open_index(grid_dir, cc, index)
        if ds is None:
            print(f"{cc}: no files for {index}, country skipped")
            return None, None

        ds = cut(fix_lon(ds), a)

        # the weights depend only on the grid and the borders: compute them once per country
        if weights is None:
            weights = make_weights(ds, a, key="fnid")

        t = area_means(ds, index, weights, key="fnid")
        table = t if table is None else table.merge(t, on=["fnid", "time"])

    table["month"] = table["time"].dt.strftime("%Y-%m")
    table["country_code"] = cc
    return table[["fnid", "country_code", "month"] + indices], weights


def all_means(countries, areas, grid_dir, indices):
    """Run country_means for every country and join the results into one table.

    Countries without grid files are skipped with a message, so the function
    can run as soon as some countries are downloaded.

    Returns the table of all countries (fnid, country_code, month, one column
    per index) and the weights of all countries (with a column country_code).
    """
    tables = []
    weights_list = []

    for cc in countries:
        table, weights = country_means(cc, areas, grid_dir, indices)
        if table is None:
            continue                      # message was already printed by country_means

        weights["country_code"] = cc      # so the weights can be checked per country later
        tables.append(table)
        weights_list.append(weights)
        print(f"{cc}: {table['fnid'].nunique()} areas, {len(table)} rows")

    if not tables:
        print("no country had grid files")
        return None, None

    return pd.concat(tables, ignore_index=True), pd.concat(weights_list, ignore_index=True)


def check_countries(table, weights, areas, indices):
    """The checks of area_means.ipynb for every country at once: one row per country."""
    rows = []
    for cc, t in table.groupby("country_code"):
        w = weights[weights["country_code"] == cc]          # weights of this country
        a = areas[areas["country_code"] == cc]              # areas of this country

        # coverage: area covered by grid squares / real area, per FEWS NET area
        full_area = a.set_index("fnid").to_crs("EPSG:6933").area / 1e6
        cut_area = w.groupby("fnid")["area_km2"].sum()
        share = cut_area / full_area

        weight_sums = w.groupby("fnid")["weight"].sum()
        months = t.groupby("fnid")["month"].nunique()

        row = {
            "country_code": cc,
            "areas_expected": len(a),                       # areas in the area file
            "areas_found": t["fnid"].nunique(),             # areas in the result
            "months_min": months.min(),
            "months_max": months.max(),
            "duplicates": t.duplicated(["fnid", "month"]).sum(),
            "weight_sum_min": weight_sums.min(),
            "weight_sum_max": weight_sums.max(),
            "coverage_min": share.min(),
        }
        for index in indices:
            row[f"{index}_missing"] = t[index].isna().sum()
            row[f"{index}_outside_3"] = (t[index].abs() > 3).sum()
        rows.append(row)

    return pd.DataFrame(rows)
