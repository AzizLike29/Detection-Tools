import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import cv2
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_state import (
    CAM1,
    CAM2,
    CAPTURE_DIR,
    DEVICE,
    MODEL_PATH,
    ROOT,
    add_borrowed,
    draw_detections,
    get_borrowed,
    get_borrowed_qty,
    get_user,
    is_qty_tool,
    log_event,
    remove_borrowed,
    run_yolo,
)
from tts_util import ucap

# Ambang Cam2 — lebih responsif dari default shared
YOLO_CONF_BORROW = 0.55
STABIL_MIN_BORROW = 3
MIN_BOX_AREA_RATIO = 0.05
ROI_MARGIN = 0.2
PENDING_TIMEOUT = 30.0
SAVE_EVERY = 1.5
YOLO_EVERY = 3

yolo_model = YOLO(str(MODEL_PATH))

camera = cv2.VideoCapture(CAM2, cv2.CAP_DSHOW)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
if not camera.isOpened():
    raise RuntimeError(f"Kamera 2 (index {CAM2}) tidak bisa dibuka")

if CAM1 == CAM2:
    print(
        "Peringatan CAM1 dan CAM2 memakai index yang sama. Jalankan satu kamera saja agar tidak konflik."
    )
print(
    f"Cam2 pinjam/kembali (device={DEVICE}, conf={YOLO_CONF_BORROW}). "
    "Arahkan tools ke zona tengah. Tunjuk dua kali untuk konfirmasi. Tekan Q untuk keluar."
)

# State deteksi, kandidat harus stabil lalu frame kosong sebelum trigger
frame_count = 0
last_result = None
candidate_tool = None
candidate_count = 0
stable_count = 0
was_empty = True
last_event_time = 0.0

# Cache user Cam1 dan pending konfirmasi tunjuk ulang
cached_user = None
user_refresh_time = 0.0
pending_tool = None
pending_count = 0
pending_since = 0.0

ACTION_TEXT = {"borrow": "meminjam", "return": "mengembalikan"}


def roi_bounds(frame_shape):
    """Hitung kotak zona tengah tempat alat harus ditunjuk."""
    height, width = frame_shape[:2]
    x1 = int(width * ROI_MARGIN)
    y1 = int(height * ROI_MARGIN)
    x2 = int(width * (1.0 - ROI_MARGIN))
    y2 = int(height * (1.0 - ROI_MARGIN))
    return x1, y1, x2, y2


def box_center_in_roi(x1, y1, x2, y2, roi):
    """True jika pusat box ada di dalam zona tengah."""
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0
    rx1, ry1, rx2, ry2 = roi
    return rx1 <= cx <= rx2 and ry1 <= cy <= ry2


def filter_borrow_detections(result, frame_shape):
    """
    Saring deteksi Cam2.
    Hanya lolos jika conf tinggi, box cukup besar, di ROI, dan satu jenis alat.
    Return (nama_alat, jumlah) atau (None, 0).
    """
    if result is None or result.boxes is None or len(result.boxes) == 0:
        return None, 0

    height, width = frame_shape[:2]
    frame_area = float(height * width)
    roi = roi_bounds(frame_shape)
    names = result.names
    accepted = []
    confidences = []

    for box in result.boxes:
        confidence = float(box.conf[0])
        if confidence < YOLO_CONF_BORROW:
            continue
        x1, y1, x2, y2 = (float(value) for value in box.xyxy[0].tolist())
        box_area = max(0.0, x2 - x1) * max(0.0, y2 - y1)
        if box_area / frame_area < MIN_BOX_AREA_RATIO:
            continue
        if not box_center_in_roi(x1, y1, x2, y2, roi):
            continue
        class_name = names[int(box.cls[0])]
        accepted.append(class_name)
        confidences.append(confidence)

    if not accepted:
        return None, 0, None

    counts = Counter(accepted)
    # Tolak jika lebih dari satu jenis alat di frame
    if len(counts) != 1:
        return None, 0, None

    tool, count = counts.most_common(1)[0]
    return tool, count, max(confidences)


def record_event(person_name, action, tool, display_frame, qty=1, confidence=None):
    """Simpan foto, catat database, lalu umumkan pinjam atau kembali."""
    action_text = ACTION_TEXT[action]
    tool_label = tool.replace("_", " ")
    time_text = datetime.now().strftime("%H.%M")
    qty_text = f" ({qty})" if qty > 1 else ""
    ucap(f"{person_name} {action_text} alat {tool_label}{qty_text}")
    print(f"{person_name} {action_text} alat {tool_label}{qty_text} jam {time_text}")
    folder = CAPTURE_DIR / tool_label
    folder.mkdir(exist_ok=True)
    capture_path = (
        folder / f"{person_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
    )
    cv2.imwrite(str(capture_path), display_frame)
    print(f"Tersimpan {capture_path}")
    log_event(
        "cam2",
        action,
        user_name=person_name,
        yolo_class=tool,
        qty=qty,
        confidence=confidence,
        img_path=capture_path.relative_to(ROOT).as_posix(),
    )


