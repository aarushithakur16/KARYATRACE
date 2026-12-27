"""Computer Vision Material Verification Service (OpenCV + optional YOLO).

Important engineering & safety boundaries:
- Object counting from 2D photographs is an assistive estimate, NOT a substitute
  for calibrated weighbridges or industrial metrology.
- Physical weight or dimensional tolerances cannot be inferred from ordinary photos.
- When no trained YOLO weights are configured via YOLO_MODEL_PATH, the service
  runs in clearly labelled OpenCV Contour Demo Mode and never presents simulated
  or heuristic detections as a trained industrial YOLO model.
- Human confirmation is always required before any ledger or quantity change.
"""

from __future__ import annotations

import json
import secrets
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.config import settings
from app.storage import get_storage

SUPPORTED_CATEGORIES = {
    "bolts_fasteners": "Bolts & Fasteners",
    "steel_bars": "Steel Bars & Shafts",
    "sheet_brackets": "Sheet Metal Brackets",
    "flanges_rings": "Machined Flanges & Rings",
    "metal_components": "General Metal Components",
}

# BGR colors matching KaryaTrace palette: Forest Green (#315B48) & Sage Green (#779782)
BGR_FOREST = (72, 91, 49)
BGR_SAGE = (130, 151, 119)
BGR_WHITE = (255, 255, 255)


def _run_yolo_if_configured(image_path: Path) -> Optional[Tuple[List[Dict[str, Any]], str]]:
    if not settings.YOLO_MODEL_PATH:
        return None
    model_path = Path(settings.YOLO_MODEL_PATH)
    if not model_path.exists():
        return None
    try:
        from ultralytics import YOLO  # type: ignore

        model = YOLO(str(model_path))
        results = model.predict(source=str(image_path), verbose=False, conf=0.35)
        detections: List[Dict[str, Any]] = []
        for r in results:
            for box in r.boxes:
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                conf = float(box.conf[0].item())
                cls_id = int(box.cls[0].item())
                label = r.names.get(cls_id, "component")
                detections.append(
                    {"bbox": [x1, y1, x2 - x1, y2 - y1], "confidence": round(conf, 3), "label": label}
                )
        return detections, f"YOLO ({model_path.name})"
    except Exception:
        return None


def _run_opencv_contour_demo(img: np.ndarray) -> List[Dict[str, Any]]:
    """OpenCV preprocessing + contour-based object estimator for demo/untrained mode."""
    h, w = img.shape[:2]
    min_area = max(120.0, (h * w) * 0.0004)
    max_area = (h * w) * 0.35

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # Combine Otsu threshold and adaptive edge mask for metallic parts on light/neutral benches
    _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    edges = cv2.Canny(blurred, 45, 135)
    combined = cv2.bitwise_or(thresh, edges)

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    detections: List[Dict[str, Any]] = []

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < min_area or area > max_area:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        if bw < 8 or bh < 8:
            continue
        aspect = max(bw, bh) / max(1, min(bw, bh))
        if aspect > 18:
            continue
        # Heuristic confidence based on contour solidity
        hull = cv2.convexHull(cnt)
        hull_area = cv2.contourArea(hull) or 1.0
        solidity = min(1.0, area / hull_area)
        conf = round(min(0.92, max(0.45, 0.52 + 0.38 * solidity)), 3)
        detections.append(
            {
                "bbox": [int(x), int(y), int(bw), int(bh)],
                "confidence": conf,
                "label": "detected_part",
            }
        )

    # Sort largest/highest confidence first and cap to reasonable visual clutter limit
    detections.sort(key=lambda d: d["confidence"], reverse=True)
    return detections[:120]


def analyze_material_image(
    *,
    stored_filename: str,
    material_category: str = "metal_components",
    reported_qty: Optional[float] = None,
) -> Dict[str, Any]:
    """Run OpenCV preprocessing and YOLO (or clearly labelled OpenCV Demo Mode) on an uploaded image."""
    storage = get_storage()
    img_path = storage.load_path(stored_filename)

    img = cv2.imread(str(img_path))
    if img is None:
        raise ValueError("Unable to decode image with OpenCV. Ensure the file is a valid JPEG, PNG, or WebP.")

    yolo_res = _run_yolo_if_configured(img_path)
    if yolo_res is not None:
        detections, model_name = yolo_res
        detection_mode = "yolo"
    else:
        detections = _run_opencv_contour_demo(img)
        detection_mode = "opencv_contour_demo"
        model_name = "OpenCV Contour Estimator (Demo Mode — Not a trained YOLO model)"

    detected_count = len(detections)
    avg_conf = round(sum(d["confidence"] for d in detections) / detected_count, 3) if detected_count > 0 else 0.0

    # Render annotated preview image
    annotated = img.copy()
    for idx, det in enumerate(detections, start=1):
        x, y, bw, bh = det["bbox"]
        color = BGR_FOREST if det["confidence"] >= 0.7 else BGR_SAGE
        cv2.rectangle(annotated, (x, y), (x + bw, y + bh), color, 2)
        tag = f"#{idx} {int(det['confidence'] * 100)}%"
        cv2.rectangle(annotated, (x, max(0, y - 18)), (x + 76, y), color, -1)
        cv2.putText(annotated, tag, (x + 3, max(12, y - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.4, BGR_WHITE, 1)

    ok, buf = cv2.imencode(".jpg", annotated, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
    if not ok:
        raise RuntimeError("Failed to encode annotated preview image.")

    annotated_filename = f"cv_{secrets.token_hex(12)}.jpg"
    annotated_path = Path(settings.UPLOAD_DIR).resolve() / annotated_filename
    annotated_path.write_bytes(buf.tobytes())

    mismatch_flagged = False
    if reported_qty is not None and reported_qty > 0:
        diff_ratio = abs(detected_count - reported_qty) / max(1.0, reported_qty)
        if diff_ratio > 0.15:
            mismatch_flagged = True

    cat_label = SUPPORTED_CATEGORIES.get(material_category, "Metal Components")
    if detected_count == 0:
        summary = (
            f"No distinct {cat_label.lower()} contours were isolated under current lighting/contrast. "
            "Verify manually before updating any challan quantity."
        )
    elif mismatch_flagged and reported_qty is not None:
        summary = (
            f"Estimated {detected_count} visible items ({avg_conf * 100:.1f}% avg confidence) vs "
            f"reported {reported_qty:g}. Potential count mismatch — human verification required."
        )
    else:
        summary = (
            f"Estimated {detected_count} visible {cat_label.lower()} ({avg_conf * 100:.1f}% avg confidence). "
            "Visual count only — does not certify physical weight, dimensions, or metallurgical quality."
        )

    return {
        "annotated_filename": annotated_filename,
        "material_category": material_category,
        "reported_qty": reported_qty,
        "detected_count": detected_count,
        "confidence_score": avg_conf,
        "detection_mode": detection_mode,
        "model_name": model_name,
        "mismatch_flagged": mismatch_flagged,
        "summary": summary,
        "detections_json": json.dumps(detections),
    }
