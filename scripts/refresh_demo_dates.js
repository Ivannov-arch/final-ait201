/**
 * Refresh demo inventory dates to a rolling window around today so the app
 * shows a realistic mix of expired / near-expiry / healthy lots.
 *
 * Also removes leftover test/exploratory batches and recomputes the derived
 * fields (days_to_expiry, shelf_life_days, risk tier/label) from the dates.
 *
 * Usage:  node scripts/refresh_demo_dates.js
 */
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const JSON_PATH = path.join(ROOT, 'data/processed/inventory_master.json');
const CSV_PATH = path.join(ROOT, 'data/processed/inventory_master.csv');

const COLUMNS = [
  'lot_id', 'product_name', 'category', 'quantity', 'uom', 'unit_price_myr',
  'cost_price_myr', 'expiry_date', 'days_to_expiry', 'shelf_life_days',
  'date_received', 'is_promoted', 'reorder_level', 'reorder_quantity',
  'turnover_ratio', 'stock_pressure', 'risk_tier', 'risk_label',
  'supplier_name', 'warehouse_location', 'store_id', 'status'
];

// Rows created while exploring/testing must never ship as demo data.
const TEST_ID = /^(LOT-(900[0-9]|1844|TEST)|CAN-TEST)/i;
const TEST_NAME = /playwright|backend (safe|critical)|ioo/i;

function startOfToday() {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
}

function parseCalendarDate(value) {
  if (!value) return null;
  if (value instanceof Date) return new Date(value.getFullYear(), value.getMonth(), value.getDate());
  const s = String(value).trim();
  let m = s.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  m = s.match(/^([A-Za-z]{3,})\s+(\d{1,2}),?\s+(\d{4})$/);
  if (m) {
    const d = new Date(`${m[1]} ${m[2]}, ${m[3]}`);
    if (!isNaN(d)) return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  }
  const d = new Date(s);
  if (!isNaN(d)) return new Date(d.getFullYear(), d.getMonth(), d.getDate());
  return null;
}

function formatIso(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${y}-${m}-${day}`;
}

function addDays(d, n) {
  const r = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  r.setDate(r.getDate() + n);
  return r;
}

function daysBetween(a, b) {
  return Math.round((b.getTime() - a.getTime()) / 86400000);
}

function riskFor(dte) {
  if (dte < 0) return { tier: 'expired', label: 'Expired' };
  if (dte <= 2) return { tier: 'high', label: 'High Risk' };
  if (dte <= 5) return { tier: 'med', label: 'Moderate Risk' };
  return { tier: 'low', label: 'Low Risk' };
}

const today = startOfToday();
const raw = JSON.parse(fs.readFileSync(JSON_PATH, 'utf8'));
const rows = Array.isArray(raw) ? raw : (raw.batches || raw.data || []);

const clean = rows.filter(b => {
  const id = String(b.lot_id || b.batch_id || '');
  const name = String(b.product_name || '');
  return !TEST_ID.test(id) && !TEST_NAME.test(name);
});

const parsed = clean.map(b => ({
  ...b,
  _expiry: parseCalendarDate(b.expiry_date),
  _received: parseCalendarDate(b.date_received)
}));

const validExpiries = parsed.map(p => p._expiry).filter(Boolean);
if (!validExpiries.length) throw new Error('No valid expiry dates found');
const minExpiry = new Date(Math.min(...validExpiries.map(d => d.getTime())));
// Earliest lot expires yesterday: a small, realistic expired/disposal cohort.
const deltaDays = daysBetween(minExpiry, addDays(today, -1));

const refreshed = parsed.map(p => {
  const expiry = p._expiry ? addDays(p._expiry, deltaDays) : addDays(today, 7);
  let received = p._received ? addDays(p._received, deltaDays) : addDays(expiry, -7);
  if (received > expiry) received = addDays(expiry, -7);
  const dte = daysBetween(today, expiry);
  const shelfLife = Math.max(1, daysBetween(received, expiry));
  const risk = riskFor(dte);
  const quantity = Number(p.quantity) || 0;
  const reorderLevel = Number(p.reorder_level) || 0;
  return {
    ...p,
    expiry_date: formatIso(expiry),
    date_received: formatIso(received),
    days_to_expiry: dte,
    shelf_life_days: shelfLife,
    turnover_ratio: p.turnover_ratio,
    stock_pressure: reorderLevel > 0 ? (quantity / reorderLevel).toFixed(2) : p.stock_pressure,
    risk_tier: risk.tier,
    risk_label: risk.label,
    status: dte < 0 ? 'Expired' : 'Active',
    _expiry: undefined,
    _received: undefined
  };
});

refreshed.sort((a, b) => a.expiry_date.localeCompare(b.expiry_date));

// JSON: preserve the original outer shape.
if (Array.isArray(raw)) {
  fs.writeFileSync(JSON_PATH, JSON.stringify(refreshed, null, 2) + '\n');
} else {
  const key = raw.batches ? 'batches' : 'data';
  fs.writeFileSync(JSON_PATH, JSON.stringify({ ...raw, [key]: refreshed }, null, 2) + '\n');
}

function csvCell(v) {
  if (v === null || v === undefined) return '';
  const s = String(v);
  return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

const csv = [COLUMNS.join(',')]
  .concat(refreshed.map(r => COLUMNS.map(c => csvCell(r[c])).join(',')))
  .join('\n') + '\n';
fs.writeFileSync(CSV_PATH, csv);

const counts = refreshed.reduce((acc, r) => {
  acc[r.risk_tier] = (acc[r.risk_tier] || 0) + 1;
  return acc;
}, {});
console.log(`Refreshed ${refreshed.length} batches (shift ${deltaDays >= 0 ? '+' : ''}${deltaDays} days).`);
console.log('Expiry window:', refreshed[0].expiry_date, '→', refreshed[refreshed.length - 1].expiry_date);
console.log('Risk mix:', counts);
console.log(`Removed ${rows.length - clean.length} test batch(es).`);
