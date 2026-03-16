from flask import Flask, request, render_template, redirect, url_for, session, g
import os
import logging
import requests
import datetime
import re
import sys
import time
import uuid
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from io import BytesIO
from urllib.parse import urlparse

from PIL import Image
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3, TXXX, ID3NoHeaderError
from mutagen.flac import FLAC
from mutagen.mp4 import MP4, MP4FreeForm, AtomDataType

def _env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AppConfig:
    mympd_api_url: str
    music_base_path: str
    web_port: int
    debug_mode: bool
    secret_key: str
    lastfm_api_key: str
    discogs_token: str
    spotify_client_id: str
    spotify_client_secret: str


def load_config():
    errors = []
    warnings = []

    mympd_api_url = os.environ.get("MYMPD_API_URL", "http://192.168.1.5:8081/api/default").strip()
    music_base_path = os.environ.get("MUSIC_BASE_PATH", "/Volumes/Multimedia/Music/clean").strip()
    secret_key = os.environ.get("FLASK_SECRET_KEY", "cue-studio-v8-artwork")
    raw_port = os.environ.get("PORT", "5001").strip()

    try:
        web_port = int(raw_port)
        if not (1 <= web_port <= 65535):
            raise ValueError
    except ValueError:
        errors.append(f"PORT must be an integer between 1 and 65535, got '{raw_port}'")
        web_port = 5001

    parsed = urlparse(mympd_api_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        errors.append("MYMPD_API_URL must be a valid http(s) URL")

    if not music_base_path or not os.path.isabs(music_base_path):
        errors.append("MUSIC_BASE_PATH must be an absolute path")
    elif not os.path.exists(music_base_path):
        warnings.append(f"MUSIC_BASE_PATH does not exist: {music_base_path}")
    elif not os.path.isdir(music_base_path):
        errors.append(f"MUSIC_BASE_PATH is not a directory: {music_base_path}")

    if secret_key == "cue-studio-v8-artwork":
        warnings.append("FLASK_SECRET_KEY is using the default value")

    if errors:
        raise SystemExit("Configuration error(s): " + "; ".join(errors))

    return AppConfig(
        mympd_api_url=mympd_api_url,
        music_base_path=music_base_path,
        web_port=web_port,
        debug_mode=_env_bool("FLASK_DEBUG", False),
        secret_key=secret_key,
        lastfm_api_key=os.environ.get("LASTFM_API_KEY", "").strip(),
        discogs_token=os.environ.get("DISCOGS_TOKEN", "").strip(),
        spotify_client_id=os.environ.get("SPOTIFY_CLIENT_ID", "").strip(),
        spotify_client_secret=os.environ.get("SPOTIFY_CLIENT_SECRET", "").strip(),
    ), warnings


APP_CONFIG, CONFIG_WARNINGS = load_config()

logging.basicConfig(
    level=logging.DEBUG if APP_CONFIG.debug_mode else logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
logger = logging.getLogger("tag-edit")

for warning in CONFIG_WARNINGS:
    logger.warning("startup_warning warning=%r", warning)

# --- Configuration ---
MYMPD_API_URL = APP_CONFIG.mympd_api_url
MUSIC_BASE_PATH = APP_CONFIG.music_base_path
WEB_PORT = APP_CONFIG.web_port
DEBUG_MODE = APP_CONFIG.debug_mode

MUSICBRAINZ_SEARCH_URL = "https://musicbrainz.org/ws/2/release/"
MUSICBRAINZ_RELEASE_URL = "https://musicbrainz.org/ws/2/release/{mbid}"
COVER_ART_ARCHIVE_URL   = "https://coverartarchive.org/release/{mbid}"
USER_AGENT = "CueStudioPro/1.0 (Flask artwork helper)"

# --- Optional API keys (leave blank to disable that source) ---
LASTFM_API_KEY = APP_CONFIG.lastfm_api_key
DISCOGS_TOKEN = APP_CONFIG.discogs_token
SPOTIFY_CLIENT_ID = APP_CONFIG.spotify_client_id
SPOTIFY_CLIENT_SECRET = APP_CONFIG.spotify_client_secret

# ── Master tag definitions ────────────────────────────────────────────────────
# Each entry defines how an internal key maps across every format we touch.
#
#  display_name  : shown in the UI
#  mympd         : myMPD / MPD field name (used in "fields" lists and FIELD_MAP)
#  cue_cmd       : CUE sheet keyword (written after REM or bare)
#  cue_rem       : True  → written as  "REM <cue_cmd> <value>"
#                  False → written as  "<cue_cmd> \"<value>\""
#  cue_quoted    : whether the value is wrapped in double-quotes in the CUE file
#  flac          : Vorbis comment tag name (FLAC)
#  mp3_easy      : EasyID3 key  (None → not writable via EasyID3)
#  mp3_txxx      : TXXX description string (None → use mp3_easy instead)
#
TAG_DEFS = {
    # key                    display_name                mympd                       cue_cmd                    cue_rem  cue_quoted  flac                           mp3_easy         mp3_txxx
    "album":               ("Album",                    "Album",                    "TITLE",                   False,   True,       "ALBUM",                       "album",          None),
    "albumartist":         ("Album Artist",             "AlbumArtist",              "PERFORMER",               False,   True,       "ALBUMARTIST",                 "albumartist",    None),
    "disc":                ("Disc",                     "Disc",                     "DISC",                    True,    False,      "DISC",                        "discnumber",     None),
    "work":                ("Work",                     "Work",                     "WORK",                    True,    True,       "WORK",                        None,             "WORK"),
    "composer":            ("Composer",                 "Composer",                 "COMPOSER",                True,    True,       "COMPOSER",                    "composer",       None),
    "conductor":           ("Conductor",                "Conductor",                "CONDUCTOR",               True,    True,       "CONDUCTOR",                   "conductor",      None),
    "label":               ("Label",                    "Label",                    "LABEL",                   True,    True,       "LABEL",                       None,             "LABEL"),
    "genre":               ("Genre",                    "Genre",                    "GENRE",                   True,    True,       "GENRE",                       "genre",          None),
    "date":                ("Date",                     "Date",                     "DATE",                    True,    False,      "DATE",                        "date",           None),
    "musicbrainz_albumid": ("MusicBrainz Album ID",     "MUSICBRAINZ_ALBUMID",      "MUSICBRAINZ_ALBUMID",     True,    True,       "MUSICBRAINZ_ALBUMID",         None,             "MusicBrainz Album Id"),
    "musicbrainz_releasegroupid": ("MusicBrainz Release Group ID", "MUSICBRAINZ_RELEASEGROUPID", "MUSICBRAINZ_RELEASEGROUPID", True, True, "MUSICBRAINZ_RELEASEGROUPID", None,        "MusicBrainz Release Group Id"),
}
# ─────────────────────────────────────────────────────────────────────────────

# Derived convenience structures (all generated from TAG_DEFS — do not edit manually)
_D = TAG_DEFS  # shorthand

TAG_SCHEME = {
    k: {
        "display_name": v[0],
        "cue": {"cmd": v[2], "is_rem": v[3], "quoted": v[4]},
    }
    for k, v in _D.items()
}

FIELD_MAP = {k: v[1] for k, v in _D.items()}

# Per-format write maps — used in write_to_audio()
FLAC_MAP    = {k: v[5]                    for k, v in _D.items() if v[5]}
MP3_EASY    = {k: v[6]                    for k, v in _D.items() if v[6] is not None}
MP3_TXXX    = {k: v[7]                    for k, v in _D.items() if v[7] is not None}
MP4_MAP = {
    "album": "\xa9alb",
    "albumartist": "aART",
    "composer": "\xa9wrt",
    "genre": "\xa9gen",
    "date": "\xa9day",
}
MP4_FREEFORM = {
    "work": "WORK",
    "conductor": "CONDUCTOR",
    "label": "LABEL",
    "musicbrainz_albumid": "MusicBrainz Album Id",
    "musicbrainz_releasegroupid": "MusicBrainz Release Group Id",
}
TRACK_MATCH_FETCH_LIMIT = 2

# myMPD field names for use in "fields" lists
MYMPD_FIELDS = [v[1] for v in _D.values()]
# Full field list for track-level searches (adds track-specific fields)
MYMPD_TRACK_FIELDS = ["Uri"] + MYMPD_FIELDS + ["Title", "Track", "Duration"]



FILE_RE  = re.compile(r"^\s*FILE\b",  re.IGNORECASE)
TRACK_RE = re.compile(r"^\s*TRACK\s+\d+\b", re.IGNORECASE)

app = Flask(__name__)
app.secret_key = APP_CONFIG.secret_key

# Make _flatten available as a Jinja filter — catches any value that reaches the template raw
app.jinja_env.filters['flatten'] = lambda v: _flatten(v)


def now_ts():
    return datetime.datetime.now().strftime("%H:%M:%S")


@app.before_request
def attach_request_context():
    g.request_id = uuid.uuid4().hex[:12]
    logger.info(
        "request_start request_id=%s method=%s path=%s",
        g.request_id,
        request.method,
        request.path,
    )


def request_id():
    try:
        return getattr(g, "request_id", "no-request-id")
    except RuntimeError:
        return "no-request-id"


def start_action_log(action):
    op_id = uuid.uuid4().hex[:10]
    logger.info(
        "action_start request_id=%s op_id=%s action=%s",
        request_id(),
        op_id,
        action,
    )
    return op_id, [f"[{now_ts()}] 🧾 op={op_id} action={action}"]


def add_action_log(log, op_id, message, level="info", **fields):
    line = f"[{now_ts()}] {message}"
    log.append(line)
    field_str = " ".join(f"{k}={fields[k]!r}" for k in sorted(fields))
    suffix = f" {field_str}" if field_str else ""
    getattr(logger, level.lower())(
        "action_event request_id=%s op_id=%s message=%r%s",
        request_id(),
        op_id,
        message,
        suffix,
    )


def build_path_health(target_path=None):
    base_exists = os.path.exists(MUSIC_BASE_PATH)
    base_is_dir = os.path.isdir(MUSIC_BASE_PATH)
    base_writable = os.access(MUSIC_BASE_PATH, os.W_OK) if base_exists else False

    health = {
        "music_base_path": MUSIC_BASE_PATH,
        "base_exists": base_exists,
        "base_is_dir": base_is_dir,
        "base_writable": base_writable,
        "config_warnings": CONFIG_WARNINGS,
        "request_id": request_id(),
        "target_path": target_path or "",
        "target_exists": False,
        "target_note": "",
        "target_diag": [],
    }

    if target_path:
        exists, resolved, note = check_phys_path(target_path)
        health["target_exists"] = exists
        health["target_path"] = resolved
        health["target_note"] = note
        if not exists:
            health["target_diag"] = diagnose_path(target_path)

    return health


def render_page(template_name, **context):
    context.setdefault("path_health", build_path_health())
    return render_template(template_name, **context)


def append_path_diagnostics(log, target_path, intro=None):
    if intro:
        log.append(f"[{now_ts()}] {intro}")
    if target_path:
        exists, resolved, note = check_phys_path(target_path)
        log.append(f"[{now_ts()}] Path diagnostic: {resolved} | exists={exists} | note={note}")
        if not exists:
            for diag in diagnose_path(target_path):
                log.append(f"[{now_ts()}] {diag}")


def _flatten_dict(d):
    """Recursively flatten all list/list-repr values in a dict."""
    if not isinstance(d, dict):
        return d
    return {k: _flatten(v) if not isinstance(v, (dict, list)) or isinstance(v, list)
            else _flatten_dict(v) if isinstance(v, dict)
            else _flatten(v)
            for k, v in d.items()}


def mympd_request(method, params):
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": method,
        "params": {
            "limit": 500,
            "offset": 0,
            "sort": "Album",
            "sortdesc": False,
            "expression": ""
        }
    }
    payload["params"].update(params)
    try:
        r = requests.post(MYMPD_API_URL, json=payload, timeout=10)
        raw = r.json()
        # Flatten all list/list-repr tag values at the source so nothing leaks downstream
        if isinstance(raw, dict) and "result" in raw and isinstance(raw["result"], dict):
            data_list = raw["result"].get("data", [])
            if isinstance(data_list, list):
                raw["result"]["data"] = [_flatten_dict(item) for item in data_list]
        return raw
    except Exception as e:
        logger.exception(
            "mympd_request_failed request_id=%s method=%s params=%r",
            request_id(),
            method,
            params,
        )
        return {"error": str(e)}


def get_phys_path(uri):
    clean = uri.split('.cue/')[0] + '.cue' if '.cue/' in uri else uri
    return os.path.join(MUSIC_BASE_PATH, clean)


def get_album_folder_and_update_uri_from_track_uri(uri):
    p = get_phys_path(uri)
    folder_phys = os.path.dirname(p)

    update_uri = os.path.dirname(uri)
    if update_uri.lower().endswith('.cue'):
        update_uri = os.path.dirname(update_uri)

    return folder_phys, update_uri


def check_phys_path(folder_phys):
    """
    Try to confirm a physical folder exists, working around macOS NFD/NFC
    unicode normalisation differences on network volumes.
    Returns (exists: bool, resolved_path: str, note: str)
    """
    import unicodedata as _ud

    if os.path.isdir(folder_phys):
        return True, folder_phys, "direct match"

    # Try NFC normalised version (macOS HFS+ uses NFD internally)
    nfc = _ud.normalize("NFC", folder_phys)
    if nfc != folder_phys and os.path.isdir(nfc):
        return True, nfc, "NFC normalised"

    nfd = _ud.normalize("NFD", folder_phys)
    if nfd != folder_phys and os.path.isdir(nfd):
        return True, nfd, "NFD normalised"

    # Walk the parent to find a case/encoding-insensitive match
    parent = os.path.dirname(folder_phys)
    target = os.path.basename(folder_phys)
    if os.path.isdir(parent):
        try:
            for entry in os.listdir(parent):
                if _ud.normalize("NFC", entry).lower() == _ud.normalize("NFC", target).lower():
                    candidate = os.path.join(parent, entry)
                    if os.path.isdir(candidate):
                        return True, candidate, f"fuzzy match '{entry}'"
        except OSError:
            pass

    return False, folder_phys, "not found"


def diagnose_path(folder_phys):
    """
    Walk up the path components and report where accessibility breaks.
    Returns a list of diagnostic strings.
    """
    import unicodedata as _ud
    lines = []
    parts = []
    head = folder_phys
    while True:
        head, tail = os.path.split(head)
        if tail:
            parts.insert(0, tail)
        else:
            parts.insert(0, head)
            break

    # Build cumulative paths and check each
    cumulative = ""
    for part in parts:
        cumulative = os.path.join(cumulative, part) if cumulative else part
        exists = os.path.isdir(cumulative)
        try:
            accessible = os.listdir(cumulative) is not None
            children = len(os.listdir(cumulative))
            status = f"✅ isdir=True, {children} entries"
        except PermissionError:
            status = "❌ isdir=True but PermissionError on listdir"
        except NotADirectoryError:
            status = "❌ not a directory"
        except Exception as ex:
            status = f"❌ {type(ex).__name__}: {ex}"
        if not exists:
            status = "❌ does not exist"
        lines.append(f"  {cumulative!r}: {status}")
        if not exists:
            break  # no point going deeper

    nfc = _ud.normalize("NFC", folder_phys)
    nfd = _ud.normalize("NFD", folder_phys)
    if nfc != folder_phys:
        lines.append(f"  NFC form differs from original")
    if nfd != folder_phys:
        lines.append(f"  NFD form differs from original")
    return lines


def cue_escape(value):
    return value.replace('"', r'\"').strip()


def escape_mympd_value(value):
    return value.replace("\\", "\\\\").replace('"', '\\"').strip()


def build_fuzzy_search_expression(album="", albumartist=""):
    parts = []
    if album:
        parts.append(f'(Album =~ "{escape_mympd_value(album)}")')
    if albumartist:
        parts.append(f'(AlbumArtist =~ "{escape_mympd_value(albumartist)}")')
    return f"({' AND '.join(parts)})" if parts else ""


def build_exact_search_expression(album="", albumartist=""):
    parts = []
    if album:
        parts.append(f'(Album == "{escape_mympd_value(album)}")')
    if albumartist:
        parts.append(f'(AlbumArtist == "{escape_mympd_value(albumartist)}")')
    return f"({' AND '.join(parts)})" if parts else ""


def existing_artwork_files(folder):
    names = ["cover.jpg", "cover.jpeg", "cover.png", "folder.jpg", "folder.jpeg", "folder.png", "front.jpg", "front.jpeg", "front.png"]
    found = []
    if os.path.isdir(folder):
        for name in names:
            p = os.path.join(folder, name)
            if os.path.isfile(p):
                found.append(name)
    return found


def _flatten(v):
    """Flatten a myMPD value to a plain string.
    Handles: actual lists, JSON-array strings, Python-repr list strings."""
    if isinstance(v, list):
        return ", ".join(str(x) for x in v if x)
    if isinstance(v, str):
        s = v.strip()
        # Python repr: "['foo', 'bar']" or "['foo']"
        if s.startswith("[") and s.endswith("]"):
            try:
                import ast as _ast
                parsed = _ast.literal_eval(s)
                if isinstance(parsed, list):
                    return ", ".join(str(x) for x in parsed if x)
            except Exception:
                pass
        return s
    return str(v).strip() if v else ""


def build_album_info_from_tracks(tracks, prefer_common=False):
    if not tracks:
        return {k: "" for k in TAG_SCHEME}

    info = {}
    for k in TAG_SCHEME:
        field = FIELD_MAP[k]
        first_value = _flatten(tracks[0].get(field, ""))

        if prefer_common:
            values = {_flatten(t.get(field, "")) for t in tracks}
            info[k] = values.pop() if len(values) == 1 else first_value
        else:
            info[k] = first_value

    return info


def write_to_cue(path, tags):
    """
    Rewrite album-level tags in a CUE file.

    Rules:
      - All album tags MUST appear before the first FILE line.
      - Existing tag lines in the header are updated in-place.
      - Tags missing from the header are prepended (before everything else
        is also safe — they belong at the top before FILE).
      - Everything from the first FILE line onward is never touched.
    """
    if not os.path.exists(path):
        return False, f"Missing file: {path}"

    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        # --- Pass 1: find boundary = first FILE or TRACK line ---
        boundary = len(lines)
        for i, line in enumerate(lines):
            if FILE_RE.match(line) or TRACK_RE.match(line):
                boundary = i
                break

        header_lines = lines[:boundary]
        body_lines   = lines[boundary:]

        # --- Pass 2: build prefix map for quick matching ---
        def tag_prefix(k):
            c = TAG_SCHEME[k]["cue"]
            pre = f"REM {c['cmd']}" if c['is_rem'] else c['cmd']
            return pre.upper()

        def make_tag_line(k, v):
            c = TAG_SCHEME[k]["cue"]
            pre = f"REM {c['cmd']}" if c['is_rem'] else c['cmd']
            q = '"' if c["quoted"] else ""
            val = cue_escape(v.strip()) if c["quoted"] else v.strip()
            return f'{pre} {q}{val}{q}\n'

        # Map each header line index to a tag key it represents (first match wins)
        line_to_tag = {}
        tag_seen = set()
        for i, line in enumerate(header_lines):
            upper = line.strip().upper()
            for k in TAG_SCHEME:
                if upper.startswith(tag_prefix(k)) and k not in tag_seen:
                    line_to_tag[i] = k
                    tag_seen.add(k)
                    break

        # --- Pass 3: rebuild header, updating existing tag lines in-place ---
        replaced = {}
        new_header = []
        for i, line in enumerate(header_lines):
            k = line_to_tag.get(i)
            if k and tags.get(k):
                new_header.append(make_tag_line(k, tags[k]))
                replaced[k] = tags[k]
            else:
                new_header.append(line)

        # --- Pass 4: prepend any tags not already in the header ---
        inserted = {}
        prepend = []
        for k in TAG_SCHEME:
            if tags.get(k) and k not in tag_seen:
                prepend.append(make_tag_line(k, tags[k]))
                inserted[k] = tags[k]

        with open(path, 'w', encoding='utf-8') as f:
            f.writelines(prepend + new_header + body_lines)

        parts = []
        if replaced: parts.append(f"replaced={list(replaced)}")
        if inserted: parts.append(f"inserted={list(inserted)}")
        if not parts: parts.append("no changes")
        return True, " | ".join(parts)

    except Exception as e:
        return False, f"{type(e).__name__}: {e}"



def write_to_audio(path, tags):
    try:
        ext = os.path.splitext(path)[1].lower()

        if ext == '.flac':
            audio = FLAC(path)

            for k, v in tags.items():
                key = FLAC_MAP.get(k)
                if key:
                    audio[key] = [v]
            audio.save()
            written = [k for k in tags if FLAC_MAP.get(k)]
            return True, f"wrote {written}"

        elif ext == '.mp3':
            try:
                easy = EasyID3(path)
            except ID3NoHeaderError:
                easy = EasyID3()
                easy.filename = path

            for k, v in tags.items():
                easy_key = MP3_EASY.get(k)
                if easy_key:
                    easy[easy_key] = [v]

            easy.save()

            # TXXX fields (label, MBIDs — anything not in EasyID3)
            try:
                audio = ID3(path)
            except ID3NoHeaderError:
                audio = ID3()

            for k, desc in MP3_TXXX.items():
                if k in tags:
                    audio.delall(f"TXXX:{desc}")
                    audio.add(TXXX(encoding=3, desc=desc, text=[tags[k]]))

            audio.save(path)
            written = [k for k in tags if k in MP3_EASY or k in MP3_TXXX]
            return True, f"wrote {written}"

        elif ext in ('.m4a', '.mp4'):
            audio = MP4(path)

            for k, atom in MP4_MAP.items():
                if k not in tags:
                    continue
                if k == "date":
                    audio[atom] = [tags[k][:10]]
                else:
                    audio[atom] = [tags[k]]

            if "disc" in tags:
                try:
                    disc_no = int(str(tags["disc"]).split("/")[0])
                    audio["disk"] = [(disc_no, 0)]
                except ValueError:
                    pass

            for k, name in MP4_FREEFORM.items():
                if k in tags:
                    atom = f"----:com.apple.iTunes:{name}"
                    audio[atom] = [
                        MP4FreeForm(tags[k].encode("utf-8"), dataformat=AtomDataType.UTF8)
                    ]

            audio.save()
            written = [
                k for k in tags
                if k in MP4_MAP or k in MP4_FREEFORM or k == "disc"
            ]
            return True, f"wrote {written}"

        return False, f"Unsupported extension: {ext}"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


def is_cue_track(uri):
    return '.cue/' in str(uri).lower()


def get_cue_file_path(uri):
    return uri.split('.cue/')[0] + '.cue' if '.cue/' in str(uri).lower() else uri


def update_cue_file(path, tags):
    ok, _ = write_to_cue(path, tags)
    return ok


def update_file_tags(path, tags):
    if not os.path.exists(path):
        return False
    if str(path).lower().endswith('.cue'):
        ok, _ = write_to_cue(path, tags)
    else:
        ok, _ = write_to_audio(path, tags)
    return ok


def group_tracks_into_folders(uris):
    folder_map = {}
    for u in uris:
        p = get_phys_path(u)
        f_phys = os.path.dirname(p)

        m_uri = os.path.dirname(u)
        if m_uri.lower().endswith('.cue'):
            m_uri = os.path.dirname(m_uri)

        if m_uri not in folder_map:
            folder_map[m_uri] = {"phys": f_phys, "tracks": []}
        folder_map[m_uri]["tracks"].append(p)
    return folder_map


def apply_tags_to_album_uris(uris, tags, log):
    success_count = 0
    refresh_started = 0

    # Flatten all tag values before writing — last defence against list reprs
    tags = {k: _flatten(v) for k, v in tags.items() if v}

    log.append(f"[{now_ts()}] 🏷️ Tags to write: { {k: v for k, v in tags.items()} }")
    log.append(f"[{now_ts()}] 📋 URIs received: {len(uris)}")
    for i, u in enumerate(uris[:3]):  # log first 3 to avoid spam
        log.append(f"[{now_ts()}]   URI[{i}]: {u}")
        log.append(f"[{now_ts()}]   → phys: {get_phys_path(u)}")

    folder_map = group_tracks_into_folders(uris)
    log.append(f"[{now_ts()}] 📁 Folders resolved: {len(folder_map)}")

    for m_uri, info in folder_map.items():
        log.append(f"[{now_ts()}] --- 📂 {m_uri} ---")
        log.append(f"[{now_ts()}]   Physical (derived): {info['phys']}")

        exists, resolved, note = check_phys_path(info["phys"])
        log.append(f"[{now_ts()}]   Path check: {note} → {'✅ exists' if exists else '❌ missing'}")

        if not exists:
            log.append(f"[{now_ts()}]   ❌ Cannot proceed — folder not found on disk.")
            for diag in diagnose_path(info["phys"]):
                log.append(f"[{now_ts()}] {diag}")
            log.append(f"[{now_ts()}]   💡 MUSIC_BASE_PATH='{MUSIC_BASE_PATH}'")
            log.append(f"[{now_ts()}]   💡 Sample URI was: {list(folder_map.get(m_uri, {}).get('tracks', ['?']))[0] if folder_map.get(m_uri, {}).get('tracks') else '?'}")
            continue

        # Use the resolved (normalised) path for all file operations
        info["phys"] = resolved

        cues = [
            os.path.join(resolved, f)
            for f in os.listdir(resolved)
            if f.lower().endswith('.cue')
        ]
        all_files = sorted(os.listdir(resolved))
        log.append(f"[{now_ts()}]   Files: {all_files}")

        if cues:
            log.append(f"[{now_ts()}] 📜 Path A: CUE detected ({len(cues)} file(s)).")
            for c in cues:
                ok, detail = write_to_cue(c, tags)
                if ok:
                    success_count += 1
                    log.append(f"[{now_ts()}]   ✅ CUE: {os.path.basename(c)} — {detail}")
                else:
                    log.append(f"[{now_ts()}]   ❌ CUE FAILED: {os.path.basename(c)} | {detail}")
        else:
            unique_tracks = list(dict.fromkeys(info["tracks"]))
            log.append(f"[{now_ts()}] 🎵 Path B: No CUE. Tagging {len(unique_tracks)} audio file(s).")
            for t_path in unique_tracks:
                ok, detail = write_to_audio(t_path, tags)
                if ok:
                    success_count += 1
                    log.append(f"[{now_ts()}]   ✅ Audio: {os.path.basename(t_path)} — {detail}")
                else:
                    log.append(f"[{now_ts()}]   ❌ Audio FAILED: {os.path.basename(t_path)} | {detail}")

        refresh = mympd_request("MYMPD_API_DATABASE_UPDATE", {"uri": m_uri})
        result = refresh.get("result", {}) if isinstance(refresh, dict) else {}
        job_id = result.get("updating_db")

        if job_id is not None:
            refresh_started += 1
            log.append(f"[{now_ts()}] 📡 MPD Refresh started: {m_uri} (job {job_id})")
        elif isinstance(refresh, dict) and "error" in refresh:
            log.append(f"[{now_ts()}] ❌ MPD Refresh failed: {m_uri} | {refresh['error']}")
        else:
            log.append(f"[{now_ts()}] ℹ️ MPD Refresh accepted: {m_uri} (no new scan job started)")

    return success_count, refresh_started


def mb_headers():
    return {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _slug(s):
    """Lowercase, strip accents, collapse whitespace — for fuzzy comparison."""
    if isinstance(s, list):
        s = " ".join(str(x) for x in s if x)
    s = unicodedata.normalize("NFD", str(s) if s else "")
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip().lower()


def _score_strings(got_album, got_artist, want_album, want_artist, want_date=""):
    """Generic 0-100 relevance score for any source."""
    score = 0
    wa, wt = _slug(want_album), _slug(want_artist)
    ga, gt = _slug(got_album),  _slug(got_artist)

    if wa and ga == wa:        score += 50
    elif wa and wa in ga:      score += 25
    elif wa and ga in wa:      score += 15

    if wt and gt == wt:        score += 35
    elif wt and wt in gt:      score += 20
    elif wt and gt in wt:      score += 12

    if want_date and want_date[:4] in (got_album + got_artist):
        score += 5
    return score


def _normalise_track_titles(track_titles):
    return [_slug(t) for t in track_titles if _slug(t)]


def _score_track_lists(candidate_tracks, wanted_tracks):
    want = _normalise_track_titles(wanted_tracks)
    got = _normalise_track_titles(candidate_tracks)
    if not want or not got:
        return 0, 0, ""

    matched = sum(1 for title in want if title in set(got))
    ratio = matched / max(len(want), 1)
    bonus = 0
    if ratio >= 0.95 and len(want) >= 3:
        bonus = 40
    elif ratio >= 0.75 and len(want) >= 3:
        bonus = 28
    elif ratio >= 0.5:
        bonus = 16
    elif matched:
        bonus = 8

    return bonus, matched, f"{matched}/{len(want)} local track titles matched"


def _make_candidate(source, title, artist, date, label, country, status,
                    thumb_url, image_url, score,
                    release_id="", releasegroup_id=""):
    return {
        "source":         source,
        "release_id":     release_id,
        "releasegroup_id": releasegroup_id,
        "title":          title,
        "artist_credit":  artist,
        "date":           date,
        "label":          label,
        "country":        country,
        "status":         status,
        "thumb_url":      thumb_url,
        "image_url":      image_url,
        "image_comment":  "",
        "score":          score,
        "has_art":        bool(thumb_url or image_url),
        "track_match_count": 0,
        "track_match_total": 0,
        "track_match_note": "",
    }


# ---------------------------------------------------------------------------
# Source: MusicBrainz + Cover Art Archive  (existing, refactored)
# ---------------------------------------------------------------------------

def mb_release_search(album, albumartist, date="", label=""):
    if not album and not albumartist:
        return []
    query_parts = []
    if album:       query_parts.append(f'release:"{album}"')
    if albumartist: query_parts.append(f'artist:"{albumartist}"')
    if date:        query_parts.append(f'date:{date}')
    if label:       query_parts.append(f'label:"{label}"')
    params = {"query": " AND ".join(query_parts), "fmt": "json", "limit": 8}
    r = requests.get(MUSICBRAINZ_SEARCH_URL, params=params, headers=mb_headers(), timeout=20)
    r.raise_for_status()
    return r.json().get("releases", [])


def mb_release_detail(release_mbid):
    url = MUSICBRAINZ_RELEASE_URL.format(mbid=release_mbid)
    r = requests.get(url, params={"fmt": "json", "inc": "release-groups+labels+artist-credits+recordings+media"},
                     headers=mb_headers(), timeout=20)
    r.raise_for_status()
    return r.json()


def _mb_track_titles(release_mbid):
    detail = mb_release_detail(release_mbid)
    titles = []
    for medium in detail.get("media", []):
        for track in medium.get("tracks", []):
            if track.get("title"):
                titles.append(track["title"])
    return titles


def _itunes_track_titles(collection_id):
    r = requests.get(
        "https://itunes.apple.com/lookup",
        params={"id": collection_id, "entity": "song"},
        timeout=15,
    )
    r.raise_for_status()
    results = r.json().get("results", [])
    return [item.get("trackName", "") for item in results if item.get("wrapperType") == "track"]


def _deezer_track_titles(album_id):
    r = requests.get(f"https://api.deezer.com/album/{album_id}", timeout=15)
    r.raise_for_status()
    tracks = ((r.json().get("tracks") or {}).get("data") or [])
    return [item.get("title", "") for item in tracks if item.get("title")]


def _spotify_album_track_titles(album_id, token):
    r = requests.get(
        f"https://api.spotify.com/v1/albums/{album_id}/tracks",
        headers={"Authorization": f"Bearer {token}"},
        params={"limit": 50},
        timeout=15,
    )
    r.raise_for_status()
    return [item.get("name", "") for item in r.json().get("items", []) if item.get("name")]


def cover_art_archive_lookup(release_mbid):
    url = COVER_ART_ARCHIVE_URL.format(mbid=release_mbid)
    r = requests.get(url, headers=mb_headers(), timeout=20)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return r.json()


def choose_front_image(caa_json):
    if not caa_json:
        return None
    for img in caa_json.get("images", []):
        if img.get("front"):
            thumbs = img.get("thumbnails", {}) or {}
            return {
                "full":    img.get("image"),
                "thumb":   thumbs.get("500") or thumbs.get("250") or img.get("image"),
                "comment": img.get("comment", ""),
                "types":   img.get("types", []),
            }
    return None


def normalize_artist_credit(release):
    ac = release.get("artist-credit", [])
    parts = []
    for item in ac:
        if isinstance(item, dict):
            parts.append((item.get("name") or "") + (item.get("joinphrase") or ""))
    return "".join(parts).strip()


def extract_label_name(release):
    for item in release.get("label-info", []):
        label = item.get("label")
        if label and label.get("name"):
            return label["name"]
    return ""


def _fetch_mb_candidates(album_info):
    releases = mb_release_search(
        album=album_info.get("album", ""),
        albumartist=album_info.get("albumartist", ""),
        date=album_info.get("date", ""),
        label=album_info.get("label", ""),
    )
    candidates = []
    wanted_track_titles = album_info.get("track_titles", [])
    want_track_total = len(_normalise_track_titles(wanted_track_titles))
    for idx, release in enumerate(releases):
        mbid = release.get("id")
        if not mbid:
            continue
        artist_credit = normalize_artist_credit(release)
        label_name    = extract_label_name(release)
        rgid = (release.get("release-group") or {}).get("id", "")

        front = None
        track_bonus = 0
        track_match_count = 0
        track_note = ""
        try:
            caa   = cover_art_archive_lookup(mbid)
            front = choose_front_image(caa)
        except Exception:
            pass

        if wanted_track_titles and idx < TRACK_MATCH_FETCH_LIMIT:
            try:
                track_bonus, track_match_count, track_note = _score_track_lists(
                    _mb_track_titles(mbid),
                    wanted_track_titles,
                )
            except Exception:
                pass

        score = _score_strings(
            release.get("title", ""), artist_credit,
            album_info.get("album", ""), album_info.get("albumartist", ""),
            album_info.get("date", ""),
        ) + int(release.get("score", 0) or 0) // 10 + track_bonus

        candidate = _make_candidate(
            source="MusicBrainz",
            title=release.get("title", ""),
            artist=artist_credit,
            date=release.get("date", ""),
            label=label_name,
            country=release.get("country", ""),
            status=release.get("status", ""),
            thumb_url=front.get("thumb") if front else "",
            image_url=front.get("full")  if front else "",
            score=score,
            release_id=mbid,
            releasegroup_id=rgid,
        )
        candidate["track_match_count"] = track_match_count
        candidate["track_match_total"] = want_track_total
        candidate["track_match_note"] = track_note
        candidates.append(candidate)
    return candidates


# ---------------------------------------------------------------------------
# Source: iTunes Search API  (no key required)
# ---------------------------------------------------------------------------

def _fetch_itunes_candidates(album_info):
    album  = album_info.get("album", "")
    artist = album_info.get("albumartist", "")
    if not album and not artist:
        return []

    term = f"{artist} {album}".strip()
    try:
        r = requests.get(
            "https://itunes.apple.com/search",
            params={"term": term, "media": "music", "entity": "album", "limit": 8},
            timeout=15,
        )
        r.raise_for_status()
        results = r.json().get("results", [])
    except Exception:
        return []

    candidates = []
    wanted_track_titles = album_info.get("track_titles", [])
    want_track_total = len(_normalise_track_titles(wanted_track_titles))
    for idx, item in enumerate(results):
        got_album  = item.get("collectionName", "")
        got_artist = item.get("artistName", "")
        art_url    = item.get("artworkUrl100", "")

        # iTunes returns 100px URLs — swap to 600px
        thumb = art_url.replace("100x100bb", "300x300bb") if art_url else ""
        full  = art_url.replace("100x100bb", "600x600bb") if art_url else ""

        track_bonus = 0
        track_match_count = 0
        track_note = ""
        if wanted_track_titles and idx < TRACK_MATCH_FETCH_LIMIT and item.get("collectionId"):
            try:
                track_bonus, track_match_count, track_note = _score_track_lists(
                    _itunes_track_titles(item["collectionId"]),
                    wanted_track_titles,
                )
            except Exception:
                pass

        score = _score_strings(got_album, got_artist, album, artist,
                               album_info.get("date", "")) + track_bonus

        candidate = _make_candidate(
            source="iTunes",
            title=got_album,
            artist=got_artist,
            date=str(item.get("releaseDate", ""))[:4],
            label=item.get("copyright", ""),
            country=item.get("country", ""),
            status="",
            thumb_url=thumb,
            image_url=full,
            score=score,
        )
        candidate["track_match_count"] = track_match_count
        candidate["track_match_total"] = want_track_total
        candidate["track_match_note"] = track_note
        candidates.append(candidate)
    return candidates


# ---------------------------------------------------------------------------
# Source: Deezer  (no key required)
# ---------------------------------------------------------------------------

def _fetch_deezer_candidates(album_info):
    album  = album_info.get("album", "")
    artist = album_info.get("albumartist", "")
    if not album and not artist:
        return []

    query = f"{artist} {album}".strip()
    try:
        r = requests.get(
            "https://api.deezer.com/search/album",
            params={"q": query, "limit": 8},
            timeout=15,
        )
        r.raise_for_status()
        results = r.json().get("data", [])
    except Exception:
        return []

    candidates = []
    wanted_track_titles = album_info.get("track_titles", [])
    want_track_total = len(_normalise_track_titles(wanted_track_titles))
    for idx, item in enumerate(results):
        got_album  = item.get("title", "")
        got_artist = (item.get("artist") or {}).get("name", "")
        thumb      = item.get("cover_medium", item.get("cover", ""))
        full       = item.get("cover_xl",     item.get("cover_big", thumb))

        track_bonus = 0
        track_match_count = 0
        track_note = ""
        if wanted_track_titles and idx < TRACK_MATCH_FETCH_LIMIT and item.get("id"):
            try:
                track_bonus, track_match_count, track_note = _score_track_lists(
                    _deezer_track_titles(item["id"]),
                    wanted_track_titles,
                )
            except Exception:
                pass

        score = _score_strings(got_album, got_artist, album, artist,
                               album_info.get("date", "")) + track_bonus

        candidate = _make_candidate(
            source="Deezer",
            title=got_album,
            artist=got_artist,
            date="",
            label="",
            country="",
            status="",
            thumb_url=thumb,
            image_url=full,
            score=score,
        )
        candidate["track_match_count"] = track_match_count
        candidate["track_match_total"] = want_track_total
        candidate["track_match_note"] = track_note
        candidates.append(candidate)
    return candidates


# ---------------------------------------------------------------------------
# Source: Last.fm  (requires LASTFM_API_KEY)
# ---------------------------------------------------------------------------

def _fetch_lastfm_candidates(album_info):
    if not LASTFM_API_KEY:
        return []
    album  = album_info.get("album", "")
    artist = album_info.get("albumartist", "")
    if not album or not artist:
        return []

    try:
        r = requests.get(
            "https://ws.audioscrobbler.com/2.0/",
            params={
                "method":  "album.search",
                "album":   f"{artist} {album}",
                "api_key": LASTFM_API_KEY,
                "format":  "json",
                "limit":   8,
            },
            timeout=15,
        )
        r.raise_for_status()
        matches = r.json().get("results", {}).get("albummatches", {}).get("album", [])
    except Exception:
        return []

    candidates = []
    for item in matches:
        got_album  = item.get("name", "")
        got_artist = item.get("artist", "")

        # Last.fm returns a list of image dicts sized small/medium/large/extralarge/mega
        images = {i.get("size"): i.get("#text") for i in item.get("image", [])}
        thumb  = images.get("large") or images.get("extralarge") or ""
        full   = images.get("mega")  or images.get("extralarge") or thumb

        # Skip placeholder image
        if "2a96cbd8b46e442fc41c2b86b821562f" in (full or ""):
            continue

        score = _score_strings(got_album, got_artist, album, artist)

        candidates.append(_make_candidate(
            source="Last.fm",
            title=got_album,
            artist=got_artist,
            date="", label="", country="", status="",
            thumb_url=thumb,
            image_url=full,
            score=score,
        ))
    return candidates


# ---------------------------------------------------------------------------
# Source: Discogs  (requires DISCOGS_TOKEN)
# ---------------------------------------------------------------------------

def _fetch_discogs_candidates(album_info):
    if not DISCOGS_TOKEN:
        return []
    album  = album_info.get("album", "")
    artist = album_info.get("albumartist", "")
    if not album and not artist:
        return []

    try:
        r = requests.get(
            "https://api.discogs.com/database/search",
            params={
                "release_title": album,
                "artist":        artist,
                "type":          "release",
                "per_page":      8,
                "page":          1,
            },
            headers={
                "Authorization": f"Discogs token={DISCOGS_TOKEN}",
                "User-Agent":    USER_AGENT,
            },
            timeout=15,
        )
        r.raise_for_status()
        results = r.json().get("results", [])
    except Exception:
        return []

    candidates = []
    for item in results:
        got_album  = item.get("title", "")
        # Discogs title is often "Artist - Album", split it
        if " - " in got_album:
            got_artist, got_album = got_album.split(" - ", 1)
        else:
            got_artist = artist

        thumb = item.get("thumb", "")
        full  = item.get("cover_image", thumb)
        year  = str(item.get("year", ""))
        label = ", ".join(item.get("label", []))

        score = _score_strings(got_album, got_artist, album, artist,
                               album_info.get("date", ""))

        candidates.append(_make_candidate(
            source="Discogs",
            title=got_album,
            artist=got_artist,
            date=year,
            label=label,
            country=item.get("country", ""),
            status=item.get("format", [""])[0] if item.get("format") else "",
            thumb_url=thumb,
            image_url=full,
            score=score,
        ))
    return candidates


# ---------------------------------------------------------------------------
# Source: Spotify  (requires SPOTIFY_CLIENT_ID + SPOTIFY_CLIENT_SECRET)
# ---------------------------------------------------------------------------

_spotify_token_cache = {"token": None, "expires_at": 0}

def _get_spotify_token():
    if _spotify_token_cache["token"] and time.time() < _spotify_token_cache["expires_at"] - 30:
        return _spotify_token_cache["token"]
    r = requests.post(
        "https://accounts.spotify.com/api/token",
        data={"grant_type": "client_credentials"},
        auth=(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET),
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    _spotify_token_cache["token"]      = data["access_token"]
    _spotify_token_cache["expires_at"] = time.time() + data.get("expires_in", 3600)
    return _spotify_token_cache["token"]


def _fetch_spotify_candidates(album_info):
    if not SPOTIFY_CLIENT_ID or not SPOTIFY_CLIENT_SECRET:
        return []
    album  = album_info.get("album", "")
    artist = album_info.get("albumartist", "")
    if not album and not artist:
        return []

    try:
        token = _get_spotify_token()
        query = f"album:{album}"
        if artist:
            query += f" artist:{artist}"
        r = requests.get(
            "https://api.spotify.com/v1/search",
            params={"q": query, "type": "album", "limit": 8},
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
        r.raise_for_status()
        items = r.json().get("albums", {}).get("items", [])
    except Exception:
        return []

    candidates = []
    wanted_track_titles = album_info.get("track_titles", [])
    want_track_total = len(_normalise_track_titles(wanted_track_titles))
    for idx, item in enumerate(items):
        got_album  = item.get("name", "")
        got_artist = ", ".join(a.get("name", "") for a in item.get("artists", []))

        images = sorted(item.get("images", []), key=lambda x: -(x.get("width") or 0))
        full   = images[0].get("url", "") if images else ""
        thumb  = next((i.get("url") for i in images if (i.get("width") or 0) <= 300), full)

        track_bonus = 0
        track_match_count = 0
        track_note = ""
        if wanted_track_titles and idx < TRACK_MATCH_FETCH_LIMIT and item.get("id"):
            try:
                track_bonus, track_match_count, track_note = _score_track_lists(
                    _spotify_album_track_titles(item["id"], token),
                    wanted_track_titles,
                )
            except Exception:
                pass

        score = _score_strings(got_album, got_artist, album, artist,
                               album_info.get("date", "")) + track_bonus

        candidate = _make_candidate(
            source="Spotify",
            title=got_album,
            artist=got_artist,
            date=(item.get("release_date") or "")[:4],
            label="",
            country="",
            status=item.get("album_type", ""),
            thumb_url=thumb,
            image_url=full,
            score=score,
        )
        candidate["track_match_count"] = track_match_count
        candidate["track_match_total"] = want_track_total
        candidate["track_match_note"] = track_note
        candidates.append(candidate)
    return candidates


# ---------------------------------------------------------------------------
# Combined search — runs all sources in parallel
# ---------------------------------------------------------------------------

SOURCE_BADGE_COLOURS = {
    "MusicBrainz": "#f0883e",
    "iTunes":      "#fc3c44",
    "Deezer":      "#a238ff",
    "Last.fm":     "#d51007",
    "Discogs":     "#333333",
    "Spotify":     "#1db954",
}

def build_artwork_candidates(album_info, folder_phys):
    # Normalise — myMPD can supply list values, all sources expect plain strings
    def _s(v):
        if isinstance(v, list):
            return ", ".join(str(x) for x in v if x)
        return str(v).strip() if v else ""

    album_info = {
        k: (_normalise_track_titles(v) if k == "track_titles" else _s(v))
        for k, v in album_info.items()
    }

    fetchers = {
        "MusicBrainz": _fetch_mb_candidates,
        "iTunes":      _fetch_itunes_candidates,
        "Deezer":      _fetch_deezer_candidates,
        "Last.fm":     _fetch_lastfm_candidates,
        "Discogs":     _fetch_discogs_candidates,
        "Spotify":     _fetch_spotify_candidates,
    }

    all_candidates = []
    errors = {}

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(fn, album_info): name for name, fn in fetchers.items()}
        for future in as_completed(futures):
            name = futures[future]
            try:
                results = future.result()
                all_candidates.extend(results)
            except Exception as e:
                errors[name] = str(e)

    # Deduplicate by image URL — keep highest-scored duplicate
    seen_urls = {}
    for c in all_candidates:
        url = c.get("image_url") or c.get("thumb_url")
        if not url:
            # No art — keep once per source+title
            key = f"{c['source']}|{c['title']}"
            if key not in seen_urls:
                seen_urls[key] = c
        elif url not in seen_urls or c["score"] > seen_urls[url]["score"]:
            seen_urls[url] = c

    deduped = list(seen_urls.values())
    deduped.sort(key=lambda x: (not x["has_art"], -x["score"], x["title"].lower()))
    return deduped, errors



def save_cover_jpg(image_url, dest_folder, overwrite=False):
    if not image_url:
        raise ValueError("No image URL supplied")

    if not dest_folder or dest_folder == MUSIC_BASE_PATH or len(dest_folder) <= len(MUSIC_BASE_PATH):
        raise ValueError(
            f"dest_folder looks wrong ('{dest_folder}') — "
            f"refusing to write to base path or above"
        )

    # Resolve any unicode normalisation issues before touching the filesystem
    exists, dest_folder, note = check_phys_path(dest_folder)
    if not exists:
        raise FileNotFoundError(
            f"Album folder not found on disk: {dest_folder} ({note}). "
            f"Check that the volume is mounted and MUSIC_BASE_PATH is correct."
        )

    out_path = os.path.join(dest_folder, "cover.jpg")
    if os.path.exists(out_path) and not overwrite:
        raise FileExistsError(f"cover.jpg already exists in {dest_folder}")

    r = requests.get(image_url, headers=mb_headers(), timeout=30)
    r.raise_for_status()

    img = Image.open(BytesIO(r.content))

    if img.mode in ("RGBA", "LA"):
        bg = Image.new("RGB", img.size, (0, 0, 0))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    elif img.mode == "P":
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (0, 0, 0))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")

    img.save(out_path, format="JPEG", quality=92)
    return out_path


@app.route("/")
def index():
    al = request.args.get("album", "")
    ar = request.args.get("albumartist", "")
    sel_al = request.args.get("sel_album")
    sel_ar = request.args.get("sel_artist")

    if sel_al and sel_ar:
        expr = build_exact_search_expression(sel_al, sel_ar)
        data = mympd_request(
            "MYMPD_API_DATABASE_SEARCH",
            {
                "expression": expr,
                "fields": MYMPD_TRACK_FIELDS,
            }
        )

        tracks = data.get("result", {}).get("data", []) if data and "result" in data else []
        # Normalise URI key and flatten all values
        for t in tracks:
            if "uri" in t and "Uri" not in t:
                t["Uri"] = t["uri"]
            for k in list(t.keys()):
                if k != "Uri":
                    t[k] = _flatten(t[k])
        # Sort by track number
        def _sort_key(t):
            disc_raw = str(t.get("Disc") or t.get("disc") or "1")
            track_raw = str(t.get("Track") or t.get("track") or "0")
            try: disc = int(disc_raw.split("/")[0])
            except ValueError: disc = 1
            try: track = int(track_raw.split("/")[0])
            except ValueError: track = 0
            return (disc, track)
        tracks.sort(key=_sort_key)
        info = build_album_info_from_tracks(tracks)

        artwork_status = {}
        if tracks:
            folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(tracks[0]["Uri"])
            artwork_status = {
                "folder_phys": folder_phys,
                "update_uri": update_uri,
                "existing_files": existing_artwork_files(folder_phys),
            }

        return render_page(
            "index.html",
            edit_mode=True,
            album_info=info,
            tracks=tracks,
            tags=TAG_SCHEME,
            artwork_status=artwork_status,
            artwork_candidates=None,
            path_health=build_path_health(artwork_status.get("folder_phys") if artwork_status else None),
        )

    results = []
    if al or ar:
        expr = build_fuzzy_search_expression(al, ar)
        data = mympd_request(
            "MYMPD_API_DATABASE_ALBUM_LIST",
            {
                "expression": expr,
                "fields": ["Album", "AlbumArtist", "uri"]
            }
        )
        albums = data.get("result", {}).get("data", []) if data and "result" in data else []

        if not albums and data and "error" in data:
            session['last_action_log'] = [
                f"[{now_ts()}] ❌ Search failed: {data['error']}",
                f"[{now_ts()}] Search expression: {expr}",
                f"[{now_ts()}] Search terms: album={al!r} albumartist={ar!r}",
                f"[{now_ts()}] Request fields: ['Album', 'AlbumArtist', 'uri']",
            ]

        for album_row in albums:
            alb_name = _flatten(album_row.get("Album", ""))
            alb_artist = _flatten(album_row.get("AlbumArtist", ""))
            rep_uri = album_row.get("uri") or album_row.get("Uri") or ""
            # Fetch full tracks for this album so we can group by disc
            t_expr = build_exact_search_expression(alb_name, alb_artist)
            t_data = mympd_request(
                "MYMPD_API_DATABASE_SEARCH",
                {"expression": t_expr, "fields": MYMPD_TRACK_FIELDS}
            )
            tracks = t_data.get("result", {}).get("data", []) if t_data and "result" in t_data else []
            for t in tracks:
                if "uri" in t and "Uri" not in t:
                    t["Uri"] = t["uri"]
                for k in list(t.keys()):
                    if k != "Uri":
                        t[k] = _flatten(t[k])

            # Sort by disc then track
            def _sk(t):
                try: d = int(str(t.get("Disc") or "1").split("/")[0])
                except ValueError: d = 1
                try: n = int(str(t.get("Track") or "0").split("/")[0])
                except ValueError: n = 0
                return (d, n)
            tracks.sort(key=_sk)

            # Group into discs
            discs = {}   # disc_label -> {"tracks": [...], "uris": [...], "info": {...}}
            for t in tracks:
                d = str(t.get("Disc") or "").strip() or "1"
                if d not in discs:
                    discs[d] = {"disc": d, "tracks": [], "uris": [], "info": build_album_info_from_tracks([t])}
                discs[d]["tracks"].append(t)
                discs[d]["uris"].append(t["Uri"])

            all_uris = [t["Uri"] for t in tracks]
            album_info = build_album_info_from_tracks(tracks, prefer_common=True)

            folder_phys = ""
            if rep_uri:
                try:
                    folder_phys, _ = get_album_folder_and_update_uri_from_track_uri(rep_uri)
                except Exception:
                    pass

            results.append({
                "Album": alb_name,
                "AlbumArtist": alb_artist,
                "_folder_phys": folder_phys,
                "_album_info": album_info,
                "_all_uris": all_uris,
                "_discs": list(discs.values()),   # sorted by disc label
                "_multi_disc": len(discs) > 1,
            })

    return render_page(
        "index.html",
        results=results,
        album=al,
        albumartist=ar,
        tags=TAG_SCHEME,
        artwork_candidates=None,
    )


@app.route("/update", methods=["POST"])
def update():
    tags = {k: request.form.get(k, "").strip() for k in TAG_SCHEME if request.form.get(k)}
    is_bulk = request.form.get("bulk") == "true"
    op_id, log = start_action_log("update_tags")

    uris = []
    if is_bulk:
        for pair in request.form.getlist("album_artist_pairs[]"):
            alb, art = pair.split("||", 1)
            data = mympd_request(
                "MYMPD_API_DATABASE_SEARCH",
                {
                    "expression": build_exact_search_expression(alb, art),
                    "fields": ["Uri"]
                }
            )
            if data and "result" in data:
                uris.extend([t.get("uri", t.get("Uri")) for t in data["result"].get("data", [])])
    else:
        uris = request.form.getlist("uris[]")

    success_count, refresh_started = apply_tags_to_album_uris(uris, tags, log)
    add_action_log(
        log,
        op_id,
        f"🏁 COMPLETE | Files updated: {success_count} | Refresh jobs started: {refresh_started}",
        files_updated=success_count,
        refresh_jobs=refresh_started,
        uri_count=len(uris),
    )

    session['last_action_log'] = log
    return redirect(url_for('index'))


@app.route("/artwork/search", methods=["POST"])
def artwork_search():
    uris = request.form.getlist("uris[]")
    album_info = {k: request.form.get(k, "").strip() for k in TAG_SCHEME}
    album_info["track_titles"] = request.form.getlist("track_titles[]")

    op_id, log = start_action_log("artwork_search")

    if not uris:
        add_action_log(log, op_id, "❌ No URIs supplied for artwork search.", level="warning")
        log.append(f"[{now_ts()}] Submitted track titles: {album_info.get('track_titles', [])[:5]}")
        session['last_action_log'] = log
        return redirect(url_for('index'))

    try:
        folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(uris[0])
        current_files = existing_artwork_files(folder_phys)

        log.append(f"[{now_ts()}] Album folder: {folder_phys}")
        if current_files:
            log.append(f"[{now_ts()}] Existing artwork: {', '.join(current_files)}")
        else:
            log.append(f"[{now_ts()}] No existing artwork found.")
    except Exception as e:
        add_action_log(log, op_id, f"❌ Folder resolution failed: {e}", level="error")
        log.append(f"[{now_ts()}] URI[0]: {uris[0]}")
        append_path_diagnostics(log, get_phys_path(uris[0]), "Filesystem diagnostics for artwork search")
        session['last_action_log'] = log
        return redirect(url_for('index'))

    try:
        candidates, src_errors = build_artwork_candidates(album_info, folder_phys)
        add_action_log(log, op_id, f"Found {len(candidates)} candidate(s) across all sources.", candidate_count=len(candidates))
        for src, err in src_errors.items():
            log.append(f"[{now_ts()}] ⚠️ {src}: {err}")
    except Exception as e:
        add_action_log(log, op_id, f"❌ Artwork search failed: {e}", level="error")
        log.append(f"[{now_ts()}] Album info used: {album_info}")
        session['last_action_log'] = log
        return redirect(url_for('index'))

    # Rebuild track list for render
    tracks = [{"Uri": u} for u in uris]

    artwork_status = {
        "folder_phys": folder_phys,
        "update_uri": update_uri,
        "existing_files": current_files,
    }

    session['last_action_log'] = log
    return render_page(
        "index.html",
        edit_mode=True,
        album_info=album_info,
        tracks=tracks,
        tags=TAG_SCHEME,
        artwork_status=artwork_status,
        artwork_candidates=candidates,
        path_health=build_path_health(folder_phys),
    )


def _fail_redirect(album_info, uris, log):
    """
    On a failure in a POST route, store the log in session and redirect back
    to the edit page by sel_album/sel_artist so the URL is always a clean GET.
    """
    session['last_action_log'] = log
    album = album_info.get("album", "") if album_info else ""
    artist = album_info.get("albumartist", "") if album_info else ""
    if album or artist:
        return redirect(url_for('index', sel_album=album, sel_artist=artist))
    return redirect(url_for('index'))


@app.route("/artwork/apply", methods=["POST"])
def artwork_apply():
    uris = request.form.getlist("uris[]")
    release_id = request.form.get("release_id", "").strip()
    releasegroup_id = request.form.get("releasegroup_id", "").strip()
    image_url = request.form.get("image_url", "").strip()
    overwrite = request.form.get("overwrite_cover") == "true"

    album_info = {k: request.form.get(k, "").strip() for k in TAG_SCHEME}
    op_id, log = start_action_log("artwork_apply")

    if not uris:
        add_action_log(log, op_id, "❌ No URIs supplied.", level="warning")
        return _fail_redirect(album_info, uris, log)

    if not image_url and not release_id:
        add_action_log(log, op_id, "❌ Neither an image URL nor a MusicBrainz release ID was supplied — nothing to do.", level="warning")
        return _fail_redirect(album_info, uris, log)

    log.append(f"[{now_ts()}] URI[0]: {uris[0]}")
    try:
        folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(uris[0])
        log.append(f"[{now_ts()}] Resolved folder: {folder_phys}")
        exists, folder_phys, note = check_phys_path(folder_phys)
        log.append(f"[{now_ts()}] Path check: {note} — {'exists' if exists else 'MISSING'}")
        if not exists:
            raise FileNotFoundError(f"Folder not found: {folder_phys}")
    except Exception as e:
        log.append(f"[{now_ts()}] ❌ Folder resolution failed: {type(e).__name__}: {e}")
        log.append(f"[{now_ts()}] 💡 MUSIC_BASE_PATH='{MUSIC_BASE_PATH}'")
        try:
            raw_phys, _ = get_album_folder_and_update_uri_from_track_uri(uris[0])
            append_path_diagnostics(log, raw_phys, "Filesystem diagnostics for artwork apply")
        except Exception:
            pass
        return _fail_redirect(album_info, uris, log)

    # Save artwork
    artwork_saved = False
    artwork_status = {
        "folder_phys": folder_phys,
        "update_uri": update_uri,
        "existing_files": existing_artwork_files(folder_phys),
    }
    if image_url:
        try:
            out = save_cover_jpg(image_url, folder_phys, overwrite=overwrite)
            log.append(f"[{now_ts()}] ✅ Saved cover art: {out}")
            artwork_saved = True
        except FileExistsError as e:
            log.append(f"[{now_ts()}] ❌ {e} — tick 'Overwrite existing cover.jpg' to replace it.")
            return _fail_redirect(album_info, uris, log)
        except Exception as e:
            log.append(f"[{now_ts()}] ❌ Artwork save failed: {type(e).__name__}: {e}")
            append_path_diagnostics(log, folder_phys, "Filesystem diagnostics after artwork save failure")
            return _fail_redirect(album_info, uris, log)
    else:
        log.append(f"[{now_ts()}] ℹ️ No image URL supplied — skipping cover download.")

    # Write MBIDs when available — this also triggers MPD rescan internally
    if release_id:
        album_info["musicbrainz_albumid"] = release_id
        album_info["musicbrainz_releasegroupid"] = releasegroup_id
        tags_to_write = {
            "musicbrainz_albumid": release_id,
            "musicbrainz_releasegroupid": releasegroup_id,
        }
        success_count, refresh_started = apply_tags_to_album_uris(uris, tags_to_write, log)
        log.append(f"[{now_ts()}] Tags written: {success_count} file(s) | MPD jobs started: {refresh_started}")
    else:
        log.append(f"[{now_ts()}] ℹ️ No MusicBrainz release ID — skipping MBID tag write.")

    # Always trigger MPD rescan for any folder where artwork was saved,
    # in case the MBID path didn't cover it (non-MB sources) or no tags were written
    if artwork_saved:
        folder_map = group_tracks_into_folders(uris)
        rescan_count = 0
        for m_uri in folder_map:
            refresh = mympd_request("MYMPD_API_DATABASE_UPDATE", {"uri": m_uri})
            job_id = (refresh.get("result") or {}).get("updating_db") if isinstance(refresh, dict) else None
            if job_id is not None:
                rescan_count += 1
                log.append(f"[{now_ts()}] 📡 MPD rescan started: {m_uri} (job {job_id})")
            elif isinstance(refresh, dict) and "error" in refresh:
                log.append(f"[{now_ts()}] ⚠️ MPD rescan failed: {m_uri} | {refresh['error']}")
            else:
                log.append(f"[{now_ts()}] 📡 MPD rescan accepted: {m_uri}")

    add_action_log(log, op_id, "🏁 COMPLETE", artwork_saved=artwork_saved, wrote_mbids=bool(release_id))

    session['last_action_log'] = log
    return redirect(url_for('index', sel_album=album_info.get("album", ""), sel_artist=album_info.get("albumartist", "")))


@app.route("/artwork/apply-with-tags", methods=["POST"])
def artwork_apply_with_tags():
    """Apply artwork AND update album tags from the selected candidate."""
    uris = request.form.getlist("uris[]")
    release_id      = request.form.get("release_id", "").strip()
    releasegroup_id = request.form.get("releasegroup_id", "").strip()
    image_url       = request.form.get("image_url", "").strip()
    overwrite       = request.form.get("overwrite_cover") == "true"

    # Tags sourced from the candidate (prefixed c_) override the album's current values
    # Fall back to existing album_info fields if a candidate field is blank
    existing = {k: request.form.get(k, "").strip() for k in TAG_SCHEME}
    candidate_fields = {
        "album":       request.form.get("c_album", "").strip(),
        "albumartist": request.form.get("c_albumartist", "").strip(),
        "date":        request.form.get("c_date", "").strip(),
        "label":       request.form.get("c_label", "").strip(),
    }

    # Build merged tag set — candidate wins where it has a value
    merged_tags = dict(existing)
    for k, v in candidate_fields.items():
        if v:
            merged_tags[k] = v
    if release_id:
        merged_tags["musicbrainz_albumid"]        = release_id
        merged_tags["musicbrainz_releasegroupid"] = releasegroup_id

    op_id, log = start_action_log("artwork_apply_with_tags")

    if not uris:
        add_action_log(log, op_id, "❌ No URIs supplied.", level="warning")
        return _fail_redirect(existing, uris, log)

    log.append(f"[{now_ts()}] URI[0]: {uris[0]}")
    try:
        folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(uris[0])
        log.append(f"[{now_ts()}] Resolved folder: {folder_phys}")
        exists, folder_phys, note = check_phys_path(folder_phys)
        log.append(f"[{now_ts()}] Path check: {note} — {'exists' if exists else 'MISSING'}")
        if not exists:
            raise FileNotFoundError(f"Folder not found: {folder_phys}")
    except Exception as e:
        log.append(f"[{now_ts()}] ❌ Folder resolution failed: {type(e).__name__}: {e}")
        log.append(f"[{now_ts()}] 💡 MUSIC_BASE_PATH='{MUSIC_BASE_PATH}'")
        try:
            raw_phys, _ = get_album_folder_and_update_uri_from_track_uri(uris[0])
            append_path_diagnostics(log, raw_phys, "Filesystem diagnostics for artwork apply-with-tags")
        except Exception:
            pass
        return _fail_redirect(existing, uris, log)

    artwork_status = {
        "folder_phys": folder_phys,
        "update_uri": update_uri,
        "existing_files": existing_artwork_files(folder_phys),
    }

    # Save artwork
    artwork_saved = False
    if image_url:
        try:
            out = save_cover_jpg(image_url, folder_phys, overwrite=overwrite)
            log.append(f"[{now_ts()}] ✅ Saved cover art: {out}")
            artwork_saved = True
        except FileExistsError as e:
            log.append(f"[{now_ts()}] ❌ {e} — tick 'Overwrite existing cover.jpg' to replace it.")
            return _fail_redirect(existing, uris, log)
        except Exception as e:
            log.append(f"[{now_ts()}] ❌ Artwork save failed: {type(e).__name__}: {e}")
            append_path_diagnostics(log, folder_phys, "Filesystem diagnostics after artwork save failure")
            return _fail_redirect(existing, uris, log)

    # Write all tags
    tags_to_write = {k: v for k, v in merged_tags.items() if v}
    log.append(f"[{now_ts()}] Writing tags: {', '.join(f'{k}={v}' for k, v in tags_to_write.items())}")
    success_count, refresh_started = apply_tags_to_album_uris(uris, tags_to_write, log)
    log.append(f"[{now_ts()}] Tags written: {success_count} file(s) | MPD jobs: {refresh_started}")

    # Rescan if artwork was saved and MPD wasn't already triggered by tag write
    if artwork_saved:
        folder_map = group_tracks_into_folders(uris)
        for m_uri in folder_map:
            refresh = mympd_request("MYMPD_API_DATABASE_UPDATE", {"uri": m_uri})
            job_id = (refresh.get("result") or {}).get("updating_db") if isinstance(refresh, dict) else None
            if job_id is not None:
                log.append(f"[{now_ts()}] 📡 MPD rescan started: {m_uri} (job {job_id})")
            elif isinstance(refresh, dict) and "error" in refresh:
                log.append(f"[{now_ts()}] ⚠️ MPD rescan failed: {m_uri} | {refresh['error']}")
            else:
                log.append(f"[{now_ts()}] 📡 MPD rescan accepted: {m_uri}")

    add_action_log(log, op_id, "🏁 COMPLETE", artwork_saved=artwork_saved, tag_count=len(tags_to_write))
    session['last_action_log'] = log
    return redirect(url_for('index', sel_album=merged_tags.get("album", ""), sel_artist=merged_tags.get("albumartist", "")))


@app.route("/missing-artwork")
def missing_artwork():
    """Scan all albums in the library and surface those missing cover art."""
    op_id, log = start_action_log("missing_artwork_scan")

    data = mympd_request(
        "MYMPD_API_DATABASE_ALBUM_LIST",
        {
            "expression": "",
            "fields": ["Album", "AlbumArtist", "Date", "uri"],
            "limit": 2000,
        }
    )

    if not data or "result" not in data:
        add_action_log(log, op_id, f"❌ Failed to retrieve album list: {data.get('error', 'unknown error')}", level="error")
        log.append(f"[{now_ts()}] Request fields: ['Album', 'AlbumArtist', 'Date', 'uri']")
        session['last_action_log'] = log
        return redirect(url_for('index'))

    all_albums = data.get("result", {}).get("data", [])
    log.append(f"[{now_ts()}] Found {len(all_albums)} total albums.")

    missing = []
    errors = []

    for album in all_albums:
        # myMPD can return AlbumArtist/Album as a list — normalise to string
        def _str(v):
            if isinstance(v, list):
                return ", ".join(str(x) for x in v if x)
            return str(v) if v else ""

        album_title  = _str(album.get("Album", ""))
        album_artist = _str(album.get("AlbumArtist", ""))
        album_date   = _str(album.get("Date", ""))

        # Resolve one representative URI to get the folder
        rep_uri = album.get("uri") or album.get("Uri", "")
        if isinstance(rep_uri, list):
            rep_uri = rep_uri[0] if rep_uri else ""
        if not rep_uri:
            # Fall back: fetch one track for this album
            try:
                expr = build_exact_search_expression(album_title, album_artist)
                track_data = mympd_request(
                    "MYMPD_API_DATABASE_SEARCH",
                    {"expression": expr, "fields": ["Uri"], "limit": 1}
                )
                tracks = track_data.get("result", {}).get("data", []) if track_data and "result" in track_data else []
                rep_uri = tracks[0].get("Uri") or tracks[0].get("uri", "") if tracks else ""
            except Exception as e:
                errors.append(f"{album_title} / {album_artist}: {e}")
                continue

        if not rep_uri:
            errors.append(f"{album_title} / {album_artist}: could not resolve URI")
            continue

        try:
            folder_phys, _ = get_album_folder_and_update_uri_from_track_uri(rep_uri)
            existing = existing_artwork_files(folder_phys)
            if not existing:
                missing.append({
                    "album": album_title,
                    "albumartist": album_artist,
                    "date": album_date,
                    "folder_phys": folder_phys,
                    "rep_uri": rep_uri,
                })
        except Exception as e:
            errors.append(f"{album_title} / {album_artist}: {e}")

    missing.sort(key=lambda x: (x["albumartist"].lower(), x["album"].lower()))
    log.append(f"[{now_ts()}] Albums missing artwork: {len(missing)} of {len(all_albums)}")
    if errors:
        log.append(f"[{now_ts()}] ⚠️ {len(errors)} album(s) could not be checked (path errors).")
    add_action_log(log, op_id, f"Scan complete: {len(missing)} missing artwork album(s).", missing_count=len(missing), total_albums=len(all_albums))

    session['last_action_log'] = log
    return render_page(
        "index.html",
        missing_artwork_mode=True,
        missing_albums=missing,
        missing_errors=errors,
        total_albums=len(all_albums),
        tags=TAG_SCHEME,
    )


@app.route("/find-art")
def find_art_for_album():
    """GET route — find artwork for any album by album+artist query params."""
    album_title  = request.args.get("album", "").strip()
    album_artist = request.args.get("albumartist", "").strip()

    op_id, log = start_action_log("find_art_for_album")
    log.append(f"[{now_ts()}] 🖼️ FIND ART: {album_title} — {album_artist}")

    if not album_title and not album_artist:
        return redirect(url_for('index'))

    expr = build_exact_search_expression(album_title, album_artist)
    track_data = mympd_request(
        "MYMPD_API_DATABASE_SEARCH",
        {
            "expression": expr,
            "fields": MYMPD_TRACK_FIELDS,
        }
    )

    tracks = track_data.get("result", {}).get("data", []) if track_data and "result" in track_data else []
    for t in tracks:
        if "uri" in t and "Uri" not in t:
            t["Uri"] = t["uri"]
        for k in list(t.keys()):
            if k != "Uri":
                t[k] = _flatten(t[k])

    if not tracks:
        log.append(f"[{now_ts()}] ⚠️ No tracks found — searching by title/artist only.")
        album_info = {k: "" for k in TAG_SCHEME}
        album_info["album"] = album_title
        album_info["albumartist"] = album_artist
        album_info["track_titles"] = []
        uris = []
    else:
        album_info = build_album_info_from_tracks(tracks)
        album_info["track_titles"] = [t.get("Title", "") for t in tracks if t.get("Title")]
        uris = [t["Uri"] for t in tracks]

    if not uris:
        log.append(f"[{now_ts()}] ℹ️ No local tracks found — showing search results without apply actions.")
        artwork_status = None
        folder_phys = ""
    else:
        try:
            folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(uris[0])
            current_files = existing_artwork_files(folder_phys)
            artwork_status = {
                "folder_phys": folder_phys,
                "update_uri": update_uri,
                "existing_files": current_files,
            }
        except Exception as e:
            log.append(f"[{now_ts()}] ❌ Folder resolution failed: {e}")
            append_path_diagnostics(log, get_phys_path(uris[0]), "Filesystem diagnostics for find-art")
            session['last_action_log'] = log
            return redirect(url_for('index'))

    try:
        candidates, src_errors = build_artwork_candidates(album_info, folder_phys)
        log.append(f"[{now_ts()}] Found {len(candidates)} candidate(s).")
        for src, err in src_errors.items():
            log.append(f"[{now_ts()}] ⚠️ {src}: {err}")
    except Exception as e:
        add_action_log(log, op_id, f"❌ Artwork search failed: {e}", level="error")
        log.append(f"[{now_ts()}] Album info used: {album_info}")
        candidates = []

    def _tn(t):
        disc_raw = str(t.get("Disc") or t.get("disc") or "1")
        track_raw = str(t.get("Track") or "0")
        try: disc = int(disc_raw.split("/")[0])
        except ValueError: disc = 1
        try: track = int(track_raw.split("/")[0])
        except ValueError: track = 0
        return (disc, track)
    tracks.sort(key=_tn)

    session['last_action_log'] = log
    add_action_log(log, op_id, f"Artwork lookup complete: {len(candidates)} candidate(s).", candidate_count=len(candidates), local_tracks=len(tracks))
    return render_page(
        "index.html",
        edit_mode=True,
        album_info=album_info,
        tracks=tracks,
        tags=TAG_SCHEME,
        artwork_status=artwork_status,
        artwork_candidates=candidates,
        path_health=build_path_health(folder_phys or None),
    )



@app.route("/missing-artwork/search-one", methods=["POST"])
def missing_artwork_search_one():
    """Jump straight into artwork search for a single album from the missing list.
    Fetches all URIs for the album then delegates to the standard artwork search flow."""
    album_title = request.form.get("album", "").strip()
    album_artist = request.form.get("albumartist", "").strip()
    rep_uri = request.form.get("rep_uri", "").strip()

    op_id, log = start_action_log("missing_artwork_search_one")
    log.append(f"[{now_ts()}] 🖼️ MISSING ART LOOKUP: {album_title} — {album_artist}")

    # Fetch full track list for this album so the artwork apply flow has all URIs
    expr = build_exact_search_expression(album_title, album_artist)
    track_data = mympd_request(
        "MYMPD_API_DATABASE_SEARCH",
        {
            "expression": expr,
            "fields": MYMPD_TRACK_FIELDS,
        }
    )

    tracks = track_data.get("result", {}).get("data", []) if track_data and "result" in track_data else []

    # Normalise URI key and flatten all values
    for t in tracks:
        if "uri" in t and "Uri" not in t:
            t["Uri"] = t["uri"]
        for k in list(t.keys()):
            if k != "Uri":
                t[k] = _flatten(t[k])

    if not tracks:
        # Fallback: use the rep_uri alone so the user still gets somewhere useful
        log.append(f"[{now_ts()}] ⚠️ Could not fetch full track list; using representative URI only.")
        tracks = [{"Uri": rep_uri}]

    album_info = build_album_info_from_tracks(tracks)
    album_info["track_titles"] = [t.get("Title", "") for t in tracks if t.get("Title")]
    uris = [t.get("Uri", t.get("uri", "")) for t in tracks]

    try:
        folder_phys, update_uri = get_album_folder_and_update_uri_from_track_uri(uris[0])
        current_files = existing_artwork_files(folder_phys)
        artwork_status = {
            "folder_phys": folder_phys,
            "update_uri": update_uri,
            "existing_files": current_files,
        }
    except Exception as e:
        add_action_log(log, op_id, f"❌ Folder resolution failed: {e}", level="error")
        append_path_diagnostics(log, get_phys_path(uris[0]), "Filesystem diagnostics for missing-art lookup")
        session['last_action_log'] = log
        return redirect(url_for('missing_artwork'))

    try:
        candidates, src_errors = build_artwork_candidates(album_info, folder_phys)
        log.append(f"[{now_ts()}] Found {len(candidates)} candidate(s) for {album_title}.")
        for src, err in src_errors.items():
            log.append(f"[{now_ts()}] ⚠️ {src}: {err}")
    except Exception as e:
        add_action_log(log, op_id, f"❌ Artwork search failed: {e}", level="error")
        log.append(f"[{now_ts()}] Album info used: {album_info}")
        candidates = []

    track_stubs = [{"Uri": u} for u in uris]
    session['last_action_log'] = log

    add_action_log(log, op_id, f"Missing-art lookup complete: {len(candidates)} candidate(s).", candidate_count=len(candidates))
    return render_page(
        "index.html",
        edit_mode=True,
        album_info=album_info,
        tracks=track_stubs,
        tags=TAG_SCHEME,
        artwork_status=artwork_status,
        artwork_candidates=candidates,
        from_missing=True,
        path_health=build_path_health(folder_phys),
    )


if __name__ == "__main__":
    port = WEB_PORT
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except ValueError:
            raise SystemExit(f"Invalid port: {sys.argv[1]}")
    app.run(host="0.0.0.0", port=port, debug=DEBUG_MODE)
