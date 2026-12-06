from flask import Blueprint, jsonify, request
from pymysql.err import OperationalError

from services.borrow_query_service import list_person_borrows

person_blueprint = Blueprint("person_routes", __name__)


@person_blueprint.get("/api/persons")
def person_list_endpoint():
    # Kembalikan daftar orang yang masih membawa alat dari MySQL
    status_filter = request.args.get("status", "semua")
    search_query = request.args.get("search", "")
    try:
        return jsonify(list_person_borrows(status_filter, search_query))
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
