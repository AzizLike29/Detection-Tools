import sys
from datetime import datetime, timedelta
from pathlib import Path

from pymysql.cursors import DictCursor

APP_DIR = Path(__file__).resolve().parent.parent.parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from shared_state import get_conn, log_event, remove_borrowed

OVERDUE_AFTER_HOURS = 8
STATUS_BORROWED = "dipinjam"
STATUS_OVERDUE = "terlambat"
STATUS_AVAILABLE = "tersedia"
STATUS_ALL = "semua"
HISTORY_LIMIT = 20


def _to_iso(value):
    # Ubah datetime MySQL menjadi teks ISO untuk frontend
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    return str(value)


def _resolve_status(borrowed_at, now=None):
    # Tentukan status pinjam atau terlambat dari waktu mulai
    if borrowed_at is None:
        return STATUS_AVAILABLE
    current_time = now or datetime.now()
    if borrowed_at.tzinfo is not None:
        borrowed_at = borrowed_at.replace(tzinfo=None)
    elapsed_hours = (current_time - borrowed_at).total_seconds() / 3600
    if elapsed_hours >= OVERDUE_AFTER_HOURS:
        return STATUS_OVERDUE
    return STATUS_BORROWED


def _matches_search(search_target, search_query):
    # Cocokkan teks pencarian tanpa membedakan huruf besar kecil
    if not search_query:
        return True
    return search_query.lower() in str(search_target).lower()


def _matches_status(status_value, status_filter):
    # Cocokkan filter status dengan nilai status baris
    if not status_filter or status_filter == STATUS_ALL:
        return True
    return status_value == status_filter


def _sort_overdue_first(rows):
    # Urutkan baris terlambat ke posisi paling atas
    return sorted(rows, key=lambda row: 0 if row["status"] == STATUS_OVERDUE else 1)


def _action_label(action_code):
    # Map event action codes to English labels for the web UI
    mapping = {
        "login": "Login",
        "logout": "Logout",
        "borrow": "Borrow",
        "return": "Return",
        "escalated": "Escalated",
        "missing": "Missing",
        "detected": "Detected",
    }
    return mapping.get(str(action_code).lower(), str(action_code))


def _to_capture_url(img_path):
    # Ubah path relatif runtime menjadi URL yang bisa diload browser
    if not img_path:
        return None
    normalized = str(img_path).replace("\\", "/")
    marker = "runtime/captures/"
    if marker in normalized:
        relative = normalized.split(marker, 1)[1]
        return f"/captures/{relative}"
    if normalized.startswith("captures/"):
        return f"/{normalized}"
    return f"/captures/{normalized.lstrip('/')}"


def _fetch_latest_event_meta(cursor, user_id=None, tool_id=None, action_code=None):
    # Ambil skor dan path foto event terbaru sesuai filter
    conditions = []
    parameters = []
    if user_id is not None:
        conditions.append("intIdUser = %s")
        parameters.append(user_id)
    if tool_id is not None:
        conditions.append("intIdTools = %s")
        parameters.append(tool_id)
    if action_code is not None:
        conditions.append("txtAction = %s")
        parameters.append(action_code)
    if not conditions:
        return None, None

    where_clause = " AND ".join(conditions)
    cursor.execute(
        f"""
        SELECT fltConfidence, txtImgPath
        FROM trEventLog
        WHERE {where_clause}
        ORDER BY dtEvent DESC
        LIMIT 1
        """,
        parameters,
    )
    row = cursor.fetchone()
    if not row:
        return None, None
    return row["fltConfidence"], _to_capture_url(row["txtImgPath"])


def _fetch_person_history(cursor, user_id):
    # Ambil histori event orang dari log database
    cursor.execute(
        """
        SELECT
            e.dtEvent,
            e.txtAction,
            e.fltConfidence,
            e.txtImgPath,
            t.txtYoloClass AS toolName
        FROM trEventLog e
        LEFT JOIN mTools t ON t.intIdTools = e.intIdTools
        WHERE e.intIdUser = %s
        ORDER BY e.dtEvent DESC
        LIMIT %s
        """,
        (user_id, HISTORY_LIMIT),
    )
    history_rows = []
    for index, row in enumerate(cursor.fetchall()):
        history_rows.append(
            {
                "eventId": f"person-{user_id}-{index}-{_to_iso(row['dtEvent'])}",
                "actionLabel": _action_label(row["txtAction"]),
                "toolName": row["toolName"] or "-",
                "confidenceScore": row["fltConfidence"],
                "photoUrl": _to_capture_url(row["txtImgPath"]),
                "eventAt": _to_iso(row["dtEvent"]),
            }
        )
    return history_rows


