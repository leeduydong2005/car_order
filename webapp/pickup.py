"""Fixed fleet + a freely selected pickup. Routing happens once per snapshot."""
from collections import OrderedDict
from copy import deepcopy
from datetime import datetime, timezone
import json
from math import atan2, cos, isfinite, radians, sin, sqrt
import os
from threading import Lock
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from uuid import uuid4

from dispatch import Behavior, Candidate, Scenario, run_suite, standard_policies
from .schemas import DriverDocument, ScenarioDocument
from .service import bundle_results, map_catalog

# Observable assumptions are fixed across locations and policies. A's factor models
# a slower approach, not live traffic. Actual travel equals the simulated ETA here.
FLEET = (
    {"driver_id": "A", "origin_id": "d1", "load": 2, "eta_factor": 3.0},
    {"driver_id": "B", "origin_id": "d2", "load": 4, "eta_factor": 1.0},
    {"driver_id": "C", "origin_id": "d3", "load": 1, "eta_factor": 1.0},
)
CACHE_TTL = 1800
CACHE_SIZE = 128
_cache = OrderedDict()
_cache_lock = Lock()
_provider_lock = Lock()
_last_request = 0.0


class RoutingUnavailable(Exception):
    pass


def meters(a, b):
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371000 * 2 * atan2(sqrt(h), sqrt(max(0, 1 - h)))


def _request_osrm(path, params=None):
    """Only fixed OSRM paths built by this module; never accept a URL from a client."""
    global _last_request
    base = os.environ.get('CAR_ORDER_OSRM_URL', 'https://router.project-osrm.org').rstrip('/')
    url = f"{base}/{path}"
    if params:
        url += '?' + urlencode(params)
    try:
        with _provider_lock:
            # Pace use of the shared public demo service. Cached snapshots need no calls.
            delay = 1.05 - (time.monotonic() - _last_request)
            if delay > 0:
                time.sleep(delay)
            _last_request = time.monotonic()
            request = Request(url, headers={'User-Agent': 'car-order-fixed-fleet/1.0', 'Accept': 'application/json'})
            with urlopen(request, timeout=8) as response:
                data = json.load(response)
    except HTTPError as error:
        if error.code == 400:
            try:
                data = json.loads(error.read())
                if data.get('code') in ('NoRoute', 'NoSegment'):
                    return data, url
            except (ValueError, OSError):
                pass
        raise RoutingUnavailable('Dịch vụ tuyến đường đang bận. Hãy thử chọn lại điểm đón sau ít giây.') from error
    except (OSError, URLError, ValueError, TimeoutError) as error:
        raise RoutingUnavailable('Không lấy được tuyến đường. Điểm đón mới cần Internet; điểm đón trước được giữ nguyên. Hãy kiểm tra mạng và thử lại.') from error
    if not isinstance(data, dict) or data.get('code') not in ('Ok', 'NoRoute', 'NoSegment'):
        raise RoutingUnavailable('Dịch vụ tuyến đường chưa trả về dữ liệu hợp lệ. Vui lòng thử lại.')
    return data, url


