"""Read-only historical capture gallery; never invokes Google Vision."""
import re
import sqlite3
from contextlib import closing
import threading
import time
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import catcam_activity
import catcam_stats
import catcam_advanced

BASE_DIR = Path('/home/pi/wildlife')
# Historical capture folders always use Eastern time.
# This is independent of the user-selected display timezone.
CAPTURE_TZ = ZoneInfo('America/New_York')
LEGACY_REFRESH_SECONDS = 300
_legacy_lock = threading.Lock()
_legacy_snapshot = None
_legacy_refreshed_at = 0.0
_legacy_base_dir = None
_legacy_refreshing = False


def _capture_time(folder, display_tz):
    """Reject paths outside the archive and malformed capture folder names."""
    if folder.parent.parent != BASE_DIR:
        return None
    try:
        original = datetime.strptime(
            folder.parent.name + '/' + folder.name, '%Y-%m-%d/%H-%M-%S'
        ).replace(tzinfo=CAPTURE_TZ)
    except ValueError:
        return None
    return original.astimezone(display_tz)


def _scan_archive(known_folders):
    """Index folders with photos once, for captures older than the event database."""
    folders = {}
    if BASE_DIR.is_dir():
        for date_dir in BASE_DIR.iterdir():
            if not date_dir.is_dir() or not date_dir.name.startswith('20'):
                continue
            for burst in date_dir.iterdir():
                if not burst.is_dir():
                    continue
                if str(burst) in known_folders:
                    continue
                # The database supplies modern event counts without disk scans.
                # Index photo presence only for historical folders.
                photos = sorted(p.name for p in burst.glob('*.jpg') if p.is_file())[:6]
                if photos:
                    folders[str(burst)] = photos
    return folders


def _refresh_legacy(known_folders):
    global _legacy_snapshot, _legacy_refreshed_at, _legacy_base_dir, _legacy_refreshing
    try:
        snapshot = _scan_archive(known_folders)
        with _legacy_lock:
            _legacy_snapshot = snapshot
            _legacy_refreshed_at = time.monotonic()
            _legacy_base_dir = BASE_DIR
    finally:
        with _legacy_lock:
            _legacy_refreshing = False


def _archive_snapshot(known_folders):
    """Refresh historical photo availability off the request thread when stale."""
    global _legacy_refreshing
    with _legacy_lock:
        if _legacy_snapshot is None or _legacy_base_dir != BASE_DIR:
            # Initial discovery must finish before an All bursts response so
            # historical photos are never silently omitted from the count.
            initial = True
        else:
            initial = False
            if (not _legacy_refreshing and
                    time.monotonic() - _legacy_refreshed_at >= LEGACY_REFRESH_SECONDS):
                _legacy_refreshing = True
                threading.Thread(target=_refresh_legacy, args=(known_folders,), daemon=True,
                                 name='CatCamGalleryIndex').start()
            return _legacy_snapshot
    if initial:
        # Only one initial scan runs, even when several viewers open together.
        with _legacy_initial_lock:
            with _legacy_lock:
                if _legacy_snapshot is not None and _legacy_base_dir == BASE_DIR:
                    return _legacy_snapshot
            _refresh_legacy(known_folders)
            with _legacy_lock:
                return _legacy_snapshot


_legacy_initial_lock = threading.Lock()


# Building the matching list is the slow part on a Pi Zero, so keep recent
# lists until the database changes. Later pages then only read their photos.
CACHE_ENTRIES = 8
_cache = {}
_cache_lock = threading.Lock()
_version_conn = None
_version_path = None


def _database_version():
    """A value that changes whenever another connection commits a change."""
    global _version_conn, _version_path
    db = Path(catcam_stats.DB_PATH)
    if not db.is_file():
        return None
    if _version_path != db:
        if _version_conn is not None:
            _version_conn.close()
        _version_conn = sqlite3.connect('file:' + str(db.resolve()) + '?mode=ro',
                                        uri=True, timeout=10, check_same_thread=False)
        _version_path = db
        _cache.clear()
    return _version_conn.execute('PRAGMA data_version').fetchone()[0]


