# CatCam — Raspberry Pi 4 AI Detection Server

This directory contains the local AI detection components for CatCam.

The Raspberry Pi 4 serves as a dedicated bird-detection and species-identification
server for the Raspberry Pi Zero W camera.

## Architecture

1. The Pi Zero detects motion and captures a burst of six photographs.
2. Syncthing synchronizes the photographs to the Pi 4.
3. The Pi Zero sends a detection request to the Pi 4 over the local network.
4. The Pi 4 uses YOLOv4-tiny to detect birds. If a burst has no bird but a
   likely other animal (for example a squirrel), it is returned as `animal`.
5. The AIY Birds model attempts to identify the bird species.
6. Results are returned to the Pi Zero for classification, statistics,
   gallery display, and Discord notifications.

## Result types

`POST /detect` returns one of:

| `classification` | Meaning |
| --- | --- |
| `bird` | YOLO found a bird at or above `confidence`. Includes `photo`, `yolo_confidence`, and (if enabled) `species` and `species_score`. |
| `animal` | No bird, but all six photos were checked and one had a `cat`, `dog`, `bear` or `teddy bear` hit at 0.30 or higher, or a bird hit from 0.20 up to the bird threshold. Includes `photo`, `animal_label` and `animal_confidence`. |
| `no_bird` | Nothing qualified. |

COCO has no squirrel class, so `animal` is a heuristic for "something furry
was at the feeder". YOLO runs at a 0.10 floor and filters per class; the
thresholds are constants at the top of `detect_and_identify.py`.

The Pi 4 does not receive image data directly through the API.
It reads photographs from its locally synchronized directory.

## What the detector searches

The detector reads only the burst photos `01.jpg` to `06.jpg`. Saved photos are
already upright. Each one is cropped to the area visible in the camera's live
preview, and YOLO and AIY both use that crop. The camera's motion ROI is not
used for detection.

`POST /detect` accepts `folder`, `photo_base`, `confidence`,
`identify_species`, `timeout`, `rotation` (0, 90, 180 or 270; default 90) and
`preview_crop` (`[x, y, width, height]` fractions of the unrotated sensor frame;
default is the IMX708 preview area). An `roi` field from an older camera version
is ignored.

## CLIP second opinion

YOLO misses many birds and cannot recognise squirrels. An optional second
opinion from CLIP (a model that scores a photo against text descriptions) runs
after YOLO. For one burst it:

- scores each photo against `squirrel`, `bird`, `other animal`, `person`,
  `empty` and `fur` (a close-up of a squirrel's body or tail at the lens);
- calls a burst a **bird** at a bird score of 0.6 or higher, or an **animal**
  at a squirrel + fur score of 0.4 or higher (`BIRD_CUTOFF` and `ANIMAL_CUTOFF`
  in `clip_logic.py`);
- ranks the three most likely **species**, mixing text descriptions with
  prototypes learned from bursts you confirmed in the Gallery.

On a day of real bursts (25 with squirrels, 70 missed birds, 47 found birds) it
recovered most missed birds, kept every correct YOLO bird and kept 23 of 25
squirrel bursts, against about 10 for the YOLO animal rule; species were right
first about 70% of the time and within the top three about 93%. These numbers
come from one afternoon and 7 species: check the shadow log before trusting
them.

After a YOLO bird only that one photo is checked. Otherwise photos are checked
in order and scanning stops at the first clear bird or squirrel; an empty burst
checks all six, at about 5 seconds a photo.

### Modes

The mode is read from `/mnt/494USB/bird-models/clip/mode` on every burst, so it
changes without a restart:

| Mode | Effect |
|------|--------|
| `off` | CLIP is not run. This is also the case if the model files are missing. |
| `shadow` (default when installed) | CLIP runs and appends one line per burst to `/home/pi/bird-detector/clip_shadow.jsonl`. **Results are unchanged.** |
| `active` | CLIP can rescue a bird YOLO missed (`classification: "bird"`, `source: "clip"`, no species) and keep a squirrel burst (`animal`, label `squirrel`). A YOLO bird is never overridden. |

The response always carries a `clip` object in `shadow` and `active` mode
(`verdict`, `bird`, `animal`, `species`, `seconds`, ...). The camera ignores it
for now. Any CLIP error is logged and detection carries on unchanged.

### Setup

The Pi 4's userland is 32-bit (`armhf`), so `onnxruntime` cannot be installed.
The model is converted on a Mac to a fixed-size form that the OpenCV already in
the detector's venv can run (output identical to onnxruntime):

    pip install onnx onnxsim onnxruntime numpy pillow "tokenizers>=0.20,<0.23"
    python3 scripts/build_clip_assets.py --out-dir clip-assets --download
    python3 scripts/build_clip_assets.py --out-dir clip-assets --prototypes \
        --truth confirmed.json --photos PHOTO_ROOT

Copy `clip-assets/vision_fixed.onnx` (336 MB) and `clip-assets/prototypes.npz` to
`/mnt/494USB/bird-models/clip/`. The USB drive is mounted `noexec`, which is
fine for data files. `models/clip_text.npz` (text embeddings) is committed.
Rebuild `prototypes.npz` after confirming more bursts.

### Performance on the Pi 4

The server runs at `nice` 10, and CLIP uses 2 of the 4 cores (`THREADS` in
`clip_check.py`), so Pi-hole and Syncthing stay ahead of it. Measured DNS
latency through Pi-hole did not change while CLIP ran. The model stays loaded in
the server (roughly 0.5 GB of memory).

### Reviewing the shadow log

From a Mac with ssh access to both Pis:

    python3 scripts/clip_shadow_report.py --since 2026-12-20

It compares CLIP with YOLO and with your confirmations, and lists bursts where
CLIP saw a bird that YOLO did not. Raise the camera's non-bird retention (for
example to 72 hours) while collecting data, so empty bursts survive long enough
to check for false alarms.

