# Detection Object - Smart Tool Access

Sistem akses alat berbasis 3 kamera: wajah (Cam1), pinjam/kembali (Cam2), dan inventori ruangan (Cam3). Raspberry menjalankan Python, menyimpan event ke MySQL, dan (tahap berikutnya) mengirim perintah ke PLC.

## Ringkasan 3 kamera

| Kamera | Script | Fungsi |
|--------|--------|--------|
| Cam1 | `app/cam1_face.py` | Kenali wajah teknisi, buka sesi user |
| Cam2 | `app/cam2_borrow.py` | Deteksi alat yang ditunjuk, catat pinjam/kembali |
| Cam3 | `app/cam3_inventory.py` | Pantau alat di ruangan, alert hilang + escalate |

Shared logic ada di `app/shared_state.py` (konfigurasi kamera, YOLO, sesi, pinjaman, inventori missing, event log). TTS: `app/tts_util.py`.

### Struktur folder

| Folder | Isi |
|--------|-----|
| `app/` | Script Cam1–Cam3 + shared state + TTS |
| `models/` | `best.pt` (YOLO) |
| `dataset/` | `train` / `valid` / `test` + `data.yaml` |
| `data/face/` | Gallery wajah + `gallery_embeddings.npz` |
| `runtime/` | Capture alat/wajah, state, file TTS sementara |
| `archive/` | Data mentah / scratch (diabaikan git) |
| `docs/` | Dokumen proyek |
| `notebooks/` | Training / evaluasi |

---

## Jalankan kamera (Git Bash)

Pakai **Python 3.10** (`py -3.10`). MySQL XAMPP harus sudah nyala (port **3307**, DB `SFSmartMaintenanceDB`).

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8"

# Cek versi
py -3.10 -V

# Cam1 + Cam2 sekaligus
py -3.10 app/main_cams.py

# Atau tiap kamera di terminal Git Bash terpisah
py -3.10 app/cam1_face.py
py -3.10 app/cam2_borrow.py
py -3.10 app/cam3_inventory.py
```

Catatan:
- Cam3 jalankan di terminal sendiri (`main_cams.py` hanya Cam1 + Cam2).
- Pastikan `models/best.pt` ada dan index `CAM1` / `CAM2` / `CAM3` di `shared_state.py` sesuai hardware.
- Tombol Cam1: `C` clear sesi, `Q` keluar. Cam2/Cam3: `Q` keluar.

---

## Alur sistem keseluruhan

Urutan operasional: **Cam1 login → Cam2 pinjam/kembali → Cam3 pantau yang tidak dipinjam.**

```mermaid
flowchart LR
  Cam1["Cam1<br/>Kenali wajah"] -->|set_user| DB[(MySQL)]
  Cam2["Cam2<br/>Pinjam / Kembali"] -->|add / remove_borrowed| DB
  Cam3["Cam3<br/>Inventori"] -->|missing / escalate| DB
  DB -->|get_user| Cam2
  DB -->|get_borrowed| Cam3
```

```text
Teknisi datang
    │
    ▼
[Cam1] Wajah dikenal → sesi OPEN di DB
    │
    ▼
[Cam2] Tunjuk alat 2× → pinjam / kembali di DB
    │
    ▼
[Cam3] Bandingkan baseline vs deteksi
         ├─ alat dipinjam → abaikan
         ├─ alat hilang → alert
         └─ hilang > 8 jam kerja WIB → escalate PIC
```

---

## Camera 1 — Akses wajah (`cam1_face.py`)

### Alur proses

1. Teknisi datang ke depan pintu.
2. Webcam 1 mengambil gambar wajah.
3. InsightFace mencocokkan ke `data/face/gallery_embeddings.npz`.
4. Nama harus stabil beberapa deteksi; wajah harus sempat hilang dari frame sebelum trigger berikutnya.
5. Jika dikenal: `set_user`, simpan foto ke `runtime/captures/faces`, TTS sambutan.
6. Tahap berikutnya: kirim sinyal Modbus ke PLC (masih TODO).

### Flow

```mermaid
flowchart TD
  A[Buka Cam1 + load gallery] --> B[Ambil frame]
  B --> C{Ada wajah dikenal?}
  C -->|Tidak| D[Reset kandidat]
  C -->|Ya| E{Baru muncul di frame?}
  E -->|Tidak| F[Jangan spam trigger]
  E -->|Ya| G{Stabil + cooldown OK?}
  G -->|Tidak| H[Tampil preview]
  G -->|Ya| I[set_user + foto + TTS]
  I --> J[TODO: buka PLC]
  D --> H
  F --> H
  J --> H
  H --> K{Tombol}
  K -->|C| L[clear_user]
  K -->|Q| M[Keluar]
  K -->|lain| B
  L --> B
