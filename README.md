# Detection Object - Smart Tool Access

3 kamera: wajah (Cam1), pinjam/kembali (Cam2), inventori (Cam3). Data ke MySQL. Modbus ke PLC masih terpisah (Pi + Poll sudah tes).

| Kamera | Script | Fungsi |
|--------|--------|--------|
| Cam1 | `app/cam1_face.py` | Kenali wajah, buka sesi |
| Cam2 | `app/cam2_borrow.py` | Tunjuk alat → pinjam/kembali |
| Cam3 | `app/cam3_inventory.py` | Pantau ruangan, alert hilang |

Shared: `app/shared_state.py`. TTS: `app/tts_util.py`.

### Folder

| Folder | Isi |
|--------|-----|
| `app/` | Cam1–Cam3, shared, TTS, web API |
| `models/` | `best.pt` |
| `dataset/` | train / valid / test + `data.yaml` |
| `data/face/` | Gallery + `gallery_embeddings.npz` |
| `runtime/` | Capture, state, TTS temp |
| `web/` | Dashboard (Vite) |
| `docs/` | Dokumen |
| `notebooks/` | Training / evaluasi |

---

## Jalankan kamera (Git Bash)

Python 3.10. MySQL XAMPP nyala (port 3307, DB `SFSmartMaintenanceDB`).

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8"

py -3.10 -V

# Cam1 + Cam2
py -3.10 app/main_cams.py

# Atau terpisah
py -3.10 app/cam1_face.py
py -3.10 app/cam2_borrow.py
py -3.10 app/cam3_inventory.py
```

- Cam3 di terminal sendiri (`main_cams.py` hanya Cam1+Cam2).
- Butuh `models/best.pt`. Index kamera di `shared_state.py` (`CAM1`/`CAM2`/`CAM3`).
- Cam1: `C` clear sesi, `Q` keluar. Cam2/Cam3: `Q` keluar.

---

## Alur

Cam1 login → Cam2 pinjam/kembali → Cam3 pantau yang tidak dipinjam.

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

## Cam1 — wajah (`cam1_face.py`)

1. Webcam 1 ambil wajah.
2. Cocokkan ke `data/face/gallery_embeddings.npz`.
3. Nama harus stabil; wajah harus sempat hilang dari frame sebelum trigger lagi.
4. Dikenal → `set_user`, foto ke `runtime/captures/faces`, TTS sambutan.
5. Hook Cam1 → PLC belum (Modbus demo di Pi sudah jalan).

Satu sesi = satu nama dikenal. File: `shared_state.py`, `tts_util.py`.

---

## WiFi Raspberry (ganti jaringan)

```bash
nmcli device wifi list
sudo nmcli device wifi connect "NAMA_WIFI" password "PASSWORD_WIFI"
iwgetid -r
hostname -I
```

IP WiFi untuk SSH/VNC. Modbus tetap Ethernet `192.168.10.2`.

---

## Modbus TCP (Raspberry)

Pi = server. Laptop (Modbus Poll) / PLC = client.

| Register | Jenis | Arah | Script |
|----------|-------|------|--------|
| 30001 | Input Register (FC04, addr 0) | Pi → client | `~/modbus_30001.py` |
| 40001 | Holding Register (FC03/06, addr 0) | Client → Pi | `~/modbus_40001.py` |

Jangan jalankan dua script sekaligus (sama-sama port 502). Stop dulu (`Ctrl+C`).

| Item | Path |
|------|------|
| Virtualenv | `~/modbus-env` |
| Script 30001 | `~/modbus_30001.py` |
| Script 40001 | `~/modbus_40001.py` |
| Paket offline (opsional) | `~/Downloads/pymodbus_pkgs` |

IP Pi: `192.168.10.2` · Port: `502` · Slave ID: `1`

### Simpan file

```bash
nano ~/modbus_30001.py
# tempel kode 30001 → Ctrl+O Enter → Ctrl+X

