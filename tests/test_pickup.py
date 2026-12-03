import base64
import copy
import csv
import io
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from webapp.api import app
from webapp import pickup
from webapp.service import map_catalog


class FixedFleetTests(unittest.TestCase):
    def setUp(self):
        with pickup._cache_lock:
            pickup._cache.clear()
        self.client = TestClient(app)
        self.catalog = map_catalog()
        self.p1 = next(p for p in self.catalog['locations'] if p['id'] == 'p1')
        self.p3 = next(p for p in self.catalog['locations'] if p['id'] == 'p3')

    def prepare(self, point=None):
        p = point or self.p1
        return self.client.post('/api/pickup/compare', json={'lat': p['lat'], 'lon': p['lon']})

    def test_three_policies_choose_different_drivers_on_default_real_routes(self):
        with patch('webapp.pickup._request_osrm', side_effect=AssertionError('Fixture must be offline')):
            response = self.prepare()
        self.assertEqual(response.status_code, 200, response.text)
        result = response.json()
        self.assertEqual([(r['policy'], r['driver_id']) for r in result['results']], [('A', 'A'), ('B0', 'B'), ('B60', 'C')])
        self.assertEqual(len({r['run_id'] for r in result['results']}), 1)
        self.assertEqual(len(result['map_context']['routes']), 3)
        self.assertEqual(result['map_context']['snapshot_id'], result['results'][0]['run_id'])

    def test_changing_pickup_keeps_fleet_origins_load_and_behavior_fixed(self):
        first, second = self.prepare().json(), self.prepare(self.p3).json()
        a, b = first['scenarios'][0]['candidates'], second['scenarios'][0]['candidates']
        self.assertEqual([d['driver_id'] for d in a], ['A', 'B', 'C'])
        for x, y in zip(a, b):
            for field in ('driver_id', 'origin_id', 'load', 'reply_s', 'accepts', 'online', 'idle', 'vehicle_type'):
                self.assertEqual(x[field], y[field], field)
        self.assertNotEqual([(d['km'], d['eta_s']) for d in a], [(d['km'], d['eta_s']) for d in b])
        self.assertEqual([d['load'] for d in a], [2, 4, 1])
        self.assertEqual(first['map_context']['fleet'], second['map_context']['fleet'])
        self.assertEqual(map_catalog(), self.catalog)

    def test_road_distance_and_explicit_eta_factor_not_straight_line(self):
        payload = self.prepare().json()
        for d in payload['scenarios'][0]['candidates']:
            route = next(r for r in payload['map_context']['routes'] if r['from_id'] == d['origin_id'])
            factor = next(f['eta_factor'] for f in payload['map_context']['fleet'] if f['driver_id'] == d['driver_id'])
            self.assertEqual(d['km'], round(route['distance_m'] / 1000, 3))
            self.assertEqual(d['eta_s'], round(route['duration_s'] * factor))
            self.assertEqual(d['travel_s'], d['eta_s'])

    def test_cached_snapshot_not_requeried_and_not_mutable_by_caller(self):
        point, routes = pickup.resolve_routes(self.p1['lat'], self.p1['lon'])
        arbitrary = {'lat': 10.773999, 'lon': 106.700777}
        with patch('webapp.pickup.resolve_routes', return_value=(point, routes)) as resolve:
            a = self.prepare(arbitrary).json()
            a['scenarios'][0]['candidates'][0]['load'] = 999
            b = self.prepare(arbitrary).json()
        self.assertEqual(resolve.call_count, 1)
        self.assertEqual(b['scenarios'][0]['candidates'][0]['load'], 2)

    def test_expired_snapshot_can_be_rebuilt(self):
        point, routes = pickup.resolve_routes(self.p1['lat'], self.p1['lon'])
        with patch('webapp.pickup.resolve_routes', side_effect=lambda *a: (copy.deepcopy(point), copy.deepcopy(routes))) as resolve:
            self.prepare()
            with patch('webapp.pickup.CACHE_TTL', -1):
                self.prepare()
        self.assertEqual(resolve.call_count, 2)

    def test_invalid_or_remote_coordinates_and_fleet_injection_rejected(self):
        for body in ({'lat': 91, 'lon': 106}, {'lat': 10, 'lon': 181}, {'lat': '10.7', 'lon': 106},
                     {'lat': 0, 'lon': 0}, {'lat': self.p1['lat'], 'lon': self.p1['lon'], 'candidates': []}):
            with self.subTest(body=body):
                self.assertEqual(self.client.post('/api/pickup/compare', json=body).status_code, 422)

    def test_provider_outage_is_reported_not_faked_as_a_route(self):
        with patch('webapp.pickup.resolve_routes', side_effect=pickup.RoutingUnavailable('Không lấy được tuyến đường')):
            response = self.prepare()
        self.assertEqual(response.status_code, 503)
        self.assertIn('Không lấy được', response.json()['detail'])
        self.assertFalse(pickup._cache)

    def test_unreachable_drivers_excluded_without_changing_fleet_count(self):
        point, routes = pickup.resolve_routes(self.p1['lat'], self.p1['lon'])
        with patch('webapp.pickup.resolve_routes', return_value=(point, routes[1:])):
            payload = self.prepare().json()
        self.assertEqual(len(payload['scenarios'][0]['candidates']), 3)
        a = payload['scenarios'][0]['candidates'][0]
        self.assertFalse(a['reachable']); self.assertIsNone(a['km']); self.assertIsNone(a['eta_s'])
        self.assertTrue(all(r['driver_id'] != 'A' for r in payload['results']))

    def test_all_unreachable_has_no_candidates_not_invented_pickups(self):
        with patch('webapp.pickup.resolve_routes', return_value=({'lat': 10.77, 'lon': 106.7, 'label': 'No road'}, [])):
            payload = self.prepare().json()
        self.assertTrue(all(r['outcome'] == 'no_candidates' and r['t2'] is None for r in payload['results']))
        self.assertTrue(all(m['value'] is None for m in payload['summary'] if m['unit'] == 's'))

    def test_dynamic_routes_requested_from_each_fixed_origin_to_same_pickup(self):
        lat, lon = 10.77555, 106.70333
        calls = []
        def provider(path, params=None):
            calls.append((path, params))
            if path.startswith('nearest/'):
                return {'code': 'Ok', 'waypoints': [{'location': [lon, lat], 'distance': 5}]}, 'https://osrm/nearest'
            from_point = path.split('/')[-1].split(';')[0].split(',')
            points = [[float(from_point[0]), float(from_point[1])], [lon, lat]]
            return {'code': 'Ok', 'routes': [{'distance': 1000, 'duration': 100, 'geometry': {'type': 'LineString', 'coordinates': points}}]}, 'https://osrm/route'
        with patch('webapp.pickup._request_osrm', side_effect=provider):
            response = self.prepare({'lat': lat, 'lon': lon})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(path.endswith(f';{lon},{lat}') for path, _ in calls[1:]))
        self.assertEqual([d['eta_s'] for d in response.json()['scenarios'][0]['candidates']], [300, 100, 100])

    def test_invalid_nearest_and_far_from_road(self):
        arbitrary = {'lat': 10.77555, 'lon': 106.70333}
        for data, status in (({'code': 'NoSegment'}, 422),
                             ({'code': 'Ok', 'waypoints': [{'location': [106.70333, 10.77555], 'distance': 300}]}, 422),
                             ({'code': 'Ok', 'waypoints': [{}]}, 503)):
            with patch('webapp.pickup._request_osrm', return_value=(data, 'https://osrm/nearest')):
                self.assertEqual(self.prepare(arbitrary).status_code, status)

    def test_same_snapshot_csv_has_three_requests_with_the_same_input(self):
        payload = self.prepare().json()
        raw = base64.b64decode(payload['exports']['requests.csv'])
        rows = list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(len({r['run_id'] for r in rows}), 1)
        self.assertEqual(len({r['case_id'] for r in rows}), 1)