```

### File terkait

| File | Fungsi |
|------|--------|
| `app/cam1_face.py` | Deteksi/kenali wajah, sesi, foto, TTS, hook PLC |
| `app/shared_state.py` | `CAM1`, threshold, `set_user` / `get_user` / `clear_user` |
| `app/tts_util.py` | Text to speech |
| `data/face/gallery_embeddings.npz` | Nama + embedding wajah terdaftar |

### Menjalankan

```bash
py -3.10 app/cam1_face.py
```

Tombol: `C` clear sesi, `Q` keluar. Fokus 1 orang per siklus. Lihat juga [Jalankan kamera (Git Bash)](#jalankan-kamera-git-bash).

---

## Camera 2 — Pinjam / Kembali (`cam2_borrow.py`)

### Alur proses

1. Butuh sesi Cam1 aktif.
2. Arahkan **satu jenis** alat ke zona tengah (ROI).
3. Filter ketat: conf ≥ 0.65, box cukup besar, pusat box di ROI.
4. Tunjuk pertama → TTS minta konfirmasi.
5. Tunjuk kedua class sama → tulis pinjam/kembali + foto di `runtime/captures/tools/`.
6. Alat qty (`bitTrackQty = 1`) ikut jumlah box; alat lain = toggle pinjam ↔ kembali.
7. Pending konfirmasi kedaluwarsa setelah 30 detik.

### Flow

```mermaid
flowchart TD
  A[Buka Cam2 + YOLO] --> B[Ambil frame]
  B --> C[Refresh get_user]
  C --> D{Sesi Cam1 ada?}
  D -->|Tidak| E[Tampil: sesi belum konfirmasi]
  D -->|Ya| F{Alat valid di ROI?}
  F -->|Tidak| E
  F -->|Ya| G{Stabil + frame sempat kosong?}
  G -->|Tidak| E
  G -->|Ya| H{Pending konfirmasi?}
  H -->|Tidak| I[Tunjuk 1: minta konfirmasi]
  H -->|Ya class sama| J[Tunjuk 2: commit ke DB]
  H -->|Ya class beda| K[Ganti kandidat pending]
  J --> L{Qty tool?}
  L -->|Ya| M[borrow / return by qty]
  L -->|Tidak| N[toggle borrow / return]
  M --> O[Foto + log + TTS]
  N --> O
  I --> E
  K --> E
  O --> E
  E --> P{Q?}
  P -->|Ya| Q[Keluar]
  P -->|Tidak| B
```

### Menjalankan

```bash
py -3.10 app/cam2_borrow.py
```

Pastikan `models/best.pt` ada dan index `CAM2` benar. Lihat juga [Jalankan kamera (Git Bash)](#jalankan-kamera-git-bash).

---

## Camera 3 — Inventori (`cam3_inventory.py`)

### Alur proses

1. Webcam 3 memindai ruangan (1280×720).
2. Beberapa frame awal digabung jadi **baseline** alat yang seharusnya ada.
3. Tiap beberapa detik bandingkan deteksi vs baseline.
4. Hilang + tidak dipinjam → `mark_tool_missing` + TTS.
5. Masih hilang ≥ 8 jam kerja (Sen–Jum 08.00–17.00 WIB) → escalate PIC + TTS.
6. Kembali terdeteksi atau tercatat dipinjam → clear status hilang.

### Flow

```mermaid
flowchart TD
  A[Buka Cam3 + YOLO] --> B[Ambil frame]
  B --> C{Baseline siap?}
  C -->|Tidak| D[Sample gabungan tools]
  D --> E{Cukup sample?}
  E -->|Tidak| B
  E -->|Ya| F[Baseline siap + TTS]
  F --> B
  C -->|Ya| G{Waktunya cek?}
  G -->|Tidak| B
  G -->|Ya| H[missing = baseline - detected]
  H --> I{Tool hilang}
  I --> J{Sedang dipinjam?}
  J -->|Ya| K[Clear / abaikan]
  J -->|Tidak| L{Sudah status missing?}
  L -->|Tidak| M[Alert hilang + DB]
  L -->|Ya| N{≥ 8 jam kerja WIB?}
  N -->|Tidak| O[Tunggu]
  N -->|Ya| P[Escalate PIC + DB]
  M --> Q[Alat kembali? clear]
  K --> Q
  P --> Q
  O --> Q
  Q --> B
