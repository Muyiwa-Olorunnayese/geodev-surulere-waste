"""One-command geospatial analysis pipeline for Surulere waste infrastructure.

Run from the repository root:
    uv run month-03/week-14/pipeline.py
"""
import logging
import time
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from lga_tools import (
    compute_service_gap,
    count_points_within,
    join_ops_table,
    load_points_from_csv,
    load_polygons,
    summarise_raster_mean,
)

# ==============================================================================
# SETTINGS
# ==============================================================================
WORKING_CRS = "EPSG:32631"
BUFFER_METERS = 1000

BOUNDARY_PATH = Path("data/processed/surulere_boundary_utm31.gpkg")
POINTS_CSV_PATH = Path("surulere_waste_points.csv")
OPS_TABLE_PATH = Path("data/raw/surulere_waste_ops.csv")
RASTER_PATH = Path("data/raw/lagos_dem.tif")

OUTPUT_DIR = Path("month-03/week-14/outputs")
OUT_GPKG = OUTPUT_DIR / "surulere_waste_analysis.gpkg"
OUT_CSV = OUTPUT_DIR / "surulere_waste_indicators.csv"
OUT_MAP = OUTPUT_DIR / "surulere_waste_map.png"
LOG_FILE = OUTPUT_DIR / "pipeline.log"