def resolve_routes(lat, lon):
    catalog = map_catalog()
    # Reuse an exact prepared fixture (including the initial pickup) offline.
    known = next((p for p in catalog['locations'] if p['kind'] == 'pickup' and meters((lat, lon), (p['lat'], p['lon'])) <= 1), None)
    if known:
        routes = [deepcopy(next(r for r in catalog['routes'] if r['from_id'] == f['origin_id'] and r['to_id'] == known['id'])) for f in FLEET]
        return {'lat': known['lat'], 'lon': known['lon'], 'label': known['label']}, routes
    nearest, _ = _request_osrm(f'nearest/v1/driving/{lon},{lat}', {'number': 1})
    if nearest.get('code') != 'Ok' or not nearest.get('waypoints'):
        raise ValueError('Không có đường ô tô gần điểm đã chọn. Hãy chọn điểm khác gần một con đường.')
    try:
        snapped = nearest['waypoints'][0]
        snapped_lon, snapped_lat = snapped['location']
        if not all(isinstance(v, (int, float)) and isfinite(v) for v in (snapped_lat, snapped_lon, snapped['distance'])):
            raise ValueError('invalid waypoint')
        if not (-90 <= snapped_lat <= 90 and -180 <= snapped_lon <= 180):
            raise ValueError('invalid coordinate')
    except (KeyError, TypeError, IndexError, ValueError) as error:
        raise RoutingUnavailable('Dịch vụ chưa trả về điểm đón trên đường hợp lệ. Vui lòng thử lại.') from error
    if snapped['distance'] > 200:
        raise ValueError('Điểm đã chọn cách đường ô tô hơn 200 m. Hãy chọn gần đường hơn.')
    routes = []
    origins = {p['id']: p for p in catalog['locations']}
    for fleet_driver in FLEET:
        origin = origins[fleet_driver['origin_id']]
        data, url = _request_osrm(f"route/v1/driving/{origin['lon']},{origin['lat']};{snapped_lon},{snapped_lat}",
                                  {'overview': 'full', 'geometries': 'geojson', 'steps': 'false', 'radiuses': '50;50'})
        if data.get('code') in ('NoRoute', 'NoSegment'):
            continue
        try:
            route = data['routes'][0]
            distance, duration = route['distance'], route['duration']
            points = route['geometry']['coordinates']
            if (not all(isinstance(n, (int, float)) and isfinite(n) and n >= 0 for n in (distance, duration))
                or route['geometry']['type'] != 'LineString' or len(points) < 2
                or not all(len(point) == 2 and all(isinstance(n, (int, float)) and isfinite(n) for n in point) for point in points)):
                raise ValueError('invalid route')
            if meters((points[-1][1], points[-1][0]), (snapped_lat, snapped_lon)) > 75:
                raise ValueError('inconsistent destination')
            routes.append({'id': '', 'from_id': fleet_driver['origin_id'], 'to_id': '', 'distance_m': distance,
                           'duration_s': duration, 'geometry': route['geometry'],
                           'source': {'provider': 'OSRM / OpenStreetMap', 'url': url, 'retrieved_at': datetime.now(timezone.utc).isoformat()}})
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise RoutingUnavailable('Tuyến đường chưa hợp lệ. Hãy chọn lại điểm đón; hệ thống không thay bằng đường thẳng.') from error
    return {'lat': snapped_lat, 'lon': snapped_lon, 'label': f'Điểm đón {snapped_lat:.5f}, {snapped_lon:.5f}'}, routes


def compare_pickup(lat, lon):
    center = map_catalog()['region']['center']
    if meters((lat, lon), center) > 20000:
        raise ValueError('Đội xe đang ở trung tâm TP.HCM. Hãy chọn điểm đón trong bán kính 20 km quanh đội xe.')
    key = (round(lat, 6), round(lon, 6))
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached[0] < CACHE_TTL:
            _cache.move_to_end(key)
            return deepcopy(cached[1])
    pickup, routes = resolve_routes(lat, lon)
    pickup_id = f'pickup-{uuid4().hex}'
    pickup.update(id=pickup_id, kind='pickup')
    drivers = []
    for fixed in FLEET:
        route = next((r for r in routes if r['from_id'] == fixed['origin_id']), None)
        eta = max(0, round(route['duration_s'] * fixed['eta_factor'])) if route else None
        drivers.append(DriverDocument(driver_id=fixed['driver_id'], origin_id=fixed['origin_id'],
                       km=round(route['distance_m'] / 1000, 3) if route else None,
                       eta_s=eta, load=fixed['load'], reachable=route is not None,
                       reply_s=10, accepts=True, travel_s=eta if eta is not None else 0))
    doc = ScenarioDocument(id=pickup_id, title='Điểm đón tự chọn · đội xe cố định', pickup_id=pickup_id,
                           description='Giữ nguyên vị trí, tải và hành vi của A/B/C; km/ETA được tính lại theo điểm đón.', candidates=drivers)
    scenario = Scenario(pickup_id, doc.title, tuple(Candidate(**{k: getattr(d, k) for k in Candidate.__dataclass_fields__}) for d in drivers),
                        {d.driver_id: Behavior(d.reply_s, d.accepts, d.travel_s) for d in drivers})
    results = run_suite([scenario], standard_policies())
    payload = bundle_results([doc], results)
    for route in routes:
        route.update(id=f"{route['from_id']}__{pickup_id}", to_id=pickup_id)
    payload['map_context'] = {
        'locations': [pickup], 'routes': routes, 'fleet': deepcopy(FLEET),
        'requested': {'lat': lat, 'lon': lon}, 'snap_distance_m': round(meters((lat, lon), (pickup['lat'], pickup['lon']))),
        'snapshot_id': results[0].run_id, 'prepared_at': datetime.now(timezone.utc).isoformat(),
        'eta_model': 'ETA mô phỏng = thời gian tuyến OSRM × hệ số cố định của xe. A=3×, B=1×, C=1×; không phải giao thông trực tiếp.',
    }
    with _cache_lock:
        _cache[key] = (time.monotonic(), deepcopy(payload))
        _cache.move_to_end(key)
        while len(_cache) > CACHE_SIZE:
            _cache.popitem(last=False)
    return payload
