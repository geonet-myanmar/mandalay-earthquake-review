# Myanmar Earthquake Dashboard

Interactive web dashboard for visualizing earthquake activity in Myanmar, built from [USGS Earthquake Hazards Program](https://earthquake.usgs.gov/) catalog data.

**Live Dashboard:** [https://geonet-myanmar.github.io/mandalay-earthquake-review/](https://geonet-myanmar.github.io/mandalay-earthquake-review/)

## Overview

This project downloads, processes, and visualizes seismic events recorded within Myanmar's national boundary from **March 28, 2025** to **March 13, 2026**. The dataset is filtered to events occurring strictly inside the country's administrative polygon (`admin0.json`), split by year, clustered by date and geographic proximity, and presented through an interactive browser-based dashboard.

### Dataset Summary

| Metric             | Value         |
|--------------------|---------------|
| Total events       | 144           |
| 2025 events        | 129           |
| 2026 events        | 15            |
| Magnitude range    | 3.4 – 7.7    |
| Daily clusters     | 115           |
| Unique active days | 89            |

## Dashboard Features

- **Interactive map** — Leaflet-based dark-themed map with color-coded circle markers scaled by magnitude. Supports optional marker clustering and daily spatial cluster overlays (dashed circles).
- **Earthquakes over time** — Combined bar + line chart showing daily event counts and maximum magnitude per day.
- **Monthly distribution** — Bar chart of events per month, color-coded by year (blue for 2025, orange for 2026).
- **Magnitude distribution** — Histogram with 0.5-unit bins, colored by severity.
- **Depth distribution** — Doughnut chart breaking events into depth ranges (0–10, 10–25, 25–50, 50–100, 100–200, 200+ km).
- **Filtering controls** — Filter by year (2025/2026/All), magnitude range, and date range. All panels update in real time.
- **Event table** — Sortable list of all filtered events showing date, time, magnitude, depth, and location.

## Project Structure

```
.
├── index.html                  # Interactive dashboard (single-page app)
├── dashboard_data.json         # Compact JSON consumed by the dashboard
├── fetch_earthquakes.py        # Python data pipeline script
├── admin0.json                 # Myanmar admin boundary (MultiPolygon GeoJSON)
├── earthquakes_all.geojson     # Complete dataset – GeoJSON
├── earthquakes_all.csv         # Complete dataset – CSV
├── earthquakes_2025.geojson    # 2025 subset – GeoJSON
├── earthquakes_2025.csv        # 2025 subset – CSV
├── earthquakes_2026.geojson    # 2026 subset – GeoJSON
├── earthquakes_2026.csv        # 2026 subset – CSV
├── earthquake_clusters.csv     # Daily spatial cluster summary
├── .nojekyll                   # Disables Jekyll on GitHub Pages
└── .github/
    └── workflows/
        └── deploy.yml          # GitHub Actions workflow for Pages deployment
```

## Data Pipeline

The `fetch_earthquakes.py` script performs the complete data acquisition and processing workflow:

1. **Fetch** — Queries the [USGS FDSN Event Web Service](https://earthquake.usgs.gov/fdsnws/event/1/) using a bounding box derived from Myanmar's boundary polygon (lat 9.61°–28.55°, lon 92.17°–101.17°).
2. **Filter** — Loads `admin0.json` (Myanmar admin level 0 MultiPolygon with 561 polygon parts) and uses Shapely point-in-polygon tests to retain only events falling inside the national boundary.
3. **Export** — Writes the complete filtered dataset as both GeoJSON and CSV, with 26 attributes per event (id, time, coordinates, magnitude, depth, place, status, significance, felt reports, alert level, etc.).
4. **Split by year** — Produces separate GeoJSON and CSV files for 2025 and 2026.
5. **Cluster** — Groups events by date, then applies greedy spatial clustering within a 50 km radius. Each cluster records the centroid, event count, magnitude statistics (min/max/avg), and average depth.
6. **Dashboard data** — Generates `dashboard_data.json`, a compact representation optimized for the web frontend.

### Prerequisites

- Python 3.10+
- Required packages: `requests`, `geopandas`, `shapely`, `pandas`, `numpy`

### Running the Pipeline

```bash
pip install requests geopandas shapely pandas numpy
python fetch_earthquakes.py
```

To update the date range, edit the `START_DATE` and `END_DATE` constants at the top of `fetch_earthquakes.py`, then re-run the script.

## Deployment

The dashboard is deployed automatically to GitHub Pages via GitHub Actions. Every push to `main` triggers the workflow in `.github/workflows/deploy.yml`, which uploads the repository root as a static site artifact and deploys it.

To deploy manually, use the **Actions** tab on GitHub and run the "Deploy to GitHub Pages" workflow via `workflow_dispatch`.

### Running Locally

Because the dashboard loads `dashboard_data.json` via `fetch()`, it must be served over HTTP rather than opened directly as a file. Any static file server will work:

```bash
# Python
python -m http.server 8080

# Node.js
npx serve .
```

Then open [http://localhost:8080](http://localhost:8080).

## Frontend Libraries

All dependencies are loaded from CDNs — no build step required.

| Library               | Version | Purpose                    |
|-----------------------|---------|----------------------------|
| Leaflet               | 1.9.4   | Interactive map             |
| Leaflet.markercluster | 1.5.3   | Marker clustering on map    |
| Chart.js              | 4.4.4   | Bar, line, and doughnut charts |
| chartjs-adapter-date-fns | 3.0.0 | Date axis handling for Chart.js |
| CARTO Dark Matter     | —       | Dark-themed base map tiles  |

## Data Formats

### CSV Columns (`earthquakes_*.csv`)

`id`, `time`, `date`, `year`, `month`, `latitude`, `longitude`, `depth_km`, `magnitude`, `mag_type`, `place`, `type`, `status`, `tsunami`, `sig`, `net`, `nst`, `dmin`, `rms`, `gap`, `felt`, `cdi`, `mmi`, `alert`, `title`, `url`

### Cluster CSV Columns (`earthquake_clusters.csv`)

`cluster_id`, `date`, `center_lat`, `center_lon`, `event_count`, `max_mag`, `min_mag`, `avg_mag`, `avg_depth`

### GeoJSON

Standard GeoJSON `FeatureCollection` format. Each feature includes all original USGS properties and point geometry with `[longitude, latitude, depth]` coordinates.

## Data Source

All earthquake data is sourced from the **USGS Earthquake Hazards Program** via the [FDSN Event Web Service API](https://earthquake.usgs.gov/fdsnws/event/1/). The Myanmar administrative boundary polygon is sourced from [MIMU (Myanmar Information Management Unit)](https://themimu.info/).

## License

This project is provided for informational and educational purposes. Earthquake data is public domain courtesy of the USGS. The Myanmar boundary dataset is provided by MIMU under their standard terms of use.
