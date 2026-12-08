import geopandas as gpd
from pathlib import Path

# Folder of this script (data/). All paths are built from it, so the script
# works from any folder and does not change the working directory.
DATA_DIR = Path(__file__).resolve().parent

# The area file sits next to this script. (No search through data/: that would
# also go through the thousands of .nc files in data/raw.)
file_path = DATA_DIR / "areas_simplified.geojson"

if not file_path.exists():
    print("GeoJSON file not found:", file_path)
else:
    print("Found file:", file_path)

    # Load the file
    gdf = gpd.read_file(file_path)

    # Display number of rows & columns
    print('Number of rows:', len(gdf))
    print('Columns:', list(gdf.columns))

    # Merge by countries (10 total)
    gdf10 = gdf.dissolve(by="country_code")

    # Display number of rows
    print('Number of rows:', len(gdf10))

    # Create country boundaries
    bounds = gdf10.bounds
    print(bounds)
    bounds["minx"] = bounds["minx"] - 0.5
    bounds["miny"] = bounds["miny"] - 0.5
    bounds["maxx"] = bounds["maxx"] + 0.5
    bounds["maxy"] = bounds["maxy"] + 0.5
    bounds = bounds.round(2)
    print(bounds)

    # Save
    gdf10.to_file(DATA_DIR / "country_areas", driver="GeoJSON") # Precise country boundaries
    bounds.to_csv(DATA_DIR / "country_boundaries.csv") # Boundary boxes (used for Copernicus data)