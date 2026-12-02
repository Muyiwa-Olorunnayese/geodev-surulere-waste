"""Reusable spatial analysis functions for the Surulere waste infrastructure pipeline."""
import logging
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask


def load_polygons(path, target_crs):
    """Load a polygon layer, repair invalid geometries, and project to target CRS."""
    gdf = gpd.read_file(path)
    gdf["geometry"] = gdf.make_valid()
    return gdf.to_crs(target_crs)


def load_points_from_csv(csv_path, target_crs):
    """Read a coordinate CSV, convert to a GeoDataFrame, and project to target CRS."""
    df = pd.read_csv(csv_path)
    gdf = gpd.GeoDataFrame(
        df,
        geometry=gpd.points_from_xy(df["longitude"], df["latitude"]),
        crs="EPSG:4326",
    )
    return gdf.to_crs(target_crs)


def join_ops_table(polygons, table_path, poly_key="lganame", table_key="lga_label"):
    """Join an external operational CSV table to polygons using standardised names."""
    table = pd.read_csv(table_path)
    polygons = polygons.copy()
    polygons["_join_key"] = polygons[poly_key].astype(str).str.strip().str.upper()
    table["_join_key"] = table[table_key].astype(str).str.strip().str.upper()
    merged = polygons.merge(table.drop(columns=[table_key]), on="_join_key", how="left")
    return merged.drop(columns=["_join_key"])


def count_points_within(polygons, points, key_col="lganame"):
    """Count how many points fall inside each polygon via spatial join."""
    joined = gpd.sjoin(points, polygons[[key_col, "geometry"]], how="inner", predicate="within")
    counts = joined.groupby(key_col).size().rename("facility_count").reset_index()
    out = polygons.merge(counts, on=key_col, how="left")
    out["facility_count"] = out["facility_count"].fillna(0).astype(int)
    return out


def compute_service_gap(polygons, points, buffer_m):
    """Compute served and unserviced area metrics using dissolved point buffers."""
    out = polygons.copy()
    out["area_km2"] = (out.geometry.area / 1_000_000).round(2)

    reach = points[["geometry"]].copy()
    reach["geometry"] = reach.buffer(buffer_m)
    reach_dissolved = reach.dissolve()

    unserviced = gpd.overlay(out, reach_dissolved, how="difference")
    unserviced_km2 = unserviced.geometry.area.sum() / 1_000_000

    out["unserviced_km2"] = round(unserviced_km2, 2)
    out["unserviced_pct"] = ((out["unserviced_km2"] / out["area_km2"]) * 100).round(1)
    out["facilities_per_10km2"] = ((out["facility_count"] / out["area_km2"]) * 10).round(2)
    return out, unserviced


def summarise_raster_mean(polygons, raster_path, out_col="mean_elevation_m"):
    """Calculate the mean raster value inside each polygon using masked clipping."""
    out = polygons.copy()
    with rasterio.open(raster_path) as src:
        polys_raster_crs = out.to_crs(src.crs)
        means = []
        for geom in polys_raster_crs.geometry:
            cells, _ = mask(src, [geom], crop=True, filled=False)
            if cells.count() == 0:
                logging.warning("Raster mask returned zero valid cells for a polygon.")
                means.append(np.nan)
            else:
                means.append(float(cells.mean()))
    out[out_col] = np.round(means, 1)
    return out