"""Batch convert Surulere waste audit CSVs into projected GeoPackages.

Run from the repository root:
    uv run month-03/week-13/my_batch.py
"""
import logging
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd

INPUT_FOLDER = Path("data/raw/surulere_batches")
OUTPUT_FOLDER = Path("data/processed/surulere_batch_gpkg")
SUMMARY_FILE = Path("month-03/week-13/my_batch_summary.csv")
LOG_FILE = Path("month-03/week-13/my_batch_run.log")
WORKING_CRS = "EPSG:32631"
OVERWRITE = False

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    handlers=[logging.FileHandler(LOG_FILE), logging.StreamHandler()],
    force=True,
)
logging.getLogger("pyogrio").setLevel(logging.WARNING)


def validate_and_build_points(csv_path):
    """Load CSV, verify required coordinate fields and return UTM 31N GeoDataFrame."""
    df = pd.read_csv(csv_path)
    if df.empty:
        raise ValueError("CSV file contains zero data rows")

    required_cols = {"name", "latitude", "longitude"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"missing required columns: {sorted(missing)}")

    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df["longitude"], df["latitude"]),
        crs="EPSG:4326",
    )
    return gdf.to_crs(WORKING_CRS)


def process_batch_file(csv_path):
    """Process a single batch CSV into a projected GeoPackage."""
    out_file = OUTPUT_FOLDER / f"{csv_path.stem}.gpkg"
    if out_file.exists() and not OVERWRITE:
        logging.info("Skipping %s (output already exists)", csv_path.name)
        return {"file": csv_path.name, "status": "skipped", "records": None}

    points_utm = validate_and_build_points(csv_path)
    points_utm.to_file(out_file, layer="waste_sites")
    logging.info("Processed %s: %d valid waste sites", csv_path.name, len(points_utm))
    return {"file": csv_path.name, "status": "done", "records": len(points_utm)}


def main():
    start = time.perf_counter()
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
    records = []

    for csv_path in sorted(INPUT_FOLDER.glob("*.csv")):
        try:
            records.append(process_batch_file(csv_path))
        except Exception as err:
            logging.error("Failed %s: %s", csv_path.name, err)
            records.append({"file": csv_path.name, "status": "failed", "records": None})

    summary_df = pd.DataFrame(records)
    summary_df["records"] = summary_df["records"].astype("Int64")
    summary_df.to_csv(SUMMARY_FILE, index=False)

    elapsed = time.perf_counter() - start
    logging.info("Batch finished (%d files in %.2f seconds)", len(records), elapsed)
    print(summary_df)


if __name__ == "__main__":
    main()