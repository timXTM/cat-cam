import json
import subprocess
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

# This file is run through a symlink on the Pi 4; find its repository neighbours.
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from preview_geometry import DEFAULT_PREVIEW_CROP, DEFAULT_ROTATION, preview_box

BASE = Path("/mnt/494USB/CatCam Wildlife")
YOLO_MODELS = Path.home() / "bird-detector" / "models"
AIY_MODEL = "/mnt/494USB/bird-models/aiy_birds_v1.tflite"
AIY_LABELS = "/mnt/494USB/bird-models/bird-labels.txt"

# COCO has no squirrel class, but squirrels at the feeder are usually reported
# as one of these. A burst with no bird but one of these hits is kept as an
# "animal" burst instead of being treated as empty (and auto-deleted).
ANIMAL_CLASSES = ("cat", "dog", "bear", "teddy bear")
ANIMAL_CONFIDENCE = 0.30
# A bird hit below the bird threshold is also worth keeping.
WEAK_BIRD_CONFIDENCE = 0.20
# YOLO always runs at this floor; hits are then filtered per class.
DETECT_FLOOR = 0.10

def analyze_burst(folder, photo_base=None, confidence=0.25, identify_species=True,
                  rotation=DEFAULT_ROTATION, preview_crop=DEFAULT_PREVIEW_CROP):
    """YOLO detection, plus the optional CLIP second opinion (see clip_check.py)."""
    result = _analyze_with_yolo(folder, photo_base, confidence, identify_species,
                                rotation, preview_crop)
    try:
        import clip_check
        run_mode = clip_check.mode()
        if run_mode != "off":
            base = Path(photo_base) if photo_base is not None else BASE
            scan = clip_check.scan(base / folder, result, rotation, preview_crop)
            if scan:
                clip_check.log_shadow(folder, result, scan, run_mode)
                import clip_logic
                result = clip_logic.merge(result, scan, run_mode)
    except Exception as exc:  # CLIP is an extra: it must never break detection
        print(f"CLIP second opinion skipped: {exc}", flush=True)
    return result


def _analyze_with_yolo(folder, photo_base=None, confidence=0.25, identify_species=True,
                       rotation=DEFAULT_ROTATION, preview_crop=DEFAULT_PREVIEW_CROP):
    base = Path(photo_base) if photo_base is not None else BASE
    directory = base / folder

    if not directory.is_dir():
        raise FileNotFoundError(str(directory))

    with open(YOLO_MODELS / "coco.names") as f:
        labels = [line.strip() for line in f]

    bird_id = labels.index("bird")
    animal_ids = {labels.index(name): name for name in ANIMAL_CLASSES}

    yolo = cv2.dnn_DetectionModel(
        str(YOLO_MODELS / "yolov4-tiny.weights"),
        str(YOLO_MODELS / "yolov4-tiny.cfg")
    )
    yolo.setInputParams(
        size=(416, 416),
        scale=1/255,
        swapRB=True
    )

    start = time.time()
    photos_checked = 0
    best_animal = None  # (confidence, label, photo name)

    # Only the six burst photos: Syncthing may briefly expose temporary JPEGs.
    for photo in (directory / f"{n:02d}.jpg" for n in range(1, 7)):
        if not photo.is_file():
            continue
        photos_checked += 1

        # Saved photos are already upright, so crop them directly.
        with Image.open(photo) as image:
            box = preview_box(image.size, rotation, preview_crop)
            crop = image.crop(box).convert("RGB")

            frame = cv2.cvtColor(
                np.asarray(crop),
                cv2.COLOR_RGB2BGR
            )

        classes, confidences, boxes = yolo.detect(
            frame,
            confThreshold=min(float(confidence), DETECT_FLOOR),
            nmsThreshold=0.4
        )

        hits = list(zip(
            (int(c) for c in np.asarray(classes).flatten()),
            (float(c) for c in np.asarray(confidences).flatten())
        ))
        birds = [conf for cls, conf in hits
                 if cls == bird_id and conf >= float(confidence)]

        if not birds:
            # Not a bird: remember the strongest non-bird animal candidate.
            for cls, conf in hits:
                if cls in animal_ids and conf >= ANIMAL_CONFIDENCE:
                    label = animal_ids[cls]
                elif cls == bird_id and conf >= WEAK_BIRD_CONFIDENCE:
                    label = "weak bird"
                else:
                    continue
                if best_animal is None or conf > best_animal[0]:
                    best_animal = (conf, label, photo.name)
            continue

        # YOLO found a bird. Run AIY only when enabled.
        if not identify_species:
            return {
                "classification": "bird",
                "photo": photo.name,
                "photos_checked": photos_checked,
                "yolo_confidence": round(max(birds), 4),
                "species": None,
                "species_score": None,
                "elapsed_seconds": round(time.time() - start, 2),
            }

        completed = subprocess.run(
            [
                str(Path.home() / "bird-classifier/venv/bin/python"),
                str(HERE / "identify.py"),
                str(photo),
                *(str(value) for value in box),
            ],
            capture_output=True,
            text=True,
            check=True,
        )

        identification = json.loads(completed.stdout)

        return {
            "classification": "bird",
            "photo": photo.name,
            "photos_checked": photos_checked,
            "yolo_confidence": round(max(birds), 4),
            "species": identification["species"],
            "species_score": identification["species_score"],
            "elapsed_seconds": round(time.time() - start, 2),
        }

    if best_animal is not None:
        conf, label, name = best_animal
        return {
            "classification": "animal",
            "photo": name,
            "photos_checked": photos_checked,
            "animal_label": label,
            "animal_confidence": round(conf, 4),
            "species": None,
            "elapsed_seconds": round(time.time() - start, 2),
        }

    return {
        "classification": "no_bird",
        "photo": None,
        "photos_checked": photos_checked,
        "species": None,
        "elapsed_seconds": round(time.time() - start, 2),
    }

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python detect_and_identify.py YYYY-MM-DD/HH-MM-SS")
        sys.exit(1)

    result = analyze_burst(sys.argv[1])
    print(json.dumps(result, indent=2))
