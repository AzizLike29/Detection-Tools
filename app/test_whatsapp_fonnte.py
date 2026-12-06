# Skrip uji kirim satu pesan WhatsApp ke nomor PIC di .env
from env_loader import load_project_env
from whatsapp_fonnte import is_whatsapp_configured, send_whatsapp_message

load_project_env()

if not is_whatsapp_configured():
    print("Gagal WHATSAPP_TOKEN atau WHATSAPP_PIC_NUMBER belum diisi di .env")
    raise SystemExit(1)

result = send_whatsapp_message(
    "\n".join(
        [
            "⚠️ TERLAMBAT",
            "",
            "Orang: Contoh Teknisi",
            "Alat: Drill #12",
            "Mulai: 06/12/2026 08.00",
            "Durasi: 9.0 jam",
            "",
            "Belum dikembalikan.",
            "Mohon segera ditindaklanjuti.",
            "",
            "(Ini pesan tes format notifikasi)",
        ]
    )
)
print(result)
if not result.get("ok"):
    raise SystemExit(1)
print("Berhasil pesan tes terkirim")
