from flask import Blueprint, jsonify, request
from pymysql.err import OperationalError

from services.borrow_query_service import list_tool_statuses, mark_tool_returned

tool_blueprint = Blueprint("tool_routes", __name__)


@tool_blueprint.get("/api/tools")
def tool_list_endpoint():
    # Kembalikan daftar status alat dari MySQL
    status_filter = request.args.get("status", "semua")
    search_query = request.args.get("search", "")
    try:
        return jsonify(list_tool_statuses(status_filter, search_query))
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


@tool_blueprint.post("/api/tools/<tool_id>/return")
def tool_return_endpoint(tool_id):
    # Tandai satu alat sebagai dikembalikan di MySQL
    try:
        updated_tool = mark_tool_returned(tool_id)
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

    if updated_tool is None:
        return jsonify({"ok": False, "message": "Alat tidak ditemukan atau tidak dipinjam"}), 404
    return jsonify({"ok": True, "tool": updated_tool})
