# Panduan Akses Database Supabase Cloud — FreshGuard

Dokumen ini berisi panduan lengkap untuk mengakses, mengelola, dan menghubungkan aplikasi ke database **Supabase Cloud PostgreSQL** pada proyek **FreshGuard (Dynamic Food Clearing House)**.

---

## 1. Informasi Proyek & Kredensial

| Parameter | Nilai Konfigurasi | Keterangan |
|---|---|---|
| **Project Name** | `Applied Machine Learning` | Proyek resmi Supabase tim |
| **Project URL** | Diset di `.env` (`SUPABASE_URL` / `VITE_SUPABASE_URL`) | Endpoint REST API & WebSocket proyek aktif |
| **Publishable Key (Anon)** | Diset di `.env` (`SUPABASE_ANON_KEY` / `VITE_SUPABASE_ANON_KEY`) | Aman untuk frontend browser (Read-only via RLS) |
| **Secret Key (Service Role)** | Diset di `.env` (`SUPABASE_SERVICE_ROLE_KEY`) | Digunakan oleh server/backend & ingestion (Bypass RLS) |

> ⚠️ **Penting:** Semua URL dan kunci akses disimpan di file `.env` root (lihat `.env.example`) dan **tidak boleh di-commit ke repositori Git**.

---

## 2. Cara Mengakses via Supabase Web Dashboard (GUI)

Jika Anda ingin melihat isi tabel secara visual atau mengeksekusi query melalui browser:

