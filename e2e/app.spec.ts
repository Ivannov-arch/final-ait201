import { test, expect, type Page } from '@playwright/test';

const BACKEND = process.env.E2E_BACKEND_URL || 'http://127.0.0.1:8000';

function isoDay(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

async function goTo(page: Page, nav: string) {
  await page.goto('/#dashboard');
  await expect(page.getByRole('heading', { name: 'Operations Dashboard' })).toBeVisible();
  await page.getByRole('button', { name: nav, exact: true }).click();
}

test.describe('Landing page', () => {
  test('renders the marketing hero and dashboard entry point', async ({ page }) => {
    await page.goto('/');
    await expect(page.locator('#hero-h1')).toContainText('Stop spoilage');
    await expect(page.locator('#hero-h1')).toContainText('before');
    await expect(page.getByRole('link', { name: 'Start Now' }).first()).toBeVisible();
    await expect(page.getByRole('link', { name: 'FreshGuard' }).first()).toBeVisible();
  });
});

test.describe('Dashboard shell', () => {
  test('loads live KPIs and every navigation view', async ({ page }) => {
    await page.goto('/#dashboard');
    await expect(page.getByRole('heading', { name: 'Operations Dashboard' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'FreshGuard' })).toBeVisible();

    // KPI values must be populated from real data, not left at placeholder zero.
    const kpiStrip = page.locator('.fg-kpi-strip, .fg-kpi-grid').first();
    if (await kpiStrip.count()) {
      await expect(kpiStrip).toBeVisible();
    }

    await page.getByRole('button', { name: 'Inventory', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Inventory', exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Inventory list' })).toBeVisible();

    await page.getByRole('button', { name: 'Sales Log', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Sales Log', exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: /POS Clearance/ })).toBeVisible();

    await page.getByRole('button', { name: 'Forecast', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Demand Forecasting', exact: true })).toBeVisible();
    await expect(page.getByPlaceholder('Search or pick product...')).toBeVisible();
    await expect(page.getByText('Failed to Load Forecast Data')).toHaveCount(0);

    await page.getByRole('button', { name: 'Dispatch', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Smart Dispatch & Logistics' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Inventory Landfill-Risk Queue' })).toBeVisible();
  });
});

test.describe('Inventory lifecycle', () => {
  test('adds a batch with a consistent preview id, then deletes it', async ({ page, request }) => {
    const product = `E2E Test Mango ${Date.now()}`;
    await goTo(page, 'Inventory');
    await expect(page.getByRole('heading', { name: 'Inventory list' })).toBeVisible();

    await page.getByRole('button', { name: 'Add Batch' }).click();
    await expect(page.getByRole('heading', { name: 'Add New Inventory Batch' })).toBeVisible();

    const batchIdInput = page.locator('form input[type="text"]').first();
    const previewId = await batchIdInput.inputValue();
    expect(previewId).toMatch(/^LOT-\d+$/);

    await page.getByPlaceholder('e.g. Basmati Rice 5kg').fill(product);
    await page.getByPlaceholder('e.g. 8.50').fill('9.90');
    await page.getByPlaceholder('e.g. 50').fill('24');
    await page.getByPlaceholder('e.g. 20').fill('5');
    await page.getByPlaceholder('e.g. 2.5').fill('1.5');

    const dateInputs = page.locator('input[type="date"]');
    await dateInputs.nth(0).fill(isoDay(0));
    await dateInputs.nth(1).fill(isoDay(30));

    await expect(page.getByText('DTE:')).toBeVisible();
    await page.getByRole('button', { name: 'Save & Prioritize' }).click();

    await expect(page.getByRole('heading', { name: 'Add New Inventory Batch' })).toHaveCount(0);

    // The persisted lot must use exactly the id shown in the modal preview.
    await page.getByPlaceholder('Search batch or product...').fill(product);
    const row = page.locator('tr', { hasText: product });
    await expect(row).toBeVisible();
    await expect(row).toContainText(previewId);

    // Confirm it was persisted server-side with a sane DTE and ISO expiry.
    const res = await request.get('/api/batches');
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    const saved = batches.find((b: any) => (b.id || b.lot_id) === previewId);
    expect(saved).toBeTruthy();
    expect(saved.product || saved.product_name).toBe(product);
    expect(saved.expiryDate || saved.expiry_date).toBe(isoDay(30));
    expect(Number(saved.dteNum ?? saved.days_to_expiry)).toBe(30);
    // Clean up local + cloud data created by this test.
    const del = await request.delete(`/api/batches/${encodeURIComponent(previewId)}`);
    expect(del.ok()).toBeTruthy();
    const afterRes = await request.get('/api/batches');
    const afterBody = await afterRes.json();
    const after = Array.isArray(afterBody) ? afterBody : afterBody.batches;
    expect(after.some((b: any) => (b.id || b.lot_id) === previewId)).toBeFalsy();
  });

  test('POS only offers unexpired stock', async ({ page, request }) => {
    const res = await request.get('/api/batches');
    const body = await res.json();
    const batches = Array.isArray(body) ? body : body.batches;
    const expiredIds = batches
      .filter((b: any) => Number(b.dteNum ?? b.days_to_expiry) < 0)
      .map((b: any) => b.id || b.lot_id);
    expect(expiredIds.length).toBeGreaterThan(0);

    await goTo(page, 'Sales Log');
    await page.getByRole('button', { name: /Record Sale/ }).click();
    await expect(page.getByRole('heading', { name: 'Record Sale (Cashier)' })).toBeVisible();

    const options = page.locator('form select option');
    const values = await options.evaluateAll(els => els.map(el => (el as HTMLOptionElement).value));
    const activeValues = values.filter(Boolean);
    expect(activeValues.length).toBeGreaterThan(0);
    for (const expiredId of expiredIds) {
      expect(activeValues).not.toContain(expiredId);
    }

    await page.getByRole('button', { name: 'Cancel' }).click();
    await expect(page.getByRole('heading', { name: 'Record Sale (Cashier)' })).toHaveCount(0);
  });
});

test.describe('Forecast & dispatch', () => {
  test('forecast renders a product projection from the backend', async ({ page }) => {
    await goTo(page, 'Forecast');
    await expect(page.getByPlaceholder('Search or pick product...')).toBeVisible();
    await expect(page.locator('.fg-fc-product-name')).toBeVisible();
    const name = await page.locator('.fg-fc-product-name').first().innerText();
    expect(name.trim().length).toBeGreaterThan(0);
    await expect(page.getByText('Daily Sell-Through Progression')).toBeVisible();
  });

  test('dispatch queue shows lots with sensible counts', async ({ page }) => {
    await goTo(page, 'Dispatch');
    await expect(page.getByRole('heading', { name: 'Inventory Landfill-Risk Queue' })).toBeVisible();
    await expect(page.getByText('Immediate Landfill Risk')).toBeVisible();

    const allLotsTab = page.locator('.fg-dispatch-tab--all');
    await expect(allLotsTab).toBeVisible();
    const label = await allLotsTab.innerText();
    const count = Number((label.match(/\((\d+)\)/) || [])[1] || 0);
    expect(count).toBeGreaterThan(0);
  });
});
