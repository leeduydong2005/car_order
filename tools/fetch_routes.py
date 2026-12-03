"""Prepare the small, fixed geographic catalog; never called by the web runtime.

The public OSRM service is queried sequentially, at most once per second. Existing
complete catalogs are reused unless --refresh is explicitly supplied. This tool
downloads route JSON only, not map tiles. Coordinates are illustrative meeting
points near the named landmarks, snapped to the driving network before routing.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "assets" / "map_catalog.json"
OSRM = "https://router.project-osrm.org"
LOCATIONS = [
    {"id": "p1", "label": "Chợ Bến Thành · Lê Lợi", "lat": 10.77210, "lon": 106.69802, "kind": "pickup"},
    {"id": "p2", "label": "Dinh Độc Lập · Nam Kỳ Khởi Nghĩa", "lat": 10.77706, "lon": 106.69617, "kind": "pickup"},
    {"id": "p3", "label": "Hồ Con Rùa · Phạm Ngọc Thạch", "lat": 10.78251, "lon": 106.69556, "kind": "pickup"},
    {"id": "d1", "label": "Điểm xe Lê Thánh Tôn", "lat": 10.77435, "lon": 106.69846, "kind": "driver"},
    {"id": "d2", "label": "Điểm xe Nguyễn Huệ", "lat": 10.77301, "lon": 106.70331, "kind": "driver"},
    {"id": "d3", "label": "Điểm xe Hai Bà Trưng", "lat": 10.78005, "lon": 106.70019, "kind": "driver"},
    {"id": "d4", "label": "Điểm xe Công viên 23/9", "lat": 10.76880, "lon": 106.69293, "kind": "driver"},
    {"id": "d5", "label": "Điểm xe Tao Đàn", "lat": 10.77480, "lon": 106.69031, "kind": "driver"},
    {"id": "d6", "label": "Điểm xe Võ Văn Tần", "lat": 10.78101, "lon": 106.69651, "kind": "driver"},
]


def complete(catalog):
    wanted = {f"d{d}__p{p}" for d in range(1, 7) for p in range(1, 4)}
    routes = catalog.get("routes", [])
    return (len(catalog.get("locations", [])) == 9
            and {r.get("id") for r in routes} == wanted
            and all(r.get("geometry", {}).get("type") == "LineString"
                    and len(r["geometry"].get("coordinates", [])) >= 2
                    and r.get("distance_m", 0) > 0
                    and r.get("duration_s", 0) > 0 for r in routes))


def fetch(url):
    request = Request(url, headers={"User-Agent": "car-order-route-preparation/1.0", "Accept": "application/json"})
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                payload = json.load(response)
            if payload.get("code") != "Ok":
                raise RuntimeError(f"OSRM returned {payload.get('code')}: {payload.get('message', '')}")
            time.sleep(1.05)
            return payload
        except OSError as error:
            last_error = error
            if attempt < 2:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Cannot prepare real route data from {url}: {last_error}")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Explicitly refresh the prepared network snapshot")
    args = parser.parse_args()
    if TARGET.exists() and not args.refresh:
        catalog = json.loads(TARGET.read_text(encoding="utf-8"))
        if complete(catalog):
            print(f"Reused {len(catalog['routes'])} stored OSRM routes; no network requests.")
            return
        raise RuntimeError("Existing map catalog is incomplete. Use --refresh to rebuild it.")

    locations = [dict(location) for location in LOCATIONS]
    for location in locations:
        url = f"{OSRM}/nearest/v1/driving/{location['lon']},{location['lat']}?number=1"
        payload = fetch(url)
        nearest = payload["waypoints"][0]
        if nearest["distance"] > 200:
            raise RuntimeError(f"Anchor {location['id']} is too far from a driving road.")
        location["lon"], location["lat"] = nearest["location"]
        print(f"Snapped {location['id']} to road ({nearest['distance']:.1f} m)", flush=True)

    routes = []
    for origin in [p for p in locations if p["kind"] == "driver"]:
        for destination in [p for p in locations if p["kind"] == "pickup"]:
            coordinates = f"{origin['lon']},{origin['lat']};{destination['lon']},{destination['lat']}"
            url = f"{OSRM}/route/v1/driving/{coordinates}?overview=full&geometries=geojson&steps=false"
            payload = fetch(url)
            route = payload["routes"][0]
            routes.append({"id": f"{origin['id']}__{destination['id']}",
                           "from_id": origin["id"], "to_id": destination["id"],
                           "distance_m": route["distance"], "duration_s": route["duration"],
                           "geometry": route["geometry"],
                           "source": {"provider": "OSRM demo server / OpenStreetMap",
                                      "url": url, "retrieved_at": datetime.now(timezone.utc).isoformat()}})
            print(f"Stored {routes[-1]['id']}: {route['distance']} m / {route['duration']} s", flush=True)

    catalog = {"region": {"name": "Trung tâm TP. Hồ Chí Minh", "center": [10.7768, 106.6968], "zoom": 15},
               "locations": locations, "routes": routes}
    if not complete(catalog):
        raise RuntimeError("Prepared catalog failed validation; no asset was written.")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(routes)} real driving routes to {TARGET}")


if __name__ == "__main__":
    main()