def _fetch_tool_history(cursor, tool_id):
    # Ambil histori event alat dari log database
    cursor.execute(
        """
        SELECT
            e.dtEvent,
            e.txtAction,
            e.fltConfidence,
            e.txtImgPath,
            u.txtName AS personName
        FROM trEventLog e
        LEFT JOIN mUsers u ON u.intIdUser = e.intIdUser
        WHERE e.intIdTools = %s
        ORDER BY e.dtEvent DESC
        LIMIT %s
        """,
        (tool_id, HISTORY_LIMIT),
    )
    history_rows = []
    for index, row in enumerate(cursor.fetchall()):
        history_rows.append(
            {
                "eventId": f"tool-{tool_id}-{index}-{_to_iso(row['dtEvent'])}",
                "actionLabel": _action_label(row["txtAction"]),
                "personName": row["personName"] or "-",
                "confidenceScore": row["fltConfidence"],
                "photoUrl": _to_capture_url(row["txtImgPath"]),
                "eventAt": _to_iso(row["dtEvent"]),
            }
        )
    return history_rows


def _load_active_borrow_rows(cursor):
    # Ambil semua baris pinjaman aktif dari header dan detail
    cursor.execute(
        """
        SELECT
            u.intIdUser AS userId,
            u.txtName AS personName,
            d.intIdBorrowDetail AS borrowDetailId,
            d.intIdTools AS toolId,
            d.intQty AS quantity,
            d.dtBorrowDate AS borrowedAt,
            t.txtYoloClass AS toolName
        FROM trBorrowDetail d
        JOIN trBorrowHeader h ON h.intIdBorrowHeader = d.intIdBorrowHeader
        JOIN mUsers u ON u.intIdUser = h.intIdUser
        JOIN mTools t ON t.intIdTools = d.intIdTools
        WHERE d.txtStatus = 'borrowed'
        ORDER BY d.dtBorrowDate ASC
        """
    )
    return cursor.fetchall()


def get_dashboard_summary():
    # Susun angka ringkasan dari data MySQL aktif
    with get_conn() as connection:
        with connection.cursor(DictCursor) as cursor:
            cursor.execute(
                """
                SELECT COUNT(*) AS borrowedCount
                FROM trBorrowDetail
                WHERE txtStatus = 'borrowed'
                """
            )
            borrowed_count = int(cursor.fetchone()["borrowedCount"])

            overdue_cutoff = datetime.now() - timedelta(hours=OVERDUE_AFTER_HOURS)
            cursor.execute(
                """
                SELECT COUNT(*) AS overdueCount
                FROM trBorrowDetail
                WHERE txtStatus = 'borrowed'
                  AND dtBorrowDate <= %s
                """,
                (overdue_cutoff,),
            )
            overdue_count = int(cursor.fetchone()["overdueCount"])

            cursor.execute(
                """
                SELECT COUNT(*) AS returnedTodayCount
                FROM trBorrowDetail
                WHERE txtStatus = 'returned'
                  AND DATE(dtReturnDate) = CURDATE()
                """
            )
            returned_today_count = int(cursor.fetchone()["returnedTodayCount"])

            cursor.execute(
                """
                SELECT COUNT(*) AS unknownFaceCount
                FROM trEventLog
                WHERE txtCamera = 'cam1'
                  AND intIdUser IS NULL
                  AND DATE(dtEvent) = CURDATE()
                """
            )
            unknown_face_count = int(cursor.fetchone()["unknownFaceCount"])

    return {
        "borrowedCount": borrowed_count,
        "overdueCount": overdue_count,
        "returnedTodayCount": returned_today_count,
        "unknownFaceCount": unknown_face_count,
    }


def list_person_borrows(status_filter=None, search_query=None):
    # Ambil pinjaman aktif per orang dari MySQL lalu terapkan filter
    with get_conn() as connection:
        with connection.cursor(DictCursor) as cursor:
            active_rows = _load_active_borrow_rows(cursor)
            grouped_people = {}

            for row in active_rows:
                user_id = row["userId"]
                if user_id not in grouped_people:
                    face_confidence, face_photo_url = _fetch_latest_event_meta(
                        cursor,
                        user_id=user_id,
                        action_code="login",
                    )
                    grouped_people[user_id] = {
                        "personId": str(user_id),
                        "personName": row["personName"],
                        "faceConfidenceScore": face_confidence,
                        "photoUrl": face_photo_url,
                        "borrowedAt": row["borrowedAt"],
                        "tools": [],
                        "history": _fetch_person_history(cursor, user_id),
                    }

                person_entry = grouped_people[user_id]
                if row["borrowedAt"] and (
                    person_entry["borrowedAt"] is None
                    or row["borrowedAt"] < person_entry["borrowedAt"]
                ):
                    person_entry["borrowedAt"] = row["borrowedAt"]

                detection_confidence, tool_photo_url = _fetch_latest_event_meta(
                    cursor,
                    tool_id=row["toolId"],
                    action_code="borrow",
                )
                person_entry["tools"].append(
                    {
                        "toolId": str(row["toolId"]),
                        "toolName": row["toolName"],
                        "detectionConfidenceScore": detection_confidence,
                        "photoUrl": tool_photo_url,
                        "borrowedAt": _to_iso(row["borrowedAt"]),
                    }
                )

            person_rows = []
            for person_entry in grouped_people.values():
                status_value = _resolve_status(person_entry["borrowedAt"])
                person_entry["status"] = status_value
                person_entry["borrowedAt"] = _to_iso(person_entry["borrowedAt"])

                tool_names = " ".join(tool_item["toolName"] for tool_item in person_entry["tools"])
                search_blob = f"{person_entry['personName']} {tool_names}"
                if not _matches_status(status_value, status_filter):
                    continue
                if not _matches_search(search_blob, search_query):
                    continue
                person_rows.append(person_entry)

    return _sort_overdue_first(person_rows)


