import sys
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared_state import (
    BASELINE_SAMPLES,
    CAM2,
    CAM3,
    DEVICE,
    ESCALATE_WORK_HOURS,
    IMGSZ_INVENTORY,
    INVENTORY_EVERY,
    INVENTORY_EVERY_FRAMES,
    MODEL_PATH,
    YOLO_CONF_INVENTORY,
    YOLO_IOU_INVENTORY,
    clear_tool_missing,
    draw_detections,
    get_borrowed,
    get_missing_status,
    mark_tool_escalated,
    mark_tool_missing,
    now_wib,
    run_yolo,
    work_seconds_between,
)
from notify_pic import (
    check_and_notify_overdue_borrows,
    clear_notify_key,
    notify_tool_escalated,
)
from tts_util import ucap

# Model deteksi alat
yolo_model = YOLO(str(MODEL_PATH))

# Kamera inventori
camera = cv2.VideoCapture(CAM3, cv2.CAP_DSHOW)
camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
if not camera.isOpened():
    raise RuntimeError(f"Kamera 3 (index {CAM3}) tidak bisa dibuka")

if CAM3 == CAM2:
    print(
        "Peringatan CAM3 dan CAM2 memakai index yang sama. Jalankan satu kamera saja agar tidak konflik."
    )
print(
    f"Cam3 inventori (device={DEVICE}, conf={YOLO_CONF_INVENTORY}). "
    "Baseline digabung dari beberapa frame. Escalate setelah "
    f"{ESCALATE_WORK_HOURS} jam kerja WIB. Tekan Q untuk keluar."
)

frame_count = 0
last_result = None
baseline = None
candidate_tools = set()
sample_count = 0
last_check_time = 0.0
active_rows = []

while True:
    camera.grab()
    frame_ok, frame = camera.retrieve()
    if not frame_ok:
        frame_ok, frame = camera.read()
    if not frame_ok:
        break
    frame_count += 1

    if frame_count % INVENTORY_EVERY_FRAMES == 0:
        last_result = run_yolo(
            yolo_model,
            frame,
            conf=YOLO_CONF_INVENTORY,
            iou=YOLO_IOU_INVENTORY,
            imgsz=IMGSZ_INVENTORY,
            track=False,
        )
        tools = (
            [last_result.names[int(c)] for c in last_result.boxes.cls]
            if last_result.boxes is not None and len(last_result.boxes)
            else []
        )
        detected_tools = set(tools)

        if baseline is None:
            # sampling awal gabungan beberapa frame
            candidate_tools |= detected_tools
            sample_count += 1
            print(
                f"Baseline sample {sample_count}/{BASELINE_SAMPLES}: "
                f"{len(candidate_tools)} tools {sorted(candidate_tools)}"
            )
            if sample_count >= BASELINE_SAMPLES and candidate_tools:
                baseline = set(candidate_tools)
                print(f"Baseline inventori {sorted(baseline)}")
                ucap("Baseline inventori siap")
        elif time.time() - last_check_time >= INVENTORY_EVERY:
            last_check_time = time.time()
            borrowed = get_borrowed()
            missing_tools = baseline - detected_tools
            checked_at = now_wib()
            active_missing = {
                row["yolo_class"]: row for row in get_missing_status()
            }

            for tool in sorted(missing_tools):
                if tool in borrowed:
                    clear_tool_missing(tool, detected=False)
                    continue

                tool_label = tool.replace("_", " ")
                state = active_missing.get(tool)
                if state is None:
                    # alert pertama speaker dan log DB
                    created = mark_tool_missing(tool)
                    if created and created["created"]:
                        ucap(f"Peringatan, alat {tool_label} tidak ada di ruangan")
                        print(
                            f"Hilang {tool} sejak "
                            f"{created['since'].strftime('%Y-%m-%d %H.%M')}"
                        )
                    continue

                if state["escalated"]:
                    continue

                work_hours = (
                    work_seconds_between(state["since"], checked_at) / 3600.0
                )
                if work_hours < ESCALATE_WORK_HOURS:
                    continue

                # escalate setelah 8 jam kerja WIB
                if mark_tool_escalated(tool):
                    ucap(
                        f"Peringatan PIC, alat {tool_label} masih hilang "
                        f"lebih dari {ESCALATE_WORK_HOURS} jam kerja"
                    )
                    print(
                        f"Escalate {tool} "
                        f"({work_hours:.1f} jam kerja sejak "
                        f"{state['since'].strftime('%Y-%m-%d %H.%M')})"
                    )
                    notify_result = notify_tool_escalated(
                        tool,
                        work_hours=work_hours,
                        missing_since=state["since"],
                    )
                    if notify_result.get("ok") and not notify_result.get("skipped"):
                        print(f"WhatsApp PIC terkirim untuk escalate {tool}")
                    elif notify_result.get("skipped"):
                        print(
                            f"WhatsApp PIC dilewati untuk escalate {tool} "
                            f"({notify_result.get('reason') or notify_result.get('message')})"
                        )
                    else:
                        print(f"WhatsApp PIC gagal untuk escalate {tool}")

            # alat kembali atau dipinjam bersihkan status
            for tool, state in list(active_missing.items()):
                if tool in detected_tools:
                    clear_tool_missing(tool, detected=True)
                    clear_notify_key(f"escalated:{tool}")
                    print(f"Kembali terdeteksi {tool}")
                elif tool in borrowed:
                    clear_tool_missing(tool, detected=False)
                    clear_notify_key(f"escalated:{tool}")

            # Cek pinjaman terlambat dan kirim WA bila perlu
            check_and_notify_overdue_borrows()

            active_rows = get_missing_status()

    display_frame = draw_detections(frame, last_result)
    escalated_count = sum(1 for row in active_rows if row["escalated"])
    status_label = (
        f"Baseline {len(baseline) if baseline else 0} | "
        f"Hilang {len(active_rows)} | Escalate {escalated_count}"
        if baseline is not None
        else f"Sampling {sample_count}/{BASELINE_SAMPLES} | Tools {len(candidate_tools)}"
    )
    cv2.putText(
        display_frame,
        status_label,
        (20, 40),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 200, 255),
        2,
    )
    cv2.imshow("Cam3 - Inventori", display_frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

camera.release()
cv2.destroyAllWindows()