1. Buka browser dan kunjungi: [https://supabase.com/dashboard](https://supabase.com/dashboard)
2. Masuk menggunakan akun Supabase Anda.
3. Pilih proyek **`Applied Machine Learning`** (`sccsbjlmpxjligwckqpp`).

### A. Melihat Isi Data Tabel (Table Editor)
* Pada **sidebar hitam sebelah kiri**, klik ikon **Table Editor** (ikon tabel grid/spreadsheet, urutan ke-2 dari atas di bawah ikon Home 🏠).
* Pilih nama tabel di bawah schema `public`:
  * **`batches`**: Seluruh inventaris produk retail, sisa hari kedaluwarsa (DTE), status stok, harga, dan rekomendasi rute FEFO.
  * **`receivers`**: Daftar lembaga penerima donasi pangan (Food Bank & NGO) terverifikasi di kawasan Lembah Klang beserta koordinat spasialnya.
  * **`simulation_events`**: Rekaman log transaksi kasir (POS), mutasi stok keluar, dan audit trail operasional toko.
  * **`dispatch_log`**: Log pengiriman donasi dan rute armada OSRM.

### B. Menjalankan Query SQL (SQL Editor)
* Pada sidebar kiri, klik ikon **SQL Editor** (ikon terminal `>_`, urutan ke-3 dari atas).
* Klik tombol **"+ New query"** dan masukkan query SQL yang ingin dijalankan:

```sql
-- 1. Melihat 10 batch dengan risiko kadaluarsa tertinggi (FEFO)
SELECT batch_id, product_name, quantity, uom, days_to_expiry, risk_label, recommended_route
FROM batches
ORDER BY days_to_expiry ASC
LIMIT 10;

-- 2. Melihat seluruh batch yang dialokasikan untuk Donasi Food Bank
SELECT batch_id, product_name, quantity, uom, days_to_expiry, unit_price_myr
FROM batches
WHERE recommended_route = 'Donation' OR days_to_expiry <= 1;

-- 3. Melihat ringkasan KPI agregat via view
SELECT * FROM v_dashboard_summary;
```
* Klik tombol **Run** (atau tekan `Ctrl + Enter`) untuk melihat hasilnya.

---

## 3. Cara Mengakses via Kode Pemrograman

### A. JavaScript / React Frontend (`@supabase/supabase-js`)

Gunakan client Supabase yang telah dikonfigurasi di file `frontend/src/services/supabase.js`:

```javascript
import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY

export const supabase = createClient(supabaseUrl, supabaseAnonKey)

// Contoh membaca data stok aktif
export async function getActiveBatches() {
  const { data, error } = await supabase
    .from('batches')
    .select('*')
    .gt('quantity', 0)
    .order('days_to_expiry', { ascending: true })

  if (error) {
    console.error('Gagal mengambil data:', error.message)
    return []
  }
  return data
}
```

---

### B. Node.js Backend / REST API (Menggunakan Secret Key)

Untuk operasi penulisan (*Insert / Update / Delete*), panggil endpoint PostgREST Supabase menggunakan `Secret Key`:

```javascript
const SUPABASE_URL = process.env.SUPABASE_URL || process.env.VITE_SUPABASE_URL
const SECRET_KEY   = process.env.SUPABASE_SERVICE_ROLE_KEY // Tersimpan di .env

const headers = {
  'apikey': SECRET_KEY,
  'Authorization': `Bearer ${SECRET_KEY}`,
  'Content-Type': 'application/json'
}

// 1. Tambah atau Perbarui Batch (Upsert)
async function upsertBatch(batchData) {
  const res = await fetch(`${SUPABASE_URL}/rest/v1/batches`, {
    method: 'POST',
    headers: { ...headers, 'Prefer': 'resolution=merge-duplicates' },
    body: JSON.stringify([batchData])
  })
  return res.status === 201
}

// 2. Potong / Update Kuantitas Stok
async function updateBatchQty(batchId, newQty) {
  const res = await fetch(`${SUPABASE_URL}/rest/v1/batches?batch_id=eq.${encodeURIComponent(batchId)}`, {
    method: 'PATCH',
    headers,
    body: JSON.stringify({ quantity: newQty })
  })
  return res.ok
}

// 3. Hapus Batch
async function deleteBatch(batchId) {
  const res = await fetch(`${SUPABASE_URL}/rest/v1/batches?batch_id=eq.${encodeURIComponent(batchId)}`, {
    method: 'DELETE',
    headers
  })
  return res.ok
}
```

---

### C. Python (FastAPI / Data Science)

Menggunakan modul `requests` atau library `supabase`:

```python
import os
import requests

SUPABASE_URL = os.getenv("SUPABASE_URL") or os.getenv("VITE_SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") # Ambil dari environment / .env

headers = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json"
}

# Ambil data seluruh batch untuk model ML
response = requests.get(f"{SUPABASE_URL}/rest/v1/batches?select=*", headers=headers)
batches = response.json()
print(f"Total batch terambil: {len(batches)}")
```

---

## 4. Struktur Skema Database Utama

### 1. Tabel `batches`
Menyimpan seluruh data lot inventaris produk supermarket (sumber utama: `lots_routed.csv` via `src/ingest/upload_batches.py`).
* `batch_id` (VARCHAR PK) — Nomor lot standar (contoh: `LOT-1000`, `LOT-1061`).
* `product_id` (VARCHAR), `product_name` (VARCHAR) — SKU & nama produk retail.
* `category`, `canonical_category` (VARCHAR) — Kategori komoditas (`Produce`, `Dairy`, `Bakery`, dll).
* `quantity` (NUMERIC) & `uom` (VARCHAR) — Jumlah stok tersisa & satuan (`kg`, `pack`, `unit`).
* `expiry_date` (DATE) & `days_to_expiry` (INT) — Tanggal kedaluwarsa & sisa hari ($DTE$).
* `unit_price_myr` (NUMERIC) — Harga jual standar dalam MYR.
* `risk_label` (VARCHAR) — Label klasifikasi risiko (`LOW`, `MODERATE`, `HIGH`).
* `recommended_route` (VARCHAR) — Rute FEFO (`Normal Sale`, `Dynamic Markdown`, `Donation`, `Disposal`).
* `discount_percent` (NUMERIC(5, 2)) — Persentase diskon **`0.00–100.00`** (contoh: `15.00`, `25.00`, `100.00` untuk donasi).
* `discounted_price_myr`, `expected_value_myr`, `channel`, `moral_hazard_flag` — Output keputusan rule engine.
* Kolom Fase 2: `waste_risk_score`, `receiver_id`, `market_price_myr`, `demand_forecast_3d`.

### 2. Tabel `simulation_events`
Rekaman event real-time yang mencatat seluruh alur barang (`received`, `active_fefo`, `markdown`, `dispatched`, `wasted`, `sale`).
* `event_id` (VARCHAR PK) — ID event unik.
* `batch_id` (VARCHAR FK) — Referensi `batches(batch_id)`.
* `store_id` (VARCHAR), `event_type` (VARCHAR), `timestamp` (TIMESTAMPTZ NOT NULL DEFAULT NOW()), `quantity` (NUMERIC), `metadata` (JSONB).

### 3. Tabel `receivers`
Daftar 20 mitra penerima donasi surplus pangan di Lembah Klang (`REC-01`–`REC-20` di `database/seed_receivers.sql`).
* `receiver_id` (VARCHAR PK) — ID lembaga (`REC-01` s/d `REC-20`).
* `name`, `type`, `address` — Identitas dan alamat mitra (`food_bank`, `soup_kitchen`, `shelter`, `ngo`, `compost_facility`).
* `lat`, `lng` (NUMERIC) — Titik koordinat GPS untuk rute OSRM.
* `capacity`, `current_occupancy`, `acceptance_rate` (NUMERIC) — Kapasitas harian (kg) & utilisasi.
* `cold_storage` (BOOLEAN) & `contact` (VARCHAR) — Dukungan rantai dingin & nomor kontak.
* `accepted_categories` (TEXT[]) & `is_active` (BOOLEAN).

### 4. Tabel `dispatch_log`
Jejak audit pengiriman donasi / logistik ke mitra penerima.
* `dispatch_id` (VARCHAR PK), `batch_id` (FK → `batches`), `receiver_id` (FK → `receivers`), `store_id` (VARCHAR).
* `distance_km`, `eta_hours`, `pickup_time`, `geometry_geojson` (JSONB).
* `status` (VARCHAR) — `'dispatched'`, `'SCHEDULED'`, `'IN_TRANSIT'`, `'DELIVERED'`, `'CANCELLED'`.

### 5. Tabel `cluster_results`
Hasil segmentasi K-Means per toko / kategori produk (`result_id`, `entity_type`, `entity_id`, `cluster_label`, `waste_rate`, `velocity`, `run_date`).

### 6. View `v_dashboard_summary`
Ringkasan KPI agregat untuk dashboard (`total_batches`, `total_inventory_qty`, `total_inventory_value_myr`, `critical_batches`, `at_risk_value_myr`, `normal_sale_batches`, `markdown_batches`, `donation_batches`, `salvaged_kg`, `moral_hazard_redirects`).

---

## 5. Keamanan & Row Level Security (RLS)

* **Hak Akses Publik (`anon`):** Dibatasi hanya untuk perintah `SELECT` pada tabel yang aktif. Ini melindungi database dari manipulasi data langsung melalui inspect element browser pengguna luar.
* **Hak Akses Server (`service_role`):** Mengizinkan eksekusi penuh `INSERT`, `UPDATE`, dan `DELETE`. Digunakan secara eksklusif oleh API middleware Vite lokal dan backend Python.

---

## 6. Pertanyaan Umum & Troubleshooting (FAQ)

### Mengapa batch yang ditambahkan di web sempat tidak terdeteksi?
Web app FreshGuard menggunakan arsitektur *Two-Way Sync*. Saat batch baru ditambahkan lewat dashboard web, data otomatis dikirim ke backend middleware yang menyimpan data tersebut secara paralel ke file lokal dan ke Supabase Cloud menggunakan *Secret Key*. Pastikan server Vite (`npm run dev`) sedang aktif saat melakukan pengujian agar sinkronisasi cloud berjalan lancar.

### Di mana file SQL inisialisasi & loader data disimpan?
Skrip DDL, migrasi, dan ingestion tersedia di repositori:
* [`database/schema.sql`](schema.sql) — Struktur tabel, RLS policy, index, dan view.
* [`database/migrate_person4_critical.sql`](migrate_person4_critical.sql) — Migrasi idempoten untuk DB yang sudah dibuat (`NUMERIC(5, 2)`, `cold_storage`, `contact`, `DEFAULT NOW()`).
* [`database/seed_receivers.sql`](seed_receivers.sql) — Data awal 20 mitra food bank (`REC-01`–`REC-20`).
* [`src/ingest/upload_batches.py`](../src/ingest/upload_batches.py) — Skrip Python kanonik untuk upload 990 batch (`lots_routed.csv`), `simulation_events.csv`, dan `dispatch_log.csv` (mendukung `--dry-run` dan `--refresh-dates`).
