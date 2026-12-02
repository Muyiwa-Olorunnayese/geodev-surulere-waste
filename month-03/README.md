# Month 3: Geospatial Python and Automation

## Research question
How much of Surulere Local Government Area (LGA) in Lagos falls outside a 1,000-metre walking service radius of formal municipal waste collection points, and what is the average terrain elevation across the LGA?

## What the pipeline does
`month-03/week-14/pipeline.py` automates the full spatial workflow in five stages:
1. **Load:** Reads the Surulere LGA boundary GeoPackage, formal waste facility coordinates CSV, operational tonnage CSV, and Lagos DEM raster.
2. **Validate:** Enforces `EPSG:32631` (WGS 84 / UTM Zone 31N) projection alignment and structural geometry validity.
3. **Analyse:** Joins daily waste tonnage records by `lganame`, counts facilities inside the LGA via spatial join, computes 1,000-metre buffer coverage and unserviced area deficit, and calculates mean terrain elevation via masked raster clipping.
4. **Check:** Runs automated quality checks and logs warnings if table joins fail, points fall outside the LGA boundary, or elevation values fall outside coastal bounds.
5. **Export:** Writes a multi-layer GeoPackage, summary CSV table, legend-equipped PNG map, and timestamped execution log into `month-03/week-14/outputs/`.

## How to run it
From the repository root:
```bash
uv run month-03/week-14/pipeline.py