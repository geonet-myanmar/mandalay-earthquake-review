"""
Fetch earthquake data from USGS, filter by Myanmar polygon, export and process.
"""
import json
import csv
import math
import requests
import geopandas as gpd
from shapely.geometry import shape, Point
from datetime import datetime, timedelta
from collections import defaultdict

# === CONFIG ===
ADMIN0_PATH = "C:/Users/Tin Ko Oo/Desktop/demo/admin0.json"
OUTPUT_DIR = "C:/Users/Tin Ko Oo/Desktop/demo"
START_DATE = "2025-03-28"
END_DATE = "2026-03-13"

# Bounding box from admin0.json (Myanmar)
MINLAT = 9.6059
MAXLAT = 28.5455
MINLON = 92.1721
MAXLON = 101.1700

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"


def fetch_usgs_data():
    """Fetch earthquake data from USGS using bounding box."""
    params = {
        "format": "geojson",
        "starttime": START_DATE,
        "endtime": END_DATE,
        "minlatitude": MINLAT,
        "maxlatitude": MAXLAT,
        "minlongitude": MINLON,
        "maxlongitude": MAXLON,
        "orderby": "time",
        "limit": 20000,
    }
    print(f"Fetching earthquakes from USGS ({START_DATE} to {END_DATE})...")
    resp = requests.get(USGS_URL, params=params, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    print(f"  Received {len(data['features'])} events from bounding box query.")
    return data


def load_polygon():
    """Load the Myanmar boundary polygon."""
    print("Loading admin0 polygon...")
    gdf = gpd.read_file(ADMIN0_PATH)
    polygon = gdf.geometry.unary_union
    print(f"  Polygon loaded ({polygon.geom_type}).")
    return polygon


def filter_by_polygon(geojson_data, polygon):
    """Filter earthquake features to only those inside the polygon."""
    filtered = []
    for feat in geojson_data["features"]:
        coords = feat["geometry"]["coordinates"]
        lon, lat = coords[0], coords[1]
        pt = Point(lon, lat)
        if polygon.contains(pt):
            filtered.append(feat)
    print(f"  {len(filtered)} events inside polygon (filtered from {len(geojson_data['features'])}).")
    return filtered


def features_to_geojson(features, metadata=None):
    """Wrap features in a GeoJSON FeatureCollection."""
    fc = {
        "type": "FeatureCollection",
        "metadata": metadata or {},
        "features": features,
    }
    return fc


def export_geojson(geojson_data, filepath):
    """Export GeoJSON to file."""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(geojson_data, f, ensure_ascii=False)
    print(f"  Exported GeoJSON: {filepath} ({len(geojson_data['features'])} features)")


def export_csv(features, filepath):
    """Export features to CSV."""
    fieldnames = [
        "id", "time", "date", "year", "month", "latitude", "longitude",
        "depth_km", "magnitude", "mag_type", "place", "type", "status",
        "tsunami", "sig", "net", "nst", "dmin", "rms", "gap", "felt", "cdi", "mmi",
        "alert", "title", "url"
    ]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for feat in features:
            props = feat["properties"]
            coords = feat["geometry"]["coordinates"]
            ts = props.get("time")
            dt = datetime.utcfromtimestamp(ts / 1000) if ts else None
            row = {
                "id": feat.get("id", ""),
                "time": dt.isoformat() + "Z" if dt else "",
                "date": dt.strftime("%Y-%m-%d") if dt else "",
                "year": dt.year if dt else "",
                "month": dt.strftime("%Y-%m") if dt else "",
                "latitude": coords[1],
                "longitude": coords[0],
                "depth_km": coords[2] if len(coords) > 2 else "",
                "magnitude": props.get("mag", ""),
                "mag_type": props.get("magType", ""),
                "place": props.get("place", ""),
                "type": props.get("type", ""),
                "status": props.get("status", ""),
                "tsunami": props.get("tsunami", ""),
                "sig": props.get("sig", ""),
                "net": props.get("net", ""),
                "nst": props.get("nst", ""),
                "dmin": props.get("dmin", ""),
                "rms": props.get("rms", ""),
                "gap": props.get("gap", ""),
                "felt": props.get("felt", ""),
                "cdi": props.get("cdi", ""),
                "mmi": props.get("mmi", ""),
                "alert": props.get("alert", ""),
                "title": props.get("title", ""),
                "url": props.get("url", ""),
            }
            writer.writerow(row)
    print(f"  Exported CSV: {filepath} ({len(features)} rows)")


def split_by_year(features):
    """Split features into 2025 and 2026 datasets."""
    by_year = defaultdict(list)
    for feat in features:
        ts = feat["properties"].get("time")
        if ts:
            dt = datetime.utcfromtimestamp(ts / 1000)
            by_year[dt.year].append(feat)
    return dict(by_year)


def haversine_km(lat1, lon1, lat2, lon2):
    """Haversine distance in km."""
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def cluster_daily(features, distance_km=50):
    """
    Group earthquakes by date, then cluster by proximity within each day.
    Uses simple greedy clustering: assign each event to nearest existing cluster
    center within distance_km, or start a new cluster.
    """
    # Group by date
    by_date = defaultdict(list)
    for feat in features:
        ts = feat["properties"].get("time")
        if ts:
            dt = datetime.utcfromtimestamp(ts / 1000)
            date_str = dt.strftime("%Y-%m-%d")
            coords = feat["geometry"]["coordinates"]
            by_date[date_str].append({
                "lat": coords[1],
                "lon": coords[0],
                "depth": coords[2] if len(coords) > 2 else 0,
                "mag": feat["properties"].get("mag", 0) or 0,
                "feature": feat,
            })

    clusters = []
    for date_str in sorted(by_date.keys()):
        events = by_date[date_str]
        day_clusters = []  # list of {"center_lat", "center_lon", "events": [...]}

        for ev in events:
            assigned = False
            for cl in day_clusters:
                dist = haversine_km(ev["lat"], ev["lon"], cl["center_lat"], cl["center_lon"])
                if dist <= distance_km:
                    cl["events"].append(ev)
                    # Update center as mean
                    n = len(cl["events"])
                    cl["center_lat"] = sum(e["lat"] for e in cl["events"]) / n
                    cl["center_lon"] = sum(e["lon"] for e in cl["events"]) / n
                    assigned = True
                    break
            if not assigned:
                day_clusters.append({
                    "center_lat": ev["lat"],
                    "center_lon": ev["lon"],
                    "events": [ev],
                })

        for i, cl in enumerate(day_clusters):
            mags = [e["mag"] for e in cl["events"]]
            depths = [e["depth"] for e in cl["events"]]
            clusters.append({
                "date": date_str,
                "cluster_id": f"{date_str}_C{i+1}",
                "center_lat": round(cl["center_lat"], 4),
                "center_lon": round(cl["center_lon"], 4),
                "event_count": len(cl["events"]),
                "max_mag": round(max(mags), 2) if mags else 0,
                "min_mag": round(min(mags), 2) if mags else 0,
                "avg_mag": round(sum(mags) / len(mags), 2) if mags else 0,
                "avg_depth": round(sum(depths) / len(depths), 2) if depths else 0,
                "event_ids": [e["feature"].get("id", "") for e in cl["events"]],
            })

    print(f"  Created {len(clusters)} daily clusters from {len(by_date)} unique dates.")
    return clusters


def export_clusters_csv(clusters, filepath):
    """Export cluster summary to CSV."""
    fieldnames = [
        "cluster_id", "date", "center_lat", "center_lon",
        "event_count", "max_mag", "min_mag", "avg_mag", "avg_depth"
    ]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for cl in clusters:
            row = {k: cl[k] for k in fieldnames}
            writer.writerow(row)
    print(f"  Exported clusters CSV: {filepath} ({len(clusters)} clusters)")


def prepare_dashboard_data(features, clusters):
    """Prepare compact JSON for the dashboard."""
    events = []
    for feat in features:
        props = feat["properties"]
        coords = feat["geometry"]["coordinates"]
        ts = props.get("time")
        dt = datetime.utcfromtimestamp(ts / 1000) if ts else None
        events.append({
            "id": feat.get("id", ""),
            "lat": round(coords[1], 4),
            "lon": round(coords[0], 4),
            "depth": round(coords[2], 2) if len(coords) > 2 else 0,
            "mag": props.get("mag") or 0,
            "time": dt.isoformat() + "Z" if dt else "",
            "date": dt.strftime("%Y-%m-%d") if dt else "",
            "year": dt.year if dt else 0,
            "month": dt.strftime("%Y-%m") if dt else "",
            "place": props.get("place", ""),
            "type": props.get("type", ""),
            "magType": props.get("magType", ""),
            "title": props.get("title", ""),
        })
    return {"events": events, "clusters": clusters}


def main():
    print("=" * 60)
    print("USGS Earthquake Data Pipeline for Myanmar")
    print("=" * 60)

    # Step 1: Fetch data
    raw_data = fetch_usgs_data()

    # Step 2: Load polygon and filter
    polygon = load_polygon()
    filtered_features = filter_by_polygon(raw_data, polygon)

    if not filtered_features:
        print("No earthquakes found inside the polygon. Exiting.")
        return

    # Step 3: Export complete dataset
    metadata = {
        "title": "Earthquakes in Myanmar",
        "start_date": START_DATE,
        "end_date": END_DATE,
        "total_events": len(filtered_features),
        "generated": datetime.utcnow().isoformat() + "Z",
    }
    complete_geojson = features_to_geojson(filtered_features, metadata)
    export_geojson(complete_geojson, f"{OUTPUT_DIR}/earthquakes_all.geojson")
    export_csv(filtered_features, f"{OUTPUT_DIR}/earthquakes_all.csv")

    # Step 4: Split by year
    by_year = split_by_year(filtered_features)
    for year, feats in sorted(by_year.items()):
        print(f"\n  Year {year}: {len(feats)} events")
        year_geojson = features_to_geojson(feats, {**metadata, "year": year, "total_events": len(feats)})
        export_geojson(year_geojson, f"{OUTPUT_DIR}/earthquakes_{year}.geojson")
        export_csv(feats, f"{OUTPUT_DIR}/earthquakes_{year}.csv")

    # Step 5: Cluster by date and location
    print("\nClustering by date and proximity (50km radius)...")
    clusters = cluster_daily(filtered_features, distance_km=50)
    export_clusters_csv(clusters, f"{OUTPUT_DIR}/earthquake_clusters.csv")

    # Step 6: Prepare dashboard data
    print("\nPreparing dashboard data...")
    dashboard_data = prepare_dashboard_data(filtered_features, clusters)
    with open(f"{OUTPUT_DIR}/dashboard_data.json", "w", encoding="utf-8") as f:
        json.dump(dashboard_data, f, ensure_ascii=False)
    print(f"  Dashboard data: {OUTPUT_DIR}/dashboard_data.json")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total events (inside Myanmar): {len(filtered_features)}")
    for year, feats in sorted(by_year.items()):
        print(f"  {year}: {len(feats)} events")
    print(f"Daily clusters: {len(clusters)}")
    mags = [f["properties"].get("mag", 0) or 0 for f in filtered_features]
    if mags:
        print(f"Magnitude range: {min(mags):.1f} - {max(mags):.1f}")
    print(f"\nOutput files:")
    print(f"  earthquakes_all.geojson / .csv  (complete dataset)")
    for year in sorted(by_year.keys()):
        print(f"  earthquakes_{year}.geojson / .csv")
    print(f"  earthquake_clusters.csv")
    print(f"  dashboard_data.json")
    print("=" * 60)


if __name__ == "__main__":
    main()