def list_tool_statuses(status_filter=None, search_query=None):
    # Ambil status semua alat aktif dari MySQL lalu terapkan filter
    with get_conn() as connection:
        with connection.cursor(DictCursor) as cursor:
            cursor.execute(
                """
                SELECT
                    t.intIdTools AS toolId,
                    t.txtYoloClass AS toolName,
                    d.dtBorrowDate AS borrowedAt,
                    u.intIdUser AS borrowerPersonId,
                    u.txtName AS borrowerPersonName
                FROM mTools t
                LEFT JOIN trBorrowDetail d
                    ON d.intIdTools = t.intIdTools
                   AND d.txtStatus = 'borrowed'
                LEFT JOIN trBorrowHeader h
                    ON h.intIdBorrowHeader = d.intIdBorrowHeader
                LEFT JOIN mUsers u
                    ON u.intIdUser = h.intIdUser
                WHERE t.bitIsActive = 1
                ORDER BY t.txtYoloClass ASC
                """
            )
            tool_rows = []
            for row in cursor.fetchall():
                if row["borrowedAt"] is None:
                    status_value = STATUS_AVAILABLE
                else:
                    status_value = _resolve_status(row["borrowedAt"])

                detection_confidence = None
                tool_photo_url = None
                if status_value != STATUS_AVAILABLE:
                    detection_confidence, tool_photo_url = _fetch_latest_event_meta(
                        cursor,
                        tool_id=row["toolId"],
                        action_code="borrow",
                    )

                frontend_tool = {
                    "toolId": str(row["toolId"]),
                    "toolName": row["toolName"],
                    "status": status_value,
                    "borrowerPersonId": str(row["borrowerPersonId"])
                    if row["borrowerPersonId"] is not None
                    else None,
                    "borrowerPersonName": row["borrowerPersonName"],
                    "borrowedAt": _to_iso(row["borrowedAt"]),
                    "detectionConfidenceScore": detection_confidence,
                    "photoUrl": tool_photo_url,
                    "history": _fetch_tool_history(cursor, row["toolId"]),
                }

                search_blob = (
                    f"{frontend_tool['toolName']} {frontend_tool['borrowerPersonName'] or ''}"
                )
                if not _matches_status(status_value, status_filter):
                    continue
                if not _matches_search(search_blob, search_query):
                    continue
                tool_rows.append(frontend_tool)

    return _sort_overdue_first(tool_rows)


def mark_tool_returned(tool_id):
    # Tandai alat dikembalikan lewat shared_state ke MySQL
    try:
        tool_id_number = int(tool_id)
    except (TypeError, ValueError):
        return None

    with get_conn() as connection:
        with connection.cursor(DictCursor) as cursor:
            cursor.execute(
                """
                SELECT
                    t.intIdTools AS toolId,
                    t.txtYoloClass AS toolName,
                    d.intQty AS quantity,
                    u.txtName AS borrowerPersonName
                FROM mTools t
                LEFT JOIN trBorrowDetail d
                    ON d.intIdTools = t.intIdTools
                   AND d.txtStatus = 'borrowed'
                LEFT JOIN trBorrowHeader h
                    ON h.intIdBorrowHeader = d.intIdBorrowHeader
                LEFT JOIN mUsers u
                    ON u.intIdUser = h.intIdUser
                WHERE t.intIdTools = %s
                LIMIT 1
                """,
                (tool_id_number,),
            )
            tool_row = cursor.fetchone()

    if tool_row is None:
        return None
    if tool_row["quantity"] is None:
        return None

    quantity = max(1, int(tool_row["quantity"]))
    returned_count = remove_borrowed(tool_row["toolName"], quantity)
    if returned_count <= 0:
        return None

    log_event(
        "web_admin",
        "return",
        user_name=tool_row["borrowerPersonName"],
        yolo_class=tool_row["toolName"],
        qty=returned_count,
        confidence=None,
        img_path=None,
    )

    tool_list = list_tool_statuses(STATUS_ALL, "")
    for tool_status in tool_list:
        if tool_status["toolId"] == str(tool_id_number):
            return tool_status
    return {
        "toolId": str(tool_id_number),
        "toolName": tool_row["toolName"],
        "status": STATUS_AVAILABLE,
        "borrowerPersonId": None,
        "borrowerPersonName": None,
        "borrowedAt": None,
        "detectionConfidenceScore": None,
        "history": [],
    }
