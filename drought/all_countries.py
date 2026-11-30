"""Drought means per FEWS NET area and month, for one country at a time.

Builds on grid_to_departments.py: for each country it opens the grid files,
cuts the grid to the country, computes the weights once and the
area-weighted mean of every index.

Folder layout it expects (one folder per country, named by its code):

    data/raw/CM/SPI1_*.nc
    data/raw/CM/SPEI1_*.nc
    data/raw/KE/...

How to use it (paths relative to the folder drought/):

    import geopandas as gpd
    from all_countries import country_means

    areas = gpd.read_file("../../data/task_set/areas_simplified.geojson")
    table, weights = country_means("CM", areas, "../../data/raw", ["SPI1", "SPEI1"])

The result has the columns fnid, country_code, month (text YYYY-MM) and one
column per index. If a country has no files yet, it returns (None, None).
"""

import glob
import xarray as xr
from grid_to_departments import make_weights, department_means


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

        t = department_means(ds, index, weights, key="fnid")
        table = t if table is None else table.merge(t, on=["fnid", "time"])

    table["month"] = table["time"].dt.strftime("%Y-%m")
    table["country_code"] = cc
    return table[["fnid", "country_code", "month"] + indices], weights