## Hardware

- Raspberry Pi 4
- External USB storage for photographs and AI models
- Raspberry Pi Zero W running the CatCam camera application

## Source Files

| File | Purpose |
|------|---------|
| server/bird_detector_server.py | Authenticated HTTP detection API |
| detect_and_identify.py | YOLO bird detection and AIY species identification, then the optional CLIP second opinion |
| clip_check.py | Runs the CLIP model with OpenCV; mode switch and shadow log |
| clip_logic.py | CLIP scoring, bird/animal/species decisions (numpy only, unit tested) |
| models/clip_text.npz | Precomputed CLIP text embeddings (the model itself is not in git) |
| identify.py | AIY species identification of one cropped photo |
| preview_geometry.py | Finds the live preview's view within saved photos |
| batch_yolo.py | Batch detection utility |
| test_bird.py | Detection testing utility |
| models/yolov4-tiny.cfg | YOLO model configuration |
| models/coco.names | COCO object classification labels |

## Software Dependencies

The application uses Python 3 and the following libraries:

- OpenCV
- NumPy
- Pillow

The AIY species-identification component also requires a compatible
TensorFlow Lite runtime.

Install dependencies in a Python virtual environment. Exact package
versions should be verified against the working Pi 4 installation.

## Model Files

Large model files are intentionally excluded from GitHub.

Expected YOLO model:

    /home/pi/bird-detector/models/yolov4-tiny.weights

Expected AIY model:

    /mnt/494USB/bird-models/aiy_birds_v1.tflite

Expected AIY labels:

    /mnt/494USB/bird-models/bird-labels.txt

The repository includes the YOLO configuration and COCO labels.

## Photograph Storage

Syncthing synchronizes photographs from the Pi Zero to:

    /mnt/494USB/CatCam Wildlife

The Pi 4 detection service reads images from this location.

## Authentication

The HTTP API uses a shared authentication token.

The server reads its token from:

    /home/pi/bird-detector/server/api_token

Requests must include the HTTP header:

    X-CatCam-Token

The token must be at least 32 characters long.

Never commit the token to GitHub.

## Network Configuration

Current Pi 4 address:

    192.168.1.75

Detection API port:

    8765

The server bind address can be configured using:

    CATCAM_AI_BIND

The Pi Zero communicates with the Pi 4 over the local network.

## Service

The application runs as a systemd service:

    catcam-local-ai.service

Useful commands:

    sudo systemctl status catcam-local-ai.service
    sudo systemctl restart catcam-local-ai.service
    journalctl -u catcam-local-ai.service -n 100 --no-pager

The service should run automatically when the Pi 4 starts.

## Repository Notes

This directory contains source code and small configuration files only.

The following are intentionally excluded:

- Authentication tokens and credentials
- Python virtual environments
- Large AI model files
- Captured photographs
- Generated detection results
- Temporary backups

The live Pi 4 installation currently resides at:

    /home/pi/bird-detector

On the current installation, `detect_and_identify.py` and
`server/bird_detector_server.py` in `/home/pi/bird-detector` are symlinks into
a clone at `/home/pi/cat-cam`. `identify.py` and `preview_geometry.py` are loaded
from that clone. `identify.py` runs with `/home/pi/bird-classifier/venv`.

### Deploying changes

Changes are not deployed automatically. To deploy:

    cd /home/pi/cat-cam
    git pull --ff-only
    sudo systemctl restart catcam-local-ai.service