def clear_cache():
    with _cache_lock:
        _cache.clear()


def _cached_matches(mode, bird_type, start, end, start_hour, end_hour, order):
    filters = (mode, bird_type, start, end, str(start_hour), str(end_hour), order,
               catcam_advanced.get('timezone'), str(BASE_DIR))
    # One request builds at a time: the Pi Zero has a single processor core.
    with _cache_lock:
        # Read the version first, so a change made while building is not missed.
        version = _database_version()
        # All bursts also lists historical folders, which are rescanned periodically.
        if mode == 'all' and not bird_type:
            version = (version, int(time.monotonic() // LEGACY_REFRESH_SECONDS))
        cached = _cache.pop(filters, None)
        if cached is None or cached[0] != version:
            cached = (version, _find_matches(
                mode, bird_type, start, end, start_hour, end_hour, order))
        _cache[filters] = cached  # Most recently used goes last.
        while len(_cache) > CACHE_ENTRIES:
            del _cache[next(iter(_cache))]
        return cached[1]


def _find_matches(mode, bird_type, start, end, start_hour, end_hour, order):
    """Return (sorted matching bursts, available bird types)."""
    # Reuse the existing date/hour/type validation and hierarchy.
    activity = catcam_activity.get_activity(start=start or None, end=end or None,
        start_hour=start_hour or None, end_hour=end_hour or None,
        bird_type=bird_type or None)
    bird_map = {}
    for event in activity['events']:
        folder = event.get('folder')
        if folder:
            bird_map[folder] = event
    types = activity['available_bird_types']
    if bird_type:
        types = catcam_activity.get_activity()['available_bird_types']

    display_tz = ZoneInfo(catcam_advanced.get('timezone'))
    first_hour = int(start_hour) if start_hour not in ('', None) else None
    last_hour = int(end_hour) if end_hour not in ('', None) else None
    candidates = {}
    db = Path(catcam_stats.DB_PATH)
    if db.is_file():
        with closing(sqlite3.connect('file:' + str(db.resolve()) + '?mode=ro', uri=True, timeout=10)) as conn:
            for folder, classification, deleted, photo_count in conn.execute(
                    'SELECT folder, classification, deleted, photo_count FROM events WHERE folder IS NOT NULL ORDER BY id'):
                if folder:
                    candidates[folder] = (classification, bool(deleted), photo_count or 0)

    # Narrow the list before the comparatively slow path and time handling.
    legacy = {}
    if bird_type or mode in ('bird', 'review'):
        folders = [f for f, bird in bird_map.items()
                   if f in candidates and not (mode == 'review' and bird.get('confirmed_species'))]
        if bird_type and mode == 'no_bird':
            folders = [f for f in folders if candidates[f][0] in ('no_bird', 'error')]
    elif mode == 'no_bird':
        folders = [f for f, row in candidates.items() if row[0] in ('no_bird', 'error')]
    elif mode == 'animal':
        folders = [f for f, row in candidates.items() if row[0] == 'animal']
    else:
        # Only All bursts can contain historical folders lacking a database row.
        legacy = _archive_snapshot(frozenset(candidates))
        folders = candidates.keys() | legacy.keys()

    matches = []
    for folder in folders:
        classification, deleted, photo_count = candidates.get(folder, ('unknown', False, 0))
        if deleted:
            continue
        is_legacy = folder not in candidates
        if is_legacy and not legacy[folder]:
            continue
        burst = Path(folder)
        # An older database row can have photos even if its recorded count is
        # zero. Check those few exceptions without scanning ordinary bursts.
        if not is_legacy and photo_count <= 0 and not any(p.is_file() for p in burst.glob('*.jpg')):
            continue
        local = _capture_time(burst, display_tz)
        if local is None:
            continue
        if start and local.date().isoformat() < start or end and local.date().isoformat() > end:
            continue
        if first_hour is not None:
            h = local.hour
            if not (first_hour <= h <= last_hour if first_hour <= last_hour else h >= first_hour or h <= last_hour):
                continue
        matches.append((burst, local, classification, bird_map.get(folder),
                        legacy.get(folder) if is_legacy else None))
    matches.sort(key=lambda item: (item[0].parent.name, item[0].name), reverse=order == 'newest')
    return matches, types


def _manual_species(folders):
    """Confirmed species of non-bird bursts (for example a confirmed squirrel)."""
    result = {}
    db = Path(catcam_stats.DB_PATH)
    if not folders or not db.is_file():
        return result
    marks = ','.join('?' * len(folders))
    with closing(sqlite3.connect('file:' + str(db.resolve()) + '?mode=ro', uri=True, timeout=10)) as conn:
        try:
            rows = conn.execute(
                'SELECT folder, confirmed_species, species_status FROM events '
                'WHERE confirmed_species IS NOT NULL AND folder IN (%s)' % marks, folders)
            result = {folder: (species, status) for folder, species, status in rows}
        except sqlite3.OperationalError:
            pass  # An older database without these columns has no confirmations.
    return result


def gallery(mode='all', bird_type='', start='', end='', start_hour='', end_hour='', order='newest', page=1, page_size=20,
            after='', only=''):
    """List bursts. mode 'review' is bird bursts with no confirmed species.

    after is a 'date/event' cursor: return the bursts that follow it in the
    sort order, so confirming bursts cannot make later ones get skipped.
    only returns that single burst, if it still matches the filters.
    """
    for key in (after, only):
        if key and not re.fullmatch(r'\d{4}-\d{2}-\d{2}/\d{2}-\d{2}-\d{2}', key):
            raise ValueError('Invalid burst reference')
    if mode not in ('all', 'bird', 'no_bird', 'review', 'animal'):
        raise ValueError('Invalid mode')
    if order not in ('newest', 'oldest'):
        raise ValueError('Invalid order')
    try:
        page = int(page)
    except (ValueError, TypeError):
        raise ValueError('Invalid page')
    if not 1 <= page <= 100000:
        raise ValueError('Invalid page')
    matches, types = _cached_matches(
        mode, bird_type, start, end, start_hour, end_hour, order)
    total = len(matches)

    def key(item):
        return item[0].parent.name + '/' + item[0].name

    if only:
        selected = [item for item in matches if key(item) == only]
        remaining = 0
    else:
        if after:
            matches = [item for item in matches
                       if (key(item) < after if order == 'newest' else key(item) > after)]
        first = 0 if after else (page - 1) * page_size
        selected = matches[first:first + page_size]
        remaining = max(0, len(matches) - first - page_size)
    manual = _manual_species([str(item[0]) for item in selected if not item[3]])
    events = []
    for burst, local, classification, bird, legacy_photos in selected:
        # Verify only the returned page's files. The capture worker and cleanup
        # worker update the DB for modern events, so no full archive walk is needed.
        photos = (legacy_photos if legacy_photos is not None else
                  sorted(p.name for p in burst.glob('*.jpg') if p.is_file())[:6])
        if not photos:
            continue
        events.append({'date': burst.parent.name, 'event': burst.name,
            'timestamp': local.isoformat(), 'classification': 'bird' if bird else classification,
            'bird_type': bird['bird_type'] if bird else None,
            'species_confidence': bird.get('species_confidence') if bird else None,
            'detection_engine': bird.get('detection_engine') if bird else None,
            'ai_species': bird.get('ai_species') if bird else None,
            'ai_common_name': bird.get('ai_common_name') if bird else None,
            'ai_species_score': bird.get('ai_species_score') if bird else None,
            'confirmed_species': (bird.get('confirmed_species') if bird
                                  else manual.get(str(burst), (None, None))[0]),
            'species_status': (bird.get('species_status') if bird
                               else manual.get(str(burst), (None, None))[1]),
            'photos': photos})
    return {'events': events, 'total': total,
            'page': page, 'page_size': page_size, 'available_bird_types': types,
            'remaining': remaining,
            # Lets the browser continue even if a page's photos have vanished.
            'cursor': key(selected[-1]) if selected else None}
