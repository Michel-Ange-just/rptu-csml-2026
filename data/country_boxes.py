import geopandas as gpd
from pathlib import Path
import os

# Set directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Find the GeoJSON file in your project
files = list(Path(".").rglob("areas_simplified.geojson"))

if not files:
    print("GeoJSON file not found!")
else:
    file_path = files[0]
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
    gdf10.to_file("country_areas", driver="GeoJSON") # Precise country boundaries
    bounds.to_csv("country_boundaries.csv") # Boundary boxes (used for Copernicus data)