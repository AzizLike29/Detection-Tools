import json
from datetime import datetime, timedelta
from pathlib import Path

from pymysql.cursors import DictCursor

from shared_state import RUNTIME_DIR, get_conn, get_missing_status
from whatsapp_fonnte import is_whatsapp_configured, send_whatsapp_message

OVERDUE_AFTER_HOURS = 8
NOTIFY_STATE_PATH = RUNTIME_DIR / "whatsapp_notify_state.json"


def _load_notify_state():
    # Baca daftar notifikasi yang sudah pernah dikirim
    if not NOTIFY_STATE_PATH.exists():
        return {"sent_keys": {}}
    try:
        payload = json.loads(NOTIFY_STATE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"sent_keys": {}}
    if not isinstance(payload, dict):
        return {"sent_keys": {}}
    sent_keys = payload.get("sent_keys")
    if not isinstance(sent_keys, dict):
        sent_keys = {}
    return {"sent_keys": sent_keys}


def _save_notify_state(notify_state):
    # Simpan daftar notifikasi agar tidak spam PIC
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    NOTIFY_STATE_PATH.write_text(
        json.dumps(notify_state, ensure_ascii=True, indent=2),
        encoding="utf-8",
    )


def _already_sent(notify_key):
    # Cek apakah kunci notifikasi sudah pernah dikirim
    notify_state = _load_notify_state()
    return notify_key in notify_state["sent_keys"]


def _mark_sent(notify_key):
    # Catat kunci notifikasi sebagai sudah terkirim
    notify_state = _load_notify_state()
    notify_state["sent_keys"][notify_key] = datetime.now().isoformat(timespec="seconds")
    _save_notify_state(notify_state)


def clear_notify_key(notify_key):
    # Hapus kunci notifikasi agar event berikutnya bisa dikirim lagi
    notify_state = _load_notify_state()
    if notify_key in notify_state["sent_keys"]:
        del notify_state["sent_keys"][notify_key]
        _save_notify_state(notify_state)
        return True
    return False


def _send_once(notify_key, message_text):
    # Kirim satu kali per kunci lalu simpan status kirim
    if _already_sent(notify_key):
        return {"ok": True, "skipped": True, "reason": "already_sent"}
    if not is_whatsapp_configured():
        return {
            "ok": False,
            "skipped": True,
            "reason": "not_configured",
        }

    send_result = send_whatsapp_message(message_text)
    if send_result.get("ok"):
        _mark_sent(notify_key)
    return send_result


def build_missing_alert_message(tool_name, work_hours=None, missing_since=None):
    # Susun teks WA hilang agar mudah discan PIC
    tool_label = str(tool_name).replace("_", " ")
    lines = [
        "🚨 ALAT HILANG",
        "",
        f"Alat: {tool_label}",
        "Status: escalate ke PIC",
    ]
    if missing_since is not None:
        if isinstance(missing_since, datetime):
            since_text = missing_since.strftime("%d/%m/%Y %H.%M")
        else:
            since_text = str(missing_since)
        lines.append(f"Hilang sejak: {since_text}")
    if work_hours is not None:
        lines.append(f"Durasi kerja: {work_hours:.1f} jam")
    lines.extend(
        [
            "",
            "Tidak terdeteksi di ruangan.",
            "Mohon segera dicek.",
        ]
    )
    return "\n".join(lines)


def build_overdue_alert_message(person_name, tool_name, borrowed_at):
    # Susun teks WA terlambat agar mudah discan PIC
    tool_label = str(tool_name).replace("_", " ")
    if isinstance(borrowed_at, datetime):
        started_text = borrowed_at.strftime("%d/%m/%Y %H.%M")
        elapsed_hours = (
            datetime.now() - borrowed_at.replace(tzinfo=None)
        ).total_seconds() / 3600
    else:
        started_text = str(borrowed_at)
        elapsed_hours = float(OVERDUE_AFTER_HOURS)

    lines = [
        "⚠️ TERLAMBAT",
        "",
        f"Orang: {person_name}",
        f"Alat: {tool_label}",
        f"Mulai: {started_text}",
        f"Durasi: {elapsed_hours:.1f} jam",
        "",
        "Belum dikembalikan.",
        "Mohon segera ditindaklanjuti.",
    ]
    return "\n".join(lines)


def notify_tool_escalated(tool_name, work_hours=None, missing_since=None):
    # Kirim WA ke PIC saat alat hilang di escalate
    message_text = build_missing_alert_message(
        tool_name,
        work_hours=work_hours,
        missing_since=missing_since,
    )
    notify_key = f"escalated:{tool_name}"
    return _send_once(notify_key, message_text)


def notify_overdue_borrow(person_name, tool_name, borrowed_at, borrow_detail_id):
    # Kirim WA ke PIC saat pinjaman alat terlambat
    message_text = build_overdue_alert_message(
        person_name,
        tool_name,
        borrowed_at,
    )
    notify_key = f"overdue:{borrow_detail_id}"
    return _send_once(notify_key, message_text)


def check_and_notify_overdue_borrows():
    # Cek pinjaman aktif yang terlambat lalu kirim notifikasi
    overdue_cutoff = datetime.now() - timedelta(hours=OVERDUE_AFTER_HOURS)
    results = []

    with get_conn() as connection:
        with connection.cursor(DictCursor) as cursor:
            cursor.execute(
                """
                SELECT
                    d.intIdBorrowDetail AS borrowDetailId,
                    d.dtBorrowDate AS borrowedAt,
                    u.txtName AS personName,
                    t.txtYoloClass AS toolName
                FROM trBorrowDetail d
                JOIN trBorrowHeader h ON h.intIdBorrowHeader = d.intIdBorrowHeader
                JOIN mUsers u ON u.intIdUser = h.intIdUser
                JOIN mTools t ON t.intIdTools = d.intIdTools
                WHERE d.txtStatus = 'borrowed'
                  AND d.dtBorrowDate <= %s
                """,
                (overdue_cutoff,),
            )
            overdue_rows = cursor.fetchall()

    for row in overdue_rows:
        send_result = notify_overdue_borrow(
            row["personName"],
            row["toolName"],
            row["borrowedAt"],
            row["borrowDetailId"],
        )
        results.append(
            {
                "type": "overdue",
                "toolName": row["toolName"],
                "personName": row["personName"],
                "result": send_result,
            }
        )
    return results


def check_and_notify_escalated_missing():
    # Cek alat hilang yang sudah escalate lalu kirim notifikasi
    results = []
    for missing_row in get_missing_status(escalated_only=True):
        send_result = notify_tool_escalated(
            missing_row["yolo_class"],
            missing_since=missing_row.get("since"),
        )
        results.append(
            {
                "type": "escalated",
                "toolName": missing_row["yolo_class"],
                "result": send_result,
            }
        )
    return results


def run_pic_notification_checks():
    # Jalankan semua cek notifikasi PIC overdue dan hilang
    overdue_results = check_and_notify_overdue_borrows()
    escalated_results = check_and_notify_escalated_missing()
    return {
        "overdue": overdue_results,
        "escalated": escalated_results,
    }
