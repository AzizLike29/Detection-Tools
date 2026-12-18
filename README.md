# Detection Object - Smart Tool Access

Sistem akses alat berbasis 3 kamera: wajah (Cam1), pinjam/kembali (Cam2), dan inventori ruangan (Cam3). Script Python jalan di mesin lokal/Raspberry, event disimpan ke MySQL, lalu (tahap berikutnya) perintah ke PLC.

## Ringkasan 3 kamera

| Kamera | Script | Fungsi |
|--------|--------|--------|
| Cam1 | `app/cam1_face.py` | Kenali wajah teknisi, buka sesi user |
| Cam2 | `app/cam2_borrow.py` | Deteksi alat yang ditunjuk, catat pinjam/kembali |
| Cam3 | `app/cam3_inventory.py` | Pantau alat di ruangan, alert hilang + escalate |

Shared logic: `app/shared_state.py`. TTS: `app/tts_util.py`.

### Struktur folder

| Folder | Isi |
|--------|-----|
| `app/` | Script Cam1–Cam3, shared state, TTS, web API |
| `models/` | `best.pt` (deteksi alat) |
| `dataset/` | `train` / `valid` / `test` + `data.yaml` |
| `data/face/` | Gallery wajah + `gallery_embeddings.npz` |
| `runtime/` | Capture alat/wajah, state, file TTS sementara |
| `web/` | Dashboard admin (Vite) |
| `docs/` | Dokumen proyek |
| `notebooks/` | Training / evaluasi |

---

## Jalankan kamera (Git Bash)

Pakai **Python 3.10**. MySQL XAMPP harus sudah nyala (port **3307**, DB `SFSmartMaintenanceDB`).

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

## Alur sistem

Urutan: **Cam1 login → Cam2 pinjam/kembali → Cam3 pantau yang tidak dipinjam.**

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

1. Teknisi datang ke depan pintu.
2. Webcam 1 mengambil gambar wajah.
3. Wajah dicocokkan ke gallery `data/face/gallery_embeddings.npz`.
4. Nama harus stabil beberapa deteksi; wajah harus sempat hilang dari frame sebelum trigger berikutnya.
5. Jika dikenal: `set_user`, simpan foto ke `runtime/captures/faces`, TTS sambutan.
6. Demo Modbus register **30001** di Raspberry sudah jalan; hook dari Cam1 ke PLC belum.

File terkait: `app/cam1_face.py`, `app/shared_state.py`, `app/tts_util.py`, `data/face/gallery_embeddings.npz`.

---

## Modbus TCP di Raspberry Pi (register 30001 & 40001)

Raspberry = **Modbus TCP server**. Laptop (Modbus Poll) / PLC = **client**.

| Register | Jenis | Arah | Tes |
|----------|-------|------|-----|
| **30001** | Input Register (FC04, addr `0`) | Pi isi → client baca | `~/modbus_30001.py` |
| **40001** | Holding Register (FC03/06, addr `0`) | Client tulis → Pi terima | `~/modbus_40001.py` |

Kedua script pakai port **502** — **jangan jalankan bersamaan**. Stop yang satu (`Ctrl+C`) sebelum menjalankan yang lain.

### Lokasi di Raspberry

| Item | Path |
|------|------|
| Virtualenv | `~/modbus-env` |
| Script 30001 | `~/modbus_30001.py` |
| Script 40001 | `~/modbus_40001.py` |
| Paket offline (opsional) | `~/Downloads/pymodbus_pkgs` |

Install cukup sekali. Folder `pymodbus_pkgs` hanya untuk install offline; tidak perlu di-install ulang tiap buka laptop.

- IP Pi (LAN ke laptop): `192.168.10.2`
- Port: `502`
- Slave / unit ID: `1`

### Terminal — simpan file

```bash
nano ~/modbus_30001.py
# tempel kode 30001 di bawah → Ctrl+O Enter → Ctrl+X

nano ~/modbus_40001.py
# tempel kode 40001 di bawah → Ctrl+O Enter → Ctrl+X
```

### Terminal — tes 30001 (Pi → Poll baca)

```bash
source ~/modbus-env/bin/activate
sudo ~/modbus-env/bin/python ~/modbus_30001.py
```

Modbus Poll: Connect `192.168.10.2:502` → **FC04 Read Input Registers**, address `0`, quantity `1`. Nilai berganti `0`/`1` tiap ~5 detik.

### Terminal — tes 40001 (Poll tulis → Pi terima)

Stop script 30001 dulu (`Ctrl+C`), lalu:

```bash
sudo ~/modbus-env/bin/python ~/modbus_40001.py
```

Modbus Poll: Connect `192.168.10.2:502` → **Functions → 06 Write Single Register**, address `0`, Value `1` lalu `0` → Send. Terminal Pi harus print `Register 40001 = 1` / `0`.

### Kode `~/modbus_30001.py`

