# CatCam — Raspberry Pi Wildlife Camera

[![Technical docs: DeepWiki](https://img.shields.io/badge/Technical_docs-DeepWiki-blue)](https://deepwiki.com/timXTM/cat-cam)

**Documentation updated:** December 5, 2026 · **Code reviewed:** `timXTM/cat-cam`, `main`.

CatCam is a self-hosted bird-feeder camera running on a Raspberry Pi Zero W. It watches a configurable region of interest (ROI) for motion, captures six high-resolution JPEGs per motion/manual trigger, classifies the burst, and serves a LAN dashboard, galleries, and bird-activity analytics. Optional Discord delivery sends bird-positive bursts. The system can use Google Cloud Vision or an authenticated local detector on a separate Raspberry Pi 4.

> **Scope:** This repository contains the Pi Zero camera application, browser UI, and Pi 4 *client*. The Pi 4 AI server source code is included in [`pi-four/`](pi-four/). Large model weights, credentials, and the Syncthing deployment are not included. The addresses and paths below describe the current installation; they are not universal defaults.

## Documentation

- **User guide:** <https://timxtm.github.io/cat-cam/> — for everyday CatCam users. Covers the dashboard, camera controls, every Settings option, the Gallery and burst detail view, Bird Activity, troubleshooting, and an FAQ, with screenshots captured from the running camera.
- **Technical documentation:** <https://deepwiki.com/timXTM/cat-cam> — for developers exploring the codebase and implementation.

The guide is built with MkDocs Material from [`docs/`](docs/) and deployed to GitHub Pages by [`.github/workflows/docs.yml`](.github/workflows/docs.yml). The CatCam header includes a **Help** link that opens `/help`, which redirects to the published guide. The guide is hosted separately so it remains available when the camera is offline.

In the repository's **Settings → Pages**, set **Build and deployment → Source** to **GitHub Actions**. A branch-based source publishes the repository README instead of the MkDocs site. Pushes that change `docs/`, `mkdocs.yml`, `requirements-docs.txt`, or the docs workflow then rebuild and deploy the guide automatically; the workflow also supports a manual run.

```bash
python3 -m venv .venv-docs
.venv-docs/bin/pip install -r requirements-docs.txt
.venv-docs/bin/mkdocs serve
```

To refresh the screenshots, start the camera, tunnel its web port if needed, and run:

```bash
CATCAM_URL=http://127.0.0.1:18080 .venv-docs/bin/python scripts/capture_docs_screenshots.py
```

## Features

- Live MJPEG preview, camera-health status, manual trigger, configurable motion ROI and threshold, focus/autofocus, and mounting orientation.
- Automatic camera-loop watchdog: if the camera pipeline stops producing frames, CatCam exits so systemd can restart it, and the dashboard reports a stalled camera instead of a stale motion value.
- Six full-resolution photographs per burst, thumbnail cache, and date/time-organized archive.
- Two detection engines: Google Cloud Vision and authenticated Pi 4 Local AI (YOLO bird detection with optional AIY Birds species identification).
- Local AI searches everything visible in the live preview, so a bird that extends beyond the motion ROI can still be detected.
- Photo-by-photo detection records, including checked photographs, first bird-positive photograph, species estimates, and confidence scores.
- Species shown as common name followed by scientific name, including AIY estimates, bird type lists, and Discord alerts.
- Bird-positive bursts retained and optionally delivered to Discord with all six photographs.
- Squirrels and other non-bird animals: a burst with no bird but an animal-like detection is kept as `animal` (shown as **Other animal**), announced on Discord, and never auto-deleted. A person can confirm the species (for example *Eastern Gray Squirrel (Sciurus carolinensis)*).
- Conservative cleanup of fully classified non-bird bursts after the configured retention period.
- Dashboard, Settings, paginated Gallery, burst details, and Bird Activity analytics.
- In-app **Help** link and `/help` redirect to the published MkDocs user guide, plus a screenshot refresh script for the docs.
- Searchable species-confirmation dropdown with the ability to add new species.
- Species review directly on Gallery cards, a **Needs review** filter, automatic loading while scrolling, and position kept when returning from a burst.
- Persistent SQLite species catalog with case-insensitive duplicate prevention.
- Manual species confirmations stored separately from original AI estimates.
- Bird Activity identification-status filters: All, AI estimated, Manually confirmed, and Unidentified.
- Separate AI Estimate and Confirmed Species columns, plus identification-status summary counters.
- Shared navigation/header, camera-health indicators, and consistent light/dark theme.
- SQLite event history, photo-level detections, API usage, and species confirmations.

## Hardware and topology

| Component | Role | Current example |
| --- | --- | --- |
| Pi Zero W + Raspberry Pi camera | Capture, motion detection, HTTP UI, event database | `192.168.1.201:8080` |
| Pi 4 | External authenticated local AI server | `192.168.1.75:8765` |
| Shared/synchronized storage | Makes Pi Zero captures accessible to Pi 4 detector | `/mnt/494USB/CatCam Wildlife` on Pi 4 |
| LAN or trusted VPN browser | View Dashboard, Gallery, Bird Activity | `http://192.168.1.201:8080/` |

The local-AI client sends a relative burst path, image rotation, preview area, confidence threshold, and species-identification preference. It does **not** upload six JPEGs in the HTTP request. Photos must already be accessible to the Pi 4 through the configured synchronized storage. The Pi 4 server is deployed separately; its source code and setup notes are available in [`pi-four/README.md`](pi-four/README.md).

## 3D-printed enclosure

The CatCam build uses a **3D-printed case from Thingiverse**: [Thingiverse design #4375297](https://www.thingiverse.com/thing:4375297).

The case is part of the physical build; its printable design files are not included in this software repository. Consult the Thingiverse listing for the original files, designer credit, printing guidance, and license. Check camera module fit, ribbon-cable clearance, and mounting orientation before assembly. The CatCam Settings page supports camera mounting orientation and image rotation adjustments.

*The Thingiverse listing was not accessible for verification during this README update, so exact print specifications and designer attribution are not asserted here.*

## Repository layout

| File | Purpose |
| --- | --- |
| [`pi-four/`](pi-four/) | Raspberry Pi 4 AI detection server, YOLO configuration, utilities, and installation documentation |
| `wildlife_camera.py` | Camera acquisition, ROI motion, six-photo capture, background workers, web server, Discord |
| `bird_detection.py` | Google Cloud Vision integration and bird-label detection |
| `catcam_local_ai.py` | Authenticated Pi 4 detection client; no silent Vision fallback |
| `pi-four/clip_check.py`, `pi-four/clip_logic.py`, `scripts/build_clip_assets.py`, `scripts/clip_shadow_report.py` | Optional CLIP second opinion for birds, squirrels and species suggestions (shadow mode first); see [`pi-four/README.md`](pi-four/README.md#clip-second-opinion) |
| `pi-four/preview_geometry.py`, `pi-four/identify.py` | Locates the preview view within saved photos; AIY species identification |
| `catcam_advanced.py` | Validation and persistence of advanced settings |
| `catcam_stats.py` | SQLite schema, events, photo detections, Vision usage, species confirmation |
| `catcam_activity.py` | Event-based bird analytics, inferred types, hierarchical filters |
| `catcam_gallery.py` | Database-first Gallery filters and pagination; matching lists cached until the database changes; cached historical-folder discovery |
| `catcam_cleanup.py` | Safe non-bird burst and thumbnail cleanup |
| `catcam_thumbnails.py` | Background thumbnail generation/cache |
| `catcam_dashboard.html` | Dashboard and Settings interface |
| `catcam_gallery.html` | Capture Gallery |
| `catcam_event.html` | Burst details, enlarged-photo viewer, species-confirmation form |
| `catcam_bird_activity.html` | Bird Activity charts and event listing |
| `catcam_bird_gallery.html` | Legacy bird gallery template (current `/bird-gallery` route uses main Gallery) |
| `catcam_header.css`, `catcam_header.js` | Shared navigation and camera-health header |
| `catcam_species_names.py`, `catcam_bird_names.py` | Species name formatting (also serves `/catcam_species_names.js`) and the generated common-name table |
| `docs/` | MkDocs user guide source and screenshots |
| `mkdocs.yml`, `requirements-docs.txt` | User guide configuration and build dependencies |
| `scripts/capture_docs_screenshots.py` | Playwright screenshot capture for the user guide |
| `.github/workflows/docs.yml` | Builds and publishes the user guide to GitHub Pages |
| `catcam.service` | Example systemd unit |
| `update.sh` | Guarded Git update, restart, and rollback helper |
| `requirements.txt` | Python dependency notes |
| `test_catcam_activity.py` | Bird Activity analytics and identification tests |
| `test_catcam_species.py` | Species catalog and manual confirmation tests |
| `test_clip_logic.py` | CLIP scoring and decision logic (skipped where numpy/Pillow are missing) |
| `test_catcam_gallery.py`, `test_catcam_cleanup_override.py` | Gallery filtering/pagination and cleanup-protection tests |
| `test_preview_geometry.py` | Detector crop geometry and input validation tests |
| `install_catcam_bird_activity.py`, `install_catcam_bird_type_gallery.py` | Older installation/migration helpers, not the standard update path |

## Installation and operation on the Pi Zero

This repository does not provide a complete fresh-install script. Configure Raspberry Pi OS, the camera, network, credentials, and systemd separately. Install Picamera2 through Raspberry Pi OS packages rather than treating it as an ordinary pip-only dependency:

```bash
sudo apt update
sudo apt install python3-picamera2 python3-numpy python3-requests python3-pil
```

The current systemd service runs as user `pi`, with working directory `/home/pi`, command `/usr/bin/python3 /home/pi/catcam/wildlife_camera.py`, and environment file `/etc/catcam.env`. Protect that file and keep all credentials out of Git.

For an existing deployment, commit/push changes from the development machine, then:

```bash
cd /home/pi/catcam
git status --short
git pull --ff-only
python3 -m py_compile wildlife_camera.py catcam_local_ai.py catcam_stats.py catcam_activity.py
sudo systemctl restart catcam.service
sudo systemctl status catcam.service --no-pager
sudo journalctl -u catcam.service -n 100 --no-pager
```

Alternatively, `./update.sh` fetches `origin/main`, rejects a dirty working tree, fast-forwards, compiles the main Python file, restarts, and attempts a rollback on failure. Read it before use: its rollback uses `git reset --hard` after first checking for local modifications.

The Pi 4 is updated separately; see [`pi-four/README.md`](pi-four/README.md#deploying-changes). When the detection request format changes, update the Pi 4 first, then the Pi Zero.

## Storage and configuration

| Path on Pi Zero | Content |
| --- | --- |
| `/home/pi/wildlife/YYYY-MM-DD/HH-MM-SS/01.jpg` … `06.jpg` | Original burst images |
| `/home/pi/catcam_data/catcam_stats.db` | SQLite event/label/usage/confirmation history |
| `/home/pi/catcam_data/thumbnails/` | Thumbnail cache |
| `/home/pi/catcam_settings.json` | Basic ROI, threshold, and focus settings |
| `/home/pi/catcam_advanced_settings.json` | Advanced persistent settings |
| `/home/pi/.catcam-discord` | File-presence toggle for Discord sending |
| `/home/pi/catcam_local_ai_token` | Secret token for Pi 4 API |
| `/home/pi/.config/catcam/vision-credentials.json` | Google Vision credentials, if used |
| `/etc/catcam.env` | Service environment, including `DISCORD_WEBHOOK_URL` |

Advanced settings cover motion enablement, pixel difference, sampling/cooldown/burst intervals, Discord/cleanup switches, retention and cleanup cadence, thumbnail/preview parameters, mounting orientation and rotation, default gallery filter, Google Vision starting photo, detection engine, Pi 4 host/port/photo root/confidence/species toggle/timeout, and IANA timezone. Defaults and validation are defined in `catcam_advanced.py`.

**Back up the SQLite database and settings files separately.** Git does not version or roll back runtime data.

## Capture and classification pipeline

1. The camera samples frames and checks motion within the configured ROI; a manual trigger is also supported.
2. A trigger records an event and captures six high-resolution images.
3. The detection worker uses the engine recorded for the event:
   - **Google Vision:** starts with the configured image number, wraps around the burst, and stops on the first bird-positive label result. Successful photo-level results are recorded. The hard-coded budget is **900 requests per calendar month** (`MONTHLY_API_LIMIT` in `catcam_stats.py`).
   - **Local AI:** calls the authenticated Pi 4 endpoint with the synchronized burst path. The Pi 4 searches everything visible in the live preview; the ROI only controls motion triggering. See [Preview view and saved photos](#preview-view-and-saved-photos). A bird result may include the detected photo, AIY species estimate, and confidence. If no bird is found but an animal candidate is, the result is `animal` (see [Other animals](#other-animals-squirrels)). Errors are **not** silently retried through Google Vision.
4. Bird-positive bursts are preserved and optionally sent to Discord as all six originals. `animal` bursts are also sent, with a message that says no bird was found and gives the best guess. `no_bird` bursts are never sent.
5. A cleanup worker periodically deletes eligible fully classified non-bird bursts after the retention interval (default 24 hours; default check interval 15 minutes).
6. A camera watchdog checks the last successful frame or still-capture timestamp. If the camera loop produces no frame for 180 seconds, CatCam exits with a failure so systemd's `Restart=on-failure` starts it again. This recovers from libcamera pipeline timeouts that would otherwise leave the process alive but the motion loop blocked forever. The dashboard uses `camera_live` and `camera_busy` from `GET /api/status` to show a stalled-camera message rather than a frozen ROI percentage.

Incomplete or failed classification must not be treated as `no_bird`. Cleanup only ever considers `no_bird` events, so `animal` bursts are never deleted by it. Cleanup requires a `no_bird` event, six expected photos, six recorded negative photo detections, and strict path/content validation. To preview candidates without deleting anything:

```bash
cd /home/pi/catcam
python3 catcam_cleanup.py --dry-run
```

### Other animals (squirrels)

The Local AI model is COCO YOLOv4-tiny, which has no squirrel class; squirrels at a feeder are usually reported as a cat, dog, bear or teddy bear, or as a weak bird. YOLO therefore always runs at a low floor (0.10) and each hit is filtered by class:

- **bird** at or above the configured confidence: a bird result (unchanged; stops at the first bird photo).
- Otherwise, the strongest **animal candidate** across all six photos decides: `cat`, `dog`, `bear` or `teddy bear` at 0.30 or higher, or a `bird` hit between 0.20 and the bird threshold. The result is `classification: "animal"` with `photo`, `animal_label` (`"weak bird"` for the last case) and `animal_confidence`. The constants are `ANIMAL_CLASSES`, `ANIMAL_CONFIDENCE`, `WEAK_BIRD_CONFIDENCE` and `DETECT_FLOOR` in `pi-four/detect_and_identify.py`.
- Anything else is `no_bird`.

On the camera, an `animal` event is stored with `classification='animal'`, `bird_photo_count=0`, `first_bird_photo` set to the photo with the best guess, and `bird_labels_json=[<label>]`. `discord_status` starts as `pending`, so the detection worker sends the normal six-photo Discord message with `kind='animal'` (and retries it like a bird alert). The best guess is also saved as a `Possible animal: <label>` label on that photo's detection record. A person can confirm the burst in the Gallery or on the burst page. Birds are listed under **Birds** and squirrels under **Other animals (squirrels)** in the species picker; the animal catalog (`ANIMAL_SPECIES` in `catcam_species_names.py`) is Eastern gray squirrel, Fox squirrel, American red squirrel, Southern flying squirrel and Eastern chipmunk, each shown as *Common name (Scientific name)*. Confirming an animal species sets `classification='animal'` (from `bird`, `no_bird` or `animal`), so the burst stays out of Bird Activity, and the species protects it from cleanup. Removing the confirmation restores the original AI classification. Confirming a bird species still sets `bird`. This is a heuristic that keeps likely animals for review; it does not name the animal, and it can still miss some frames.

The Discord file toggle is enabled with `touch /home/pi/.catcam-discord` and disabled with `rm -f /home/pi/.catcam-discord`; the advanced Discord setting and configured webhook must also permit delivery.

### Preview view and saved photos

Saved photos use the full 4608x2592 sensor frame. The 640x480 preview and 320x240 motion stream show only its centre (about 2304x1728 on the IMX708), so saved photos include more around the edges.

At startup CatCam reads this area from the camera's `ScalerCrop` metadata and logs it as `Preview crop within full photo`. Each Local AI request sends it as `preview_crop` (`[x, y, width, height]`, as fractions of the unrotated sensor frame) with `rotation` (the clockwise rotation applied to saved photos). The Pi 4 crops the upright photo to that area for both YOLO and AIY. Google Vision receives the whole photo.

Picamera2's `RGB888` arrays are ordered blue, green, red; the live preview reverses the channels before JPEG encoding.

## Species identification and manual confirmation

CatCam distinguishes automated species estimates from human-confirmed identifications.

### Automated identification

- Google Vision labels are interpreted using the species and broader-category rules in `catcam_activity.py`.
- Local AI can return an AIY scientific species name and confidence score.
- AIY scientific names are translated to English common names using CatCam's curated aliases, then the generated table in `catcam_bird_names.py` (from Wikidata). A few labels without an English name stay scientific.
- The original AI estimate remains stored even when a person confirms a different species.
- Automated predictions are estimates, not verified identifications.

### Manual confirmation

Open a bird-positive burst's Event Details page to confirm its species.

1. Select a species using the searchable dropdown.
2. If the species is missing, select **Add new species**.
3. Enter the new species name and save it to the catalog.
4. Select the species and confirm the identification.

Adding a new species does not automatically confirm the current burst.

Species added by users are stored in the SQLite `species_catalog` table and remain available for future confirmations. The catalog combines built-in species with user-added entries.

Confirmations are saved per burst, not per photograph. They can be changed or cleared.

CatCam stores `confirmed_species` and `species_status` separately from the original AI estimate. A confirmed species takes precedence in Gallery and Bird Activity displays, while the original estimate remains available for comparison.

Any saved burst can receive a manual confirmation: a bird species marks it `bird`, and a squirrel or other animal species marks it `animal`. Unknown species must first be added to the catalog. Invalid species names, including names containing control characters, are rejected.

Saving or clearing a confirmation does not rerun detection, modify photographs, or consume Google Vision requests.

### Bird Activity identification status

Bird Activity includes an Identification Status filter:

- **All:** All matching bird-positive events.
- **AI estimated:** A species estimate exists without manual confirmation.
- **Manually confirmed:** A person has confirmed the species.
- **Unidentified:** No species estimate or confirmation is available.

The Bird Type filter remains available and uses the best identification: human confirmation when present, otherwise the automated estimate.

The event table includes separate AI Estimate and Confirmed Species columns, allowing the original prediction to remain visible.

Summary counters distinguish confirmed, estimated, and unidentified events. Counts represent capture events (bursts), not individual photographs or unique bird visits.

## Web interface and API

| Route | Function |
| --- | --- |
| `/`, `/?tab=dashboard` | Dashboard, camera preview, controls |
| `/?tab=settings` | Settings, detection engine, conditional Vision usage |
| `/help`, `/help/` | Redirects to the published user guide on GitHub Pages |
| `/gallery` | Paginated historical Gallery |
| `/event?date=YYYY-MM-DD&event=HH-MM-SS` | Burst detail and enlarged-photo viewer |
| `/bird-activity` | Bird Activity charts |
| `GET /api/status` | Camera health; `camera_live` is true when a frame was captured within 90 seconds, `camera_busy` is true during a burst, and `camera_age_seconds` reports the age of the last frame |
| `GET /api/statistics` | Event and API usage statistics |
| `GET /api/gallery` | Gallery events, pagination, filters |
| `GET /api/bird-activity` | Event-based bird analytics |
| `GET /api/advanced-settings` | Read advanced settings |
| `POST /api/advanced-settings` | Update advanced settings |
| `POST /settings` | Save basic camera settings |
| `POST /trigger` | Manual capture request |
| `GET /api/species-options` | List available species, including user-added entries |
| `POST /api/species-add` | Add a species to the persistent SQLite catalog |
| `POST /api/species-confirmation` | Set or clear species for a bird-positive burst |
| `/stream.mjpg` | Live MJPEG |
| `/photo/...`, `/thumb/...` | Full JPEG and cached thumbnail |

Gallery query parameters: `mode=all|bird|review|no_bird|animal` (`review` is bird bursts without a confirmed species; `no_bird` includes classification errors; `animal` is bursts kept as other animals), `after=YYYY-MM-DD/HH-MM-SS` (return the bursts following this one in sort order), `only=YYYY-MM-DD/HH-MM-SS` (return that burst if it still matches), `bird_type`, `start`, `end`, `start_hour`, `end_hour`, `order=newest|oldest`, `page`. Default page size is 20. Responses include `cursor` and `remaining`; the Gallery page uses `after` so that confirmations cannot cause bursts to be skipped.

Performance: the matching list is built once per filter and reused until the database changes; the page requests the next batch in advance; browsers keep thumbnails of finished bursts for 30 days. A changed thumbnail size or quality applies to new thumbnails only.

Bird Activity query parameters: `start`, `end` (`YYYY-MM-DD`), optional `start_hour`, `end_hour` (0–23, including overnight ranges), and `bird_type`. The response includes `total_events`, `by_hour`, `by_day`, `by_bird_type`, `available_bird_types`, and matching events. Broader filters such as `Cardinal` may include more specific types such as `Northern cardinal`.

**Metric definition:** A bird-positive capture event counts **one burst**, not six photos, not the number of bird labels, and not necessarily one unique bird visit. Repeated triggers can create multiple events.

Species confirmation request body:

```json
{"date":"2026-10-21","event":"18-59-45","species":"Northern Cardinal"}
```

Send JSON to `POST /api/species-confirmation`. Set `"species": null` to clear a confirmation. The capture must exist. A bird species sets the event to `bird`; one of the animal species sets it to `animal`. Both record the previous classification as `original_ai_classification`, and clearing the confirmation restores it.


### Species catalog API

`GET /api/species-options` returns the available species for the confirmation dropdown. Each entry in `species_options` has `value`, `label` (*Common name (Scientific name)*) and `group` (`bird` or `animal`).

`POST /api/species-add` accepts a JSON object containing a species name.

Example request body:

    {"species": "Purple finch"}

User-added species persist in SQLite and are available for future confirmations. Adding a species does not automatically confirm the current event.

### Identification-status filtering

`GET /api/bird-activity` supports the existing date, hour, and bird-type filters, plus the optional `identification_status` parameter.

Accepted values:

- `confirmed` — manually confirmed species.
- `estimated` — AI-estimated species without manual confirmation.
- `unidentified` — no species estimate or confirmation.

Omit the parameter to include all identification statuses.

The Bird Activity response includes identification-status summary counts and separate AI-estimated and confirmed species information.

**Timezone caveat:** Gallery display supports the configurable IANA timezone, but Bird Activity analytics currently use `America/New_York` in `catcam_activity.py`, and Gallery interprets folder names initially in that timezone. Changing the display timezone is not yet a full system-wide timezone migration.

## Tests and troubleshooting

### Automated test coverage

The current automated suites contain 40 tests:

- 9 Bird Activity tests covering analytics, species estimates, confirmations, and identification-status filtering.
- 11 species tests covering the persistent catalog, duplicates, validation, confirmations, and clearing confirmations.
- 12 Gallery tests covering filtering (including `animal`), review, cursors, caching, and pagination.
- 4 species name tests covering common-name lookup and display.
- 6 cleanup tests covering protection of manually confirmed captures, squirrel confirmation and its reversal, and `animal` bursts.
- 3 detector geometry tests covering rotation, the preview area, and input validation.

The species tests use temporary SQLite databases rather than the production database.

### Configurable database path

The production SQLite database defaults to:

    /home/pi/catcam_data/catcam_stats.db

For isolated testing, set the `CATCAM_STATS_DB_PATH` environment variable before importing `catcam_stats.py`.

This override is intended for testing and controlled deployments. Do not change the production database path without planning a data migration.

### Validation limitations

Unit tests and static JavaScript checks do not replace live browser, HTTP, camera, Discord, or Pi 4 integration testing.


```bash
cd /home/pi/catcam
python3 -m unittest -v test_catcam_activity.py test_catcam_species.py test_catcam_gallery.py test_catcam_cleanup_override.py test_preview_geometry.py test_catcam_names.py
python3 -m py_compile wildlife_camera.py bird_detection.py catcam_local_ai.py catcam_stats.py catcam_activity.py catcam_gallery.py catcam_cleanup.py catcam_advanced.py
curl -sS http://192.168.1.201:8080/api/status
curl -sS 'http://192.168.1.201:8080/api/gallery?mode=bird&page=1'
sudo journalctl -u catcam.service -n 100 --no-pager
```

Check Pi 4 local-AI health with the shared token (the unauthenticated endpoint can return `Unauthorized`):

```bash
TOKEN=$(cat /home/pi/catcam_local_ai_token)
curl -sS --max-time 10 -H "X-CatCam-Token: $TOKEN" http://192.168.1.75:8765/health
unset TOKEN
```

- **Camera offline/checking:** inspect `GET /api/status`, service logs, and camera initialization. `camera_live: false` with an increasing `camera_age_seconds` means the camera loop has stalled; the dashboard shows a stalled-camera message instead of the last ROI value. The watchdog should exit the process after 180 seconds and systemd should restart it. The shared header uses recent camera frames, not an extra camera stream.
- **Gallery missing photos:** non-bird originals may have been removed by retention; thumbnails do not substitute for originals.
- **No Discord notification:** check event classification, advanced Discord toggle, `/home/pi/.catcam-discord`, environment webhook, and logs.
- **Pi 4 detection failure:** verify service, matching tokens, synchronized files, network, and timeout; do not interpret failure as a negative detection.
- **Unexpected species:** review AI confidence, per-photo labels, and human confirmation. Predictions are not verified identifications.
- **Update blocked:** inspect `git status --short` before pulling; avoid overwriting local edits.

## Security and limitations

- Designed for a **trusted LAN or VPN**, **not public internet exposure**. The web server has no application-level login or authorization for settings, manual trigger, or species-confirmation writes.
- Do not commit webhook URLs, service-account credentials, tokens, photo archives, or the runtime database.
- Pi 4 server source code and setup notes are included in `pi-four/`; model installation and Syncthing configuration remain external.
- Changing detection settings does not automatically reprocess historical bursts.
- Existing unit tests focus on Bird Activity logic; hardware capture, browser UI, Discord, and Pi 4 integration require separate end-to-end testing.
