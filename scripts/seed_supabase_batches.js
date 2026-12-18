/**
 * Seed/refresh the Supabase `batches` table from the local inventory snapshot.
 *
 * Keeps parity with src/engine/rule_engine.py:
 * - dates are calendar dates (no UTC shifting)
 * - days_to_expiry is derived from expiry_date
 * - discount_percent is 0.00–100.00 (NUMERIC(5,2)), 100.0 = 100% donation
 * - expired lots (DTE < 0) become Disposal, never Donation/Normal Sale
 * - respects ML early-warning overrides & the 30% store donation quota cap
 * - never deletes existing cloud rows unless --prune is explicitly passed
 *
 * Usage:
 *   node scripts/seed_supabase_batches.js
 *   node scripts/seed_supabase_batches.js --dry-run
 *   node scripts/seed_supabase_batches.js --prune
 */
const fs = require('fs');
const path = require('path');

function getEnvKey(key) {
  for (const file of ['.env', 'frontend/.env']) {
    try {
      const envPath = path.resolve(__dirname, '..', file);
      if (!fs.existsSync(envPath)) continue;
      const match = fs.readFileSync(envPath, 'utf8').match(new RegExp(`^${key}=(.*)$`, 'm'));
      if (match && match[1].trim()) return match[1].trim();
    } catch (_) {}
  }
  return '';
}

const DRY_RUN = process.argv.includes('--dry-run');
const PRUNE = process.argv.includes('--prune');

const SUPABASE_URL = process.env.SUPABASE_URL || process.env.VITE_SUPABASE_URL || getEnvKey('SUPABASE_URL') || getEnvKey('VITE_SUPABASE_URL');
const SECRET_KEY = process.env.SUPABASE_SERVICE_ROLE_KEY || getEnvKey('SUPABASE_SERVICE_ROLE_KEY');

if (!DRY_RUN && (!SUPABASE_URL || !SECRET_KEY)) {
  console.error('Missing SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY');
  process.exit(1);
}

const MASTER_PATH = path.resolve(__dirname, '../data/processed/inventory_master.json');
const rows = JSON.parse(fs.readFileSync(MASTER_PATH, 'utf8'));

function todayLocal() {
  const d = new Date();
  return new Date(d.getFullYear(), d.getMonth(), d.getDate());
}

function parseDate(value, fallbackOffsetDays) {
  if (value) {
    const s = String(value).trim();
    let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
    if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    m = s.match(/^([A-Za-z]{3,})\s+(\d{1,2}),?\s+(\d{4})$/);
    if (m) {
      const d = new Date(`${m[1]} ${m[2]}, ${m[3]}`);
      if (!isNaN(d)) return new Date(d.getFullYear(), d.getMonth(), d.getDate());
    }
    const d = new Date(s);
    if (!isNaN(d)) return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }
  const d = todayLocal();
  d.setDate(d.getDate() + fallbackOffsetDays);
  return d;
}

