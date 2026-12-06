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

def analyze_burst(folder, photo_base=None, confidence=0.25, identify_species=True,
                  rotation=DEFAULT_ROTATION, preview_crop=DEFAULT_PREVIEW_CROP):
    base = Path(photo_base) if photo_base is not None else BASE
    directory = base / folder

    if not directory.is_dir():
        raise FileNotFoundError(str(directory))

    with open(YOLO_MODELS / "coco.names") as f:
        labels = [line.strip() for line in f]

    bird_id = labels.index("bird")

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
            confThreshold=float(confidence),
            nmsThreshold=0.4
        )

        birds = [
            float(conf)
            for cls, conf in zip(
                np.asarray(classes).flatten(),
                np.asarray(confidences).flatten()
            )
            if int(cls) == bird_id
        ]

        if not birds:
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
