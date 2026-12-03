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
    IMGSZ_INVENTORY,
    INVENTORY_EVERY,
    INVENTORY_EVERY_FRAMES,
    ROOT,
    YOLO_CONF_INVENTORY,
    YOLO_IOU_INVENTORY,
    draw_detections,
    get_borrowed,
    log_event,
    run_yolo,
)
from tts_util import ucap

yolo_model = YOLO(str(ROOT / "best.pt"))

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
    "Baseline digabung dari beberapa frame. Tekan Q untuk keluar."
)

frame_count = 0
last_result = None
baseline = None
candidate_tools = set()
sample_count = 0
last_check_time = 0.0
alerted = set()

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
            # Gabungkan semua kelas yang sempat terlihat, jangan kunci di 1 frame saja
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
            for tool in sorted(missing_tools):
                if tool in borrowed:
                    continue
                if tool in alerted:
                    continue
                tool_label = tool.replace("_", " ")
                ucap(f"Peringatan, alat {tool_label} tidak ada di ruangan")
                print(f"Hilang {tool}")
                alerted.add(tool)
                log_event("cam3", "missing", yolo_class=tool)
            returned_tools = alerted & detected_tools
            for tool in sorted(returned_tools):
                alerted.discard(tool)
                print(f"Kembali terdeteksi {tool}")
                log_event("cam3", "detected", yolo_class=tool)

    display_frame = draw_detections(frame, last_result)
    status_label = (
        f"Baseline {len(baseline) if baseline else 0} | Alert {len(alerted)}"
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
