import { test, expect } from '@playwright/test';

const BACKEND = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8000';

/**
 * Backend contract + data-integrity checks.
 * These run against the FastAPI service on :8000 (the same data source the
 * Vite middleware mirrors).
 */
test.describe('FastAPI backend contract', () => {
  test('batch list is well-formed and FEFO-sorted', async ({ request }) => {
    const res = await request.get(`${BACKEND}/api/batches`);
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    expect(Array.isArray(batches)).toBeTruthy();
    expect(batches.length).toBeGreaterThan(0);

    for (const batch of batches.slice(0, 10)) {
      expect(batch.batch_id || batch.lot_id).toBeTruthy();
      expect(batch.food_name || batch.product_name || batch.product).toBeTruthy();
      expect(Number.isFinite(Number(batch.days_to_expiry))).toBeTruthy();
      expect(batch.expiryDate || batch.expiry_date).toMatch(/^\d{4}-\d{2}-\d{2}$/);
      // The aliased product fields must agree with the canonical field.
      expect(batch.product || batch.food_name).toBe(batch.food_name || batch.product_name || batch.product);
    }
  });

  test('dashboard summary matches live batch data', async ({ request }) => {
    const [summaryRes, batchesRes] = await Promise.all([
      request.get(`${BACKEND}/api/dashboard/summary`),
      request.get(`${BACKEND}/api/batches`),
    ]);
    expect(summaryRes.ok()).toBeTruthy();
    expect(batchesRes.ok()).toBeTruthy();

    const summary = await summaryRes.json();
    const body = await batchesRes.json();
    const batches = (Array.isArray(body) ? body : body.batches)
      .filter((b: any) => Number(b.quantity) > 0);

    expect(summary.total_batches).toBe(batches.length);

    const dte = (b: any) => Number(b.days_to_expiry);
    const expired = batches.filter((b: any) => dte(b) < 0);
    const donation = batches.filter((b: any) => dte(b) >= 0 && dte(b) <= 1);
    const markdown = batches.filter((b: any) => dte(b) > 1 && dte(b) <= 3);
    const normal = batches.filter((b: any) => dte(b) > 3);

    // Critical = expired (disposal) + imminent expiry (donation).
    expect(summary.critical_batches).toBe(expired.length + donation.length);
    expect(summary.donation_batches).toBe(donation.length);
    expect(summary.markdown_batches).toBe(markdown.length);
    expect(summary.normal_sale_batches).toBe(normal.length);
    expect(
      summary.critical_batches + summary.markdown_batches + summary.normal_sale_batches
    ).toBe(batches.length);
  });

  test('expired lots are never marked donation/normal sale', async ({ request }) => {
    const res = await request.get(`${BACKEND}/api/batches`);
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    const expired = batches.filter((b: any) => Number(b.days_to_expiry) < 0);
    expect(expired.length).toBeGreaterThan(0);
    for (const batch of expired) {
      expect(batch.status).toBe('Expired');
      expect(batch.risk_tier).toBe('expired');
      expect(batch.risk_label).toBe('Expired');
      expect(batch.riskType).toBe('expired');
    }
  });

  test('forecast rejects invalid store and limit', async ({ request }) => {
    const badStore = await request.get(`${BACKEND}/api/forecast/products?store_nbr=0&limit=10`);
    expect(badStore.status()).toBe(400);

    const badLimit = await request.get(`${BACKEND}/api/forecast/products?store_nbr=1&limit=-1`);
    expect(badLimit.status()).toBe(400);

    const badStoreRoute = await request.get(`${BACKEND}/api/forecast/store/0`);
    expect(badStoreRoute.status()).toBe(400);

    const badHorizon = await request.get(`${BACKEND}/api/forecast/horizon/0`);
    expect(badHorizon.status()).toBe(400);

    const ok = await request.get(`${BACKEND}/api/forecast/products?store_nbr=1&limit=5`);
    expect(ok.ok()).toBeTruthy();
    const forecast = await ok.json();
    expect(forecast.status).toBe('success');
    expect(forecast.total_products).toBe(5);
  });

  test('receivers and dispatch route endpoints respond with real data', async ({ request }) => {
    const receivers = await request.get(`${BACKEND}/api/receivers`);
    expect(receivers.ok()).toBeTruthy();
    const rbody = await receivers.json();
    const list = Array.isArray(rbody) ? rbody : rbody.receivers;
    expect(Array.isArray(list)).toBeTruthy();
    expect(list.length).toBeGreaterThan(0);
    for (const rec of list) {
      expect(rec.name).toBeTruthy();
      expect(Number(rec.lat)).toBeGreaterThan(-90);
      expect(Number(rec.lng)).toBeGreaterThan(-180);
    }

    // At least one receiver must advertise cold-chain capability (Dairy/Meat
    // donation otherwise silently routes chilled food to an ambient facility).
    expect(list.some((r: any) => r.cold_storage)).toBeTruthy();
  });

  test('expired batches are blocked from food-bank dispatch', async ({ request }) => {
    const res = await request.get(`${BACKEND}/api/batches`);
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    const expired = batches.find((b: any) => Number(b.days_to_expiry) < 0);
    expect(expired).toBeTruthy();

    const route = await request.get(`${BACKEND}/api/dispatch-route/${expired.batch_id}`);
    expect(route.status()).toBe(409);
    const detail = await route.json();
    expect(String(detail.detail || '')).toMatch(/expired/i);
  });

  test('cold-chain cargo is routed to a cold-storage receiver', async ({ request }) => {
    const res = await request.get(`${BACKEND}/api/batches`);
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    const coldBatch = batches.find((b: any) =>
      Number(b.days_to_expiry) >= 1 &&
      ['Dairy', 'Meat', 'Seafood', 'Prepared Food'].includes(b.category)
    );
    if (!coldBatch) return;

    const route = await request.get(`${BACKEND}/api/dispatch-route/${coldBatch.batch_id}`);
    expect(route.ok()).toBeTruthy();
    const data = await route.json();
    expect(data.cargo_specs.cold_chain_required).toBeTruthy();
    expect(data.destination.cold_storage).toBeTruthy();
  });
});

test.describe('Vite middleware API parity', () => {
  test('local API matches backend batch count and dates', async ({ request }) => {
    const [localRes, backendRes] = await Promise.all([
      request.get('/api/batches'),
      request.get(`${BACKEND}/api/batches`),
    ]);
    expect(localRes.ok()).toBeTruthy();
    expect(backendRes.ok()).toBeTruthy();

    const localBody = await localRes.json();
    const local = Array.isArray(localBody) ? localBody : localBody.batches;
    const backendBody = await backendRes.json();
    const backend = Array.isArray(backendBody) ? backendBody : backendBody.batches;

    expect(local.length).toBe(backend.length);
    const localIds = new Set(local.map(b => b.id || b.lot_id));
    for (const batch of backend) {
      expect(localIds.has(batch.batch_id || batch.lot_id)).toBeTruthy();
    }
  });

  test('local forecast endpoint validates input', async ({ request }) => {
    const bad = await request.get('/api/forecast/products?store_nbr=0&limit=10');
    expect(bad.status()).toBe(400);
    const ok = await request.get('/api/forecast/products?store_nbr=1&limit=5');
    expect(ok.ok()).toBeTruthy();
  });
});
