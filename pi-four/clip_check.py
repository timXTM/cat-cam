"""CLIP second opinion for the Pi 4 detector (OpenCV runner, mode, shadow log).

Needs, on the Pi 4 (see pi-four/README.md, "CLIP second opinion"):
  /mnt/494USB/bird-models/clip/vision_fixed.onnx   the CLIP image model
  pi-four/models/clip_text.npz                     text embeddings (in git)
  /mnt/494USB/bird-models/clip/prototypes.npz      optional, learned from confirmed bursts
  /mnt/494USB/bird-models/clip/mode                 'off', 'shadow' (default) or 'active'

shadow logs what CLIP would have said and changes nothing; active lets it
rescue missed birds and keep squirrel bursts. Any failure here is swallowed
by the caller: CLIP must never break detection.
"""
import json
import os
import threading
import time
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import clip_logic
from preview_geometry import preview_box

CLIP_DIR = Path(os.environ.get("CATCAM_CLIP_DIR", "/mnt/494USB/bird-models/clip"))
MODEL = CLIP_DIR / "vision_fixed.onnx"
PROTOTYPES = CLIP_DIR / "prototypes.npz"
MODE_FILE = CLIP_DIR / "mode"
TEXT = Path(__file__).resolve().parent / "models" / "clip_text.npz"
SHADOW_LOG = Path.home() / "bird-detector" / "clip_shadow.jsonl"
THREADS = 2  # leave half the cores for Pi-hole, Syncthing and the rest

_lock = threading.Lock()
_net = None
_assets = None
_assets_stamp = None


def mode():
    """'off', 'shadow' or 'active'. Default: shadow when the model is installed."""
    if not MODEL.is_file() or not TEXT.is_file():
        return "off"
    try:
        value = MODE_FILE.read_text().strip().lower()
    except OSError:
        return "shadow"
    return value if value in ("off", "shadow", "active") else "shadow"


def _load():
    """Load the model and text assets once; reload prototypes when they change."""
    global _net, _assets, _assets_stamp
    stamp = PROTOTYPES.stat().st_mtime if PROTOTYPES.is_file() else None
    if _net is not None and _assets is not None and stamp == _assets_stamp:
        return
    if _net is None:
        _net = cv2.dnn.readNetFromONNX(str(MODEL))
    text = np.load(TEXT, allow_pickle=False)
    proto_names = proto_emb = None
    if stamp is not None:
        proto = np.load(PROTOTYPES, allow_pickle=False)
        proto_names, proto_emb = list(proto["names"]), proto["embeddings"]
    _assets = clip_logic.Assets(
        list(text["class_names"]), text["class_emb"],
        list(text["species_names"]), text["species_emb"], proto_names, proto_emb)
    _assets_stamp = stamp


def _embedder(rotation, preview_crop):
    names = _net.getUnconnectedOutLayersNames()

    def embed(photo):
        with Image.open(photo) as image:
            crop = image.crop(preview_box(image.size, rotation, preview_crop)).convert("RGB")
        _net.setInput(clip_logic.preprocess(crop)[None], "pixel_values")
        return clip_logic.normalize(np.asarray(_net.forward(names)[0]).reshape(-1))

    return embed


def scan(directory, yolo_result, rotation, preview_crop):
    """Run CLIP on a burst. After a YOLO bird, only that one photo is checked."""
    directory = Path(directory)
    if yolo_result.get("classification") == "bird" and yolo_result.get("photo"):
        photos = [directory / yolo_result["photo"]]
    else:
        photos = [p for p in (directory / f"{n:02d}.jpg" for n in range(1, 7)) if p.is_file()]
    if not photos:
        return None
    started = time.time()
    with _lock:
        _load()
        previous = cv2.getNumThreads()
        cv2.setNumThreads(THREADS)
        try:
            result = clip_logic.scan_burst(photos, _embedder(rotation, preview_crop), _assets)
        finally:
            cv2.setNumThreads(previous)
    result["seconds"] = round(time.time() - started, 2)
    return result


def log_shadow(folder, yolo_result, scan_result, run_mode):
    """Append one JSON line so CLIP and YOLO can be compared later."""
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "folder": folder,
        "mode": run_mode,
        "yolo": {k: yolo_result.get(k) for k in (
            "classification", "photo", "yolo_confidence", "animal_label",
            "animal_confidence", "species", "species_score")},
        "clip": scan_result,
    }
    with open(SHADOW_LOG, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, separators=(",", ":")) + "\n")