def setup_logging():
    """Configure file and console logging inside the outputs directory."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, mode="w"), logging.StreamHandler()],
        force=True,
    )
    logging.getLogger("pyogrio").setLevel(logging.WARNING)
    logging.getLogger("matplotlib").setLevel(logging.WARNING)


def stage_1_load():
    """Stage 1: Load vector, tabular, and raster inputs."""
    logging.info("Stage 1: Loading datasets...")
    boundary = load_polygons(BOUNDARY_PATH, WORKING_CRS)
    points = load_points_from_csv(POINTS_CSV_PATH, WORKING_CRS)
    logging.info("Loaded %d polygon(s) and %d facility points.", len(boundary), len(points))
    return boundary, points


def stage_2_validate(boundary, points):
    """Stage 2: Validate CRS alignment and geometry integrity."""
    logging.info("Stage 2: Validating CRS and geometries...")
    if boundary.crs != WORKING_CRS or points.crs != WORKING_CRS:
        raise ValueError(f"CRS mismatch: expected {WORKING_CRS}")
    if not boundary.is_valid.all() or not points.is_valid.all():
        raise ValueError("Invalid geometries detected after loading.")
    if not RASTER_PATH.exists():
        raise FileNotFoundError(f"Missing raster file: {RASTER_PATH}")
    logging.info("Validation passed: all inputs valid in %s.", WORKING_CRS)


def stage_3_analyse(boundary, points):
    """Stage 3: Join operational table and compute four spatial/raster indicators."""
    logging.info("Stage 3: Running spatial and raster indicators...")
    gdf = join_ops_table(boundary, OPS_TABLE_PATH, poly_key="lganame", table_key="lga_label")
    gdf = count_points_within(gdf, points, key_col="lganame")
    gdf, unserviced = compute_service_gap(gdf, points, buffer_m=BUFFER_METERS)
    gdf = summarise_raster_mean(gdf, RASTER_PATH, out_col="mean_elevation_m")
    gdf["tons_per_facility"] = (gdf["daily_waste_tons"] / gdf["facility_count"].replace(0, 1)).round(1)
    return gdf, unserviced


def stage_4_check(gdf, points):
    """Stage 4: Run automated quality checks and log warnings on anomalies."""
    logging.info("Stage 4: Checking output indicators for anomalies...")

    # Check 1: Unmatched attribute join records
    unmatched = gdf["daily_waste_tons"].isna().sum()
    if unmatched > 0:
        logging.warning("Check 1 Warning: %d polygon(s) failed to match the operational table.", unmatched)
    else:
        logging.info("Check 1 Passed: 100%% of polygons matched operational records.")

    # Check 2: Points falling outside polygon boundary
    counted = int(gdf["facility_count"].sum())
    if counted < len(points):
        logging.warning(
            "Check 2 Warning: Only %d of %d points fell inside the boundary polygon.",
            counted,
            len(points),
        )
    else:
        logging.info("Check 2 Passed: All %d points accounted for inside boundary.", counted)

    # Check 3: Realistic coastal elevation bounds for Lagos (0m to 100m)
    mean_elev = float(gdf["mean_elevation_m"].iloc[0])
    if not (0.0 <= mean_elev <= 100.0):
        logging.warning("Check 3 Warning: Mean elevation %.1f m is outside expected Lagos range.", mean_elev)
    else:
        logging.info("Check 3 Passed: Mean elevation %.1f m is within expected coastal range.", mean_elev)


def stage_5_export(gdf, unserviced, points):
    """Stage 5: Save GeoPackage, summary CSV, and presentation map with legend."""
    logging.info("Stage 5: Exporting deliverables to %s...", OUTPUT_DIR)

    gdf.to_file(OUT_GPKG, layer="surulere_indicators")
    unserviced.to_file(OUT_GPKG, layer="unserviced_zones")

    export_cols = [
        "lganame",
        "area_km2",
        "facility_count",
        "facilities_per_10km2",
        "unserviced_km2",
        "unserviced_pct",
        "mean_elevation_m",
        "daily_waste_tons",
        "tons_per_facility",
    ]
    gdf[export_cols].to_csv(OUT_CSV, index=False)

    fig, ax = plt.subplots(figsize=(8, 8))
    gdf.plot(ax=ax, color="#E8F5E9", edgecolor="#1B5E20", linewidth=1.5)
    unserviced.plot(ax=ax, color="#FFCCBC", edgecolor="#E64A19", alpha=0.65)
    points.plot(ax=ax, color="#B71C1C", markersize=55, zorder=4)

    for x, y, label in zip(points.geometry.x, points.geometry.y, points["name"]):
        ax.annotate(label, xy=(x, y), xytext=(5, 5), textcoords="offset points", fontsize=8)

    legend_items = [
        Patch(facecolor="#E8F5E9", edgecolor="#1B5E20", label="Served Zone (within 1 km)"),
        Patch(facecolor="#FFCCBC", edgecolor="#E64A19", label=f"Unserviced Deficit ({gdf['unserviced_pct'].iloc[0]}%)"),
        plt.Line2D([0], [0], marker="o", color="w", label="Waste Facility", markerfacecolor="#B71C1C", markersize=8),
    ]
    ax.legend(handles=legend_items, loc="lower left", frameon=True, fontsize=9)
    ax.set_title(
        f"Surulere Waste Service Deficit & Terrain Profile\n"
        f"Area: {gdf['area_km2'].iloc[0]} km² | Mean Elevation: {gdf['mean_elevation_m'].iloc[0]} m",
        fontsize=11,
    )
    ax.set_axis_off()
    fig.savefig(OUT_MAP, dpi=150, bbox_inches="tight")
    plt.close(fig)

    logging.info("Exported GeoPackage, CSV, and Map PNG successfully.")


def main():
    start = time.perf_counter()
    setup_logging()
    logging.info("Starting Surulere Waste Infrastructure Pipeline...")

    boundary, points = stage_1_load()
    stage_2_validate(boundary, points)
    gdf, unserviced = stage_3_analyse(boundary, points)
    stage_4_check(gdf, points)
    stage_5_export(gdf, unserviced, points)

    elapsed = time.perf_counter() - start
    logging.info("Pipeline completed in %.2f seconds.", elapsed)
    print(gdf[["lganame", "area_km2", "facility_count", "unserviced_pct", "mean_elevation_m", "tons_per_facility"]])


if __name__ == "__main__":
    main()