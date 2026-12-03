import base64
import copy
import csv
import io
import json
import unittest
from pathlib import Path
from zipfile import ZipFile

from fastapi.testclient import TestClient

from dispatch import run_suite
from dispatch.export import request_row
from webapp.api import app
from webapp.service import standard_documents


class WebsiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.documents = [d.model_dump() for d in standard_documents()]

    def test_api_suite_matches_same_engine_all24_and_metrics(self):
        response = self.client.post('/api/compare', json={'suite': True})
        self.assertEqual(response.status_code, 200, response.text)
        payload = response.json()
        reference = run_suite()
        self.assertEqual(len(payload['results']), 24)
        for observed, expected in zip(payload['results'], reference):
            row = request_row(expected)
            for key in ('case_id', 'policy', 't0', 't1', 't2', 'outcome', 'offer_count', 'T1_s', 'T2_s', 'T_s'):
                self.assertEqual(observed[key], row[key], (row['case_id'], row['policy'], key))
        self.assertEqual([d['difference_s'] for d in payload['differences']], [-150, -170, -160, 120])
        metric = next(m for m in payload['summary'] if m['policy'] == 'B60' and m['metric'] == 'mean_wait_s')
        self.assertEqual(metric['value'], 388)

    def test_export_bytes_from_same_run_and_zip_match(self):
        payload = self.client.post('/api/compare', json={'suite': True}).json()
        files = {name: base64.b64decode(data) for name, data in payload['exports'].items()}
        requests = list(csv.DictReader(io.StringIO(files['requests.csv'].decode('utf-8-sig'))))
        self.assertEqual(len(requests), 24)
        self.assertEqual(requests[0]['run_id'], payload['results'][0]['run_id'])
        self.assertEqual(sum(int(r['T_s']) for r in requests if r['policy'] == 'B60' and r['t2']) / 5, 388)
        with ZipFile(io.BytesIO(files['du_lieu_dieu_phoi.zip'])) as archive:
            for name in archive.namelist():
                self.assertEqual(archive.read(name), files[name])

    def test_custom_thresholds_and_deadlines_are_independent(self):
        for delta, driver in ((29, 'B'), (30, 'C')):
            response = self.client.post('/api/simulate', json={'scenario': self.documents[0], 'policy': {'rule': 'B', 'delta_s': delta}})
            self.assertEqual(response.status_code, 200, response.text)
            result = response.json()['results'][0]
            self.assertEqual(result['driver_id'], driver)
            self.assertEqual(result['search_limit_s'], 60)

    def test_empty_pool_and_zero_cancellation(self):
        doc = copy.deepcopy(self.documents[0]); doc['candidates'] = []; doc['cancel_at_s'] = 0
        response = self.client.post('/api/simulate', json={'scenario': doc, 'policy': {'rule': 'A', 'delta_s': 0}})
        result = response.json()['results'][0]
        self.assertEqual((result['outcome'], result['terminal_at_s'], result['offer_count']), ('cancelled_before_match', 0, 0))

    def test_invalid_scenarios_report_errors(self):
        mutations = [lambda d: d.update(pickup_id='unknown'), lambda d: d.update(destination_id=d['pickup_id']),
                     lambda d: d['candidates'][0].update(origin_id='unknown'),
                     lambda d: d['candidates'].append(d['candidates'][0]),
                     lambda d: d.update(search_limit_s=0), lambda d: d.update(cancel_at_s=-1),
                     lambda d: d['candidates'][0].update(reply_s=-1),
                     lambda d: d['candidates'][0].update(travel_s=1.5)]
        for mutate in mutations:
            doc = copy.deepcopy(self.documents[0]); mutate(doc)
            with self.subTest(doc=doc):
                self.assertEqual(self.client.post('/api/scenarios/validate', json=doc).status_code, 422)
        for body in ({}, {'suite': True, 'scenario': self.documents[0]}):
            self.assertEqual(self.client.post('/api/compare', json=body).status_code, 422)

    def test_observable_negative_values_excluded_with_reason(self):
        doc = copy.deepcopy(self.documents[0]); doc['candidates'][0]['km'] = -1
        payload = self.client.post('/api/simulate', json={'scenario': doc, 'policy': {'rule': 'A'}}).json()
        row = payload['results'][0]['decisions'][0]
        self.assertFalse(row['eligible'])
        self.assertIn('không hợp lệ', row['reason'])

    def test_catalog_is_immutable_between_custom_requests(self):
        before = self.client.get('/api/catalog').json()
        custom = copy.deepcopy(before['scenarios'][0]); custom['id'] = 'custom-test'; custom['candidates'][0]['load'] = 900
        self.assertEqual(self.client.post('/api/scenarios/validate', json=custom).status_code, 200)
        self.assertEqual(self.client.get('/api/catalog').json(), before)
        self.assertEqual(len(before['scenarios']), 8)

    def test_map_catalog_has_real_routes_for_every_anchor_pickup(self):
        catalog = self.client.get('/api/catalog').json()
        pickups = [p for p in catalog['locations'] if p['kind'] == 'pickup']
        origins = [p for p in catalog['locations'] if p['kind'] == 'driver']
        self.assertEqual(len(pickups), 3)
        self.assertEqual(len(origins), 6)
        for origin in origins:
            for pickup in pickups:
                route = next(r for r in catalog['routes'] if (r['from_id'], r['to_id']) == (origin['id'], pickup['id']))
                self.assertEqual(route['geometry']['type'], 'LineString')
                self.assertGreater(len(route['geometry']['coordinates']), 2)
                self.assertGreater(route['distance_m'], 0)
                self.assertGreater(route['duration_s'], 0)
                self.assertIn('http', route['source']['url'])

    def test_json_roundtrip_and_bpmn_preserve_original(self):
        doc = self.documents[2]
        loaded = self.client.post('/api/scenarios/validate', json=json.loads(json.dumps(doc))).json()
        self.assertEqual(loaded, doc)
        original = Path('assets/dispatch.bpmn').read_bytes()
        self.assertEqual(self.client.get('/assets/dispatch.bpmn').content, original)
        page = self.client.get('/process')
        self.assertEqual(page.status_code, 200)
        self.assertIn('viewer.importXML', page.text)

    def test_served_build_is_reachable_and_asset_namespace_separate(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Car Order', response.text)
        self.assertIn('/web-assets/', response.text)
        self.assertEqual(self.client.get('/api/unknown').status_code, 404)