def commit_tool_event(person_name, tool, count, event_frame, confidence=None):
    """Tulis pinjam atau kembali ke database setelah konfirmasi lolos."""
    # Alat stok jumlah ikut banyak box, sudah dipinjam return belum borrow
    if is_qty_tool(tool):
        if get_borrowed_qty(tool) > 0:
            returned_count = remove_borrowed(tool, count)
            if returned_count:
                record_event(
                    person_name,
                    "return",
                    tool,
                    event_frame,
                    returned_count,
                    confidence=confidence,
                )
                return True
        else:
            borrowed_count = add_borrowed(tool, count)
            if borrowed_count:
                record_event(
                    person_name,
                    "borrow",
                    tool,
                    event_frame,
                    borrowed_count,
                    confidence=confidence,
                )
                return True
        return False

    # Alat non-stok pakai toggle pinjam atau kembali
    borrowed = get_borrowed()
    if tool in borrowed:
        remove_borrowed(tool)
        record_event(
            person_name,
            "return",
            tool,
            event_frame,
            confidence=confidence,
        )
        return True
    add_borrowed(tool)
    record_event(
        person_name,
        "borrow",
        tool,
        event_frame,
        confidence=confidence,
    )
    return True


def clear_pending():
    """Hapus kandidat yang menunggu tunjuk ulang."""
    global pending_tool, pending_count, pending_since
    pending_tool = None
    pending_count = 0
    pending_since = 0.0


def reset_candidate():
    """Reset hitungan kestabilan deteksi."""
    global candidate_tool, candidate_count, stable_count
    candidate_tool = None
    candidate_count = 0
    stable_count = 0


def ask_confirm(tool, count):
    """Simpan kandidat dan minta teknisi tunjuk ulang."""
    global pending_tool, pending_count, pending_since
    pending_tool = tool
    pending_count = count
    pending_since = time.time()
    tool_label = tool.replace("_", " ")
    qty_text = f" sebanyak {count}" if count > 1 else ""
    ucap(f"Terdeteksi {tool_label}{qty_text}. Tunjuk lagi untuk konfirmasi")
    print(f"Menunggu konfirmasi {tool_label}{qty_text}")


def make_event_frame(frame, result, session_label):
    """Siapkan frame bukti dengan box dan label sesi."""
    event_frame = draw_detections(frame, result)
    cv2.putText(
        event_frame,
        session_label,
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2,
    )
    return event_frame


while True:
    camera.grab()
    frame_ok, frame = camera.retrieve()
    if not frame_ok:
        frame_ok, frame = camera.read()
    if not frame_ok:
        break
    frame_count += 1

    current_time = time.time()
    # Batalkan konfirmasi yang terlalu lama
    if pending_tool and current_time - pending_since > PENDING_TIMEOUT:
        print(f"Konfirmasi {pending_tool} kedaluwarsa")
        clear_pending()

    # Refresh user sesi tiap setengah detik
    if current_time - user_refresh_time > 0.5:
        cached_user = get_user()
        user_refresh_time = current_time
    session_user = cached_user
    session_label = (
        f"Sesi {session_user}" if session_user else "Sesi belum konfirmasi (Cam1)"
    )

    # Deteksi hanya tiap beberapa frame; saring conf, ukuran, ROI, satu jenis alat
    if frame_count % YOLO_EVERY == 0:
        last_result = run_yolo(yolo_model, frame, conf=YOLO_CONF_BORROW)
        tool, count, detection_confidence = filter_borrow_detections(
            last_result, frame.shape
        )

        if tool is None:
            was_empty = True
            reset_candidate()
        elif was_empty:
            if tool == candidate_tool and count == candidate_count:
                stable_count += 1
            else:
                candidate_tool = tool
                candidate_count = count
                stable_count = 1

            if (
                stable_count >= STABIL_MIN_BORROW
                and session_user
                and current_time - last_event_time >= SAVE_EVERY
            ):
                # Tunjuk pertama, minta konfirmasi
                if pending_tool is None:
                    ask_confirm(tool, count)
                    was_empty = False
                    reset_candidate()
                # Tunjuk kedua class sama, tulis database
                elif tool == pending_tool:
                    event_frame = make_event_frame(frame, last_result, session_label)
                    wrote = commit_tool_event(
                        session_user,
                        tool,
                        count,
                        event_frame,
                        confidence=detection_confidence,
                    )
                    if wrote:
                        last_event_time = current_time
                    clear_pending()
                    was_empty = False
                    reset_candidate()
                # Class beda saat menunggu, ganti kandidat
                else:
                    ask_confirm(tool, count)
                    was_empty = False
                    reset_candidate()
        else:
            # Alat masih di frame setelah tahap sebelumnya; tunggu kosong dulu
            reset_candidate()

    display_frame = draw_detections(frame, last_result)
    rx1, ry1, rx2, ry2 = roi_bounds(display_frame.shape)
    cv2.rectangle(display_frame, (rx1, ry1), (rx2, ry2), (255, 200, 0), 2)
    cv2.putText(
        display_frame,
        session_label,
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 255, 255),
        2,
    )
    if pending_tool:
        guide = f"Konfirmasi tunjuk ulang {pending_tool.replace('_', ' ')}"
    else:
        guide = "Arahkan alat ke zona tengah"
    cv2.putText(
        display_frame,
        guide,
        (20, 70),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 200, 0),
        2,
    )
    cv2.imshow("Cam2 - Pinjam/Kembali", display_frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()