```

### Menjalankan

```bash
py -3.10 app/cam3_inventory.py
```

YOLO inventori memakai conf lebih rendah (`0.25`), imgsz `960`, dan `predict` (bukan track) agar alat padat tidak hilang dari deteksi. Lihat juga [Jalankan kamera (Git Bash)](#jalankan-kamera-git-bash).

---

## Shared state (`shared_state.py`)

Pintu masuk bersama ke MySQL + helper YOLO/waktu untuk Cam1–Cam3.

| Area | Fungsi utama |
|------|----------------|
| Sesi Cam1 | `set_user`, `get_user`, `clear_user` |
| Pinjam Cam2 | `add_borrowed`, `remove_borrowed`, `get_borrowed`, `get_borrowed_qty`, `is_qty_tool` |
| Inventori Cam3 | `mark_tool_missing`, `mark_tool_escalated`, `clear_tool_missing`, `get_missing_status` |
| Waktu | `now_wib`, `work_seconds_between` (Sen–Jum 08–17 WIB), `ESCALATE_WORK_HOURS = 8` |
| YOLO | `run_yolo` (track Cam2 / predict Cam3), `draw_detections` |
| Log | `log_event` → `trEventLog` |

### Flow data

```mermaid
flowchart TB
  Cam1 --> Header[trBorrowHeader]
  Cam2 --> Detail[trBorrowDetail]
  Cam3 --> Missing[trInventoryMissing]
  Cam1 --> Log[trEventLog]
  Cam2 --> Log
  Cam3 --> Log
  MasterU[mUsers] -.-> Header
  MasterT[mTools] -.-> Detail
  MasterT -.-> Missing
```

| Tabel | Siapa menulis | Isi |
|-------|---------------|-----|
| `trBorrowHeader` | Cam1 | Sesi user open/closed |
| `trBorrowDetail` | Cam2 | Detail pinjam/kembali + qty |
| `trInventoryMissing` | Cam3 | Status hilang / escalate / cleared |
| `trEventLog` | Semua | Log aksi (login, borrow, missing, dll) |
| `mUsers` / `mTools` | Dibaca saja | Master user & alat |

---

## Status saat ini

- Cam1: pengenalan wajah + sesi jalan; koneksi PLC masih TODO
- Cam2: pinjam/kembali dengan konfirmasi tunjuk ulang jalan
- Cam3: baseline, alert hilang, dan escalate jam kerja jalan
- Event utama tersimpan di MySQL `SFSmartMaintenanceDB`

## Catatan

- Cam1: fokus 1 orang per siklus; banyak wajah boleh terdeteksi, sesi memakai 1 nama dikenal pertama.
- Cam2: menolak multi-jenis alat dalam satu frame; tanpa sesi Cam1 tidak menulis pinjam.
- Cam3: mengabaikan alat yang sedang dipinjam Cam2.
- Sesuaikan index `CAM1` / `CAM2` / `CAM3` di `shared_state.py` jika hardware berbeda.

---

## Web admin dashboard

Frontend: `web/` (Vite + Tailwind). Backend API: `app/web_api/` (Flask). Data dari MySQL.

### Lokal (development)

```bash
# Terminal 1 — API
cd app/web_api
py app.py

# Terminal 2 — UI
cd web
npm run dev
```

- UI: http://localhost:5173/
- API: http://127.0.0.1:5000/api/summary

### Build production frontend

```bash
cd web
npm run build
```

Hasil ada di `web/dist`.

---

## Web publik (Cloudflare Tunnel — gratis)

Cara cepat biar dashboard bisa dibuka dari internet.
Laptop harus tetap nyala. Link berubah tiap restart tunnel.

### Syarat

- MySQL XAMPP jalan (port **3307**, DB `SFSmartMaintenanceDB`)
- `cloudflared.exe` ada di root project (download Windows amd64 dari GitHub Cloudflare)
- Sudah pernah `npm run build` di folder `web/`
- `waitress` terpasang: `py -m pip install waitress`
- Token WhatsApp (opsional) ada di `.env` — jangan di-commit

### Tiap buka laptop (jalankan berurutan)

**1. Start MySQL** di XAMPP.

**2. API (terminal 1)**

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8/app/web_api"
py -c "from waitress import serve; from app import app; serve(app, host='0.0.0.0', port=5000)"
```

Cek: http://127.0.0.1:5000/api/summary  
Waitress biasanya diam (tidak print "Running on") — itu normal.

**3. Web preview (terminal 2)**

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8/web"
npm run preview -- --host 0.0.0.0 --port 4173
```

Kalau PowerShell error ExecutionPolicy, pakai Git Bash atau `npm.cmd run preview -- --host 0.0.0.0 --port 4173`.  
Cek: http://127.0.0.1:4173

**4. Tunnel (terminal 3)**

Git Bash:

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8"
./cloudflared.exe tunnel --url http://127.0.0.1:4173
```

PowerShell:

```powershell
cd "D:\DATA C\Projek\Detection Object - Yolo8"
.\cloudflared.exe tunnel --url http://127.0.0.1:4173
```

**5. Copy link publik** dari log cloudflared, contoh:

`https://....trycloudflare.com`

### Catatan tunnel

- Jangan Ctrl+C ketiga terminal selama masih dipakai.
- Jangan pakai link lama setelah restart tunnel (link biasanya berganti).
- PC sleep / mati → link publik ikut mati.
- Ini demo gratis, bukan hosting 24 jam. Untuk online permanen perlu VPS.