function iso(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function dteFrom(expiryIso) {
  const [y, m, d] = expiryIso.split('-').map(Number);
  return Math.round((new Date(y, m - 1, d) - todayLocal()) / 86400000);
}

const DONATION_QUOTA_CAP = 0.30;
const MARKDOWN_AGGRESSIVE = 0.50;
const MARKDOWN_TIERS = { 3: 0.15, 2: 0.25, 1: 0.40 };
const ML_OVERRIDE_DISCOUNTS = { HIGH: 0.25, MODERATE: 0.15 };

function normalizeRiskLabel(raw) {
  if (raw == null) return null;
  const s = String(raw).trim().toUpperCase();
  if (!s || s === 'NONE' || s === 'NAN' || s === 'NULL') return null;
  if (s.includes('HIGH') || s.includes('CRITICAL')) return 'HIGH';
  if (s.includes('MODERATE') || s === 'MED' || s.startsWith('MED ')) return 'MODERATE';
  if (s.includes('LOW')) return 'LOW';
  return null;
}

// Pre-compute store-level surplus totals and FEFO order so 30% donation cap matches rule_engine.py
const prepared = rows.map(b => {
  const expiryIso = iso(parseDate(b.expiry_date, 5));
  const receivedIso = iso(parseDate(b.date_received, -7));
  const dte = dteFrom(expiryIso);
  const qty = Number(b.quantity) || 0;
  const price = parseFloat(b.unit_price_myr) || 5.0;
  const storeId = b.store_id || 'MY-KL-001';
  const normRisk = normalizeRiskLabel(b.risk_label);
  const dailyDemand = Math.max(1.0, (Number(b.reorder_quantity) || 10) / 7.0);
  const demand3d = b.demand_forecast_3d != null ? Number(b.demand_forecast_3d) : dailyDemand * 3.0;
  const isSurplus = dte >= 0 && (dte <= 3 || qty > demand3d);
  return { b, expiryIso, receivedIso, dte, qty, price, storeId, normRisk, isSurplus };
});

const totalSurplusByStore = {};
for (const item of prepared) {
  if (item.isSurplus) {
    totalSurplusByStore[item.storeId] = (totalSurplusByStore[item.storeId] || 0) + item.qty;
  }
}

// Process in FEFO order (lowest DTE first) for cumulative donation tracking
prepared.sort((a, b) => a.dte - b.dte);
const donatedByStore = {};

const payload = prepared.map(({ b, expiryIso, receivedIso, dte, qty, price, storeId, normRisk }) => {
  const totalSurplus = totalSurplusByStore[storeId] || 0;
  const donatedSoFar = donatedByStore[storeId] || 0;

  let riskLabel, route, discountFrac, channel, moralHazard = false;
  if (dte < 0) {
    riskLabel = 'HIGH'; route = 'Disposal'; discountFrac = 0; channel = 'waste_compost';
  } else if (dte <= 1) {
    riskLabel = normRisk || 'HIGH';
    const quotaOk = totalSurplus <= 0 || (donatedSoFar + qty) <= totalSurplus * DONATION_QUOTA_CAP;
    if (quotaOk) {
      route = 'Donation'; discountFrac = 1.0; channel = 'closed_ngo';
      donatedByStore[storeId] = donatedSoFar + qty;
    } else {
      route = 'Dynamic Markdown'; discountFrac = MARKDOWN_AGGRESSIVE; channel = 'retail';
      moralHazard = true;
    }
  } else if (dte <= 3) {
    riskLabel = normRisk || 'MODERATE';
    route = 'Dynamic Markdown';
    discountFrac = MARKDOWN_TIERS[dte] || 0.15;
    channel = 'retail';
  } else if (normRisk && ML_OVERRIDE_DISCOUNTS[normRisk]) {
    riskLabel = normRisk;
    route = 'Dynamic Markdown';
    discountFrac = ML_OVERRIDE_DISCOUNTS[normRisk];
    channel = 'retail';
  } else {
    riskLabel = normRisk || 'LOW';
    route = 'Normal Sale';
    discountFrac = 0;
    channel = 'retail';
  }

  // Store 0.00–100.00 to match batches.discount_percent NUMERIC(5,2) and rule_engine.py.
  const discountPct = Math.round(discountFrac * 10000) / 100;
  const discountedPrice = route === 'Donation' || route === 'Disposal'
    ? 0
    : (discountFrac > 0 ? Math.round(price * (1 - discountFrac) * 100) / 100 : Math.round(price * 100) / 100);
  const expectedValue = route === 'Donation' || route === 'Disposal' ? 0 : Math.round(qty * discountedPrice * 100) / 100;
  const digits = String(b.lot_id).replace(/\D/g, '') || '1000';

  return {
    batch_id: b.lot_id,
    product_id: b.product_id || `PRD-${digits}`,
    product_name: b.product_name,
    category: b.category || 'Produce',
    canonical_category: b.canonical_category || b.category || 'Produce',
    quantity: qty,
    uom: b.uom || 'units',
    expiry_date: expiryIso,
    date_received: receivedIso,
    shelf_life_days: Number(b.shelf_life_days) || Math.max(1, dte + 7),
    days_to_expiry: dte,
    turnover_ratio: parseFloat(b.turnover_ratio) || 1.5,
    stock_pressure: parseFloat(b.stock_pressure) || 1.0,
    reorder_level: Number(b.reorder_level) || 15,
    unit_price_myr: price,
    store_id: storeId,
    risk_label: riskLabel,
    recommended_route: route,
    discount_percent: discountPct,
    discounted_price_myr: discountedPrice,
    expected_value_myr: expectedValue,
    channel,
    moral_hazard_flag: moralHazard,
    updated_at: new Date().toISOString(),
  };
});

const headers = {
  apikey: SECRET_KEY,
  Authorization: `Bearer ${SECRET_KEY}`,
  'Content-Type': 'application/json',
};

async function getExistingIds() {
  const res = await fetch(`${SUPABASE_URL}/rest/v1/batches?select=batch_id`, { headers });
  if (!res.ok) return [];
  const data = await res.json();
  return data.map(r => r.batch_id);
}

async function main() {
  if (DRY_RUN) {
    const routes = payload.reduce((acc, p) => { acc[p.recommended_route] = (acc[p.recommended_route] || 0) + 1; return acc; }, {});
    const discounts = [...new Set(payload.map(p => p.discount_percent))].sort((a, b) => a - b);
    console.log(`[DRY-RUN] Prepared ${payload.length} batches (prune=${PRUNE}). Routes:`, routes, 'Discounts:', discounts);
    return;
  }

  if (PRUNE) {
    const localIds = new Set(payload.map(p => p.batch_id));
    const existing = await getExistingIds();
    const stale = existing.filter(id => !localIds.has(id));

    if (stale.length) {
      const inList = stale.map(id => `"${id}"`).join(',');
      const del = await fetch(`${SUPABASE_URL}/rest/v1/batches?batch_id=in.(${encodeURIComponent(inList)})`, {
        method: 'DELETE', headers,
      });
      console.log(del.ok ? `Removed ${stale.length} stale cloud batch(es).` : `Stale delete failed: ${del.status}`);
    }
  }

  const res = await fetch(`${SUPABASE_URL}/rest/v1/batches`, {
    method: 'POST',
    headers: { ...headers, Prefer: 'resolution=merge-duplicates,return=minimal' },
    body: JSON.stringify(payload),
  });

  if (res.ok || res.status === 201 || res.status === 204) {
    const counts = payload.reduce((acc, p) => { acc[p.risk_label] = (acc[p.risk_label] || 0) + 1; return acc; }, {});
    console.log(`SUCCESS: upserted ${payload.length} batches. Risk mix:`, counts);
  } else {
    console.error(`FAILED (${res.status}):`, await res.text());
    process.exit(1);
  }
}

main().catch(err => { console.error(err); process.exit(1); });
