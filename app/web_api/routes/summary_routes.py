import sys
from pathlib import Path

from flask import Blueprint, jsonify
from pymysql.err import OperationalError

from services.borrow_query_service import get_dashboard_summary

APP_DIR = Path(__file__).resolve().parent.parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

summary_blueprint = Blueprint("summary_routes", __name__)


@summary_blueprint.get("/api/summary")
def summary_endpoint():
    # Kembalikan ringkasan angka dashboard admin dari MySQL
    try:
        # Sambil memuat ringkasan cek notifikasi PIC overdue dan hilang
        try:
            from notify_pic import run_pic_notification_checks

            run_pic_notification_checks()
        except Exception as notify_error:
            print(f"Notifikasi PIC dilewati {notify_error}")

        return jsonify(get_dashboard_summary())
    except OperationalError as database_error:
        return (
            jsonify(
                {
                    "ok": False,
                    "message": "Tidak bisa terhubung ke MySQL",
                    "detail": str(database_error),
                }
            ),
            503,
        )