nano ~/modbus_40001.py
# tempel kode 40001 → Ctrl+O Enter → Ctrl+X
```

### Tes 30001 (Pi → Poll baca)

```bash
source ~/modbus-env/bin/activate
sudo ~/modbus-env/bin/python ~/modbus_30001.py
```

Poll: Connect `192.168.10.2:502` → FC04, address 0, quantity 1. Nilai 0/1 tiap ~5 detik.

### Tes 40001 (Poll tulis → Pi)

Stop 30001 (`Ctrl+C`), lalu:

```bash
sudo ~/modbus-env/bin/python ~/modbus_40001.py
```

Poll: Connect → Functions → 06 Write Single Register, address 0, Value 1 lalu 0 → Send.  
Pi print `Register 40001 = 1` / `0`.

Tes Poll sudah OK. PLC + door lock + hook wajah belum.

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

---

## Cam2 — pinjam/kembali (`cam2_borrow.py`)

1. Butuh sesi Cam1.
2. Satu jenis alat di zona tengah (ROI).
3. conf ≥ 0.65, box cukup besar, pusat di ROI.
4. Tunjuk 1× → TTS konfirmasi.
5. Tunjuk 2× class sama → tulis pinjam/kembali + foto `runtime/captures/tools/`.
6. Alat qty (`bitTrackQty = 1`) = jumlah box; lainnya toggle pinjam ↔ kembali.
7. Pending hangus setelah 30 detik.

Tanpa sesi Cam1 tidak menulis. Multi-jenis dalam satu frame ditolak.

---

## Cam3 — inventori (`cam3_inventory.py`)

1. Scan 1280×720.
2. Frame awal → baseline.
3. Bandingkan deteksi vs baseline.
4. Hilang + tidak dipinjam → `mark_tool_missing` + TTS.
5. Hilang ≥ 8 jam kerja (Sen–Jum 08–17 WIB) → escalate PIC.
6. Kembali / dipinjam → clear status.

Conf `0.25`, imgsz `960`. Alat yang sedang dipinjam Cam2 diabaikan.

---

## Shared state (`shared_state.py`)

| Area | Fungsi |
|------|--------|
| Sesi Cam1 | `set_user`, `get_user`, `clear_user` |
| Pinjam Cam2 | `add_borrowed`, `remove_borrowed`, `get_borrowed`, `get_borrowed_qty`, `is_qty_tool` |
| Inventori Cam3 | `mark_tool_missing`, `mark_tool_escalated`, `clear_tool_missing`, `get_missing_status` |
| Waktu | `now_wib`, `work_seconds_between`, `ESCALATE_WORK_HOURS = 8` |
| Deteksi | `run_yolo`, `draw_detections` |
| Log | `log_event` → `trEventLog` |

| Tabel | Siapa | Isi |
|-------|-------|-----|
| `trBorrowHeader` | Cam1 | Sesi open/closed |
| `trBorrowDetail` | Cam2 | Pinjam/kembali + qty |
| `trInventoryMissing` | Cam3 | Hilang / escalate / cleared |
| `trEventLog` | Semua | Log aksi |
| `mUsers` / `mTools` | Baca saja | Master |

---

## Web dashboard

UI: `web/` (Vite). API: `app/web_api/` (Flask). MySQL.

### Lokal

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

```bash
cd web
npm run build
```

Output: `web/dist`.

---

## Web publik (Cloudflare Tunnel)

Laptop harus nyala. Link berubah tiap restart tunnel.

### Syarat

- MySQL XAMPP (port 3307, DB `SFSmartMaintenanceDB`)
- `cloudflared.exe` di root project
- Sudah `npm run build` di `web/`
- `waitress`: `py -3.10 -m pip install waitress`
- Token WhatsApp (opsional) di `.env` — jangan share

### Tiap buka laptop

**1.** Start MySQL di XAMPP.

**2. API (terminal 1)**

```bash
cd "d:/DATA C/Projek/Detection Object - Yolo8/app/web_api"
py -3.10 -c "from waitress import serve; from app import app; serve(app, host='0.0.0.0', port=5000)"
```

Cek: http://127.0.0.1:5000/api/summary  
Waitress biasanya diam — itu normal.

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

**5.** Copy link dari log cloudflared (`https://....trycloudflare.com`).

- Jangan Ctrl+C ketiga terminal selama dipakai.
- Restart tunnel → link lama mati.
- PC sleep/mati → link mati.
- Ini demo gratis, bukan hosting 24 jam.