```python
import asyncio
from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

async def demo_30001(server):
    await asyncio.sleep(1)
    while True:
        await server.async_setValues(1, 4, 0, [1])  # FC4 addr 0 = 30001
        print("Register 30001 = 1")
        await asyncio.sleep(5)
        await server.async_setValues(1, 4, 0, [0])
        print("Register 30001 = 0")
        await asyncio.sleep(5)

async def main():
    server = ModbusTcpServer(
        SimDevice(
            1,
            SimData(0, count=100, values=0, datatype=DataType.REGISTERS),
        ),
        address=("0.0.0.0", 502),
    )
    asyncio.create_task(demo_30001(server))
    print("Modbus TCP Server 0.0.0.0:502 (IR 30001)")
    await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
```

### Kode `~/modbus_40001.py`

```python
import asyncio
from pymodbus.server import ModbusTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

async def watch_40001(server):
    await asyncio.sleep(1)
    last = None
    while True:
        vals = await server.async_getValues(1, 3, 0, 1)  # FC3 addr 0 = 40001
        value = int(vals[0]) if vals else None
        if value != last:
            print(f"Register 40001 = {value}")
            last = value
        await asyncio.sleep(0.2)

async def main():
    server = ModbusTcpServer(
        SimDevice(
            1,
            SimData(0, count=100, values=0, datatype=DataType.REGISTERS),
        ),
        address=("0.0.0.0", 502),
    )
    asyncio.create_task(watch_40001(server))
    print("Modbus TCP Server 0.0.0.0:502 (HR 40001)")
    await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
```

### Status vs flowchart

- Sudah: Raspberry Modbus TCP server; demo **30001** (Pi→client) dan **40001** (client→Pi) via Modbus Poll
- Belum: trigger dari Cam1 wajah; PLC gantikan Poll; door lock

---

## Camera 2 — Pinjam / Kembali (`cam2_borrow.py`)

1. Butuh sesi Cam1 aktif.
2. Arahkan **satu jenis** alat ke zona tengah (ROI).
3. Filter: conf ≥ 0.65, box cukup besar, pusat box di ROI.
4. Tunjuk pertama → TTS minta konfirmasi.
5. Tunjuk kedua class sama → tulis pinjam/kembali + foto di `runtime/captures/tools/`.
6. Alat qty (`bitTrackQty = 1`) ikut jumlah box; alat lain = toggle pinjam ↔ kembali.
7. Pending konfirmasi kedaluwarsa setelah 30 detik.

---

## Camera 3 — Inventori (`cam3_inventory.py`)

1. Webcam 3 memindai ruangan (1280×720).
2. Beberapa frame awal digabung jadi **baseline** alat yang seharusnya ada.
3. Tiap beberapa detik bandingkan deteksi vs baseline.
4. Hilang + tidak dipinjam → `mark_tool_missing` + TTS.
5. Masih hilang ≥ 8 jam kerja (Sen–Jum 08.00–17.00 WIB) → escalate PIC + TTS.
6. Kembali terdeteksi atau tercatat dipinjam → clear status hilang.

Deteksi inventori memakai conf lebih rendah (`0.25`) dan imgsz `960` supaya alat yang rapat tetap terdeteksi.

---

## Shared state (`shared_state.py`)

Pintu masuk bersama ke MySQL + helper deteksi/waktu untuk Cam1–Cam3.

| Area | Fungsi utama |
|------|----------------|
| Sesi Cam1 | `set_user`, `get_user`, `clear_user` |
| Pinjam Cam2 | `add_borrowed`, `remove_borrowed`, `get_borrowed`, `get_borrowed_qty`, `is_qty_tool` |
| Inventori Cam3 | `mark_tool_missing`, `mark_tool_escalated`, `clear_tool_missing`, `get_missing_status` |
| Waktu | `now_wib`, `work_seconds_between` (Sen–Jum 08–17 WIB), `ESCALATE_WORK_HOURS = 8` |
| Deteksi | `run_yolo` (track Cam2 / predict Cam3), `draw_detections` |
| Log | `log_event` → `trEventLog` |

| Tabel | Siapa menulis | Isi |
|-------|---------------|-----|
| `trBorrowHeader` | Cam1 | Sesi user open/closed |
| `trBorrowDetail` | Cam2 | Detail pinjam/kembali + qty |
| `trInventoryMissing` | Cam3 | Status hilang / escalate / cleared |
| `trEventLog` | Semua | Log aksi (login, borrow, missing, dll) |
| `mUsers` / `mTools` | Dibaca saja | Master user & alat |

---

## Status saat ini

- Cam1: pengenalan wajah + sesi jalan; hook Cam1 → PLC belum
- Cam2: pinjam/kembali dengan konfirmasi tunjuk ulang jalan
- Cam3: baseline, alert hilang, dan escalate jam kerja jalan
- Event utama tersimpan di MySQL `SFSmartMaintenanceDB`
- Modbus di Raspberry: demo **30001** (`~/modbus_30001.py`) dan **40001** (`~/modbus_40001.py`) sudah jalan via Modbus Poll; PLC belum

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
py -3.10 app.py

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
- `waitress` terpasang: `py -3.10 -m pip install waitress`
- Token WhatsApp (opsional) ada di `.env` — jangan upload / share file itu

### Tiap buka laptop (jalankan berurutan)

**1. Start MySQL** di XAMPP.

**2. API (terminal 1)**

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8/app/web_api"
py -3.10 -c "from waitress import serve; from app import app; serve(app, host='0.0.0.0', port=5000)"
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
