import test from 'node:test'
import assert from 'node:assert/strict'
import { alongRoute, driverPosition, eventIndexAt, scenarioError, visibleState } from './simulation'
import type { Catalog, Result, Route, Scenario } from './types'

const route: Route = { id: 'r', from_id: 'd1', to_id: 'p1', distance_m: 2000, duration_s: 100,
  geometry: { type: 'LineString', coordinates: [[106, 10], [106.01, 10], [106.01, 10.01]] },
  source: { provider: 'fixture', url: '', retrieved_at: '' } }
const scenario: Scenario = { version: 1, id: 'custom', title: 'test', description: '', pickup_id: 'p1', destination_id: 'p2', required_vehicle: 'car', cancel_at_s: null, search_limit_s: 60, offer_limit_s: 20,
  candidates: [{ driver_id: 'A', origin_id: 'd1', km: 1, eta_s: 20, load: 0, online: true, idle: true, reachable: true, vehicle_type: 'car', reply_s: 10, travel_s: 100, accepts: true }] }
const catalog = { routes: [route], locations: [{ id: 'd1', lat: 10, lon: 106, kind: 'driver' }, { id: 'p1', lat: 10.01, lon: 106.01, kind: 'pickup' }, { id: 'p2', lat: 10.02, lon: 106.02, kind: 'pickup' }] } as Catalog
const result = { terminal_at_s: 110, outcome: 'picked_up', events: [
  { sequence: 1, at_s: 0, event: 'request_created', driver_id: null, offer_id: null },
  { sequence: 2, at_s: 0, event: 'decision', driver_id: null, offer_id: null },
  { sequence: 3, at_s: 0, event: 'offer_sent', driver_id: 'A', offer_id: 'offer-1' },
  { sequence: 4, at_s: 10, event: 'offer_accepted', driver_id: 'A', offer_id: 'offer-1' },
  { sequence: 5, at_s: 110, event: 'pickup', driver_id: 'A', offer_id: 'offer-1' },
  { sequence: 6, at_s: 110, event: 'terminal', driver_id: 'A', offer_id: null },
] } as Result

test('time seek preserves same-second processing order and zero timestamps', () => {
  assert.equal(eventIndexAt(result.events, 0), 2)
  assert.equal(eventIndexAt(result.events, 9), 2)
  assert.equal(eventIndexAt(result.events, 10), 3)
  assert.equal(eventIndexAt(result.events, 110), 5)
})
test('manual event cursor never reveals a future acceptance or outcome', () => {
  assert.equal(visibleState(result, 0).offer, null)
  assert.equal(visibleState(result, 2).offer?.driver_id, 'A')
  assert.equal(visibleState(result, 2).accepted, null)
  assert.equal(visibleState(result, 3).offer, null)
  assert.equal(visibleState(result, 3).terminal, false)
  assert.equal(visibleState(result, 5).terminal, true)
  assert.equal(visibleState(result, 1).accepted, null)
})
test('route interpolation clamps and follows bends, not a straight shortcut', () => {
  assert.deepEqual(alongRoute(route, -1), [10, 106])
  assert.deepEqual(alongRoute(route, 1), [10.01, 106.01])
  assert.deepEqual(alongRoute(route, 4), [10.01, 106.01])
  const quarter = alongRoute(route, .25)
  assert.equal(quarter[0], 10)
  assert.ok(quarter[1] > 106 && quarter[1] < 106.01)
})
test('vehicle stays still before acceptance and rewinding restores its origin', () => {
  assert.deepEqual(driverPosition(catalog, scenario, 'A', result, 2, 9), [10, 106])
  assert.notDeepEqual(driverPosition(catalog, scenario, 'A', result, 3, 60), [10, 106])
  assert.deepEqual(driverPosition(catalog, scenario, 'A', result, 5, 110), [10.01, 106.01])
  assert.deepEqual(driverPosition(catalog, scenario, 'A', result, 1, 0), [10, 106])
})
test('cancellation freezes vehicle at terminal time and zero travel reaches pickup', () => {
  const cancelled = { ...result, terminal_at_s: 30, outcome: 'cancelled_after_match', events: [...result.events.slice(0, 4), { sequence: 5, at_s: 30, event: 'terminal', driver_id: 'A', offer_id: null }] }
  assert.deepEqual(driverPosition(catalog, scenario, 'A', cancelled, 4, 999), alongRoute(route, .2))
  const zero = { ...scenario, candidates: [{ ...scenario.candidates[0], travel_s: 0 }] }
  assert.deepEqual(driverPosition(catalog, zero, 'A', result, 3, 10), [10.01, 106.01])
})
test('scenario editor validates duplicate IDs, deadlines, zero times and empty pool', () => {
  assert.equal(scenarioError(scenario, catalog), null)
  assert.match(scenarioError({ ...scenario, candidates: [...scenario.candidates, ...scenario.candidates] }, catalog)!, /trùng/)
  assert.match(scenarioError({ ...scenario, search_limit_s: 0 }, catalog)!, /nguyên dương/)
  assert.equal(scenarioError({ ...scenario, cancel_at_s: 0, candidates: [] }, catalog), null)
  assert.match(scenarioError({ ...scenario, destination_id: 'p1' }, catalog)!, /khác nhau/)
})
