import os
import sys
import re
import time
import math
import json
import random
import secrets
import threading
import urllib.parse
from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory, make_response, has_request_context
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    import requests as http_requests
except ImportError:
    http_requests = None

try:
    from dotenv import load_dotenv as _load_dotenv
except ImportError:
    _load_dotenv = None

if sys.stdout is not None:
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
if sys.stderr is not None:
    try:
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

from core.game_map import (
    load_map,
    get_tile,
    get_direction_name,
    get_direction_delta,
    find_next_step_bfs,
    GAME_MAP,
    MAP_LANDMARKS,
    MAP_WIDTH,
    MAP_HEIGHT,
)
from core.weapon_system import WEAPON_MASTER_DB, load_svr_databases, calculate_combat_shot
from core.loot_system import (
    GROUND_ITEMS,
    init_world_ground_items,
    get_active_ground_items,
    create_weapon_ground_item,
    create_magazine_ground_item,
    spawn_enemy_drop,
)
from core.team_match import (
    MAX_TEAM_SIZE,
    REVIVE_COOLDOWN_SEC,
    ROUND_INTERMISSION_SEC,
    TEAM_INFO,
    MATCH_STATE,
    BOT_CALLSIGNS_ALPHA,
    BOT_CALLSIGNS_BRAVO,
    BOT_WEAPONS_POOL,
    get_team_members,
    pick_balanced_team,
    get_spawn_coords,
    check_team_elimination_victory,
    reset_new_round,
    has_clear_line_of_sight,
)
from core.room_manager import ROOM_MANAGER, GameRoom
from core.bot_ai import (
    ensure_room_ai_state,
    reset_room_ai_memory,
    record_sensory_event,
    assign_bot_roles,
    maybe_bot_radio_callout,
    update_bot_perception,
    find_cover_tile,
    bot_try_self_heal,
    pick_patrol_target,
    get_preferred_combat_distance,
    compute_fair_hit_probability,
    maybe_bot_corner_check,
    VALID_TEAM_ORDERS,
    TEAM_ORDER_LABELS,
    TEAM_ORDER_RADIO_EVENT,
    get_team_order,
    set_team_order,
    pick_best_evade_destination,
)
from core.hq_radio import (
    HQ_RADIO_VOLUME,
    pick_hq_radio_clip,
    reset_room_hq_radio_state,
    can_trigger_hq_radio,
    can_trigger_hq_radio_for_player,
)
from core.caster_voice import (
    CASTER_DEFAULT_VOLUME,
    pick_caster_clip,
    reset_room_caster_state,
    can_trigger_caster,
    get_caster_silence_info,
    record_killer_for_double_kill,
    _get_state as get_caster_room_state,
)

VALID_UI_MODES = ("desktop", "blind_mobile", "sighted_mobile")
VALID_SLOT_KEYS = ("1", "2", "3", "4", "5", "6")
BOT_TAKEOVER_SEC = 60.0  # หากผู้เล่นขาดการติดต่อ 60 วินาที บอท AI จะเข้าควบคุมแทนชั่วคราวจนกว่าจะกลับมา
_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_SCRIPT_TAG_RE = re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_username(val, max_len: int = 24) -> str:
    if val is None:
        return ""
    s = str(val)
    s = _SCRIPT_TAG_RE.sub("", s)
    s = _HTML_TAG_RE.sub("", s)
    s = _CTRL_CHARS_RE.sub(" ", s)
    s = re.sub(r"[<>\"'`]", "", s)
    return s.strip()[:max_len]


def sanitize_room_name(val, max_len: int = 40) -> str:
    return sanitize_username(val, max_len=max_len)


def sanitize_chat_text(val, max_len: int = 200) -> str:
    if val is None:
        return ""
    s = str(val)
    s = _SCRIPT_TAG_RE.sub("", s)
    s = _HTML_TAG_RE.sub("", s)
    s = _CTRL_CHARS_RE.sub(" ", s)
    s = s.replace("<", "").replace(">", "")
    return s.strip()[:max_len]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if _load_dotenv is not None:
    try:
        _load_dotenv(os.path.join(BASE_DIR, ".env"), override=False)
    except Exception:
        pass

SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(SOUNDS_DIR, exist_ok=True)
os.makedirs(DATA_DIR, exist_ok=True)

COMMUNITY_PORTAL_URL = "https://tabgroup.tab.or.th/games4all/"
GOOGLE_USERS_FILE = os.path.join(DATA_DIR, "google_users.json")
_GOOGLE_USERS_LOCK = threading.Lock()


def get_google_oauth_config():
    client_id = str(os.environ.get("GOOGLE_CLIENT_ID") or "").strip()
    client_secret = str(os.environ.get("GOOGLE_CLIENT_SECRET") or "").strip()
    redirect_uri = str(os.environ.get("GOOGLE_REDIRECT_URI") or "").strip()
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "configured": bool(client_id and client_secret),
    }


def _load_google_users_db():
    with _GOOGLE_USERS_LOCK:
        if not os.path.exists(GOOGLE_USERS_FILE):
            return {}
        try:
            with open(GOOGLE_USERS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}


def _save_google_user_record(sub: str, record: dict):
    if not sub:
        return
    with _GOOGLE_USERS_LOCK:
        db = {}
        if os.path.exists(GOOGLE_USERS_FILE):
            try:
                with open(GOOGLE_USERS_FILE, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, dict):
                    db = loaded
            except Exception:
                db = {}
        existing = db.get(sub, {}) if isinstance(db.get(sub), dict) else {}
        existing.update(record)
        db[sub] = existing
        try:
            tmp_path = GOOGLE_USERS_FILE + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(db, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, GOOGLE_USERS_FILE)
        except Exception as e:
            print(f"[GoogleAuth] Failed to persist user record: {e}")


def build_google_redirect_uri():
    cfg = get_google_oauth_config()
    if cfg["redirect_uri"]:
        return cfg["redirect_uri"]
    proto = (request.headers.get("X-Forwarded-Proto") or request.scheme or "http").split(",")[0].strip()
    host = (request.headers.get("X-Forwarded-Host") or request.host or "").split(",")[0].strip()
    script_root = (request.script_root or "").rstrip("/")
    if host:
        return f"{proto}://{host}{script_root}/auth/google/callback"
    return url_for("auth_google_callback", _external=True)


app = Flask(__name__, static_folder="static", template_folder="templates")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or "pk_games_operation_kill_crazy_brutal_secret_key"
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
socketio = SocketIO(
    app,
    cors_allowed_origins="*",
    async_mode="threading",
    ping_timeout=30,
    ping_interval=15,
    max_http_buffer_size=2_000_000,
)


_BOT_THREAD_LOCK = threading.Lock()
_BOT_THREAD = None
_BOT_THREAD_PID = None
_BOT_LOOP_TICKS = 0
_BOT_LAST_TICK_TS = 0.0
_BOT_LAST_ERROR = ""

_JOIN_ANNOUNCE_LOCK = threading.Lock()
_LAST_JOIN_ANNOUNCE = {}  # (room_id, username_lower) -> timestamp


def can_announce_room_join(room_id: str, username: str, cooldown_sec: float = 8.0) -> bool:
    """ป้องกันประกาศเข้าร่วมห้อง/ออนไลน์ซ้ำ 2 รอบจากการเรียก /api/join_room + connect + sync_room ต่อเนื่องกัน"""
    key = (str(room_id or ""), str(username or "").strip().lower())
    now = time.time()
    with _JOIN_ANNOUNCE_LOCK:
        last_ts = _LAST_JOIN_ANNOUNCE.get(key, 0.0)
        if now - last_ts < cooldown_sec:
            return False
        _LAST_JOIN_ANNOUNCE[key] = now
        if len(_LAST_JOIN_ANNOUNCE) > 512:
            cutoff = now - 60.0
            for k in [kk for kk, vv in list(_LAST_JOIN_ANNOUNCE.items()) if vv < cutoff]:
                _LAST_JOIN_ANNOUNCE.pop(k, None)
        return True


def ensure_bot_background_loop():
    """รับประกันว่า Background Thread ของ AI Bot & Round Timer ทำงานใน Worker PID ปัจจุบันเสมอ (รองรับ Gunicorn/Render)"""
    global _BOT_THREAD, _BOT_THREAD_PID
    pid = os.getpid()
    if _BOT_THREAD_PID == pid and _BOT_THREAD is not None and _BOT_THREAD.is_alive():
        return
    with _BOT_THREAD_LOCK:
        if _BOT_THREAD_PID == pid and _BOT_THREAD is not None and _BOT_THREAD.is_alive():
            return
        _BOT_THREAD_PID = pid
        _BOT_THREAD = threading.Thread(target=_bot_background_loop, name=f"bot_loop_{pid}", daemon=True)
        _BOT_THREAD.start()


@app.before_request
def _ensure_bot_loop_before_request():
    ensure_bot_background_loop()


def pick_death_scream_sfx() -> str:
    """สุ่มเสียงร้องตอนล้ม/ตาย (m_death1..3.ogg) หากไม่มีไฟล์ให้ fallback เป็น death.ogg"""
    candidates = [f"m_death{i}.ogg" for i in (1, 2, 3) if f"m_death{i}.ogg" in _AUDIO_FILE_INDEX]
    return random.choice(candidates) if candidates else "death.ogg"


def get_team_leader(room, team_id: str):
    """
    คืนชื่อหัวหน้าทีมของฝั่งนั้น (alpha หรือ bravo):
    - หากหัวหน้าเดิมยังอยู่ในทีมและออนไลน์ (ไม่ถูกบอทคุมแทน) ให้คงเดิม
    - มิฉะนั้นถ้าเจ้าของห้องอยู่ฝั่งนี้และออนไลน์ ให้เป็นหัวหน้าฝั่งนี้
    - มิฉะนั้นเลือกผู้เล่นคนจริงที่ออนไลน์คนแรกของฝั่งนี้
    """
    if not room or team_id not in ("alpha", "bravo"):
        return None
    if not hasattr(room, "team_leaders") or not isinstance(room.team_leaders, dict):
        room.team_leaders = {"alpha": None, "bravo": None}

    eligible = [
        uname for uname, pl in list(room.players.items())
        if pl
        and pl.get("team") == team_id
        and not pl.get("is_bot")
        and not pl.get("is_spectator")
        and pl.get("online", True)
        and not pl.get("bot_takeover")
    ]
    if not eligible:
        # fallback: คนจริงในทีมแม้จะเพิ่งหลุดชั่วคราว
        eligible = [
            uname for uname, pl in list(room.players.items())
            if pl
            and pl.get("team") == team_id
            and not pl.get("is_bot")
            and not pl.get("is_spectator")
        ]
    if not eligible:
        room.team_leaders[team_id] = None
        return None

    cur_leader = room.team_leaders.get(team_id)
    if cur_leader and cur_leader in eligible:
        return cur_leader
    if room.creator and room.creator in eligible:
        room.team_leaders[team_id] = room.creator
        return room.creator
    room.team_leaders[team_id] = eligible[0]
    return eligible[0]


def get_team_leaders_map(room) -> dict:
    return {
        "alpha": get_team_leader(room, "alpha"),
        "bravo": get_team_leader(room, "bravo"),
    }


@app.route('/healthz', methods=['GET'])
def healthz():
    ensure_bot_background_loop()
    return jsonify({
        "status": "ok",
        "rooms": len(ROOM_MANAGER.rooms),
        "audio_files": len(_AUDIO_MANIFEST),
        "worker_pid": os.getpid(),
        "bot_thread_pid": _BOT_THREAD_PID,
        "bot_loop_alive": bool(_BOT_THREAD is not None and _BOT_THREAD.is_alive()),
        "bot_loop_ticks": _BOT_LOOP_TICKS,
        "bot_last_error": _BOT_LAST_ERROR,
    }), 200


@app.context_processor
def inject_portal_and_auth_context():
    g_user = session.get("google_user") if has_request_context() else None
    g_cfg = get_google_oauth_config()
    return {
        "community_url": COMMUNITY_PORTAL_URL,
        "google_user": g_user if isinstance(g_user, dict) else None,
        "google_oauth_configured": g_cfg["configured"],
    }

# ==========================================================
# 1. ระบบดัชนีไฟล์เสียงในหน่วยความจำ (O(1) Audio File Index)
# ==========================================================
_AUDIO_FILE_INDEX = {}
_AUDIO_MANIFEST = []
_AUDIO_VERSION = "1"
_WEAPON_DELAY_DB = {}
_BULLET_DB = {}
_WEAPON_SVR_DB = {}
_BULLET_RICO_POOL = []


def build_audio_index():
    global _AUDIO_FILE_INDEX, _AUDIO_MANIFEST, _AUDIO_VERSION, _BULLET_RICO_POOL
    idx = {}
    manifest = []
    rico_pool = []
    latest_mtime = 0

    if os.path.exists(SOUNDS_DIR):
        for root, dirs, files in os.walk(SOUNDS_DIR):
            dirs[:] = [d for d in dirs if d.lower() != "hq_radio_raw"]
            for f in files:
                if f.lower().endswith(('.ogg', '.wav', '.mp3')):
                    full_p = os.path.join(root, f)
                    rel_p = os.path.relpath(full_p, SOUNDS_DIR).replace('\\', '/')
                    key_lower = f.lower()
                    name_no_ext = os.path.splitext(key_lower)[0]
                    idx[key_lower] = rel_p
                    idx[name_no_ext] = rel_p
                    idx[rel_p.lower()] = rel_p

                    if (
                        name_no_ext == "rico"
                        or (name_no_ext.startswith("rico") and any(c.isdigit() for c in name_no_ext))
                        or name_no_ext.startswith("ricometal")
                        or name_no_ext.startswith("rico2metal")
                        or name_no_ext in ("ricofive", "ricothree")
                    ):
                        rico_pool.append(f)

                    try:
                        st = os.stat(full_p)
                        mtime = int(st.st_mtime)
                        sz = st.st_size
                    except Exception:
                        mtime = 0
                        sz = 0
                    if mtime > latest_mtime:
                        latest_mtime = mtime
                    manifest.append({"name": f, "path": rel_p, "size": sz, "mtime": mtime})

    _AUDIO_FILE_INDEX = idx
    _AUDIO_MANIFEST = manifest
    _AUDIO_VERSION = str(latest_mtime)
    _BULLET_RICO_POOL = sorted(rico_pool) if rico_pool else [f"rico{i}.ogg" for i in range(3, 10)]


def load_weapon_svr_data():
    global _WEAPON_DELAY_DB, _BULLET_DB, _WEAPON_SVR_DB
    _WEAPON_DELAY_DB, _BULLET_DB, _WEAPON_SVR_DB = load_svr_databases()


build_audio_index()
load_weapon_svr_data()
DEFAULT_MAP = "command_center.txt"
load_map("command_center.txt")
load_map("mission_base.txt")
init_world_ground_items()


def pick_ricochet_sound(weapon_cfg):
    wid = (weapon_cfg.get("id") or weapon_cfg.get("sound_prefix") or "").lower()
    cat = weapon_cfg.get("category", "gun")

    if cat == "melee" or not weapon_cfg.get("requires_ammo", True):
        melee_ricos = [c for c in ["kniferico.ogg", "swordrico.ogg", "axerico.ogg", "ricometal1.ogg", "ricometal2.ogg"] if c.lower() in _AUDIO_FILE_INDEX]
        if melee_ricos:
            return random.choice(melee_ricos)

    candidates = list(_BULLET_RICO_POOL)
    if "sniper" in wid or "barrett" in wid or "m24" in wid or "svd" in wid or "dragunov" in wid:
        if "sniperrico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["sniperrico.ogg"] * 4)
    elif "m4" in wid or "m16" in wid or "ar_15" in wid or "famas" in wid:
        if "ar15rico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["ar15rico.ogg"] * 4)
    elif "shotgun" in wid or "mossberg" in wid or "saiga" in wid or "remington" in wid:
        if "remingtonrico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["remingtonrico.ogg"] * 4)
    elif "minigun" in wid or "m134" in wid:
        if "vulcanrico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["vulcanrico.ogg"] * 4)
    elif "machine" in wid or "blz83" in wid or "m60" in wid or "browning" in wid:
        for m_rico in ("m60rico.ogg", "m240rico.ogg"):
            if m_rico in _AUDIO_FILE_INDEX:
                candidates.extend([m_rico] * 3)
    elif "rpg" in wid or "rocket" in wid or "bazooka" in wid:
        if "bazucarico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["bazucarico.ogg"] * 4)
    elif "cannon" in wid:
        if "canonrico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["canonrico.ogg"] * 4)
    elif "laser" in wid:
        if "laserrico.ogg" in _AUDIO_FILE_INDEX:
            candidates.extend(["laserrico.ogg"] * 4)

    if candidates:
        return random.choice(candidates)
    return "rico3.ogg"


def get_weapon_config(wid):
    info = dict(WEAPON_MASTER_DB.get(wid, WEAPON_MASTER_DB["knife"]))
    if wid in _WEAPON_DELAY_DB:
        d_ms, mode = _WEAPON_DELAY_DB[wid]
        info["delay_ms"] = min(d_ms, 500) if wid == "knife" else d_ms
        info["mode"] = mode
    if wid in _BULLET_DB:
        info["bullet_type"] = _BULLET_DB[wid]
    if wid in _WEAPON_SVR_DB:
        svr = _WEAPON_SVR_DB[wid]
        info["atk"] = svr["atk"]
        info["range"] = svr["range"]
        info["sprite"] = svr["sprite"]
        info["lvl"] = svr["lvl"]
        info["min_dmg"] = max(1, int(round(svr["atk"] * 0.85)))
        info["max_dmg"] = max(info["min_dmg"], int(round(svr["atk"] * 1.15)))

    sprite_val = max(5, int(info.get("sprite", 15)))
    base_delay = int(info.get("delay_ms", 300))
    info["delay_ms"] = max(90, int(base_delay * (1.0 - min(0.20, sprite_val * 0.003))))

    prefix = info["sound_prefix"]
    fire_variants = [f"{prefix}fire{i}.ogg" for i in range(1, 7) if f"{prefix}fire{i}.ogg".lower() in _AUDIO_FILE_INDEX]
    if not fire_variants:
        if f"{prefix}.ogg".lower() in _AUDIO_FILE_INDEX:
            fire_variants = [f"{prefix}.ogg"]
        elif "revolver" in prefix:
            fire_variants = ["revolverfire.ogg"]
        else:
            fire_variants = ["knifefire1.ogg"]

    hit_variants = [f"{prefix}hit{i}.ogg" for i in range(1, 6) if f"{prefix}hit{i}.ogg".lower() in _AUDIO_FILE_INDEX]
    if not hit_variants:
        for cand in [f"{prefix}hit.ogg", f"{prefix}impact.ogg", "revolverhit.ogg", "knifehit1.ogg"]:
            if cand.lower() in _AUDIO_FILE_INDEX:
                hit_variants.append(cand)
                break

    draw_sfx = f"{prefix}draw.ogg" if f"{prefix}draw.ogg".lower() in _AUDIO_FILE_INDEX else ("getgun.ogg" if info["category"] == "gun" else "getsword.ogg")
    reload_sfx = f"{prefix}reload.ogg" if f"{prefix}reload.ogg".lower() in _AUDIO_FILE_INDEX else ("revolverload.ogg" if "revolver" in prefix else "getbullet.ogg")
    empty_sfx = f"{prefix}empty.ogg" if f"{prefix}empty.ogg".lower() in _AUDIO_FILE_INDEX else "revolverempty.ogg"

    info["fire_sounds"] = fire_variants
    info["hit_sounds"] = hit_variants
    info["draw_sfx"] = draw_sfx
    info["reload_sfx"] = reload_sfx
    info["empty_sfx"] = empty_sfx
    return info


def create_empty_slot(slot_num: int):
    return {
        "slot_num": int(slot_num),
        "empty": True,
        "id": None,
        "thai_name": "ว่างเปล่า",
        "category": "none",
        "requires_ammo": False,
        "max_ammo": 0,
        "reload_ms": 0,
        "delay_ms": 300,
        "mode": "norm",
        "atk": 0,
        "range": 0,
        "sprite": 0,
        "lvl": 1,
        "min_dmg": 0,
        "max_dmg": 0,
        "bullet_type": "none",
        "bullet_thai": "ไม่มี",
        "sound_prefix": "",
        "fire_sounds": [],
        "hit_sounds": [],
        "draw_sfx": "weedscuff.ogg",
        "reload_sfx": "",
        "empty_sfx": "revolverempty.ogg",
        "chamber_ammo": 0,
        "reserve_ammo": 0,
    }


def build_populated_slot(slot_num: int, wid: str, chamber_ammo=None, reserve_ammo=None, initial_mags=4):
    cfg = get_weapon_config(wid)
    max_ammo = max(0, int(cfg.get("max_ammo", 0) or 0))
    req_ammo = bool(cfg.get("requires_ammo", False))
    if req_ammo:
        c_ammo = max_ammo if chamber_ammo is None else max(0, min(max_ammo, int(chamber_ammo)))
        r_ammo = (max_ammo * max(0, int(initial_mags))) if reserve_ammo is None else max(0, int(reserve_ammo))
    else:
        c_ammo = 0
        r_ammo = 0
    return {
        "slot_num": int(slot_num),
        "empty": False,
        "id": wid,
        "thai_name": cfg["thai_name"],
        "category": cfg["category"],
        "requires_ammo": req_ammo,
        "max_ammo": max_ammo,
        "reload_ms": cfg["reload_ms"],
        "delay_ms": cfg["delay_ms"],
        "mode": cfg["mode"],
        "atk": cfg.get("atk", 100),
        "range": cfg["range"],
        "sprite": cfg.get("sprite", 10),
        "lvl": cfg.get("lvl", 1),
        "min_dmg": cfg["min_dmg"],
        "max_dmg": cfg["max_dmg"],
        "bullet_type": cfg["bullet_type"],
        "bullet_thai": cfg["bullet_thai"],
        "sound_prefix": cfg["sound_prefix"],
        "fire_sounds": cfg["fire_sounds"],
        "hit_sounds": cfg["hit_sounds"],
        "draw_sfx": cfg["draw_sfx"],
        "reload_sfx": cfg["reload_sfx"],
        "empty_sfx": cfg["empty_sfx"],
        "chamber_ammo": c_ammo,
        "reserve_ammo": r_ammo,
    }


# ==========================================================
# 2. ระบบเลเวล (Level 1-5+) และค่าประสบการณ์ (EXP)
# ==========================================================
LEVEL_EXP_REQUIREMENTS = {
    1: 100,
    2: 250,
    3: 500,
    4: 1000,
    5: 2000,
}


def get_exp_for_next_level(level: int) -> int:
    return LEVEL_EXP_REQUIREMENTS.get(level, 2000 + max(0, level - 5) * 1000)


def award_player_exp(p, exp_gain: int):
    if exp_gain <= 0:
        return False, ""
    p["exp"] = p.get("exp", 0) + int(exp_gain)
    p["max_exp"] = get_exp_for_next_level(p.get("level", 1))
    leveled_up = False
    unlocked_names = []

    while p["exp"] >= p["max_exp"]:
        p["exp"] -= p["max_exp"]
        p["level"] = p.get("level", 1) + 1
        p["max_exp"] = get_exp_for_next_level(p["level"])
        p["max_hp"] = 1000 + (p["level"] - 1) * 150
        if p.get("alive", True):
            p["hp"] = p["max_hp"]
        leveled_up = True

        for s in p.get("slots", {}).values():
            if not s.get("empty") and s.get("lvl") == p["level"]:
                unlocked_names.append(f"สล็อต {s['slot_num']} ({s['thai_name']})")

    if leveled_up:
        unlock_txt = f" ปลดล็อกสิทธิ์ใช้อาวุธระดับเลเวล {p['level']}"
        if unlocked_names:
            unlock_txt += f": {', '.join(unlocked_names)}!"
        else:
            unlock_txt += " เรียบร้อยแล้ว!"
        
        r_id = p.get("room_id")
        if r_id:
            try:
                socketio.emit("spatial_event", {
                    "type": "level_up",
                    "actor": p["username"],
                    "level": p["level"],
                    "x": p["x"],
                    "y": p["y"],
                    "sfx": "level.ogg",
                    "msg": f"⭐ ทหาร {p['username']} เลื่อนขั้นเป็น เลเวล {p['level']}!"
                }, to=f"room_{r_id}")
            except Exception:
                pass

        return True, f"เลเวลอัพ! คุณเลื่อนขั้นเป็น เลเวล {p['level']} (HP สูงสุดเพิ่มเป็น {p['max_hp']})!{unlock_txt}"
    return False, ""


# ==========================================================
# 3. ระบบผู้เล่นออนไลน์ 2 ทีม (4v4), บอท AI, และการชุบชีวิตเพื่อน
# ==========================================================
DEFAULT_ROOM = ROOM_MANAGER.get_or_create_room("default")
PLAYERS = DEFAULT_ROOM.players
SID_TO_USER = {}
SID_TO_ROOM = {}
USER_TO_SID = {}
ROOM_USER_TO_SID = {}  # (room_id, username) -> sid (แยกการส่ง event ต่อห้อง ป้องกันข้อความ/ดาเมจข้ามห้อง!)
STATE_LOCK = threading.RLock()


def bind_socket_to_room(sid, room_id, username):
    if not sid or not room_id or not username:
        return
    with STATE_LOCK:
        old_room = SID_TO_ROOM.get(sid)
        old_user = SID_TO_USER.get(sid)
        if old_room and old_user and (old_room != room_id or old_user != username):
            if ROOM_USER_TO_SID.get((old_room, old_user)) == sid:
                ROOM_USER_TO_SID.pop((old_room, old_user), None)
            if old_user != username and USER_TO_SID.get(old_user) == sid:
                USER_TO_SID.pop(old_user, None)
        SID_TO_ROOM[sid] = room_id
        SID_TO_USER[sid] = username
        USER_TO_SID[username] = sid
        ROOM_USER_TO_SID[(room_id, username)] = sid


def unbind_socket(sid):
    with STATE_LOCK:
        username = SID_TO_USER.pop(sid, None)
        room_id = SID_TO_ROOM.pop(sid, None) or "command_hq"
        if not username:
            return None, room_id, False
        cur_room_sid = ROOM_USER_TO_SID.get((room_id, username))
        if cur_room_sid == sid:
            ROOM_USER_TO_SID.pop((room_id, username), None)
            still_connected_in_room = False
        else:
            still_connected_in_room = bool(cur_room_sid and SID_TO_ROOM.get(cur_room_sid) == room_id)
        if USER_TO_SID.get(username) == sid:
            USER_TO_SID.pop(username, None)
        return username, room_id, still_connected_in_room


def get_room_user_sid(room_id, username):
    """คืนค่า Socket ID ของผู้เล่นเฉพาะที่อยู่ในห้อง room_id เท่านั้น (ป้องกันส่ง event ข้ามห้อง)"""
    if not room_id or not username:
        return None
    if room_id not in ("command_hq", "default") and ROOM_MANAGER.get_room(room_id) is None:
        return None
    with STATE_LOCK:
        sid = ROOM_USER_TO_SID.get((room_id, username))
        if sid and SID_TO_ROOM.get(sid) == room_id and SID_TO_USER.get(sid) == username:
            return sid
        fallback = USER_TO_SID.get(username)
        if fallback and SID_TO_ROOM.get(fallback) == room_id and SID_TO_USER.get(fallback) == username:
            ROOM_USER_TO_SID[(room_id, username)] = fallback
            return fallback
        return None


def _on_room_removed_cleanup(room_obj, reason="explicit"):
    """ทำความสะอาด mapping ของ Socket และแจ้งเตือนผู้ที่ยังค้างอยู่ในห้องที่ถูกปิดอัตโนมัติ"""
    if not room_obj:
        return
    rid = room_obj.id
    with STATE_LOCK:
        stale_keys = [k for k in list(ROOM_USER_TO_SID.keys()) if k[0] == rid]
        for k in stale_keys:
            ROOM_USER_TO_SID.pop(k, None)
        stale_sids = [sid for sid, r_val in list(SID_TO_ROOM.items()) if r_val == rid]
        for sid in stale_sids:
            SID_TO_ROOM.pop(sid, None)
    if reason != "explicit":
        reason_text_map = {
            "match_over_timeout": "การแข่งขันจบครบ 5 รอบและหมดเวลาพักสรุปผล (5 นาที)",
            "waiting_idle_timeout": "เปิดห้องรอไว้เกิน 15 นาทีโดยไม่ได้เริ่มปฏิบัติการ",
            "waiting_offline_timeout": "ไม่มีผู้เล่นออนไลน์ในห้องรอเกิน 2 นาที",
            "playing_offline_timeout": "ไม่มีผู้เล่นออนไลน์ในสมรภูมิเกิน 10 นาที",
            "waiting_empty": "ไม่มีผู้เล่นเหลืออยู่ในห้องรอแล้ว",
            "playing_empty": "ไม่มีผู้เล่นเหลืออยู่ในสมรภูมิแล้ว",
            "match_over_empty": "การแข่งขันสิ้นสุดลงและไม่มีผู้เล่นเหลืออยู่",
            "match_over_offline": "การแข่งขันสิ้นสุดลงและไม่มีผู้เล่นออนไลน์",
        }
        r_msg = reason_text_map.get(reason, "ห้องปฏิบัติการหมดเวลาการใช้งานแล้ว")
        try:
            socketio.emit("spatial_event", {
                "type": "room_disbanded",
                "room_id": rid,
                "event": "room_disbanded",
                "sfx": "offline.ogg",
                "msg": f'ปิดปฏิบัติการ "{room_obj.name}" อัตโนมัติ ({r_msg}) กำลังพากลับสู่ห้องบัญชาการทหาร',
            }, to=f"room_{rid}")
            socketio.emit("room_not_found", {
                "room_id": rid,
                "fallback": "command_hq",
                "reason": reason,
            }, to=f"room_{rid}")
        except Exception:
            pass


ROOM_MANAGER.on_room_removed = _on_room_removed_cleanup


def cleanup_player_from_other_battle_rooms(username, keep_room_id=None):
    """
    เมื่อผู้เล่นสร้างห้องใหม่หรือย้ายเข้าห้องสมรภูมิอื่น ให้เคลียร์ตัวตนออกจากห้องรบเดิมอย่างสะอาด:
    - หากเป็นเจ้าของห้องเดิมที่ไม่มีผู้เล่นคนอื่นแล้ว (waiting) ให้ปิดห้องเดิมทิ้งทันที ไม่ให้เป็นห้องค้าง/ชื่อซ้ำ
    - หากห้องเดิมยังมีผู้เล่นคนอื่นอยู่ ให้โอนสิทธิ์เจ้าของห้องให้ผู้เล่นคนถัดไป
    """
    if not username:
        return
    now_t = time.time()
    for r in ROOM_MANAGER.get_all_rooms():
        if r.id in ("command_hq", "default") or (keep_room_id and r.id == keep_room_id):
            continue
        with r.lock:
            if username not in r.players:
                continue
            r.players.pop(username, None)
            with STATE_LOCK:
                ROOM_USER_TO_SID.pop((r.id, username), None)

            other_humans = [
                pl for pl in r.players.values()
                if not pl.get("is_bot") and not pl.get("is_spectator")
                and (pl.get("online") or (now_t - pl.get("last_seen", 0) < 300))
            ]
            if r.creator == username:
                if other_humans:
                    next_leader = other_humans[0]["username"]
                    r.creator = next_leader
                    r.touch()
                    socketio.emit("spatial_event", {
                        "type": "player_left",
                        "room_id": r.id,
                        "actor": username,
                        "sfx": "offline.ogg",
                        "msg": f"หัวหน้าทีม {username} ออกจากปฏิบัติการแล้ว โอนสิทธิ์หัวหน้าทีมให้ {next_leader}"
                    }, to=f"room_{r.id}")
                    broadcast_world_sync(room_id=r.id)
                else:
                    ROOM_MANAGER.delete_room(r.id)
            else:
                r.touch()
                socketio.emit("spatial_event", {
                    "type": "player_left",
                    "room_id": r.id,
                    "actor": username,
                    "sfx": "offline.ogg",
                    "msg": f"ทหาร {username} ออกจากปฏิบัติการแล้ว"
                }, to=f"room_{r.id}")
                broadcast_world_sync(room_id=r.id)

TARGETS = DEFAULT_ROOM.targets


def get_current_room_id(data=None):
    if data and isinstance(data, dict) and data.get("room_id"):
        return str(data["room_id"])
    if request:
        try:
            rid = request.args.get("room_id")
            if rid:
                return str(rid)
        except Exception:
            pass
        if has_request_context():
            rid = session.get("room_id")
            if rid:
                return str(rid)
    return "default"


def get_current_room(room_id=None, data=None):
    rid = room_id or get_current_room_id(data)
    return ROOM_MANAGER.get_or_create_room(rid)


def release_bot_takeover(room, p, notify=True):
    """คืนการควบคุมตัวละครให้ผู้เล่นคนจริงทันทีเมื่อเชื่อมต่อกลับเข้ามา (ยกเลิกโหมดบอท AI ควบคุมแทน)"""
    if not room or not p or p.get("is_bot"):
        return False
    if not p.get("bot_takeover"):
        return False
    p["bot_takeover"] = False
    p["bot_takeover_at"] = 0.0
    p["aiming_at"] = None
    p["burst_shots"] = 0
    if notify and room.status == "playing" and room.id not in ("command_hq", "default"):
        t_name = p.get("team_name") or TEAM_INFO.get(p.get("team", "alpha"), {}).get("name", "หน่วยรบพิเศษ")
        msg = f"ทหาร {p['username']} ({t_name}) กลับเข้าควบคุมตัวละครด้วยตนเองแล้ว (ยกเลิกบอท AI ควบคุมแทน)!"
        socketio.emit("spatial_event", {
            "type": "bot_takeover_released",
            "room_id": room.id,
            "actor": p["username"],
            "team": p.get("team"),
            "team_name": t_name,
            "x": p.get("x", 50),
            "y": p.get("y", 50),
            "angle": p.get("angle", 0),
            "sfx": "player_reconnected.wav",
            "msg": msg,
        }, to=f"room_{room.id}")
        try:
            broadcast_world_sync(room_id=room.id, force=True)
        except Exception:
            pass
    return True


def mark_player_online(room, p, notify_takeover_release=True):
    """อัปเดตสถานะผู้เล่นคนจริงว่าออนไลน์แล้ว และคืนการควบคุมจากบอท AI ทันทีหากเคยถูกควบคุมแทน"""
    if not p or p.get("is_bot"):
        return False
    p["online"] = True
    p["last_seen"] = time.time()
    p["disconnected_at"] = 0.0
    return release_bot_takeover(room, p, notify=notify_takeover_release)


def resolve_room_and_player(data=None):
    username = None
    if data and isinstance(data, dict):
        username = (data.get("username") or "").strip() or None
    if not username and request and hasattr(request, "sid"):
        username = SID_TO_USER.get(request.sid)
    if not username and has_request_context():
        username = (session.get("username") or request.args.get("username") or "").strip() or None

    room_id = None
    if data and isinstance(data, dict):
        room_id = (data.get("room_id") or "").strip() or None
    if not room_id and request and hasattr(request, "sid"):
        room_id = SID_TO_ROOM.get(request.sid)
    if not room_id and has_request_context():
        room_id = (request.args.get("room_id") or session.get("room_id") or "").strip() or None
    if not room_id:
        room_id = "command_hq"

    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            return None, None
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id)
    p = room.players.get(username) if username else None
    if not p and username:
        p = get_or_create_player(username, room_id=room.id)
    if p and not p.get("is_bot"):
        mark_player_online(room, p, notify_takeover_release=True)
    return room, p


def create_default_slots():
    return {
        "1": build_populated_slot(1, "knife", initial_mags=0),
        "2": build_populated_slot(2, "beretta_m9_pistol", initial_mags=4),
        "3": create_empty_slot(3),
        "4": create_empty_slot(4),
        "5": create_empty_slot(5),
        "6": create_empty_slot(6),
    }


def get_or_create_player(username, preferred_team=None, room_id=None):
    with STATE_LOCK:
        room = get_current_room(room_id)
        players = room.players
        is_spectator = bool(session.get("is_spectator")) if has_request_context() else False
        room_map = getattr(room, "map_name", "command_center.txt" if room.id in ("command_hq", "default") else "mission_base.txt")

        # หากปฏิบัติการเริ่มการรบแล้ว (playing) ผู้เล่นใหม่ที่ไม่ใช่นักรบเดิมในห้องจะเข้าได้เฉพาะโหมดผู้ชมเท่านั้น
        if (
            room.id not in ("command_hq", "default")
            and room.status == "playing"
            and username not in players
            and not room.is_registered_fighter(username)
        ):
            is_spectator = True
            if has_request_context():
                session["is_spectator"] = True

        if username not in players:
            if is_spectator:
                players[username] = {
                    "username": username,
                    "room_id": room.id,
                    "is_bot": False,
                    "is_spectator": True,
                    "team": "spectator",
                    "team_name": "โหมดรับชมการต่อสู้ (ผู้ชม)",
                    "map": room_map,
                    "x": 50,
                    "y": 50,
                    "z": 0,
                    "angle": 0,
                    "level": 1,
                    "exp": 0,
                    "max_exp": 100,
                    "hp": 1000,
                    "max_hp": 1000,
                    "alive": True,
                    "downed_at": 0.0,
                    "kills": 0,
                    "deaths": 0,
                    "revives": 0,
                    "current_slot": "1",
                    "slots": create_default_slots(),
                    "ammo_pouch": {},
                    "blood_bags": 10,
                    "is_reloading": False,
                    "reload_end_time": 0.0,
                    "last_fire_time": 0.0,
                    "online": True,
                    "last_seen": time.time(),
                }
            elif room.id in ("command_hq", "default"):
                # ในห้องบัญชาการทหาร เกิดที่หน้าโต๊ะวางแผนยุทธการ (x=13, y=12) หันหน้าทิศเหนือ
                players[username] = {
                    "username": username,
                    "room_id": room.id,
                    "is_bot": False,
                    "is_spectator": False,
                    "team": "command",
                    "team_name": "ห้องบัญชาการทหาร",
                    "map": room_map,
                    "x": 13,
                    "y": 12,
                    "z": 0,
                    "angle": 0,
                    "level": 1,
                    "exp": 0,
                    "max_exp": get_exp_for_next_level(1),
                    "hp": 1000,
                    "max_hp": 1000,
                    "alive": True,
                    "downed_at": 0.0,
                    "kills": 0,
                    "deaths": 0,
                    "revives": 0,
                    "current_slot": "1",
                    "slots": create_default_slots(),
                    "ammo_pouch": {},
                    "blood_bags": 10,
                    "is_reloading": False,
                    "reload_end_time": 0.0,
                    "last_fire_time": 0.0,
                    "online": True,
                    "last_seen": time.time(),
                }
            else:
                reg_team = room.get_registered_team(username) if hasattr(room, "get_registered_team") else None
                if reg_team in ("alpha", "bravo"):
                    team_id = reg_team
                elif preferred_team in ("alpha", "bravo"):
                    team_id = preferred_team
                elif username == room.creator and getattr(room, "creator_team", None) in ("alpha", "bravo"):
                    team_id = getattr(room, "creator_team", "alpha")
                else:
                    team_id = pick_balanced_team(players)
                if hasattr(room, "register_team"):
                    room.register_team(username, team_id)
                team_members = get_team_members(players, team_id)
                sx, sy, s_angle = get_spawn_coords(team_id, len(team_members))
                players[username] = {
                    "username": username,
                    "room_id": room.id,
                    "is_bot": False,
                    "is_spectator": False,
                    "team": team_id,
                    "team_name": TEAM_INFO[team_id]["name"],
                    "map": room_map,
                    "x": sx,
                    "y": sy,
                    "z": 0,
                    "angle": s_angle,
                    "level": 1,
                    "exp": 0,
                    "max_exp": get_exp_for_next_level(1),
                    "hp": 1000,
                    "max_hp": 1000,
                    "alive": True,
                    "downed_at": 0.0,
                    "kills": 0,
                    "deaths": 0,
                    "revives": 0,
                    "current_slot": "1",
                    "slots": create_default_slots(),
                    "ammo_pouch": {},
                    "blood_bags": 10,
                    "is_reloading": False,
                    "reload_end_time": 0.0,
                    "last_fire_time": 0.0,
                    "online": True,
                    "last_seen": time.time(),
                }
        else:
            p = players[username]
            p.setdefault("blood_bags", 10)
            p["online"] = True
            p["last_seen"] = time.time()
            p["room_id"] = room.id
            p["map"] = room_map
            if room.id in ("command_hq", "default"):
                p["is_spectator"] = False
                p["team"] = "command"
                p["team_name"] = "ห้องบัญชาการทหาร"
                # ป้องกันพิกัดหลุดออกนอกแผนที่ command_center.txt (1..25) เมื่อกลับมาจากสมรภูมิใหญ่ (เช่น 48, 84)
                cur_t = get_tile(room_map, p.get("x", -1), p.get("y", -1), 0)
                if (
                    cur_t is None
                    or cur_t.get("where") == "wall"
                    or not (1 <= int(p.get("x", 0) or 0) <= 25 and 1 <= int(p.get("y", 0) or 0) <= 25)
                ):
                    p["x"], p["y"], p["angle"] = 13, 12, 0
            elif p.get("is_spectator"):
                p["x"] = 50
                p["y"] = 50
                p["team"] = "spectator"
                p["team_name"] = "โหมดรับชมการต่อสู้ (ผู้ชม)"
            else:
                # คงทีมเดิมของผู้เล่นไว้เสมอ (ห้ามเปลี่ยนฝั่งโดยไม่ได้กดสลับฝ่ายเอง)
                if p.get("team") not in ("alpha", "bravo"):
                    reg_team = room.get_registered_team(username) if hasattr(room, "get_registered_team") else None
                    fallback_team = (
                        reg_team if reg_team in ("alpha", "bravo")
                        else (preferred_team if preferred_team in ("alpha", "bravo")
                              else (getattr(room, "creator_team", "alpha") if username == room.creator else "alpha"))
                    )
                    p["team"] = fallback_team
                    p["team_name"] = TEAM_INFO[fallback_team]["name"]
                else:
                    p["team_name"] = TEAM_INFO[p["team"]]["name"]
                    if hasattr(room, "register_team"):
                        room.register_team(username, p["team"])
                if "alive" not in p:
                    p["alive"] = p.get("hp", 1000) > 0
                if "downed_at" not in p:
                    p["downed_at"] = 0.0
                if "level" not in p:
                    p["level"] = 1
                if "exp" not in p:
                    p["exp"] = 0
                if "ammo_pouch" not in p:
                    p["ammo_pouch"] = {}
                p["max_exp"] = get_exp_for_next_level(p["level"])
        room.touch()
        return players[username]


def enforce_team_limits(room):
    """ตรวจและกำจัดบอทส่วนเกิน เพื่อให้แต่ละทีมมีสมาชิก (คน+บอท) ไม่เกิน 4 นายแน่นอน"""
    if not room:
        return
    for tid in ("alpha", "bravo"):
        members = get_team_members(room.players, tid)
        while len(members) > MAX_TEAM_SIZE:
            bot = next((m for m in members if m.get("is_bot")), None)
            if bot:
                room.players.pop(bot["username"], None)
                members = get_team_members(room.players, tid)
            else:
                break


def spawn_bot_for_team(team_id: str, room_id=None):
    """เพิ่มบอท AI เข้าสู่ทีมที่ระบุ (สูงสุดทีมละ 4 คน รวมผู้เล่นจริง) ห้ามสร้างในห้องบัญชาการทหาร"""
    room = get_current_room(room_id)
    if room.id in ("command_hq", "default") or room.status == "command_hq":
        return None, "ไม่อนุญาตให้สร้างบอทในห้องบัญชาการทหาร"
    enforce_team_limits(room)
    players = room.players
    members = get_team_members(players, team_id)
    existing_team_bots = [p for p in players.values() if p.get("is_bot") and p.get("team") == team_id]
    if len(members) >= MAX_TEAM_SIZE or len(existing_team_bots) >= MAX_TEAM_SIZE:
        return None, f"{TEAM_INFO[team_id]['name']} มีสมาชิกครบ {MAX_TEAM_SIZE} นายแล้ว!"

    total_bots = sum(1 for p in players.values() if p.get("is_bot"))
    if total_bots >= 8:
        return None, "บอทในสมรภูมิเต็มความจุ 8 ตัวแล้ว!"

    callsigns = BOT_CALLSIGNS_ALPHA if team_id == "alpha" else BOT_CALLSIGNS_BRAVO
    bot_name = None
    for cs in callsigns:
        if cs not in players:
            bot_name = cs
            break
    if not bot_name:
        bot_name = f"{team_id.capitalize()}-Bot-{random.randint(10, 99)}"

    sx, sy, s_angle = get_spawn_coords(team_id, len(members))
    slots = create_default_slots()

    bot = {
        "username": bot_name,
        "room_id": room.id,
        "is_bot": True,
        "team": team_id,
        "team_name": TEAM_INFO[team_id]["name"],
        "map": getattr(room, "map_name", "mission_base.txt"),
        "x": sx,
        "y": sy,
        "z": 0,
        "angle": s_angle,
        "level": 1,
        "exp": 0,
        "max_exp": get_exp_for_next_level(1),
        "hp": 1000,
        "max_hp": 1000,
        "alive": True,
        "downed_at": 0.0,
        "kills": 0,
        "deaths": 0,
        "revives": 0,
        "current_slot": "2",
        "slots": slots,
        "ammo_pouch": {},
        "blood_bags": random.randint(1, 3),
        "is_reloading": False,
        "reload_end_time": 0.0,
        "last_fire_time": 0.0,
        "next_action_at": time.time() + random.uniform(0.3, 1.1),
        "preferred_lane": random.choice(["west", "center", "east"]),
        "online": True,
        "last_seen": time.time(),
    }
    players[bot_name] = bot
    assign_bot_roles(room)
    room.touch()
    return bot, f"เพิ่มบอท {bot_name} เข้าสู่ {TEAM_INFO[team_id]['name']} (ถือ {slots['2']['thai_name']}) เรียบร้อย! (สมาชิกทีม {len(members)+1}/{MAX_TEAM_SIZE})"


def check_target_respawns():
    now = time.time()
    for t in TARGETS:
        if not t["alive"] and t["respawn_at"] > 0 and now >= t["respawn_at"]:
            t["alive"] = True
            t["hp"] = t["max_hp"]
            t["respawn_at"] = 0


def check_player_reload(p):
    if p.get("is_reloading") and time.time() >= p.get("reload_end_time", 0):
        p["is_reloading"] = False
        cur_slot = str(p.get("current_slot", "1"))
        slot = p.get("slots", {}).get(cur_slot)
        if slot and not slot.get("empty") and slot.get("requires_ammo"):
            max_ammo = max(0, int(slot.get("max_ammo", 0) or 0))
            chamber = max(0, int(slot.get("chamber_ammo", 0) or 0))
            reserve = max(0, int(slot.get("reserve_ammo", 0) or 0))
            needed = max(0, max_ammo - chamber)
            take = max(0, min(needed, reserve))
            slot["chamber_ammo"] = chamber + take
            slot["reserve_ammo"] = reserve - take
            return True
    return False


def get_public_players_list(map_name, exclude_user=None, room_id=None):
    room = get_current_room(room_id)
    players = room.players
    res = []
    now = time.time()
    for uname, p in list(players.items()):
        if uname == exclude_user or p.get("is_spectator"):
            continue
        is_bot = bool(p.get("is_bot"))
        is_takeover = bool(p.get("bot_takeover", False))
        is_active = p.get("online") or is_takeover or (now - p.get("last_seen", 0) < 300)
        if (is_bot or is_active):
            cur_slot = str(p.get("current_slot", "1"))
            cur_w = p.get("slots", {}).get(cur_slot) or p.get("slots", {}).get("1") or {}
            is_alive = bool(p.get("alive", True))
            downed_at = float(p.get("downed_at", 0.0))
            wait_sec = 0
            if not is_alive and downed_at > 0:
                wait_sec = max(0, int(math.ceil(REVIVE_COOLDOWN_SEC - (now - downed_at))))
            res.append({
                "username": uname,
                "is_bot": is_bot,
                "online": bool(p.get("online", True)),
                "bot_takeover": is_takeover,
                "team": p.get("team", "alpha"),
                "team_name": p.get("team_name", TEAM_INFO[p.get("team", "alpha")]["name"]),
                "x": p["x"],
                "y": p["y"],
                "z": p.get("z", 0),
                "angle": p["angle"],
                "level": p.get("level", 1),
                "hp": p.get("hp", 0),
                "max_hp": p.get("max_hp", 1000),
                "alive": is_alive,
                "downed_at": downed_at,
                "revive_wait_sec": wait_sec,
                "revive_ready": (not is_alive) and (wait_sec <= 0),
                "kills": p.get("kills", 0),
                "deaths": p.get("deaths", 0),
                "revives": p.get("revives", 0),
                "current_slot": cur_slot,
                "weapon_name": cur_w.get("thai_name", "อาวุธ"),
            })
    return res


def get_round_remaining_sec(room) -> int:
    if not room or room.id in ("command_hq", "default"):
        return 0
    ms = getattr(room, "match_state", None) or {}
    if ms.get("round_over") and not ms.get("match_over"):
        next_at = float(ms.get("next_round_at", 0.0) or 0.0)
        if next_at > 0:
            return max(1, int(math.ceil(next_at - time.time())))
    return 0


def is_round_locked(room) -> bool:
    if not room or room.id in ("command_hq", "default"):
        return False
    ms = getattr(room, "match_state", None) or {}
    return bool(ms.get("round_over") or ms.get("match_over"))


def check_round_lockout_message(room):
    if not room or room.id in ("command_hq", "default"):
        return None
    ms = getattr(room, "match_state", None) or {}
    a_w = int(ms.get("alpha_wins", 0) or 0)
    b_w = int(ms.get("bravo_wins", 0) or 0)
    if ms.get("match_over"):
        return (
            f"จบการแข่งขัน 5/5 รอบแล้ว สกอร์ ทหาร {a_w} ผู้ก่อการร้าย {b_w} : "
            f"กด 1 เพื่อเริ่มแมตช์ใหม่ กด 2 กลับห้องจัดทีม หรือ กด 3 กลับศูนย์บัญชาการ"
        )
    if ms.get("round_over"):
        remaining = get_round_remaining_sec(room)
        if remaining <= 0:
            remaining = 1
        return f"ทหาร {a_w} ผู้ก่อการร้าย {b_w} : โปรดรอกำลังเริ่มรอบถัดไปในอีก {remaining} วินาที"
    return None


def emit_round_lockout(room, p, kind="weapon", is_held=False):
    lock_msg = check_round_lockout_message(room)
    if not lock_msg:
        return False
    if is_held:
        return True
    ms = getattr(room, "match_state", None) or {}
    rem_sec = get_round_remaining_sec(room)
    round_over = bool(ms.get("round_over", False))
    match_over = bool(ms.get("match_over", False))
    next_round_at = float(ms.get("next_round_at", 0.0) or 0.0)
    a_w = int(ms.get("alpha_wins", 0) or 0)
    b_w = int(ms.get("bravo_wins", 0) or 0)

    if kind == "move":
        emit("move_result", {
            "moved": False,
            "blocked": True,
            "round_locked": True,
            "round_over": round_over,
            "match_over": match_over,
            "next_round_at": next_round_at,
            "round_remaining_sec": rem_sec,
            "alpha_wins": a_w,
            "bravo_wins": b_w,
            "x": p["x"],
            "y": p["y"],
            "angle": p["angle"],
            "sfx": "error_beep.ogg",
            "msg": lock_msg,
        })
    else:
        cur_slot = str(p.get("current_slot", "1"))
        slot_data = p.get("slots", {}).get(cur_slot) or create_empty_slot(1)
        emit("weapon_state", {
            "current_slot": cur_slot,
            "slot_data": slot_data,
            "blocked": True,
            "round_locked": True,
            "round_over": round_over,
            "match_over": match_over,
            "next_round_at": next_round_at,
            "round_remaining_sec": rem_sec,
            "alpha_wins": a_w,
            "bravo_wins": b_w,
            "sfx": "error_beep.ogg",
            "msg": lock_msg,
        })
    return True


def get_match_summary(room_id=None):
    room = get_current_room(room_id)
    players = room.players
    match_state = room.match_state
    alpha_m = get_team_members(players, "alpha")
    bravo_m = get_team_members(players, "bravo")
    alpha_alive = sum(1 for p in alpha_m if p.get("alive", True) and p.get("hp", 0) > 0)
    bravo_alive = sum(1 for p in bravo_m if p.get("alive", True) and p.get("hp", 0) > 0)
    round_over = bool(match_state.get("round_over", False))
    match_over = bool(match_state.get("match_over", False))
    next_round_at = float(match_state.get("next_round_at", 0.0) or 0.0)
    rem_sec = get_round_remaining_sec(room)
    return {
        "round_num": match_state.get("round_num", 1),
        "max_rounds": match_state.get("max_rounds", 5),
        "alpha_wins": match_state.get("alpha_wins", 0),
        "bravo_wins": match_state.get("bravo_wins", 0),
        "alpha_alive": alpha_alive,
        "alpha_total": len(alpha_m),
        "bravo_alive": bravo_alive,
        "bravo_total": len(bravo_m),
        "round_over": round_over,
        "winner_team": match_state.get("winner_team"),
        "winner_team_name": match_state.get("winner_team_name", ""),
        "last_victory_msg": match_state.get("last_victory_msg", ""),
        "match_over": match_over,
        "match_winner": match_state.get("match_winner"),
        "next_round_at": next_round_at,
        "round_remaining_sec": rem_sec,
        "server_time": time.time(),
    }


_SERIALIZED_MAP_CACHE = {}


def resolve_step_sound(sfx_name):
    if not sfx_name:
        return f"concretestep{random.randint(1, 8)}.ogg"
    s = sfx_name.lower()
    if "weedstep" in s or "grass" in s:
        return f"weedstep{random.randint(1, 5)}.ogg"
    if "metalstep" in s or "metal" in s:
        return f"metalstep{random.randint(1, 8)}.ogg"
    if "sandstep" in s or "sand" in s:
        return f"sandstep{random.randint(1, 8)}.ogg"
    if "waterstep" in s or "shallow" in s or "water" in s:
        return f"waterstep{random.randint(1, 8)}.ogg"
    if "stonestep" in s or "stone" in s:
        return f"stonestep{random.randint(1, 5)}.ogg"
    if "concrete" in s:
        return f"concretestep{random.randint(1, 8)}.ogg"
    return sfx_name


def serialize_map_grid(map_name):
    if map_name in _SERIALIZED_MAP_CACHE:
        return _SERIALIZED_MAP_CACHE[map_name]
    if map_name not in GAME_MAP:
        load_map(map_name)
    tiles = GAME_MAP.get(map_name, {})
    out = []
    for (x, y, z), info in tiles.items():
        out.append({
            "x": x,
            "y": y,
            "color": info["color"],
            "where": info.get("where", "where"),
            "sfx": info.get("sfx", "concrete.ogg"),
            "description": info.get("description", ""),
        })
    _SERIALIZED_MAP_CACHE[map_name] = out
    return out


# ==========================================================
# 4. Routes หน้าล็อบบี้จัดทีม 4v4 ก่อนเริ่มเกม & API เสียง
# ==========================================================
def serialize_lobby_team(team_id, room_id=None):
    room = get_current_room(room_id)
    members = get_team_members(room.players, team_id)
    # เรียง: ผู้สร้าง/เจ้าของห้องอยู่สล็อตแรกสุดเสมอ ตามด้วยผู้เล่นคนจริงตามลำดับ joined_at แล้วตามด้วยบอท
    members.sort(key=lambda m: (
        0 if m.get("username") == room.creator else 1,
        1 if m.get("is_bot") else 0,
        m.get("joined_at", 0),
        m.get("username", "")
    ))
    return [
        {
            "username": m["username"],
            "is_bot": bool(m.get("is_bot", False)),
            "is_creator": bool(m["username"] == room.creator),
            "team": m.get("team", team_id),
            "online": bool(m.get("online", True)),
        }
        for m in members
    ]


def assign_player_to_team(username, team_id, room_id=None):
    if team_id not in ("alpha", "bravo"):
        team_id = "alpha"
    room = get_current_room(room_id)
    if room.id in ("command_hq", "default"):
        p = get_or_create_player(username, room_id=room.id)
        p["team"] = "command"
        p["team_name"] = "ห้องบัญชาการทหาร"
        p["is_spectator"] = False
        return p
    players = room.players
    if hasattr(room, "register_team"):
        room.register_team(username, team_id)
    p = get_or_create_player(username, preferred_team=team_id, room_id=room.id)
    if "joined_at" not in p:
        p["joined_at"] = time.time()
    p["is_spectator"] = False
    if p.get("team") != team_id:
        p["team"] = team_id
        p["team_name"] = TEAM_INFO[team_id]["name"]
        sx, sy, s_angle = get_spawn_coords(team_id, max(0, len(get_team_members(players, team_id)) - 1))
        p["x"], p["y"], p["angle"] = sx, sy, s_angle
    mark_player_online(room, p, notify_takeover_release=True)
    enforce_team_limits(room)
    room.touch()
    return p


@app.route('/')
def index():
    """
    ผู้เล่นเข้าสู่เกมออนไลน์ทันทีในห้องบัญชาการทหาร (Command Center HQ)
    มีอาวุธ กระสุน และหุ่นให้ซ้อมยิง พร้อมกด Enter เพื่อเลือกหรือสร้างทีมออกปฏิบัติการ
    """
    username = sanitize_username(request.args.get("username") or session.get("username") or "", max_len=24)
    room_id = str(request.args.get("room_id") or session.get("room_id") or "").strip()[:64]
    force_hq = bool(request.args.get("room_closed") or request.args.get("hq"))

    if not username:
        import uuid
        username = f"ทหาร_{uuid.uuid4().hex[:4]}"
        session["username"] = username
    else:
        session["username"] = username

    # ตรวจสอบการ Reconnect อัตโนมัติ: หากมีตัวตนอยู่ในห้องสมรภูมิที่ยังไม่ปิด (ทั้ง waiting และ playing) พากลับห้องเดิมทันที
    if not force_hq and username and room_id and room_id not in ("command_hq", "default"):
        active_r = ROOM_MANAGER.get_room(room_id)
        if active_r and username in active_r.players:
            return redirect(url_for("game_page", room_id=room_id, username=username))

    room_id = "command_hq"
    session["room_id"] = room_id
    room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")
    p = get_or_create_player(username, room_id=room.id)
    if p:
        mark_player_online(room, p, notify_takeover_release=True)
    return render_template("game.html", username=username, room_id=room.id, room_name=room.name)


@app.route('/lobby')
def lobby_page():
    return render_template("lobby.html", username=session.get("username", ""))


@app.route('/api/rooms', methods=['GET'])
def api_list_rooms():
    return jsonify({
        "status": "success",
        "rooms": ROOM_MANAGER.list_rooms()
    })


@app.route('/api/online_players', methods=['GET'])
def api_online_players():
    """คืนรายชื่อผู้เล่นคนจริงที่ออนไลน์อยู่ทั้งหมดในระบบขณะนี้ (ทุกห้องและทุกแม็ป)"""
    cur_room_id = str(request.args.get("room_id") or session.get("room_id") or "command_hq").strip()
    cur_user = str(request.args.get("username") or session.get("username") or "").strip()
    now = time.time()
    ROOM_MANAGER.clean_idle_rooms()

    online_by_user = {}
    for r in ROOM_MANAGER.get_all_rooms():
        r_status = getattr(r, "status", "waiting")
        if r.id in ("command_hq", "default"):
            status_label = "ห้องบัญชาการทหาร"
        elif r_status == "playing":
            status_label = "กำลังปฏิบัติการ"
        else:
            status_label = "กำลังรอผู้เข้าร่วม"

        for uname, pl in list(r.players.items()):
            if pl.get("is_bot"):
                continue
            is_online = bool(pl.get("online", False))
            is_takeover = bool(pl.get("bot_takeover", False))
            last_seen = float(pl.get("last_seen", 0.0) or 0.0)
            # นับเฉพาะผู้เล่นที่ออนไลน์อยู่จริงขณะนี้ (ไม่ค้างเกิน 120 วิ) หรือผู้เล่นในสมรภูมิที่บอท AI ควบคุมแทนอยู่
            is_active_online = is_online and (last_seen == 0.0 or (now - last_seen) < 120.0)
            if not (is_active_online or is_takeover):
                continue

            team = pl.get("team", "command")
            if pl.get("is_spectator"):
                team_short = "ผู้ชม"
            elif team == "bravo":
                team_short = "ผู้ก่อการร้าย"
            elif team == "alpha":
                team_short = "หน่วยรบพิเศษ"
            else:
                team_short = "ศูนย์บัญชาการ"

            w_slot = str(pl.get("current_slot", "1"))
            w_obj = (pl.get("slots") or {}).get(w_slot) or {}
            w_name = w_obj.get("thai_name", "มีด") if not w_obj.get("empty") else "มือเปล่า"

            entry = {
                "username": uname,
                "room_id": r.id,
                "room_name": r.name or ("ห้องบัญชาการทหาร" if r.id in ("command_hq", "default") else r.id),
                "room_status": r_status,
                "room_status_label": status_label,
                "same_room": (r.id == cur_room_id),
                "is_self": (uname == cur_user and r.id == cur_room_id),
                "team": team,
                "team_name": team_short,
                "is_spectator": bool(pl.get("is_spectator", False)),
                "online": is_online,
                "bot_takeover": is_takeover,
                "alive": bool(pl.get("alive", True)),
                "hp": int(pl.get("hp", 1000) or 0),
                "max_hp": int(pl.get("max_hp", 1000) or 1000),
                "level": int(pl.get("level", 1) or 1),
                "x": int(pl.get("x", 0) or 0),
                "y": int(pl.get("y", 0) or 0),
                "weapon_name": w_name,
                "_priority": (
                    1 if r.id not in ("command_hq", "default") else 0,
                    1 if is_online else 0,
                    last_seen,
                ),
            }
            prev = online_by_user.get(uname)
            if prev is None or entry["_priority"] > prev["_priority"]:
                online_by_user[uname] = entry

    online_humans = []
    for entry in online_by_user.values():
        entry.pop("_priority", None)
        online_humans.append(entry)

    # จัดลำดับ: ตัวเอง -> เพื่อน/คนในห้องเดียวกัน -> คนในห้องปฏิบัติการอื่น -> ห้องบัญชาการทหาร
    online_humans.sort(key=lambda x: (
        0 if x["is_self"] else 1,
        0 if x["same_room"] else 1,
        0 if x["room_id"] not in ("command_hq", "default") else 1,
        x["room_name"],
        x["username"].lower(),
    ))

    return jsonify({
        "status": "success",
        "total_online": len(online_humans),
        "players": online_humans,
    })


@app.route('/api/create_room', methods=['POST'])
def api_create_room():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    name = sanitize_room_name(data.get("name"), max_len=40)
    password = _CTRL_CHARS_RE.sub("", str(data.get("password") or "")).strip()[:64]
    creator = sanitize_username(data.get("creator") or session.get("username") or "ผู้เล่น", max_len=24) or "ผู้เล่น"
    team = str(data.get("team") or "alpha").strip()
    if team not in ("alpha", "bravo"):
        team = "alpha"

    if not name:
        return jsonify({"status": "error", "msg": "กรุณาตั้งชื่อปฏิบัติการก่อนสร้างห้อง (ห้ามเว้นว่าง)"}), 400

    # เคลียร์ห้องเก่าของผู้สร้างที่อาจทิ้งค้างไว้ก่อนตรวจชื่อซ้ำ (เช่น สร้างใหม่แล้วอยากใช้ชื่อเดิม)
    cleanup_player_from_other_battle_rooms(creator)

    try:
        room = ROOM_MANAGER.create_room(name=name, password=password, creator=creator)
    except ValueError as ve:
        code = str(ve)
        if code == "DUPLICATE_ROOM_NAME":
            return jsonify({
                "status": "error",
                "duplicate_name": True,
                "msg": f'มีปฏิบัติการชื่อ "{name}" เปิดใช้งานอยู่แล้ว กรุณาตั้งชื่อปฏิบัติการใหม่ที่ไม่ซ้ำกัน'
            }), 409
        if code == "RESERVED_ROOM_NAME":
            return jsonify({
                "status": "error",
                "duplicate_name": True,
                "msg": f'ชื่อ "{name}" เป็นชื่อสงวนของระบบ กรุณาตั้งชื่อปฏิบัติการอื่น'
            }), 400
        return jsonify({"status": "error", "msg": "กรุณาตั้งชื่อปฏิบัติการให้ถูกต้อง"}), 400

    with room.lock:
        room.creator_team = team
        session["room_id"] = room.id
        if creator:
            session["username"] = creator
            assign_player_to_team(creator, team, room_id=room.id)

    return jsonify({
        "status": "success",
        "room_id": room.id,
        "room_name": room.name,
        "redirect": url_for("game_page", room_id=room.id, username=creator)
    })


@app.route('/api/join_room', methods=['POST'])
def api_join_room():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        data = {}
    room_id = str(data.get("room_id") or "").strip()[:64]
    password = _CTRL_CHARS_RE.sub("", str(data.get("password") or "")).strip()[:64]
    username = sanitize_username(data.get("username") or session.get("username") or "", max_len=24)
    role = str(data.get("role") or "player").strip()   # "player" หรือ "spectator"
    if role not in ("player", "spectator"):
        role = "player"
    team = str(data.get("team") or "").strip()         # "alpha" หรือ "bravo"

    if not room_id:
        return jsonify({"status": "error", "msg": "กรุณาระบุรหัสห้องสมรภูมิ"}), 400

    room = ROOM_MANAGER.get_room(room_id)
    if not room:
        return jsonify({"status": "error", "msg": "ไม่พบห้องสมรภูมิที่ระบุ อาจถูกปิดไปแล้ว"}), 404

    if not room.check_password(password):
        return jsonify({"status": "error", "msg": "รหัสผ่านห้องไม่ถูกต้อง กรุณาลองใหม่อีกครั้ง"}), 403

    if not username:
        username = session.get("username") or f"ทหาร_{random.randint(100, 999)}"

    # ป้องกันผู้เล่นคนละคนใช้ชื่อซ้ำกันในห้องเดียวกันขณะที่เจ้าของชื่อเดิมยังออนไลน์อยู่
    prev_session_user = sanitize_username(session.get("username") or "", max_len=24)
    with room.lock:
        existing_p = room.players.get(username)
        if existing_p and not existing_p.get("is_bot"):
            live_sid = get_room_user_sid(room.id, username)
            is_different_client = bool(live_sid and prev_session_user and prev_session_user != username)
            if is_different_client and existing_p.get("online", False):
                return jsonify({
                    "status": "error",
                    "duplicate_username": True,
                    "msg": f'มีทหารชื่อ "{username}" กำลังออนไลน์อยู่ในปฏิบัติการนี้แล้ว กรุณาเปลี่ยนชื่อทหารของคุณก่อนเข้าร่วม'
                }), 409

        # ออกจากห้องรบเดิม (ถ้ามี) เพื่อไม่ให้ผู้เล่น 1 คนอยู่ 2 สมรภูมิพร้อมกัน
        cleanup_player_from_other_battle_rooms(username, keep_room_id=room.id)

        session["room_id"] = room.id
        session["username"] = username

        # 1. กรณีเลือกบทบาท "รับชมการต่อสู้" (Spectator Mode)
        if role == "spectator":
            session["is_spectator"] = True
            spectator_obj = {
                "username": username,
                "room_id": room.id,
                "is_bot": False,
                "is_spectator": True,
                "team": "spectator",
                "team_name": "โหมดรับชมการต่อสู้ (ผู้ชม)",
                "map": getattr(room, "map_name", "mission_base.txt"),
                "x": 50,
                "y": 50,
                "z": 0,
                "angle": 0,
                "level": 1,
                "exp": 0,
                "max_exp": 100,
                "hp": 1000,
                "max_hp": 1000,
                "alive": True,
                "downed_at": 0.0,
                "kills": 0,
                "deaths": 0,
                "revives": 0,
                "current_slot": "1",
                "slots": create_default_slots(),
                "ammo_pouch": {},
                "blood_bags": 10,
                "is_reloading": False,
                "reload_end_time": 0.0,
                "last_fire_time": 0.0,
                "online": True,
                "last_seen": time.time(),
                "joined_at": time.time(),
            }
            room.players[username] = spectator_obj
            room.touch()
            target_redirect = url_for("game_page", room_id=room.id, username=username) if room.status == "playing" else url_for("room_team_lobby", room_id=room.id, username=username)
            return jsonify({
                "status": "success",
                "room_id": room.id,
                "role": "spectator",
                "redirect": target_redirect
            })

        # 2. กรณีเลือกบทบาท "ผู้เล่น" (Player Mode)
        # ป้องกันผู้เล่นใหม่เข้าแทรกปฏิบัติการที่เริ่มการรบไปแล้ว (ยกเว้นนักรบเดิมที่เชื่อมต่อกลับเข้ามา)
        if room.status == "playing" and not room.is_registered_fighter(username):
            return jsonify({
                "status": "error",
                "spectator_only": True,
                "msg": "ปฏิบัติการนี้เริ่มการรบไปแล้ว ผู้เล่นอื่นไม่สามารถเข้าร่วมรบได้ สามารถเข้าได้เฉพาะโหมดผู้ชม (Spectator) เท่านั้น"
            }), 403

        session["is_spectator"] = False
        counts = room.get_counts()
        if counts["players"] >= 8 and username not in room.players:
            return jsonify({
                "status": "error",
                "msg": "ห้องนี้มีผู้เล่นเต็มแล้ว (8/8 นาย) ไม่สามารถเข้าเล่นได้ แต่คุณสามารถกด 'รับชมการต่อสู้' ได้ครับ",
                "is_full": True
            }), 400

        # จัดสรรทีมอย่างชาญฉลาด: หากเคยลงทะเบียนทีมไว้แล้วในห้องนี้ ให้ยึดทีมเดิมก่อน (เว้นแต่เลือกทีมใหม่ชัดเจน)
        if team not in ("alpha", "bravo"):
            reg_team = room.get_registered_team(username) if hasattr(room, "get_registered_team") else None
            if reg_team in ("alpha", "bravo"):
                team = reg_team
            elif username in room.players and room.players[username].get("team") in ("alpha", "bravo"):
                team = room.players[username]["team"]
            else:
                team = pick_balanced_team(room.players)

        now_t = time.time()
        members = get_team_members(room.players, team)
        humans = [
            m for m in members
            if not m.get("is_bot")
            and m.get("username") != username
            and (m.get("online") or (now_t - m.get("last_seen", 0) < 120))
        ]
        if len(humans) >= 4:
            return jsonify({
                "status": "error",
                "msg": f"{TEAM_INFO[team]['name']} มีผู้เล่นคนจริงเต็ม 4 นายแล้ว กรุณาเลือกอีกฝ่าย",
                "team_full": True
            }), 400

        # หากมีบอทและรวมครบ 4 ให้ถอดบอท 1 ตัวออกเพื่อให้คนเข้าเล่นได้
        if len(members) >= 4 and username not in room.players:
            bot_in_team = next((m for m in members if m.get("is_bot")), None)
            if bot_in_team:
                room.players.pop(bot_in_team["username"], None)

        assign_player_to_team(username, team, room_id=room.id)
        room.touch()
        room_channel = f"room_{room.id}"
        # แจ้งเตือนทุกคนในห้องผ่าน Socket.IO เพียงครั้งเดียว (ป้องกันแจ้งซ้ำ 2 รอบกับ connect / sync_room)
        broadcast_assembly_update(
            room,
            event_type="player_joined",
            actor=username,
            sfx=None,
            msg=f"{username} ได้เข้าร่วมห้อง"
        )
        if can_announce_room_join(room.id, username):
            skip_s = get_room_user_sid(room.id, username)
            emit_kwargs = {"to": room_channel}
            if skip_s:
                emit_kwargs["skip_sid"] = skip_s
            socketio.emit("spatial_event", {
                "type": "player_joined",
                "room_id": room.id,
                "actor": username,
                "team": team,
                "team_name": TEAM_INFO[team]["name"],
                "sfx": "online.ogg",
                "msg": f"ทหาร {username} ({TEAM_INFO[team]['name']}) ได้เข้าร่วมสมรภูมิแล้ว! (ผู้เล่นรวม {len(room.players)} นาย)"
            }, **emit_kwargs)
    # ส่งเข้าเล่นเกมผ่าน game_page
    target_redirect = url_for("game_page", room_id=room.id, username=username)
    return jsonify({
        "status": "success",
        "room_id": room.id,
        "role": "player",
        "team": team,
        "redirect": target_redirect
    })


@app.route('/api/demo_bot_spectator', methods=['POST'])
def api_demo_bot_spectator():
    """
    คีย์ลัด Alt+Shift+P: สร้างห้องศึกบอท 4v4 สู้กันเองแบบเรียลไทม์ (เหมือนดูหนัง/ถ่ายทอดสด Esports)
    แล้วนำผู้เรียกเข้าสู่โหมดผู้ชม (Spectator) ทันทีโดยอัตโนมัติ
    """
    data = request.get_json(silent=True) or {}
    username = sanitize_username(data.get("username") or session.get("username") or "", max_len=24)
    if not username:
        import uuid as _uuid
        username = f"ผู้ชม_{_uuid.uuid4().hex[:4]}"
    session["username"] = username

    cleanup_player_from_other_battle_rooms(username, keep_room_id=None)

    base_label = f"ศึกบอท 4v4 สาธิต ({username})"
    room_name = base_label[:40]
    existing_names = {r.name.strip().lower() for r in ROOM_MANAGER.get_all_rooms() if getattr(r, "name", None)}
    suffix = 1
    while room_name.strip().lower() in existing_names and suffix < 50:
        suffix += 1
        room_name = f"{base_label[:34]} #{suffix}"

    room = ROOM_MANAGER.create_room(name=room_name, password="", creator=username)
    room.is_bot_demo = True

    with room.lock:
        for tid in ("alpha", "bravo"):
            while len(get_team_members(room.players, tid)) < MAX_TEAM_SIZE:
                bot, _ = spawn_bot_for_team(tid, room_id=room.id)
                if not bot:
                    break
        enforce_team_limits(room)
        room.status = "playing"
        room.reset_round(increment_round=False)
        reset_room_ai_memory(room)
        reset_room_hq_radio_state(room)
        reset_room_caster_state(room)

        # เพิ่มผู้เรียกเข้าเป็นผู้ชม (Spectator) ในห้องสาธิตทันที
        now_ts = time.time()
        session["is_spectator"] = True
        room.players[username] = {
            "username": username,
            "room_id": room.id,
            "is_bot": False,
            "is_spectator": True,
            "team": "spectator",
            "team_name": "โหมดรับชมการต่อสู้ (ผู้ชม)",
            "map": getattr(room, "map_name", "mission_base.txt"),
            "x": 50,
            "y": 50,
            "z": 0,
            "angle": 0,
            "level": 1,
            "exp": 0,
            "max_exp": 100,
            "hp": 1000,
            "max_hp": 1000,
            "alive": True,
            "downed_at": 0.0,
            "kills": 0,
            "deaths": 0,
            "revives": 0,
            "current_slot": "1",
            "slots": create_default_slots(),
            "ammo_pouch": {},
            "blood_bags": 10,
            "is_reloading": False,
            "reload_end_time": 0.0,
            "last_fire_time": 0.0,
            "online": True,
            "last_seen": now_ts,
            "joined_at": now_ts,
        }
        room.touch()

    session["room_id"] = room.id
    session.modified = True
    ensure_bot_background_loop()

    target_redirect = url_for("game_page", room_id=room.id, username=username)
    return jsonify({
        "status": "success",
        "room_id": room.id,
        "room_name": room.name,
        "role": "spectator",
        "redirect": target_redirect,
    })


def broadcast_assembly_update(room, event_type="roster_update", actor="", sfx=None, msg=""):
    """ส่งอัปเดตสถานะห้องเตรียมพร้อม (Assembly Room) ให้ทุกคนในห้องแบบ Real-Time พร้อมเสียงและข้อความ"""
    if not room:
        return
    payload = {
        "type": event_type,
        "actor": actor,
        "sfx": sfx,
        "msg": msg,
        "room_id": room.id,
        "room_name": room.name,
        "room_status": room.status,
        "creator": room.creator or "ระบบ",
        "alpha_members": serialize_lobby_team("alpha", room_id=room.id),
        "bravo_members": serialize_lobby_team("bravo", room_id=room.id),
    }
    socketio.emit("assembly_event", payload, to=f"room_{room.id}")


@app.route('/room/<room_id>')
def room_team_lobby(room_id):
    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            return redirect(url_for("index", room_closed=1))
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id)
    session["room_id"] = room.id
    username = (request.args.get("username") or session.get("username") or "").strip()
    team = (request.args.get("team") or "").strip()

    if username:
        session["username"] = username
        # หากปฏิบัติการเริ่มการรบไปแล้วและไม่ใช่สมาชิกเดิมในห้อง ให้เข้าเป็นผู้ชมเท่านั้น
        if (
            room.id not in ("command_hq", "default")
            and room.status == "playing"
            and not room.is_registered_fighter(username)
        ):
            session["is_spectator"] = True
            get_or_create_player(username, room_id=room.id)
            room.touch()
            return redirect(url_for("game_page", room_id=room.id, username=username))
        # ถ้าผู้เล่นอยู่ในห้องอยู่แล้ว ให้คงทีมเดิมไว้เสมอ (ไม่สลับฝั่งมั่วเมื่อ F5)
        if username in room.players:
            p = room.players[username]
            p["online"] = True
            p["last_seen"] = time.time()
            if team in ("alpha", "bravo") and p.get("team") != team:
                assign_player_to_team(username, team, room_id=room.id)
        elif username == room.creator:
            creator_team = team if team in ("alpha", "bravo") else getattr(room, "creator_team", "alpha")
            assign_player_to_team(username, creator_team, room_id=room.id)
        else:
            target_team = team if team in ("alpha", "bravo") else pick_balanced_team(room.players)
            assign_player_to_team(username, target_team, room_id=room.id)
        room.touch()

    # รับประกันความปลอดภัยสูงสุด: เจ้าของห้อง room.creator ต้องไม่หลุดออกจาก room.players เด็ดขาด
    if room.creator and room.creator != "ระบบ" and room.creator not in room.players:
        assign_player_to_team(room.creator, getattr(room, "creator_team", "alpha"), room_id=room.id)
        room.touch()

    return render_template(
        "index.html",
        room_id=room.id,
        room_name=room.name,
        username=username
    )


@app.route('/api/lobby_state', methods=['GET'])
def api_lobby_state():
    room_id = request.args.get("room_id") or session.get("room_id", "default")
    room = ROOM_MANAGER.get_or_create_room(room_id)
    curr_user = (request.args.get("username") or session.get("username") or "").strip()

    if curr_user:
        session["username"] = curr_user
        if curr_user in room.players:
            room.players[curr_user]["online"] = True
            room.players[curr_user]["last_seen"] = time.time()
            room.touch()
        elif curr_user == room.creator:
            assign_player_to_team(curr_user, getattr(room, "creator_team", "alpha"), room_id=room.id)
            room.touch()

    # รับประกันความปลอดภัย: เจ้าของห้อง room.creator ต้องคงอยู่ใน room.players เสมอ
    if room.creator and room.creator != "ระบบ" and room.creator not in room.players:
        assign_player_to_team(room.creator, getattr(room, "creator_team", "alpha"), room_id=room.id)
        room.touch()

    is_creator = bool((curr_user and curr_user == room.creator) or not room.creator)
    return jsonify({
        "status": "success",
        "room_id": room.id,
        "room_name": room.name,
        "room_status": room.status,
        "creator": room.creator or "ระบบ",
        "curr_user": curr_user,
        "is_creator": is_creator,
        "alpha_members": serialize_lobby_team("alpha", room_id=room.id),
        "bravo_members": serialize_lobby_team("bravo", room_id=room.id),
    })


@app.route('/api/start_match', methods=['POST'])
def api_start_match():
    data = request.get_json(silent=True) or {}
    room_id = str(data.get("room_id") or session.get("room_id") or "").strip()
    if not room_id:
        return jsonify({"status": "error", "msg": "ไม่พบรหัสห้องสมรภูมิ"}), 400
    if room_id in ("command_hq", "default"):
        return jsonify({"status": "error", "msg": "ไม่สามารถเริ่มการรบในห้องบัญชาการทหารได้ กรุณาสร้างปฏิบัติการก่อน"}), 400

    room = ROOM_MANAGER.get_room(room_id)
    if not room:
        return jsonify({"status": "error", "msg": "ไม่พบห้องสมรภูมิที่ระบุ อาจถูกปิดไปแล้ว"}), 404

    username = (data.get("username") or session.get("username") or "").strip()
    if not username or (room.creator and username != room.creator):
        return jsonify({"status": "error", "msg": f"เฉพาะเจ้าของห้อง ({room.creator or 'ผู้สร้าง'}) เท่านั้นที่มีสิทธิ์กดเริ่มเกมส์"}), 403

    autofill = bool(data.get("autofill_4v4", True))
    if autofill:
        for tid in ("alpha", "bravo"):
            while len(get_team_members(room.players, tid)) < MAX_TEAM_SIZE:
                bot, _ = spawn_bot_for_team(tid, room_id=room.id)
                if not bot:
                    break

    enforce_team_limits(room)
    room.status = "playing"
    room.reset_round(increment_round=False)
    reset_room_ai_memory(room)
    reset_room_hq_radio_state(room)
    reset_room_caster_state(room)
    room.touch()
    ensure_bot_background_loop()
    emit_caster_to_spectators(room, "round_start", delay_ms=1100)

    # แจ้งเตือนทุกคนในห้องผ่าน Socket.IO ให้เริ่มการรบพร้อมกันทันที
    room_channel = f"room_{room.id}"
    sync_players = {
        uname: {
            "username": pl["username"],
            "team": pl.get("team"),
            "team_name": pl.get("team_name"),
            "is_bot": pl.get("is_bot", False),
            "alive": pl.get("alive", True),
            "hp": pl.get("hp", 1000),
            "max_hp": pl.get("max_hp", 1000),
            "x": pl["x"],
            "y": pl["y"],
            "angle": pl["angle"],
            "slots": pl.get("slots", {}),
            "blood_bags": pl.get("blood_bags", 10),
            "weapon_name": (pl.get("slots", {}).get(str(pl.get("current_slot", "1")), {}) or {}).get("thai_name", "มีด"),
        }
        for uname, pl in list(room.players.items())
    }
    match_payload = {
        "room_id": room.id,
        "room_status": "playing",
        "round_num": room.match_state.get("round_num", 1),
        "max_rounds": room.match_state.get("max_rounds", 5),
        "alpha_wins": room.match_state.get("alpha_wins", 0),
        "bravo_wins": room.match_state.get("bravo_wins", 0),
        "round_over": False,
        "match_over": False,
        "next_round_at": 0.0,
        "round_remaining_sec": 0,
        "sync_all_players": sync_players,
        "sfx": "round_start.wav",
        "msg": "เจ้าของห้องเริ่มการรบแล้ว! สมรภูมิ 4v4 เริ่มต้นขึ้น! สมาชิกและบอททุกคนเข้าประจำตำแหน่ง!",
        "redirect": url_for("game_page", room_id=room.id)
    }
    round_payload = {
        "type": "round_started",
        "room_id": room.id,
        "room_status": "playing",
        "round_num": 1,
        "max_rounds": 5,
        "alpha_wins": 0,
        "bravo_wins": 0,
        "round_over": False,
        "match_over": False,
        "next_round_at": 0.0,
        "round_remaining_sec": 0,
        "sync_all_players": sync_players,
        "sfx": "round_start.wav",
        "msg": "เจ้าของห้องเริ่มการรบแล้ว! สมรภูมิ 4v4 เริ่มต้นขึ้น! สมาชิกและบอททุกคนเข้าประจำตำแหน่ง!",
    }
    socketio.emit("match_started", match_payload, to=room_channel)
    socketio.emit("spatial_event", round_payload, to=room_channel)
    # ส่งตรงถึง SID ของผู้เล่นคนจริงทุกคนที่อยู่ในห้องนี้เท่านั้น (ป้องกันส่งข้ามห้องเมื่อชื่อซ้ำกัน)
    for uname, pl in list(room.players.items()):
        if pl.get("is_bot"):
            continue
        p_sid = get_room_user_sid(room.id, uname)
        if p_sid:
            try:
                socketio.emit("match_started", match_payload, to=p_sid)
            except Exception:
                pass
    broadcast_world_sync(room_id=room.id, force=True)
    emit_hq_radio_to_team(room, "alpha", "round_start", delay_ms=1100)
    emit_hq_radio_to_team(room, "bravo", "round_start", delay_ms=1100)

    return jsonify({
        "status": "success",
        "room_id": room.id,
        "room_status": "playing",
        "match_payload": match_payload,
        "redirect": url_for("game_page", room_id=room.id)
    })


@app.route('/api/lobby_action', methods=['POST'])
def api_lobby_action():
    data = request.get_json(silent=True) or {}
    room_id = str(data.get("room_id") or session.get("room_id") or "").strip()
    if not room_id or room_id in ("command_hq", "default"):
        return jsonify({"status": "error", "msg": "ไม่สามารถจัดการทีม 4v4 ในห้องบัญชาการทหารได้ กรุณาสร้างหรือเข้าร่วมปฏิบัติการก่อน"}), 400
    room = ROOM_MANAGER.get_room(room_id)
    if not room:
        return jsonify({"status": "error", "msg": "ไม่พบห้องสมรภูมิที่ระบุ อาจถูกปิดไปแล้ว"}), 404
    action = (data.get("action") or "").strip()
    team_id = (data.get("team") or "alpha").strip()
    if team_id not in ("alpha", "bravo"):
        team_id = "alpha"
    username = (data.get("username") or session.get("username") or "").strip()[:24]

    msg = ""
    curr_user = session.get("username") or username
    is_creator = bool((curr_user and curr_user == room.creator) or not room.creator)

    if username and action != "kick_player" and action != "remove_specific_bot":
        session["username"] = username
        session["room_id"] = room.id
        if username in room.players:
            room.players[username]["online"] = True
            room.players[username]["last_seen"] = time.time()
            if action == "join_or_update" and team_id in ("alpha", "bravo"):
                assign_player_to_team(username, team_id, room_id=room.id)
        else:
            target_t = team_id if action == "join_or_update" else (getattr(room, "creator_team", "alpha") if username == room.creator else pick_balanced_team(room.players))
            assign_player_to_team(username, target_t, room_id=room.id)

    if action == "join_or_update" and username:
        assign_player_to_team(username, team_id, room_id=room.id)
        a_cnt = len(get_team_members(room.players, "alpha"))
        b_cnt = len(get_team_members(room.players, "bravo"))
        msg = f"ทหาร {username} เข้าร่วม {TEAM_INFO[team_id]['name']} (รบพิเศษ {a_cnt}/4 vs ก่อการร้าย {b_cnt}/4)"

    elif action == "kick_player":
        target_user = (data.get("target_username") or "").strip()
        if not is_creator:
            return jsonify({"status": "error", "msg": "เฉพาะเจ้าของห้องเท่านั้นที่มีสิทธิ์เตะผู้เล่น"}), 403
        if target_user == room.creator:
            return jsonify({"status": "error", "msg": "ไม่สามารถเตะเจ้าของห้องได้"}), 400
        if target_user in room.players:
            room.players.pop(target_user, None)
            room.touch()
            socketio.emit("spatial_event", {
                "type": "kicked",
                "actor": target_user,
                "msg": f"ทหาร {target_user} ถูกเจ้าของห้องเตะออกจากห้องสมรภูมิ"
            }, to=f"room_{room.id}")
            msg = f"เตะ {target_user} ออกจากห้องสมรภูมิเรียบร้อยแล้ว"
        else:
            msg = f"ไม่พบผู้เล่น {target_user} ในห้องนี้"

    elif action == "remove_specific_bot":
        target_bot = (data.get("target_bot") or "").strip()
        if not is_creator:
            return jsonify({"status": "error", "msg": "เฉพาะเจ้าของห้องเท่านั้นที่มีสิทธิ์ลบบอท"}), 403
        if target_bot in room.players and room.players[target_bot].get("is_bot"):
            room.players.pop(target_bot, None)
            room.touch()
            msg = f"นำบอท {target_bot} ออกจากห้องเรียบร้อยแล้ว"
        else:
            msg = f"ไม่พบบอท {target_bot}"

    elif action == "autofill_4v4":
        for tid in ("alpha", "bravo"):
            while len(get_team_members(room.players, tid)) < MAX_TEAM_SIZE:
                bot, _ = spawn_bot_for_team(tid, room_id=room.id)
                if not bot:
                    break
        msg = "เติมบอทครบทั้งสองฝ่ายเรียบร้อยแล้ว (หน่วยรบพิเศษ 4/4 ปะทะ ผู้ก่อการร้าย 4/4) พร้อมเริ่มการรบ!"

    elif action == "add_bot":
        bot, b_msg = spawn_bot_for_team(team_id, room_id=room.id)
        a_cnt = len(get_team_members(room.players, "alpha"))
        b_cnt = len(get_team_members(room.players, "bravo"))
        msg = f"{b_msg} (รบพิเศษ {a_cnt}/4 vs ก่อการร้าย {b_cnt}/4)"

    elif action == "remove_bot":
        bots_in_team = [m for m in get_team_members(room.players, team_id) if m.get("is_bot")]
        if bots_in_team:
            rem = bots_in_team[-1]
            room.players.pop(rem["username"], None)
            a_cnt = len(get_team_members(room.players, "alpha"))
            b_cnt = len(get_team_members(room.players, "bravo"))
            msg = f"นำบอท {rem['username']} ออกจาก {TEAM_INFO[team_id]['name']} แล้ว (รบพิเศษ {a_cnt}/4 vs ก่อการร้าย {b_cnt}/4)"
        else:
            msg = f"ไม่มีบอทใน {TEAM_INFO[team_id]['name']} ให้ลบแล้ว"

    elif action == "clear_bots":
        bot_keys = [k for k, v in room.players.items() if v.get("is_bot")]
        for k in bot_keys:
            room.players.pop(k, None)
        a_cnt = len(get_team_members(room.players, "alpha"))
        b_cnt = len(get_team_members(room.players, "bravo"))
        msg = f"ลบบอททั้งหมดออกจากห้องเตรียมพร้อมแล้ว (รบพิเศษ {a_cnt}/4 vs ก่อการร้าย {b_cnt}/4)"

    broadcast_assembly_update(
        room,
        event_type="roster_update",
        actor=username,
        sfx="online.ogg" if action == "join_or_update" else None,
        msg=msg
    )

    return jsonify({
        "status": "success",
        "msg": msg,
        "creator": room.creator or "ระบบ",
        "curr_user": curr_user,
        "is_creator": is_creator,
        "alpha_members": serialize_lobby_team("alpha", room_id=room.id),
        "bravo_members": serialize_lobby_team("bravo", room_id=room.id),
    })


@app.route('/api/leave_room', methods=['POST', 'GET'])
def api_leave_room():
    data = request.get_json(silent=True) or request.args
    room_id = (data.get("room_id") or session.get("room_id") or "").strip()
    username = (data.get("username") or session.get("username") or "").strip()
    disband = bool(data.get("disband"))
    room = ROOM_MANAGER.get_room(room_id)
    if room and username and username in room.players:
        with room.lock:
            if disband and username == room.creator:
                broadcast_assembly_update(
                    room,
                    event_type="room_disbanded",
                    actor=username,
                    sfx="offline.ogg",
                    msg=f"หัวหน้าทีม {username} ได้ทำการยกเลิกทีมออกปฏิบัติการนี้แล้ว"
                )
                socketio.emit("spatial_event", {
                    "type": "room_disbanded",
                    "room_id": room.id,
                    "event": "room_disbanded",
                    "actor": username,
                    "sfx": "offline.ogg",
                    "msg": f"หัวหน้าทีม {username} ได้ทำการยกเลิกทีมออกปฏิบัติการนี้แล้ว กำลังพาทุกคนกลับสู่ห้องบัญชาการทหาร"
                }, to=f"room_{room.id}")
                room.players.pop(username, None)
                with STATE_LOCK:
                    ROOM_USER_TO_SID.pop((room.id, username), None)
                ROOM_MANAGER.delete_room(room_id)
                return jsonify({"status": "success", "disbanded": True})

            if username == room.creator:
                # หากยังมีผู้เล่นคนอื่นในห้อง ให้โอนสิทธิ์หัวหน้าทีม; หากไม่มีคนอื่นเลยในห้องรอ ให้ปิดห้องทิ้งไม่ให้ค้าง!
                now_t = time.time()
                other_humans = [
                    pl for uname_o, pl in room.players.items()
                    if uname_o != username and not pl.get("is_bot") and not pl.get("is_spectator")
                    and (pl.get("online") or (now_t - pl.get("last_seen", 0) < 300))
                ]
                room.players.pop(username, None)
                with STATE_LOCK:
                    ROOM_USER_TO_SID.pop((room.id, username), None)
                if other_humans:
                    next_leader = other_humans[0]["username"]
                    room.creator = next_leader
                    room.touch()
                    socketio.emit("spatial_event", {
                        "type": "player_left",
                        "room_id": room.id,
                        "actor": username,
                        "sfx": "offline.ogg",
                        "msg": f"หัวหน้าทีม {username} ถอนตัวแล้ว โอนสิทธิ์หัวหน้าทีมให้ {next_leader}"
                    }, to=f"room_{room.id}")
                    broadcast_world_sync(room_id=room.id)
                    return jsonify({"status": "success", "is_creator": True, "new_creator": next_leader})
                if room.id not in ("command_hq", "default"):
                    ROOM_MANAGER.delete_room(room.id)
                    return jsonify({"status": "success", "is_creator": True, "auto_closed": True})
                return jsonify({"status": "success", "is_creator": True})

            room.players.pop(username, None)
            with STATE_LOCK:
                ROOM_USER_TO_SID.pop((room.id, username), None)
            remaining_humans = [
                pl for pl in room.players.values()
                if not pl.get("is_bot") and not pl.get("is_spectator")
            ]
            if not remaining_humans and room.id not in ("command_hq", "default"):
                ROOM_MANAGER.delete_room(room.id, reason="waiting_empty" if room.status == "waiting" else "playing_empty")
                return jsonify({"status": "success", "auto_closed": True})
            room.touch()
            broadcast_assembly_update(
                room,
                event_type="player_left",
                actor=username,
                sfx="offline.ogg",
                msg=f"{username} ออกจากห้องแล้ว"
            )
            socketio.emit("spatial_event", {
                "type": "player_left",
                "room_id": room.id,
                "actor": username,
                "sfx": "offline.ogg",
                "msg": f"ทหาร {username} ถอนตัวออกจากทีมแล้ว"
            }, to=f"room_{room.id}")
            broadcast_world_sync(room_id=room.id)
    return jsonify({"status": "success"})


@app.route('/api/set_profile', methods=['POST'])
@app.route('/api/submit_identity', methods=['POST'])
def api_set_profile():
    data = request.get_json(silent=True) or request.form or {}
    # ใช้ชื่อเดิมจาก session เท่านั้น (ห้ามรับ old_username จาก client ป้องกันการขโมยตัวตน/สิทธิ์เจ้าของห้อง)
    old_username = sanitize_username(session.get("username") or "", max_len=24)
    username = sanitize_username(data.get("username") or "", max_len=24)
    if not username:
        return jsonify({"status": "error", "msg": "กรุณาระบุชื่อทหาร/รหัสเรียกขานของคุณ"}), 400

    raw_ui_mode = str(data.get("ui_mode") or session.get("ui_mode") or "desktop").strip().lower()
    ui_mode = raw_ui_mode if raw_ui_mode in VALID_UI_MODES else "desktop"

    # หากเปลี่ยนชื่อระหว่างอยู่ในห้อง ให้ย้ายข้อมูลตัวตน ทีม และสิทธิ์เจ้าของห้องตามชื่อใหม่ด้วย (ห้ามทับผู้เล่นอื่นที่มีชื่อนี้อยู่แล้ว)
    if old_username and old_username != username:
        with STATE_LOCK:
            for r in ROOM_MANAGER.get_all_rooms():
                if username in r.players:
                    continue
                if old_username in r.players:
                    p_obj = r.players.pop(old_username)
                    p_obj["username"] = username
                    r.players[username] = p_obj
                if hasattr(r, "team_registry") and old_username in r.team_registry and username not in r.team_registry:
                    r.team_registry[username] = r.team_registry.pop(old_username)
                if r.creator == old_username:
                    r.creator = username
                if (r.id, old_username) in ROOM_USER_TO_SID and (r.id, username) not in ROOM_USER_TO_SID:
                    ROOM_USER_TO_SID[(r.id, username)] = ROOM_USER_TO_SID.pop((r.id, old_username))
            if username not in USER_TO_SID:
                old_sid = USER_TO_SID.pop(old_username, None)
                if old_sid:
                    USER_TO_SID[username] = old_sid
                    SID_TO_USER[old_sid] = username

    session["username"] = username
    session["ui_mode"] = ui_mode
    g_user = session.get("google_user")
    if isinstance(g_user, dict) and g_user.get("sub"):
        g_user["soldier_name"] = username
        g_user["ui_mode"] = ui_mode
        session["google_user"] = g_user
        _save_google_user_record(g_user["sub"], {
            "soldier_name": username,
            "ui_mode": ui_mode,
            "updated_at": time.time(),
        })
    session.modified = True
    return jsonify({
        "status": "success",
        "username": username,
        "ui_mode": ui_mode,
        "google_user": g_user if isinstance(g_user, dict) else None,
    })


@app.route('/api/auth_status', methods=['GET'])
def api_auth_status():
    cfg = get_google_oauth_config()
    g_user = session.get("google_user")
    return jsonify({
        "status": "success",
        "google_oauth_configured": cfg["configured"],
        "google_user": g_user if isinstance(g_user, dict) else None,
        "username": session.get("username") or "",
        "ui_mode": session.get("ui_mode") or "desktop",
        "community_url": COMMUNITY_PORTAL_URL,
    })


@app.route('/auth/google', methods=['GET'])
def auth_google_login():
    cfg = get_google_oauth_config()
    next_path = str(request.args.get("next") or "/").strip()
    if not next_path.startswith("/") or next_path.startswith("//"):
        next_path = "/"
    req_mode = str(request.args.get("ui_mode") or "").strip().lower()
    if req_mode in VALID_UI_MODES:
        session["pending_google_ui_mode"] = req_mode

    if not cfg["configured"]:
        sep = "&" if "?" in next_path else "?"
        return redirect(f"{next_path}{sep}google_auth_error=not_configured")

    state = secrets.token_urlsafe(24)
    session["google_oauth_state"] = state
    session["google_oauth_next"] = next_path
    session.modified = True

    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": build_google_redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
        "access_type": "online",
    }
    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(params)
    return redirect(auth_url)


@app.route('/auth/google/callback', methods=['GET'])
def auth_google_callback():
    cfg = get_google_oauth_config()
    next_path = str(session.pop("google_oauth_next", "/") or "/").strip()
    if not next_path.startswith("/") or next_path.startswith("//"):
        next_path = "/"
    sep = "&" if "?" in next_path else "?"

    if not cfg["configured"] or http_requests is None:
        return redirect(f"{next_path}{sep}google_auth_error=not_configured")

    if request.args.get("error"):
        return redirect(f"{next_path}{sep}google_auth_error=cancelled")

    expected_state = session.pop("google_oauth_state", None)
    received_state = request.args.get("state")
    code = request.args.get("code")
    if not expected_state or not received_state or not secrets.compare_digest(str(expected_state), str(received_state)):
        return redirect(f"{next_path}{sep}google_auth_error=invalid_state")
    if not code:
        return redirect(f"{next_path}{sep}google_auth_error=missing_code")

    try:
        token_resp = http_requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": cfg["client_id"],
                "client_secret": cfg["client_secret"],
                "redirect_uri": build_google_redirect_uri(),
                "grant_type": "authorization_code",
            },
            timeout=12,
        )
        if token_resp.status_code != 200:
            return redirect(f"{next_path}{sep}google_auth_error=token_failed")
        token_data = token_resp.json() or {}
        access_token = token_data.get("access_token")
        if not access_token:
            return redirect(f"{next_path}{sep}google_auth_error=token_failed")

        userinfo_resp = http_requests.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=12,
        )
        if userinfo_resp.status_code != 200:
            return redirect(f"{next_path}{sep}google_auth_error=profile_failed")
        uinfo = userinfo_resp.json() or {}
    except Exception as e:
        print(f"[GoogleAuth] OAuth exchange error: {e}")
        return redirect(f"{next_path}{sep}google_auth_error=network_error")

    sub = str(uinfo.get("sub") or "").strip()
    email = str(uinfo.get("email") or "").strip()
    display_name = sanitize_username(uinfo.get("name") or uinfo.get("given_name") or (email.split("@")[0] if email else ""), max_len=24)
    picture = str(uinfo.get("picture") or "").strip()
    if not display_name:
        display_name = f"ทหาร_{sub[:4] or secrets.token_hex(2)}"

    db = _load_google_users_db()
    saved_rec = db.get(sub, {}) if sub and isinstance(db.get(sub), dict) else {}
    pending_mode = session.pop("pending_google_ui_mode", None)
    soldier_name = sanitize_username(saved_rec.get("soldier_name") or display_name, max_len=24) or display_name
    ui_mode = pending_mode if pending_mode in VALID_UI_MODES else (
        saved_rec.get("ui_mode") if saved_rec.get("ui_mode") in VALID_UI_MODES else session.get("ui_mode", "desktop")
    )
    if ui_mode not in VALID_UI_MODES:
        ui_mode = "desktop"

    old_username = sanitize_username(session.get("username") or "", max_len=24)
    if old_username and old_username != soldier_name:
        with STATE_LOCK:
            for r in ROOM_MANAGER.get_all_rooms():
                if soldier_name in r.players:
                    continue
                if old_username in r.players:
                    p_obj = r.players.pop(old_username)
                    p_obj["username"] = soldier_name
                    r.players[soldier_name] = p_obj
                if hasattr(r, "team_registry") and old_username in r.team_registry and soldier_name not in r.team_registry:
                    r.team_registry[soldier_name] = r.team_registry.pop(old_username)
                if r.creator == old_username:
                    r.creator = soldier_name

    g_profile = {
        "sub": sub,
        "name": display_name,
        "email": email,
        "picture": picture,
        "soldier_name": soldier_name,
        "ui_mode": ui_mode,
    }
    if sub:
        _save_google_user_record(sub, {
            "name": display_name,
            "email": email,
            "picture": picture,
            "soldier_name": soldier_name,
            "ui_mode": ui_mode,
            "last_login_at": time.time(),
        })

    session["google_user"] = g_profile
    session["username"] = soldier_name
    session["ui_mode"] = ui_mode
    session.modified = True
    return redirect(f"{next_path}{sep}google_logged_in=1")


@app.route('/auth/google/logout', methods=['GET', 'POST'])
def auth_google_logout():
    session.pop("google_user", None)
    session.modified = True
    if request.method == "POST" or "application/json" in (request.headers.get("Accept") or ""):
        return jsonify({"status": "success"})
    next_path = str(request.args.get("next") or "/").strip()
    if not next_path.startswith("/") or next_path.startswith("//"):
        next_path = "/"
    return redirect(next_path)


@app.route('/login', methods=['POST'])
def login():
    data = request.get_json(silent=True) or request.form or {}
    username = sanitize_username(data.get("username") or "", max_len=24)
    if not username:
        return jsonify({"status": "error", "msg": "กรุณาระบุชื่อทหาร/รหัสเรียกขานของคุณ"}), 400
    team_id = (data.get("team") or "alpha").strip()
    if team_id not in ("alpha", "bravo"):
        team_id = "alpha"
    autofill_4v4 = data.get("autofill_4v4", True)
    room_id = data.get("room_id") or session.get("room_id", "default")
    room = ROOM_MANAGER.get_or_create_room(room_id)

    session["username"] = username
    session["room_id"] = room.id
    assign_player_to_team(username, team_id, room_id=room.id)

    # หากผู้เล่นติ๊กให้เติมบอทอัตโนมัติครบ 4v4 หรือฝั่งตรงข้ามยังไม่มีใครเลย ให้เติมบอทให้พร้อมรบทันที
    enemy_team = "bravo" if team_id == "alpha" else "alpha"
    if autofill_4v4:
        for tid in ("alpha", "bravo"):
            while len(get_team_members(room.players, tid)) < MAX_TEAM_SIZE:
                bot, _ = spawn_bot_for_team(tid, room_id=room.id)
                if not bot:
                    break
    elif len(get_team_members(room.players, enemy_team)) == 0:
        spawn_bot_for_team(enemy_team, room_id=room.id)

    if room.id in ("command_hq", "default"):
        room.status = "command_hq"
    elif room.status != "playing":
        room.status = "waiting"
    return jsonify({"status": "success", "redirect": url_for("game_page")})


@app.route('/logout')
def logout():
    uname = session.pop("username", None)
    room_id = session.get("room_id", "default")
    room = ROOM_MANAGER.get_room(room_id)
    if uname and room and uname in room.players:
        room.players[uname]["online"] = False
        socketio.emit("spatial_event", {
            "type": "system",
            "sfx": "offline.ogg",
            "x": room.players[uname]["x"],
            "y": room.players[uname]["y"],
            "msg": f"ทหาร {uname} ถอนกำลังออกจากสมรภูมิ"
        }, to=f"room_{room.id}")
    return redirect(url_for("index"))


@app.route('/game')
def game_page():
    username = sanitize_username(request.args.get("username") or session.get("username") or "", max_len=24)
    room_id = str(request.args.get("room_id") or session.get("room_id") or "command_hq").strip()[:64]
    if username:
        session["username"] = username
    if not username:
        return redirect(url_for("index"))

    # ห้ามสร้างห้องผีขึ้นมาใหม่ถ้าห้องสมรภูมิเก่าปิดไปแล้ว ให้พากลับศูนย์บัญชาการอย่างปลอดภัย
    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            session["room_id"] = "command_hq"
            return redirect(url_for("index", username=username, room_closed=1))
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")

    session["room_id"] = room.id
    p = get_or_create_player(username, room_id=room.id)
    if p:
        mark_player_online(room, p, notify_takeover_release=True)
    return render_template("game.html", username=username, room_id=room.id, room_name=room.name)


@app.route('/api/audio/manifest', methods=['GET'])
def get_audio_manifest():
    if not _AUDIO_MANIFEST:
        build_audio_index()
    total_sz = sum(item["size"] for item in _AUDIO_MANIFEST)
    return jsonify({
        "status": "success",
        "version": _AUDIO_VERSION,
        "total_files": len(_AUDIO_MANIFEST),
        "total_size": total_sz,
        "files": _AUDIO_MANIFEST
    })


@app.route('/api/audio/<path:filename>')
def serve_audio(filename):
    if not filename:
        return ("", 404)
    clean_fn = filename.strip().replace('\\', '/')
    if ".." in clean_fn or clean_fn.startswith("/") or "\x00" in clean_fn:
        return ("", 404)
    if "," in clean_fn:
        parts = [p.strip() for p in clean_fn.split(",") if p.strip().endswith((".ogg", ".wav", ".mp3"))]
        clean_fn = parts[0] if parts else clean_fn.split(",")[-1].strip()

    clean_lower = clean_fn.lower()
    base_no_ext = os.path.splitext(clean_lower)[0]
    rel_path = _AUDIO_FILE_INDEX.get(clean_lower) or _AUDIO_FILE_INDEX.get(base_no_ext)

    if not rel_path:
        if os.path.exists(os.path.join(SOUNDS_DIR, clean_fn)):
            rel_path = clean_fn
        else:
            resp = make_response("", 204)
            resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
            return resp

    resp = make_response(send_from_directory(SOUNDS_DIR, rel_path))
    resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return resp


@app.route('/api/init_state', methods=['GET'])
def api_init_state():
    username = (request.args.get("username") or session.get("username") or "").strip()
    room_id = (request.args.get("room_id") or session.get("room_id") or "command_hq").strip()
    if not username:
        return jsonify({"status": "error", "msg": "Unauthorized"}), 401
    session["username"] = username

    room_closed = False
    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            # ห้องสมรภูมิที่เคยอยู่ปิดไปแล้ว ห้ามสร้างห้องผีใหม่ ให้ส่งกลับศูนย์บัญชาการ
            room_closed = True
            room_id = "command_hq"
            room = ROOM_MANAGER.get_or_create_room("command_hq", name="ห้องบัญชาการทหาร")
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")

    session["room_id"] = room.id
    p = get_or_create_player(username, room_id=room.id)
    if p:
        mark_player_online(room, p, notify_takeover_release=True)
    # ในสถานะ waiting จะไม่มีการเติมบอทอัตโนมัติ เพื่อให้ผู้เล่นรอเพื่อนเข้ามาร่วมในแผนที่จริง
    # เจ้าของห้องอยากเริ่มตอนไหนค่อยกดเริ่ม ระบบจะเติมบอทให้ครบ 4v4 ในขั้นตอนเริ่มเกม
    check_player_reload(p)
    check_target_respawns()
    tile = get_tile(p["map"], p["x"], p["y"], p["z"])

    sorted_weapons = sorted(
        WEAPON_MASTER_DB.items(),
        key=lambda kv: (kv[1].get("lvl", 1), kv[1].get("atk", 100), kv[0])
    )
    match_summary = get_match_summary(room_id=room.id)
    ui_mode = session.get("ui_mode", "desktop")
    if ui_mode not in VALID_UI_MODES:
        ui_mode = "desktop"
    return jsonify({
        "status": "success",
        "room_closed": room_closed,
        "room_id": room.id,
        "room_name": room.name,
        "room_status": room.status,
        "creator": room.creator or "ระบบ",
        "ui_mode": ui_mode,
        "player": p,
        "tile": tile,
        "dir_name": get_direction_name(p["angle"]),
        "map_grid": serialize_map_grid(p["map"]),
        "other_players": get_public_players_list(p["map"], exclude_user=username, room_id=room.id),
        "targets": room.targets,
        "ground_items": room.get_active_ground_items(),
        "landmarks": MAP_LANDMARKS,
        "map_width": MAP_WIDTH,
        "map_height": MAP_HEIGHT,
        "match": match_summary,
        "team_orders": {
            "alpha": get_team_order(room, "alpha"),
            "bravo": get_team_order(room, "bravo"),
        },
        "team_leaders": get_team_leaders_map(room),
        "round_over": match_summary["round_over"],
        "match_over": match_summary["match_over"],
        "next_round_at": match_summary["next_round_at"],
        "round_remaining_sec": match_summary["round_remaining_sec"],
        "armory_catalog": []
    })


# ==========================================================
# 5. Real-Time Socket.IO Events
# ==========================================================
def build_world_sync_payload(room, map_name=None):
    room_map = getattr(room, "map_name", map_name or "mission_base.txt")
    match_summary = get_match_summary(room_id=room.id)
    now_t = time.time()
    all_players_sync = {}
    for uname, pl in list(room.players.items()):
        is_alive = bool(pl.get("alive", True))
        downed_at = float(pl.get("downed_at", 0.0) or 0.0)
        wait_sec = 0
        if not is_alive and downed_at > 0:
            wait_sec = max(0, int(math.ceil(REVIVE_COOLDOWN_SEC - (now_t - downed_at))))
        all_players_sync[uname] = {
            "username": pl["username"],
            "team": pl.get("team"),
            "team_name": pl.get("team_name"),
            "is_bot": bool(pl.get("is_bot", False)),
            "is_spectator": bool(pl.get("is_spectator", False)),
            "online": bool(pl.get("online", True)),
            "bot_takeover": bool(pl.get("bot_takeover", False)),
            "alive": is_alive,
            "downed_at": downed_at,
            "revive_wait_sec": wait_sec,
            "revive_ready": (not is_alive) and (wait_sec <= 0),
            "hp": pl.get("hp", 1000),
            "max_hp": pl.get("max_hp", 1000),
            "x": pl.get("x", 0),
            "y": pl.get("y", 0),
            "angle": pl.get("angle", 0),
            "last_move_seq": int(pl.get("last_move_seq", 0) or 0),
        }
    return {
        "room_id": room.id,
        "room_name": room.name,
        "room_status": getattr(room, "status", "waiting"),
        "creator": room.creator or "ระบบ",
        "other_players": get_public_players_list(room_map, room_id=room.id),
        "all_players": all_players_sync,
        "targets": room.targets,
        "ground_items": room.get_active_ground_items(),
        "map_width": MAP_WIDTH,
        "map_height": MAP_HEIGHT,
        "match": match_summary,
        "team_orders": {
            "alpha": get_team_order(room, "alpha"),
            "bravo": get_team_order(room, "bravo"),
        },
        "team_leaders": get_team_leaders_map(room),
        "round_over": match_summary["round_over"],
        "match_over": match_summary["match_over"],
        "next_round_at": match_summary["next_round_at"],
        "round_remaining_sec": match_summary["round_remaining_sec"],
    }


def broadcast_world_sync(map_name=None, room_id=None, force=False):
    if not room_id:
        room_id = get_current_room_id()
    room = ROOM_MANAGER.get_room(room_id)
    if not room:
        return
    now_ts = time.time()
    # จำกัดความถี่ world_sync ต่อห้องไม่เกิน ~5 ครั้ง/วินาที (ยกเว้น force=True) เพื่อไม่ให้ท่อเน็ต/มือถือกระตุก
    if not force:
        last_b = float(getattr(room, "_last_world_sync_ts", 0.0) or 0.0)
        if now_ts - last_b < 0.18:
            return
    room._last_world_sync_ts = now_ts
    room_map = getattr(room, "map_name", map_name or "mission_base.txt")
    room_channel = f"room_{room.id}"
    payload = build_world_sync_payload(room, map_name=room_map)
    socketio.emit("world_sync", payload, to=room_channel)
    if room.id == "default":
        socketio.emit("world_sync", payload, to=room_map)


def handle_victory_if_any(map_name=None, room_id=None):
    if not room_id:
        room_id = get_current_room_id()
    room = ROOM_MANAGER.get_room(room_id)
    if not room or room.id in ("command_hq", "default") or room.status != "playing":
        return None, ""
    with room.lock:
        winner_team, v_msg = room.check_victory()
        if not winner_team:
            return None, ""
        survivors = []
        if winner_team in ("alpha", "bravo"):
            for m in get_team_members(room.players, winner_team):
                award_player_exp(m, 200)
                if m.get("alive", True) and m.get("hp", 0) > 0:
                    survivors.append(m["username"])
        winner_name = (
            TEAM_INFO[winner_team]["name"]
            if winner_team in ("alpha", "bravo")
            else "เสมอกันทั้งสองทีม"
        )
        is_match_over = bool(room.match_state.get("match_over"))
        match_winner = room.match_state.get("match_winner")
        match_winner_name = (
            TEAM_INFO[match_winner]["name"]
            if match_winner in ("alpha", "bravo")
            else ("เสมอกันทั้งสองฝ่าย" if match_winner == "draw" else "")
        )

        scoreboard = []
        for pl in list(room.players.values()):
            if pl.get("is_spectator"):
                continue
            kills_v = int(pl.get("kills", 0) or 0)
            deaths_v = int(pl.get("deaths", 0) or 0)
            revives_v = int(pl.get("revives", 0) or 0)
            win_bonus = 2.0 if (is_match_over and match_winner in ("alpha", "bravo") and pl.get("team") == match_winner) else 0.0
            mvp_score = round(kills_v * 3.0 + revives_v * 2.5 - deaths_v * 0.5 + win_bonus, 2)
            scoreboard.append({
                "username": pl["username"],
                "team": pl.get("team", "alpha"),
                "team_name": pl.get("team_name", ""),
                "is_bot": bool(pl.get("is_bot")),
                "kills": kills_v,
                "deaths": deaths_v,
                "revives": revives_v,
                "level": pl.get("level", 1),
                "exp": pl.get("exp", 0),
                "mvp_score": mvp_score,
            })
        scoreboard.sort(key=lambda x: (x["mvp_score"], x["kills"], x["revives"], -x["deaths"]), reverse=True)

        # คำนวณรางวัลเกียรติยศหลังจบแมตช์ 5 รอบ (สไตล์ RoV / PUBG: MVP, มือปืน, หมอสนาม, First Blood)
        awards = []
        mvp_username = None
        if scoreboard:
            mvp_p = scoreboard[0]
            mvp_username = mvp_p["username"]
            awards.append({
                "id": "mvp",
                "icon": "🏆",
                "title": "MVP ประจำสมรภูมิ",
                "username": mvp_p["username"],
                "team": mvp_p["team"],
                "detail": f"สังหาร {mvp_p['kills']} • ชุบ {mvp_p['revives']} • ตาย {mvp_p['deaths']}",
            })
            top_killer = max(scoreboard, key=lambda x: (x["kills"], -x["deaths"]))
            if top_killer["kills"] > 0:
                awards.append({
                    "id": "top_killer",
                    "icon": "🎯",
                    "title": "มือปืนสังหารสูงสุด",
                    "username": top_killer["username"],
                    "team": top_killer["team"],
                    "detail": f"สังหารรวม {top_killer['kills']} นาย",
                })
            best_medic = max(scoreboard, key=lambda x: (x["revives"], x["kills"]))
            if best_medic["revives"] > 0:
                awards.append({
                    "id": "best_medic",
                    "icon": "💉",
                    "title": "หมอสนามยอดเยี่ยม",
                    "username": best_medic["username"],
                    "team": best_medic["team"],
                    "detail": f"ชุบเพื่อนร่วมทีม {best_medic['revives']} ครั้ง",
                })
            fb_user = room.match_state.get("first_blood")
            if fb_user:
                fb_row = next((x for x in scoreboard if x["username"] == fb_user), None)
                awards.append({
                    "id": "first_blood",
                    "icon": "⚡",
                    "title": "First Blood",
                    "username": fb_user,
                    "team": fb_row["team"] if fb_row else "alpha",
                    "detail": "สังหารเปิดเกมส์แรกของแมตช์",
                })

        room_channel = f"room_{room.id}"
        rem_sec = get_round_remaining_sec(room)
        event_payload = {
            "type": "round_victory",
            "room_id": room.id,
            "winner_team": winner_team,
            "winner_team_name": winner_name,
            "round_num": room.match_state["round_num"],
            "max_rounds": room.match_state.get("max_rounds", 5),
            "alpha_wins": room.match_state["alpha_wins"],
            "bravo_wins": room.match_state["bravo_wins"],
            "round_over": True,
            "match_over": is_match_over,
            "is_match_over": is_match_over,
            "match_winner": match_winner,
            "match_winner_name": match_winner_name,
            "scoreboard": scoreboard,
            "awards": awards,
            "mvp_username": mvp_username,
            "first_blood": room.match_state.get("first_blood"),
            "survivors": survivors,
            "next_round_at": room.match_state.get("next_round_at", 0.0),
            "round_remaining_sec": rem_sec,
            "server_time": time.time(),
            "sfx": "win_5.ogg",
            "x": 50,
            "y": 50,
            "msg": v_msg,
        }
        socketio.emit("spatial_event", event_payload, to=room_channel)
        # ส่งตรงถึง SID ของผู้เล่นคนจริงทุกคนในห้องด้วย เผื่อบางคนเพิ่งต่อ Socket กลับมายังไม่ทันรับจาก room_channel (ป้องกันพลาดเสียงจบรอบ!)
        for uname_h, pl_h in list(room.players.items()):
            if pl_h.get("is_bot"):
                continue
            h_sid = get_room_user_sid(room.id, uname_h)
            if h_sid:
                try:
                    socketio.emit("spatial_event", event_payload, to=h_sid)
                except Exception:
                    pass
        if room.id == "default":
            socketio.emit("spatial_event", event_payload, to=map_name)
        broadcast_world_sync(map_name, room_id=room.id, force=True)
        if winner_team in ("alpha", "bravo"):
            loser_team = "bravo" if winner_team == "alpha" else "alpha"
            emit_hq_radio_to_team(room, winner_team, "round_win", delay_ms=1800)
            emit_hq_radio_to_team(room, loser_team, "round_lose", delay_ms=1800)
        if is_match_over and match_winner in ("alpha", "bravo"):
            emit_caster_to_spectators(room, f"{match_winner}_match_win", delay_ms=1200)
        elif winner_team in ("alpha", "bravo"):
            emit_caster_to_spectators(room, f"{winner_team}_round_win", delay_ms=950)
        return winner_team, v_msg


@socketio.on("connect")
def on_socket_connect():
    username = (request.args.get("username") or session.get("username") or "").strip()
    room_id = (request.args.get("room_id") or session.get("room_id") or "command_hq").strip()
    if not username:
        return
    session["username"] = username

    # ตรวจสอบว่าห้องสมรภูมิที่ขอเชื่อมต่อยังมีอยู่จริงหรือไม่ (ห้ามสร้างห้องผี)
    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            room_id = "command_hq"
            room = ROOM_MANAGER.get_or_create_room("command_hq", name="ห้องบัญชาการทหาร")
            emit("room_not_found", {"room_id": request.args.get("room_id"), "fallback": "command_hq"})
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")

    session["room_id"] = room.id
    existed_before = username in room.players
    was_offline = existed_before and not room.players[username].get("online", True)
    was_takeover = existed_before and bool(room.players[username].get("bot_takeover", False))
    is_reconnect = bool(existed_before and room.status == "playing")

    p = get_or_create_player(username, room_id=room.id)
    if p:
        # ถ้าเป็น is_reconnect ในห้อง playing เราจะแจ้งทีเดียวในบล็อกด้านล่าง (ป้องกันเสียง/ข้อความซ้ำ 2 รอบ)
        mark_player_online(room, p, notify_takeover_release=not is_reconnect)
    bind_socket_to_room(request.sid, room.id, username)
    room_channel = f"room_{room.id}"
    join_room(room_channel)
    if room.id == "default":
        join_room(p["map"])

    if p.get("is_spectator"):
        emit("spatial_event", {
            "type": "spectator_join",
            "room_id": room.id,
            "actor": username,
            "x": 50,
            "y": 50,
            "sfx": "online.ogg",
            "msg": f"ผู้ชม {username} เข้าสู่โหมดรับชมการต่อสู้ (จุดศูนย์กลางแผนที่ 50, 50)"
        }, to=room_channel, include_self=False)
        if getattr(room, "is_bot_demo", False) and room.status == "playing" and (time.time() - room.created_at) < 25.0:
            emit_caster_to_spectators(room, "round_start", delay_ms=1000)
    elif is_reconnect:
        t_name = p.get("team_name") or (TEAM_INFO.get(p.get("team", "alpha"), {}).get("name", "หน่วยรบพิเศษ"))
        if was_takeover:
            recon_msg = f"ทหาร {username} ({t_name}) เชื่อมต่อกลับเข้าสู่สนามรบและควบคุมตัวละครเองแล้ว (ยกเลิกบอท AI ควบคุมแทน)!"
        else:
            recon_msg = f"ทหาร {username} ({t_name}) เชื่อมต่อกลับเข้าสู่สนามรบอีกครั้ง!"
        socketio.emit("spatial_event", {
            "type": "bot_takeover_released" if was_takeover else "player_reconnected",
            "room_id": room.id,
            "actor": username,
            "team": p.get("team"),
            "team_name": t_name,
            "x": p["x"],
            "y": p["y"],
            "angle": p.get("angle", 0),
            "sfx": "player_reconnected.wav",
            "msg": recon_msg
        }, to=room_channel, include_self=False)
    elif (not existed_before or was_offline) and can_announce_room_join(room.id, username):
        emit("spatial_event", {
            "type": "join",
            "room_id": room.id,
            "actor": username,
            "x": p["x"],
            "y": p["y"],
            "sfx": "online.ogg",
            "msg": f"ทหาร {username} ({p.get('team_name', 'หน่วยรบพิเศษ')}, Lv.{p.get('level', 1)}) เข้าร่วมสมรภูมิที่พิกัด ({p['x']}, {p['y']})"
        }, to=room_channel, include_self=False)
    ensure_bot_background_loop()

    # ส่ง world_sync ตรงถึงผู้เล่นที่เพิ่งเชื่อมต่อทันทีเพื่อให้สถานะห้อง (waiting/playing) และทีมตรง 100%
    emit("world_sync", build_world_sync_payload(room, map_name=p["map"]))
    broadcast_world_sync(p["map"], room_id=room.id)


@socketio.on("disconnect")
def on_socket_disconnect():
    username, room_id, still_connected_in_room = unbind_socket(request.sid)
    if not username:
        return

    # ป้องกัน F5 Race Condition: หากผู้เล่นเปิด Socket ใหม่เชื่อมต่อกลับมาในห้องเดิมแล้วก่อนที่ Socket เก่าจะปิด
    # ห้ามตั้งค่า offline และห้ามประกาศว่าผู้เล่นหลุด!
    if still_connected_in_room:
        return

    room = ROOM_MANAGER.get_room(room_id)
    if room and username in room.players:
        with room.lock:
            p = room.players.get(username)
            if not p:
                return
            p["online"] = False
            p["last_seen"] = time.time()
            p["disconnected_at"] = time.time()
            room.touch()
            # ข้อสำคัญ: ไม่ลบผู้เล่นหรือเจ้าของห้องออกจาก room.players เมื่อเกิด socket disconnect
            # และเก็บทีมเดิมไว้ใน room.team_registry เพื่อให้เชื่อมต่อกลับมาอยู่ฝั่งเดิม 100%
            if room.status == "playing":
                room_channel = f"room_{room.id}"
                t_name = p.get("team_name") or (TEAM_INFO.get(p.get("team", "alpha"), {}).get("name", "หน่วยรบพิเศษ"))
                disc_msg = f"ทหาร {username} ({t_name}) ขาดการติดต่อ (หากไม่กลับมาใน 60 วินาที บอท AI จะเข้าควบคุมแทนชั่วคราว)"
                socketio.emit("spatial_event", {
                    "type": "player_disconnected",
                    "room_id": room.id,
                    "actor": username,
                    "team": p.get("team"),
                    "team_name": t_name,
                    "x": p.get("x", 50),
                    "y": p.get("y", 50),
                    "sfx": "player_disconnected.wav",
                    "msg": disc_msg
                }, to=room_channel)
                broadcast_world_sync(p["map"], room_id=room.id)


@socketio.on("sync_room")
def on_sync_room(data=None):
    """ซิงค์การเป็นสมาชิก Socket Room โดยไม่ลบตัวตน ไม่รีเซ็ตพิกัด และไม่เปลี่ยนฝั่งผู้เล่น"""
    room_id = ((data or {}).get("room_id") or session.get("room_id") or "command_hq").strip()
    username = ((data or {}).get("username") or session.get("username") or "").strip()
    if not username:
        return

    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            emit("room_not_found", {"room_id": room_id, "fallback": "command_hq"})
            return
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")

    prev_room_id = SID_TO_ROOM.get(request.sid)
    if prev_room_id and prev_room_id != room.id:
        try:
            leave_room(f"room_{prev_room_id}")
        except Exception:
            pass
    for legacy_map in ("command_center.txt", "mission_base.txt"):
        try:
            leave_room(legacy_map)
        except Exception:
            pass

    session["room_id"] = room.id
    session["username"] = username
    bind_socket_to_room(request.sid, room.id, username)
    join_room(f"room_{room.id}")

    p = get_or_create_player(username, room_id=room.id)
    if p:
        mark_player_online(room, p, notify_takeover_release=True)
    emit("world_sync", build_world_sync_payload(room))


@socketio.on("join_assembly_room")
def on_join_assembly_room(data):
    room_id = (data or {}).get("room_id") or session.get("room_id")
    username = (data or {}).get("username") or session.get("username")
    if room_id:
        room = ROOM_MANAGER.get_room(room_id)
        room_channel = f"room_{room_id}"
        join_room(room_channel)
        if username and room:
            bind_socket_to_room(request.sid, room_id, username)
            if username in room.players:
                room.players[username]["online"] = True
                room.players[username]["last_seen"] = time.time()
                room.touch()
            elif username == room.creator:
                assign_player_to_team(username, getattr(room, "creator_team", "alpha"), room_id=room.id)
                room.touch()
            broadcast_assembly_update(
                room,
                event_type="player_joined",
                actor=username,
                sfx="online.ogg",
                msg=f"{username} ได้เข้าร่วมห้อง"
            )


@socketio.on("leave_assembly_room")
def on_leave_assembly_room(data):
    room_id = (data or {}).get("room_id") or session.get("room_id")
    username = (data or {}).get("username") or session.get("username")
    room = ROOM_MANAGER.get_room(room_id)
    if room and username and username in room.players:
        if username == room.creator:
            room.players[username]["online"] = False
            room.players[username]["last_seen"] = time.time()
            room.touch()
            return
        room.players.pop(username, None)
        room.touch()
        broadcast_assembly_update(
            room,
            event_type="player_left",
            actor=username,
            sfx="offline.ogg",
            msg=f"{username} ออกจากห้องแล้ว"
        )


@socketio.on("switch_game_room")
def on_switch_game_room(data):
    old_room_id = ((data or {}).get("old_room_id") or "").strip()
    room_id = ((data or {}).get("room_id") or "command_hq").strip()
    username = ((data or {}).get("username") or session.get("username") or "").strip()
    if not username:
        return

    # หากเป็นการซิงค์ห้องเดิม (old_room_id == room_id) ให้ใช้ on_sync_room เพื่อไม่ให้ลบตัวตนหรือรีเซ็ตพิกัด/ทีม
    if old_room_id and old_room_id == room_id:
        on_sync_room({"room_id": room_id, "username": username})
        return

    # ตรวจสอบห้องเป้าหมายว่ายังมีอยู่จริงหรือไม่ (ห้ามสร้างห้องผีสำหรับห้องรบที่ปิดไปแล้ว)
    if room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(room_id)
        if not room:
            emit("room_not_found", {"room_id": room_id, "fallback": "command_hq"})
            return
    else:
        room = ROOM_MANAGER.get_or_create_room(room_id, name="ห้องบัญชาการทหาร")

    prev_sid_room = SID_TO_ROOM.get(request.sid)
    session["room_id"] = room.id
    session["username"] = username
    bind_socket_to_room(request.sid, room.id, username)

    # ออกจาก socket channel ของห้องเดิม พร้อมล้าง channel แผนที่เดิมกันข้อความข้ามห้อง
    rooms_to_leave = set()
    if old_room_id and old_room_id != room.id:
        rooms_to_leave.add(old_room_id)
    if prev_sid_room and prev_sid_room != room.id:
        rooms_to_leave.add(prev_sid_room)

    for lr_id in rooms_to_leave:
        try:
            leave_room(f"room_{lr_id}")
        except Exception:
            pass
    for legacy_map in ("command_center.txt", "mission_base.txt"):
        try:
            leave_room(legacy_map)
        except Exception:
            pass

    if old_room_id and old_room_id != room.id:
        try:
            old_r = ROOM_MANAGER.get_room(old_room_id)
            if old_r and username in old_r.players:
                with old_r.lock:
                    if old_room_id not in ("command_hq", "default"):
                        old_r.players.pop(username, None)
                        with STATE_LOCK:
                            ROOM_USER_TO_SID.pop((old_room_id, username), None)
                        now_t = time.time()
                        other_humans = [
                            pl for pl in old_r.players.values()
                            if not pl.get("is_bot") and not pl.get("is_spectator")
                            and (pl.get("online") or (now_t - pl.get("last_seen", 0) < 300))
                        ]
                        if username == old_r.creator:
                            if other_humans:
                                next_leader = other_humans[0]["username"]
                                old_r.creator = next_leader
                                old_r.touch()
                                socketio.emit("spatial_event", {
                                    "type": "player_left",
                                    "room_id": old_room_id,
                                    "actor": username,
                                    "sfx": "offline.ogg",
                                    "msg": f"หัวหน้าทีม {username} ออกจากสมรภูมิแล้ว โอนสิทธิ์หัวหน้าทีมให้ {next_leader}",
                                }, to=f"room_{old_room_id}")
                                broadcast_world_sync(room_id=old_room_id)
                            else:
                                ROOM_MANAGER.delete_room(old_room_id)
                        else:
                            old_r.touch()
                            socketio.emit("spatial_event", {
                                "type": "player_left",
                                "room_id": old_room_id,
                                "actor": username,
                                "sfx": "offline.ogg",
                                "msg": f"ทหาร {username} ออกจากสมรภูมิแล้ว",
                            }, to=f"room_{old_room_id}")
                            broadcast_world_sync(room_id=old_room_id)
                    else:
                        socketio.emit("spatial_event", {
                            "type": "player_left",
                            "room_id": old_room_id,
                            "actor": username,
                            "sfx": "offline.ogg",
                            "msg": f"ทหาร {username} ออกจากห้องบัญชาการทหารแล้ว",
                        }, to=f"room_{old_room_id}")
        except Exception:
            pass

    # เข้าร่วม socket channel ของห้องใหม่
    existed_in_target = username in room.players
    join_room(f"room_{room.id}")
    p = get_or_create_player(username, room_id=room.id)
    if p:
        target_map = getattr(room, "map_name", "command_center.txt" if room.id in ("command_hq", "default") else "mission_base.txt")
        p["map"] = target_map
        mark_player_online(room, p, notify_takeover_release=True)

        if room.id in ("command_hq", "default"):
            p["x"], p["y"], p["angle"] = 13, 12, 0
            p["team"] = "command"
            p["team_name"] = "ห้องบัญชาการทหาร"
        elif not p.get("is_spectator"):
            # ยึดทีมเดิมที่ลงทะเบียนไว้ในห้องนี้เป็นหลัก ห้ามสุ่มเปลี่ยนฝั่ง!
            if p.get("team") not in ("alpha", "bravo"):
                reg_team = room.get_registered_team(username) if hasattr(room, "get_registered_team") else None
                chosen = (
                    reg_team if reg_team in ("alpha", "bravo")
                    else (getattr(room, "creator_team", "alpha") if username == room.creator else pick_balanced_team(room.players))
                )
                p["team"] = chosen
                p["team_name"] = TEAM_INFO[chosen]["name"]
                if hasattr(room, "register_team"):
                    room.register_team(username, chosen)
            # ตั้งจุดเกิดเฉพาะกรณีเข้าห้องใหม่ (ถ้ามีตัวตนเดิมและเกมกำลังเล่นอยู่ ให้คงพิกัดเดิมไว้)
            if not existed_in_target or room.status == "waiting":
                team_members = get_team_members(room.players, p["team"])
                my_idx = 0
                for i, m in enumerate(team_members):
                    if m["username"] == username:
                        my_idx = i
                        break
                sx, sy, s_angle = get_spawn_coords(p["team"], my_idx)
                p["x"], p["y"], p["angle"] = sx, sy, s_angle

        if room.id == "default":
            join_room(p["map"])
        if can_announce_room_join(room.id, username):
            socketio.emit("spatial_event", {
                "type": "player_joined",
                "room_id": room.id,
                "actor": username,
                "team": p["team"],
                "team_name": p.get("team_name", ""),
                "sfx": "online.ogg",
                "msg": f"ทหาร {username} ({p.get('team_name', '')}) ได้เข้าร่วมสมรภูมิแล้ว!",
                "x": p["x"],
                "y": p["y"],
            }, to=f"room_{room.id}", include_self=False)
        emit("world_sync", build_world_sync_payload(room))
        broadcast_world_sync(room_id=room.id)
        ensure_bot_background_loop()


@socketio.on("player_move")
def on_player_move(data):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room:
        return
    if p.get("is_spectator"):
        emit("move_result", {
            "moved": False,
            "x": 50, "y": 50, "angle": p.get("angle", 0),
            "sfx": "error_beep.ogg",
            "msg": "โหมดรับชมการต่อสู้: คุณอยู่ที่พิกัดศูนย์กลาง (50, 50) ไม่สามารถเคลื่อนที่ได้"
        })
        return
    if emit_round_lockout(room, p, kind="move"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    p["last_seen"] = time.time()
    check_player_reload(p)
    room.check_target_respawns()

    # บันทึกลำดับคำสั่งเดิน (move_seq) เพื่อป้องกันหน้าจอมือถือเด้งย้อนกลับเมื่อเน็ตมีความหน่วง (anti rubber-banding)
    req_seq = 0
    if "seq" in data:
        try:
            req_seq = max(0, int(data.get("seq") or 0))
            if req_seq > 0:
                p["last_move_seq"] = max(int(p.get("last_move_seq", 0) or 0), req_seq)
        except (ValueError, TypeError):
            req_seq = 0

    # หากผู้เล่นบาดเจ็บสาหัสนอนหมดสติอยู่ (alive == False) จะเดินไม่ได้
    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        emit("move_result", {
            "moved": False,
            "blocked": True,
            "seq": req_seq,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "sfx": "error_beep.ogg",
            "msg": "คุณหมดสติอยู่ ขยับไม่ได้! รอเพื่อนร่วมทีมมากด Enter ชุบชีวิต"
        })
        return

    action = str(data.get("action", "")).strip()
    target_map = getattr(room, "map_name", "command_center.txt" if room.id in ("command_hq", "default") else "mission_base.txt")
    p["map"] = target_map

    # ใช้พิกัด p['x'], p['y'] บนเซิร์ฟเวอร์เป็นหลัก (Server-authoritative 1 ก้าวต่อคำสั่ง)
    # ห้ามเขียนทับ p['x'], p['y'] ด้วยพิกัดปลายทางจาก Client ก่อนคำนวณก้าวเดิน เพราะจะทำให้เซิร์ฟเวอร์กระโดด 2 ช่องข้ามไอเทม!

    if action == "turn_left":
        p["angle"] = (p["angle"] - 90) % 360
        emit("move_result", {
            "moved": False,
            "turned": True,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "dir_name": get_direction_name(p["angle"]),
            "sfx": "weedscuff.ogg",
            "msg": f"หันซ้าย มุ่งหน้า{get_direction_name(p['angle'])}"
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "turn_right":
        p["angle"] = (p["angle"] + 90) % 360
        emit("move_result", {
            "moved": False,
            "turned": True,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "dir_name": get_direction_name(p["angle"]),
            "sfx": "weedscuff.ogg",
            "msg": f"หันขวา มุ่งหน้า{get_direction_name(p['angle'])}"
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "turn_back":
        p["angle"] = (p["angle"] + 180) % 360
        emit("move_result", {
            "moved": False,
            "turned": True,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "dir_name": get_direction_name(p["angle"]),
            "sfx": "weedscuff.ogg",
            "msg": f"กลับหลังหัน มุ่งหน้า{get_direction_name(p['angle'])}"
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "face_north":
        p["angle"] = 0
        emit("move_result", {
            "moved": False,
            "turned": True,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "dir_name": get_direction_name(p["angle"]),
            "sfx": "weedscuff.ogg",
            "msg": "ปรับทิศทางหันหน้าตรงไปทางทิศเหนือ"
        })
        broadcast_world_sync(room_id=room.id)
        return

    # ซิงค์มุมหันหน้าจาก Client หากเป็นทิศหลักที่ถูกต้อง เพื่อให้ก้าวเดินหลังการหมุนตรงกัน 100%
    if "angle" in data:
        try:
            c_ang = int(data["angle"]) % 360
            if c_ang in (0, 90, 180, 270):
                p["angle"] = c_ang
        except (ValueError, TypeError):
            pass

    fx, fy = get_direction_delta(p["angle"])
    if action == "forward":
        dx, dy = fx, fy
    elif action == "backward":
        dx, dy = -fx, -fy
    elif action == "strafe_left":
        dx, dy = get_direction_delta((p["angle"] - 90) % 360)
    elif action == "strafe_right":
        dx, dy = get_direction_delta((p["angle"] + 90) % 360)
    else:
        return

    nx = p["x"] + dx
    ny = p["y"] + dy
    target_map = getattr(room, "map_name", "command_center.txt" if room.id in ("command_hq", "default") else "mission_base.txt")
    p["map"] = target_map
    next_tile_check = get_tile(target_map, nx, ny, p.get("z", 0))
    if nx < 0 or ny < 0 or nx >= MAP_WIDTH or ny >= MAP_HEIGHT or next_tile_check is None:
        emit("move_result", {
            "moved": False,
            "blocked": True,
            "seq": req_seq,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "sfx": "wall.ogg",
            "msg": f"ติด ขอบแผนที่ ที่พิกัด ({nx}, {ny}) ก้าวต่อไม่ได้"
        })
        return
    target_tile = get_tile(p["map"], nx, ny, p["z"])

    if not target_tile or target_tile.get("where") == "wall":
        wall_sfx = target_tile.get("sfx", "wall.ogg") if target_tile else "wall.ogg"
        desc = target_tile.get("description", "ขอบแผนที่") if target_tile else "ขอบแผนที่"
        emit("move_result", {
            "moved": False,
            "blocked": True,
            "seq": req_seq,
            "x": p["x"], "y": p["y"], "angle": p["angle"],
            "sfx": wall_sfx,
            "msg": f"ติด {desc} ที่พิกัด ({nx}, {ny}) ก้าวต่อไม่ได้"
        })
        return

    for t in room.targets:
        if t["alive"] and t["x"] == nx and t["y"] == ny:
            emit("move_result", {
                "moved": False,
                "blocked": True,
                "seq": req_seq,
                "x": p["x"], "y": p["y"], "angle": p["angle"],
                "sfx": "wall.ogg",
                "msg": f"มี {t['name']} ขวางอยู่ที่พิกัด ({nx}, {ny})!"
            })
            return

    old_tile = get_tile(p["map"], p["x"], p["y"], p["z"])
    old_desc = old_tile.get("description", "") if old_tile else ""

    p["x"] = nx
    p["y"] = ny
    p["last_move_time"] = time.time()
    record_sensory_event(room, username, p.get("team", ""), p["x"], p["y"], "footstep")

    step_sfx = resolve_step_sound(target_tile.get("sfx", "concrete.ogg"))

    new_desc = target_tile.get("description", "")
    zone_changed = (new_desc != old_desc) or (target_tile.get("where") in ("commander", "armory", "objective"))

    msg_parts = []
    if zone_changed:
        msg_parts.append(f"{new_desc} (พิกัด {p['x']}, {p['y']})")

    # ตรวจสอบว่ามีเพื่อนร่วมทีมนอนตาย/หมดสติอยู่ที่พิกัดนี้หรือไม่ -> แจ้งสถานะเวลารอชุบชีวิต
    now_t = time.time()
    downed_mates_objs = [
        m for m in get_team_members(room.players, p["team"])
        if m["username"] != username and not m.get("alive", True) and m["x"] == p["x"] and m["y"] == p["y"]
    ]
    downed_mates = [m["username"] for m in downed_mates_objs]
    if downed_mates_objs:
        ready_names = [m["username"] for m in downed_mates_objs if (now_t - m.get("downed_at", 0.0)) >= REVIVE_COOLDOWN_SEC]
        if ready_names:
            msg_parts.append(f"พบเพื่อนร่วมทีม ({', '.join(ready_names)}) นอนหมดสติครบ 1 นาทีแล้ว! กด Enter เพื่อชุบชีวิตเพื่อนทันที!")
        else:
            min_wait = min(max(1, int(math.ceil(REVIVE_COOLDOWN_SEC - (now_t - m.get("downed_at", now_t))))) for m in downed_mates_objs)
            msg_parts.append(f"พบเพื่อนร่วมทีม ({', '.join(downed_mates)}) นอนหมดสติอยู่ที่นี่ (ต้องรออีก {min_wait} วินาทีจึงจะกด Enter ชุบชีวิตได้)")

    # ตรวจสอบไอเทมตกตามพื้น
    items_here = room.get_active_ground_items(p["x"], p["y"])
    if items_here:
        names = ", ".join(it["name"] for it in items_here)
        msg_parts.append(f"พบไอเทมตกอยู่บนพื้น: {names} (กด F เพื่อเก็บ)")

    emit("move_result", {
        "moved": True,
        "seq": req_seq,
        "x": p["x"],
        "y": p["y"],
        "angle": p["angle"],
        "dir_name": get_direction_name(p["angle"]),
        "sfx": step_sfx,
        "item_notice_sfx": "get.ogg" if items_here else ("online.ogg" if downed_mates else ""),
        "ambient": target_tile.get("ambient", ""),
        "tile_desc": new_desc,
        "where": target_tile.get("where", "where"),
        "zone_changed": zone_changed,
        "ground_items_here": items_here,
        "downed_teammates_here": downed_mates,
        "msg": " | ".join(msg_parts)
    })

    emit("spatial_event", {
        "type": "footstep",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "sfx": step_sfx,
    }, to=room_channel, include_self=False)

    broadcast_world_sync(room_id=room.id)


@socketio.on("revive_teammate")
@socketio.on("revive_ally")
def on_revive_teammate(data=None):
    """ปุ่ม Enter บนตำแหน่งที่เพื่อนร่วมทีมนอนตายอยู่: ต้องตายครบ 1 นาที (60 วินาที) ก่อนจึงจะชุบชีวิตได้"""
    data = data if isinstance(data, dict) else None
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"

    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": "คุณกำลังบาดเจ็บหมดสติอยู่ ไม่สามารถชุบชีวิตผู้อื่นได้!"
        })
        return

    downed_mates = [
        m for m in get_team_members(room.players, p["team"])
        if m["username"] != username and not m.get("alive", True) and m["x"] == p["x"] and m["y"] == p["y"]
    ]
    if not downed_mates:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": f"ไม่มีเพื่อนร่วมทีมนอนหมดสติอยู่ที่พิกัด ({p['x']}, {p['y']})"
        })
        return

    now_t = time.time()
    ready_mates = [m for m in downed_mates if (now_t - m.get("downed_at", 0.0)) >= REVIVE_COOLDOWN_SEC]
    if not ready_mates:
        min_wait = min(
            max(1, int(math.ceil(REVIVE_COOLDOWN_SEC - (now_t - m.get("downed_at", now_t)))))
            for m in downed_mates
        )
        names_waiting = ", ".join(m["username"] for m in downed_mates)
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": f"ยังชุบชีวิต {names_waiting} ไม่ได้! ต้องตายครบ 1 นาทีก่อน (รออีก {min_wait} วินาที)"
        })
        return

    revived_names = []
    for mate in ready_mates:
        mate["alive"] = True
        mate["downed_at"] = 0.0
        mate["hp"] = int(round(mate["max_hp"] * 0.70))
        revived_names.append(mate["username"])

    p["revives"] = p.get("revives", 0) + len(revived_names)
    leveled_up, lvl_msg = award_player_exp(p, 100 * len(revived_names))

    names_str = ", ".join(revived_names)
    announce_msg = f"ทหาร {username} ชุบชีวิตเพื่อนร่วมทีม ({names_str}) ที่พิกัด ({p['x']}, {p['y']}) สำเร็จ! (ฟื้นฟูเลือด 70% HP)"
    if lvl_msg:
        announce_msg += f" | {lvl_msg}"

    socketio.emit("spatial_event", {
        "type": "player_revived",
        "reviver": username,
        "reviver_team": p.get("team", "alpha"),
        "revived_list": revived_names,
        "x": p["x"],
        "y": p["y"],
        "sfx": "revive.ogg",
        "msg": announce_msg,
    }, to=room_channel)

    for r_name in revived_names:
        r_sid = get_room_user_sid(room.id, r_name)
        if r_sid:
            socketio.emit("victim_revived", {
                "room_id": room.id,
                "reviver": username,
                "x": p["x"],
                "y": p["y"],
            }, to=r_sid)

    emit_caster_to_spectators(room, "revive", delay_ms=400)
    broadcast_world_sync(room_id=room.id)


@socketio.on("manage_team_bots")
def on_manage_team_bots(data):
    """จัดการทีม 4v4 และเพิ่ม/ลดบอทเมื่อเพื่อนเล่นไม่พอ (อนุญาตเฉพาะในห้องปฏิบัติการ ห้ามใช้ในห้องบัญชาการทหารเด็ดขาด!)"""
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if room.id in ("command_hq", "default"):
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": "คุณอยู่ในห้องบัญชาการทหาร กรุณาสร้างทีมหรือเข้าร่วมปฏิบัติการก่อนจึงจะจัดการทีม 4v4 หรือเริ่มรอบได้"
        })
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    action = (data or {}).get("action", "")

    creator_only_actions = {"autofill_4v4", "add_bot_alpha", "add_bot_bravo", "clear_bots", "restart_round", "restart_match"}
    if action in creator_only_actions and room.id not in ("command_hq", "default"):
        if room.creator and room.creator != "ระบบ" and username != room.creator:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": p["slots"][p["current_slot"]],
                "sfx": "error_beep.ogg",
                "msg": f"เฉพาะหัวหน้าทีม ({room.creator}) เท่านั้นที่มีสิทธิ์จัดการบอทหรือเริ่มรอบใหม่"
            })
            return

    if action == "autofill_4v4":
        with room.lock:
            added_names = []
            for tid in ("alpha", "bravo"):
                while len(get_team_members(room.players, tid)) < MAX_TEAM_SIZE:
                    bot, _ = room.spawn_bot_for_team(tid)
                    if bot:
                        added_names.append(f"{bot['username']} ({TEAM_INFO[tid]['short_name']})")
                    else:
                        break
        msg = (
            f"เติมบอทเข้าประจำการครบ 4v4 เรียบร้อย ({', '.join(added_names) if added_names else 'ทั้งสองทีมครบ 4 นายอยู่แล้ว'})! รอเจ้าของห้องกดเริ่มออกปฏิบัติการ"
        )
        socketio.emit("spatial_event", {
            "type": "team_update",
            "room_id": room.id,
            "sfx": "online.ogg",
            "x": p["x"],
            "y": p["y"],
            "msg": msg,
            "sync_all_players": room.players,
        }, to=room_channel)
        broadcast_world_sync(room_id=room.id)
        return

    if action == "add_bot_alpha":
        bot, msg = room.spawn_bot_for_team("alpha")
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "online.ogg" if bot else "revolverempty.ogg",
            "msg": msg
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "add_bot_bravo":
        bot, msg = room.spawn_bot_for_team("bravo")
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "online.ogg" if bot else "revolverempty.ogg",
            "msg": msg
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "clear_bots":
        bot_keys = [k for k, v in room.players.items() if v.get("is_bot")]
        for k in bot_keys:
            room.players.pop(k, None)
        room.match_state["round_over"] = False
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "offline.ogg",
            "msg": f"เคลียร์บอททั้งหมด ({len(bot_keys)} นาย) ออกจากสมรภูมิเรียบร้อยแล้ว"
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action == "switch_team":
        if room.id not in ("command_hq", "default") and room.status == "playing" and not room.match_state.get("match_over"):
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": p["slots"][p["current_slot"]],
                "sfx": "error_beep.ogg",
                "msg": "ไม่สามารถสลับฝั่งระหว่างการรบได้ กรุณารอให้จบแมตช์ก่อน"
            })
            return
        with room.lock:
            new_team = "bravo" if p.get("team") == "alpha" else "alpha"
            members = get_team_members(room.players, new_team)
            if len(members) >= MAX_TEAM_SIZE:
                bot_in_target = next((m for m in members if m.get("is_bot")), None)
                if bot_in_target:
                    room.players.pop(bot_in_target["username"], None)
                else:
                    emit("weapon_state", {
                        "current_slot": p["current_slot"],
                        "slot_data": p["slots"][p["current_slot"]],
                        "sfx": "error_beep.ogg",
                        "msg": f"ไม่สามารถย้ายเข้า {TEAM_INFO[new_team]['name']} ได้เนื่องจากมีผู้เล่นครบ {MAX_TEAM_SIZE} นายแล้ว!"
                    })
                    return

            p["team"] = new_team
            p["team_name"] = TEAM_INFO[new_team]["name"]
            if hasattr(room, "register_team"):
                room.register_team(username, new_team)
            sx, sy, s_angle = get_spawn_coords(new_team, len(get_team_members(room.players, new_team)) - 1)
            p["x"], p["y"], p["angle"] = sx, sy, s_angle
            p["hp"] = p["max_hp"]
            p["alive"] = True

        emit("move_result", {
            "moved": True,
            "x": p["x"],
            "y": p["y"],
            "angle": p["angle"],
            "dir_name": get_direction_name(p["angle"]),
            "sfx": "online.ogg",
            "msg": f"คุณย้ายเข้าสู่ {p['team_name']} เรียบร้อยแล้ว! เกิดที่ฐานพิกัด ({p['x']}, {p['y']})"
        })
        broadcast_world_sync(room_id=room.id)
        return

    if action in ("restart_round", "restart_match"):
        with room.lock:
            if room.match_state.get("match_over") or action == "restart_match":
                # ครบ 5 รอบแล้วเริ่มแมตช์ใหม่ ให้รีเซ็ตทั้งคะแนน อาวุธ และเลเวลเพื่อเริ่มแข่งใหม่หมดจด
                reset_msg = room.reset_match(reset_inventory=True)
            else:
                # ภายใน 5 รอบ ให้คงอาวุธและเลเวลเดิมไว้เสมอ (ไม่รีเซ็ต)
                reset_msg = room.reset_round(increment_round=False)
            sync_players = {
                uname: {
                    "username": pl["username"],
                    "team": pl.get("team"),
                    "team_name": pl.get("team_name"),
                    "is_bot": pl.get("is_bot", False),
                    "alive": pl.get("alive", True),
                    "hp": pl.get("hp", 1000),
                    "max_hp": pl.get("max_hp", 1000),
                    "x": pl["x"],
                    "y": pl["y"],
                    "angle": pl["angle"],
                    "slots": pl.get("slots", {}),
                    "blood_bags": pl.get("blood_bags", 10),
                }
                for uname, pl in list(room.players.items())
            }
        socketio.emit("spatial_event", {
            "type": "round_started",
            "room_id": room.id,
            "round_num": room.match_state["round_num"],
            "max_rounds": room.match_state.get("max_rounds", 5),
            "alpha_wins": room.match_state["alpha_wins"],
            "bravo_wins": room.match_state["bravo_wins"],
            "round_over": False,
            "match_over": False,
            "next_round_at": 0.0,
            "round_remaining_sec": 0,
            "sfx": "round_start.wav",
            "x": p["x"],
            "y": p["y"],
            "msg": reset_msg,
            "sync_all_players": sync_players,
        }, to=room_channel)
        broadcast_world_sync(room_id=room.id)
        return


@socketio.on("select_slot")
def on_select_slot(data):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    slot_key = str(data.get("slot", "1")).strip()
    if slot_key not in VALID_SLOT_KEYS or slot_key not in p["slots"]:
        return

    p["is_reloading"] = False
    p["current_slot"] = slot_key
    p["last_fire_time"] = 0.0
    w = p["slots"][slot_key]

    if w.get("empty"):
        emit("weapon_state", {
            "current_slot": slot_key,
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"สล็อต {slot_key}: ว่างเปล่า (เดินไปหาอาวุธที่ตกตามพื้นแล้วกด F เพื่อเก็บเข้าสล็อต)"
        })
        broadcast_world_sync(room_id=room.id)
        return

    req_lvl = w.get("lvl", 1)
    player_lvl = p.get("level", 1)

    if player_lvl < req_lvl:
        emit("weapon_state", {
            "current_slot": slot_key,
            "slot_data": w,
            "sfx": w.get("empty_sfx", "revolverempty.ogg"),
            "msg": f"สล็อต {slot_key}: {w['thai_name']} (อาวุธนี้ต้องการเลเวล {req_lvl} จึงจะยิงได้ | เลเวลปัจจุบันคือ {player_lvl} | กด Delete หากต้องการทิ้ง)"
        })
        broadcast_world_sync(room_id=room.id)
        return

    mode_str = "ยิงรัวอัตโนมัติ" if w["mode"] == "auto" else ("โจมตีระยะประชิด" if not w["requires_ammo"] else "ยิงทีละนัด")
    if w["requires_ammo"]:
        msg = f"สล็อต {slot_key}: {w['thai_name']} (Lv.{req_lvl}, {mode_str}) กระสุนในรังเพลิง {w['chamber_ammo']} ทับ {w['max_ammo']}"
    else:
        msg = f"สล็อต {slot_key}: {w['thai_name']} (Lv.{req_lvl}, {mode_str})"

    emit("weapon_state", {
        "current_slot": slot_key,
        "slot_data": w,
        "sfx": w["draw_sfx"],
        "msg": msg
    })

    emit("spatial_event", {
        "type": "draw",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "sfx": w["draw_sfx"],
    }, to=room_channel, include_self=False)

    broadcast_world_sync(room_id=room.id)


@socketio.on("drop_weapon")
def on_drop_weapon(data=None):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    req_slot = data.get("slot")
    slot_key = str(req_slot).strip() if req_slot is not None else str(p["current_slot"])
    if slot_key not in VALID_SLOT_KEYS or slot_key not in p["slots"]:
        return
    w = p["slots"].get(slot_key)

    if not w or w.get("empty"):
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": f"สล็อต {slot_key} ว่างเปล่าอยู่แล้ว ไม่มีอาวุธให้ทิ้ง"
        })
        return

    p["is_reloading"] = False
    dropped_name = w["thai_name"]
    wid = w["id"]

    dropped_item = create_weapon_ground_item(
        p["x"],
        p["y"],
        wid,
        chamber_ammo=max(0, int(w.get("chamber_ammo", 0) or 0)),
        reserve_mags=0,
        is_world_spawn=False,
    )
    dropped_item["reserve_ammo"] = max(0, int(w.get("reserve_ammo", 0) or 0))
    room.ground_items.append(dropped_item)

    p["slots"][slot_key] = create_empty_slot(int(slot_key))

    emit("armory_updated", {
        "slots": p["slots"],
        "current_slot": p["current_slot"],
        "sfx": "weedscuff.ogg",
        "msg": f"ทิ้ง {dropped_name} จากสล็อต {slot_key} ลงบนพื้นพิกัด ({p['x']}, {p['y']}) เรียบร้อยแล้ว (สล็อต {slot_key} ว่างเปล่า)"
    })

    emit("spatial_event", {
        "type": "drop",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "sfx": "weedscuff.ogg",
    }, to=room_channel, include_self=False)

    broadcast_world_sync(room_id=room.id)


@socketio.on("pickup_item")
def on_pickup_item(data=None):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        return

    if room.id not in ("command_hq", "default") and room.status != "playing":
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": "โหมดสำรวจแผนที่: คุณยังไม่สามารถเก็บไอเทมได้ (รอเจ้าของห้องกดเริ่มออกปฏิบัติการ)"
        })
        return

    req_uid = data.get("uid")
    client_x = data.get("x")
    client_y = data.get("y")

    # ตรวจสอบพิกัดจาก Client ให้อยู่ภายในระยะประชิดจากพิกัดจริงบนเซิร์ฟเวอร์ (ป้องกันข้ามแผนที่เก็บไอเทม)
    valid_client_xy = None
    if client_x is not None and client_y is not None:
        try:
            cx, cy = int(client_x), int(client_y)
            if 0 <= cx < MAP_WIDTH and 0 <= cy < MAP_HEIGHT and max(abs(cx - p["x"]), abs(cy - p["y"])) <= 2:
                valid_client_xy = (cx, cy)
        except (ValueError, TypeError):
            pass

    all_active_items = room.get_active_ground_items()
    target_item = None

    # 1. ค้นหาตาม UID ไอเทมที่ระบุ (ต้องอยู่ในระยะประชิด <= 2 ช่องจากพิกัดเซิร์ฟเวอร์)
    if req_uid:
        match_item = next((it for it in all_active_items if it.get("uid") == req_uid), None)
        if match_item:
            dist_server = max(abs(match_item["x"] - p["x"]), abs(match_item["y"] - p["y"]))
            dist_client = max(abs(match_item["x"] - valid_client_xy[0]), abs(match_item["y"] - valid_client_xy[1])) if valid_client_xy else 99
            if dist_server <= 2 and (dist_server <= 1 or dist_client <= 1):
                target_item = match_item

    # 2. ค้นหาไอเทมบนพิกัด p['x'], p['y'] ของเซิร์ฟเวอร์
    if not target_item:
        items_here = [it for it in all_active_items if it["x"] == p["x"] and it["y"] == p["y"]]
        if items_here:
            target_item = items_here[0]

    # 3. ค้นหาไอเทมบนพิกัด client_x, client_y (เฉพาะกรณีผ่านเกณฑ์ระยะ <= 2 ช่องแล้ว)
    if not target_item and valid_client_xy is not None:
        cx, cy = valid_client_xy
        items_client = [it for it in all_active_items if it["x"] == cx and it["y"] == cy]
        if items_client:
            target_item = items_client[0]

    # 4. ตรวจสอบไอเทมรอบข้างในระยะประชิด 1 ช่อง (adjacent 1-tile buffer สำหรับการนำทางคนตาบอด)
    if not target_item:
        adjacent_items = [it for it in all_active_items if max(abs(it["x"] - p["x"]), abs(it["y"] - p["y"])) <= 1]
        if adjacent_items:
            adjacent_items.sort(key=lambda it: abs(it["x"] - p["x"]) + abs(it["y"] - p["y"]))
            target_item = adjacent_items[0]

    # 5. หากไม่พบไอเทมใดๆ แจ้งข้อความชัดเจนพร้อมบอกพิกัดไอเทมที่ใกล้ที่สุด
    if not target_item:
        msg = f"ไม่มีอาวุธหรือแม็กกาซีนตกอยู่บนพื้นที่พิกัด ({p['x']}, {p['y']})"
        if all_active_items:
            closest = min(all_active_items, key=lambda it: abs(it["x"] - p["x"]) + abs(it["y"] - p["y"]))
            c_dist = abs(closest["x"] - p["x"]) + abs(closest["y"] - p["y"])
            msg += f" (ไอเทมที่ใกล้ที่สุดคือ {closest.get('name', 'ไอเทม')} ห่างออกไป {c_dist} ก้าว ที่พิกัด {closest['x']}, {closest['y']})"
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "sfx": "error_beep.ogg",
            "msg": msg
        })
        return

    # หากเก็บสำเร็จ ซิงค์พิกัดตัวละคร p ให้ตรงกับ target_item เฉพาะกรณีเป็นพื้นเดินได้และอยู่ใกล้ตัว
    item_tile = get_tile(p["map"], target_item["x"], target_item["y"], p.get("z", 0))
    if item_tile and item_tile.get("where") != "wall" and max(abs(target_item["x"] - p["x"]), abs(target_item["y"] - p["y"])) <= 2:
        p["x"] = target_item["x"]
        p["y"] = target_item["y"]

    if target_item["type"] == "weapon":
        target_slot_key = None
        if p["slots"][p["current_slot"]].get("empty"):
            target_slot_key = p["current_slot"]
        else:
            for k in ["1", "2", "3", "4", "5", "6"]:
                if p["slots"][k].get("empty"):
                    target_slot_key = k
                    break

        if not target_slot_key:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": p["slots"][p["current_slot"]],
                "sfx": "error_beep.ogg",
                "msg": "สล็อตอาวุธ 1 ถึง 6 เต็มหมดแล้ว! กดเลือกสล็อตแล้วกดปุ่ม Delete เพื่อทิ้งอาวุธเก่าก่อนเก็บอาวุธใหม่"
            })
            return

        wid = target_item["weapon_id"]
        cfg = get_weapon_config(wid)
        btype = cfg["bullet_type"]
        pouch_bonus = p.get("ammo_pouch", {}).pop(btype, 0) if cfg["requires_ammo"] else 0

        new_slot = build_populated_slot(
            int(target_slot_key),
            wid,
            chamber_ammo=target_item.get("chamber_ammo", cfg["max_ammo"]),
            reserve_ammo=target_item.get("reserve_ammo", cfg["max_ammo"] * 2) + pouch_bonus,
        )
        p["slots"][target_slot_key] = new_slot
        p["current_slot"] = target_slot_key
        p["is_reloading"] = False

        target_item["active"] = False
        if target_item.get("is_world_spawn"):
            target_item["respawn_at"] = time.time() + 45.0

        pouch_txt = f" (นำกระสุน {btype} ในซองกระสุน {pouch_bonus} นัดใส่ให้ทันที)" if pouch_bonus > 0 else ""
        lvl_tip = f" [ต้องใช้เลเวล {cfg.get('lvl', 1)} จึงจะยิงได้ / เลเวลคุณคือ {p.get('level', 1)}]" if p.get("level", 1) < cfg.get("lvl", 1) else ""
        msg = f"เก็บ {cfg['thai_name']} เข้าสล็อต {target_slot_key} เรียบร้อยแล้ว!{pouch_txt}{lvl_tip}"

        emit("armory_updated", {
            "slots": p["slots"],
            "current_slot": target_slot_key,
            "x": p["x"],
            "y": p["y"],
            "sfx": new_slot["draw_sfx"],
            "msg": msg
        })

        emit("spatial_event", {
            "type": "pickup",
            "actor": username,
            "x": p["x"],
            "y": p["y"],
            "sfx": new_slot["draw_sfx"],
        }, to=room_channel, include_self=False)

        if int(cfg.get("lvl", 1) or 1) >= 4 and room.status == "playing":
            emit_caster_to_spectators(room, "high_tier_loot", delay_ms=250)

        broadcast_world_sync(room_id=room.id)
        return

    elif target_item["type"] == "magazine":
        btype = target_item["bullet_type"]
        rounds = max(0, int(target_item.get("total_rounds", 0) or 0))
        matched_slots = [
            (k, s) for k, s in p["slots"].items()
            if not s.get("empty") and s.get("requires_ammo") and s.get("bullet_type") == btype
        ]

        if matched_slots:
            k, s = matched_slots[0]
            s["reserve_ammo"] += rounds
            target_item["active"] = False
            if target_item.get("is_world_spawn"):
                target_item["respawn_at"] = time.time() + 35.0

            mags_total = math.ceil(s["reserve_ammo"] / s["max_ammo"]) if s["max_ammo"] > 0 else 0
            msg = f"เก็บแม็กกาซีน{target_item['name']} (+{rounds} นัด) เติมเข้า {s['thai_name']} ในสล็อต {k} เรียบร้อย (รวมมีกระสุนสำรอง {s['reserve_ammo']} นัด หรือ ~{mags_total} แม็ก)"

            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": p["slots"][p["current_slot"]],
                "x": p["x"],
                "y": p["y"],
                "sfx": "getbullet.ogg",
                "msg": msg
            })

            emit("spatial_event", {
                "type": "pickup_ammo",
                "actor": username,
                "x": p["x"],
                "y": p["y"],
                "sfx": "getbullet.ogg",
            }, to=room_channel, include_self=False)

            broadcast_world_sync(room_id=room.id)
            return
        else:
            p.setdefault("ammo_pouch", {})
            p["ammo_pouch"][btype] = p["ammo_pouch"].get(btype, 0) + rounds
            target_item["active"] = False
            if target_item.get("is_world_spawn"):
                target_item["respawn_at"] = time.time() + 35.0

            msg = f"เก็บแม็กกาซีน{target_item['name']} (+{rounds} นัด) ใส่ซองกระสุนสำรองไว้ (ยังไม่มีปืนที่ใช้กระสุนชนิดนี้ในตัว เมื่อเก็บปืนชนิดนี้ได้จะบรรจุกระสุนให้ทันที)"
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": p["slots"][p["current_slot"]],
                "x": p["x"],
                "y": p["y"],
                "sfx": "getbullet.ogg",
                "msg": msg
            })

            emit("spatial_event", {
                "type": "pickup_ammo",
                "actor": username,
                "x": p["x"],
                "y": p["y"],
                "sfx": "getbullet.ogg",
            }, to=room_channel, include_self=False)

            broadcast_world_sync(room_id=room.id)
            return

    elif target_item["type"] == "blood_bag":
        target_item["active"] = False
        if target_item.get("is_world_spawn"):
            target_item["respawn_at"] = time.time() + 35.0
        p["blood_bags"] = p.get("blood_bags", 0) + 1
        msg = f"เก็บถุงเลือดสำเร็จ (ฟื้นฟู 200-400 HP)! คุณมีถุงเลือดทั้งหมด {p['blood_bags']} ถุง (กด M เพื่อใช้)"

        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "blood_bags": p["blood_bags"],
            "x": p["x"],
            "y": p["y"],
            "sfx": "getbag.ogg",
            "msg": msg
        })

        emit("spatial_event", {
            "type": "pickup_bag",
            "actor": username,
            "x": p["x"],
            "y": p["y"],
            "sfx": "getbag.ogg",
        }, to=room_channel, include_self=False)

        broadcast_world_sync(room_id=room.id)
        return


@socketio.on("use_blood_bag")
def on_use_blood_bag(data=None):
    data = data if isinstance(data, dict) else None
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"

    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        return

    # ป้องกันการกดใช้ถุงเลือดรัวผิดปกติ (Anti-spam cooldown 0.4s)
    now_t = time.time()
    if now_t - float(p.get("last_heal_time", 0.0) or 0.0) < 0.4:
        return

    p["max_hp"] = max(1, int(p.get("max_hp", 1000) or 1000))
    p["hp"] = max(0, min(p["max_hp"], int(p.get("hp", 0) or 0)))

    # ถ้าเลือดเต็มจะกดไม่ได้!
    if p["hp"] >= p["max_hp"]:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "blood_bags": max(0, int(p.get("blood_bags", 0) or 0)),
            "sfx": "error_beep.ogg",
            "msg": f"พลังชีวิตของคุณเต็มอยู่แล้ว (HP {p['hp']}/{p['max_hp']}) ไม่จำเป็นต้องใช้ถุงเลือด!"
        })
        return

    bags = max(0, int(p.get("blood_bags", 0) or 0))
    if bags <= 0:
        p["blood_bags"] = 0
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": p["slots"][p["current_slot"]],
            "blood_bags": 0,
            "sfx": "error_beep.ogg",
            "msg": "คุณไม่มีถุงเลือดเหลืออยู่! เดินหาถุงเลือดที่ตกตามพื้นแล้วกด F เพื่อเก็บ"
        })
        return

    p["last_heal_time"] = now_t
    p["blood_bags"] = bags - 1
    heal = random.randint(200, 400)
    old_hp = p["hp"]
    p["hp"] = min(p["max_hp"], p["hp"] + heal)
    actual_heal = p["hp"] - old_hp

    msg = f"ใช้ถุงเลือดสำเร็จ! ฟื้นฟูพลังชีวิต +{actual_heal} HP (เลือดปัจจุบัน HP {p['hp']}/{p['max_hp']}) เหลือถุงเลือด {p['blood_bags']} ถุง"

    emit("blood_bag_used", {
        "success": True,
        "hp": p["hp"],
        "max_hp": p["max_hp"],
        "blood_bags": p["blood_bags"],
        "healed": actual_heal,
        "sfx": "syringe.ogg",
        "msg": msg
    })

    emit("weapon_state", {
        "current_slot": p["current_slot"],
        "slot_data": p["slots"][p["current_slot"]],
        "hp": p["hp"],
        "max_hp": p["max_hp"],
        "blood_bags": p["blood_bags"],
    })

    emit("spatial_event", {
        "type": "heal",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "sfx": "syringe.ogg",
    }, to=room_channel, include_self=False)
    record_sensory_event(room, username, p.get("team", ""), p["x"], p["y"], "heal")
    if old_hp <= int(p["max_hp"] * 0.35) and room.status == "playing":
        emit_caster_to_spectators(room, "clutch_heal", delay_ms=250)

    broadcast_world_sync(room_id=room.id)


@socketio.on("reload_weapon")
def on_reload_weapon(data=None):
    data = data if isinstance(data, dict) else None
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if emit_round_lockout(room, p, kind="weapon"):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    check_player_reload(p)
    cur_slot = str(p.get("current_slot", "1"))
    if cur_slot not in p.get("slots", {}):
        return
    w = p["slots"][cur_slot]

    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        return

    if w.get("empty"):
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"สล็อต {p['current_slot']} ว่างเปล่าอยู่ ไม่มีปืนให้บรรจุกระสุน"
        })
        return

    if not w["requires_ammo"]:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"{w['thai_name']} เป็นอาวุธประชิด ไม่ต้องบรรจุกระสุน"
        })
        return

    if p.get("is_reloading"):
        rem = max(0.1, p["reload_end_time"] - time.time())
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"กำลังบรรจุกระสุน รออีก {rem:.1f} วินาที"
        })
        return

    if w["chamber_ammo"] >= w["max_ammo"]:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"กระสุนเต็มรังเพลิงแล้ว ({w['chamber_ammo']} ทับ {w['max_ammo']} นัด)"
        })
        return

    if w["reserve_ammo"] <= 0:
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "sfx": "error_beep.ogg",
            "msg": f"กระสุนสำรองหมด! เดินหาแม็กกาซีน{w['bullet_thai']}ที่ตกตามพื้นแล้วกด F เพื่อเก็บเพิ่ม"
        })
        return

    reload_sec = max(0.5, w["reload_ms"] / 1000.0)
    p["is_reloading"] = True
    p["reload_end_time"] = time.time() + reload_sec

    emit("reload_started", {
        "current_slot": p["current_slot"],
        "reload_ms": int(reload_sec * 1000),
        "sfx": w["reload_sfx"],
        "msg": f"กำลังบรรจุกระสุน {w['thai_name']}..."
    })

    emit("spatial_event", {
        "type": "reload",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "sfx": w["reload_sfx"],
    }, to=room_channel, include_self=False)
    record_sensory_event(room, username, p.get("team", ""), p["x"], p["y"], "reload")


@socketio.on("finish_reload")
def on_finish_reload(data=None):
    data = data if isinstance(data, dict) else None
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    if is_round_locked(room):
        return
    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        return
    if p.get("is_reloading"):
        # ป้องกัน Instant-Reload Exploit (อนุญาตความคลาดเคลื่อนเครือข่ายไม่เกิน 250ms)
        if time.time() + 0.25 < float(p.get("reload_end_time", 0.0) or 0.0):
            return
        p["reload_end_time"] = 0
        check_player_reload(p)
        w = p["slots"][p["current_slot"]]
        mags_left = math.ceil(w["reserve_ammo"] / w["max_ammo"]) if w.get("max_ammo", 0) > 0 else 0
        emit("weapon_state", {
            "current_slot": p["current_slot"],
            "slot_data": w,
            "msg": f"บรรจุกระสุนเสร็จสิ้น ในรังเพลิง {w['chamber_ammo']} นัด เหลือแม็กกาซีนสำรอง {mags_left} แม็ก ({w['reserve_ammo']} นัด)"
        })


@socketio.on("fire_weapon")
def on_fire_weapon(data):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room or p.get("is_spectator"):
        return
    is_held = bool(data.get("is_held", False))
    if emit_round_lockout(room, p, kind="weapon", is_held=is_held):
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    p["last_seen"] = time.time()
    check_player_reload(p)
    room.check_target_respawns()

    target_map = getattr(room, "map_name", "command_center.txt" if room.id in ("command_hq", "default") else "mission_base.txt")
    p["map"] = target_map
    if "x" in data and "y" in data:
        try:
            cx = int(data["x"])
            cy = int(data["y"])
            if (
                0 <= cx < MAP_WIDTH
                and 0 <= cy < MAP_HEIGHT
                and max(abs(cx - p["x"]), abs(cy - p["y"])) <= 2
            ):
                c_tile = get_tile(target_map, cx, cy, p.get("z", 0))
                if c_tile and c_tile.get("where") != "wall":
                    p["x"] = cx
                    p["y"] = cy
        except (ValueError, TypeError):
            pass
    if "angle" in data:
        try:
            p["angle"] = int(data["angle"]) % 360
        except (ValueError, TypeError):
            pass

    w = p["slots"][p["current_slot"]]

    if not p.get("alive", True) or p.get("hp", 0) <= 0:
        if not is_held:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": "error_beep.ogg",
                "msg": "คุณบาดเจ็บหมดสติอยู่ ยิงไม่ได้! รอเพื่อนร่วมทีมมากด Enter ชุบชีวิต"
            })
        return

    if room.id not in ("command_hq", "default") and room.status != "playing":
        if not is_held:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": "error_beep.ogg",
                "msg": "โหมดสำรวจแผนที่: คุณยังไม่สามารถยิงปืนได้ (รอเจ้าของห้องกดเริ่มออกปฏิบัติการ)"
            })
        return

    if w.get("empty"):
        if not is_held:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": "error_beep.ogg",
                "msg": f"สล็อต {p['current_slot']} ว่างเปล่าอยู่! เดินหาอาวุธที่ตกตามพื้นแล้วกด F เพื่อเก็บเข้าสล็อต"
            })
        return

    req_lvl = w.get("lvl", 1)
    player_lvl = p.get("level", 1)
    if player_lvl < req_lvl:
        if not is_held:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": "error_beep.ogg",
                "msg": f"ไม่สามารถยิง {w['thai_name']} ได้! อาวุธนี้ต้องการเลเวล {req_lvl} (เลเวลคุณคือ {player_lvl})"
            })
        return

    if p.get("is_reloading"):
        if not is_held:
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": "error_beep.ogg",
                "msg": "กำลังบรรจุกระสุนอยู่ ยิงไม่ได้!"
            })
        return

    now = time.time()
    if (now - p.get("last_fire_time", 0)) * 1000.0 < w["delay_ms"] * 0.85:
        return

    if is_held and w["mode"] != "auto":
        return

    if w["requires_ammo"]:
        if w["chamber_ammo"] <= 0:
            p["last_fire_time"] = now
            msg = "กระสุนในรังเพลิงหมด! กด R เพื่อบรรจุกระสุน" if w["reserve_ammo"] > 0 else f"กระสุนหมดเกลี้ยง! เดินหาแม็กกาซีน{w['bullet_thai']}ตามพื้นแล้วกด F เพื่อเก็บ"
            emit("weapon_state", {
                "current_slot": p["current_slot"],
                "slot_data": w,
                "sfx": w["empty_sfx"],
                "msg": msg if not is_held else ""
            })
            emit("spatial_event", {
                "type": "empty_click",
                "actor": username,
                "x": p["x"],
                "y": p["y"],
                "sfx": w["empty_sfx"],
            }, to=room_channel, include_self=False)
            return
        w["chamber_ammo"] -= 1

    p["last_fire_time"] = now
    fire_sfx = random.choice(w["fire_sounds"]) if w["fire_sounds"] else "knifefire1.ogg"
    hit_sfx = random.choice(w["hit_sounds"]) if w["hit_sounds"] else "knifehit1.ogg"

    emit("spatial_event", {
        "type": "gunshot",
        "actor": username,
        "x": p["x"],
        "y": p["y"],
        "angle": p.get("angle", 0),
        "range": w.get("range", 12),
        "sfx": fire_sfx,
    }, to=room_channel, include_self=False)
    record_sensory_event(room, username, p.get("team", ""), p["x"], p["y"], "gunshot")

    fx, fy = get_direction_delta(p["angle"])
    w_range = w.get("range", 12)
    hit_entity = None
    hit_type = None
    hit_dist = 0
    wall_hit = False
    wall_x = p["x"] + fx * w_range
    wall_y = p["y"] + fy * w_range
    wall_dist = w_range
    rico_sfx = ""

    # 1. เช็คสิ่งกีดขวาง/กำแพงตามแนวแกนตรง เพื่อหาระยะกำแพงที่ใกล้ที่สุด
    for step in range(1, w_range + 1):
        tx = p["x"] + (fx * step)
        ty = p["y"] + (fy * step)
        tile = get_tile(p["map"], tx, ty, p.get("z", 0))
        if not tile or tile.get("where") == "wall":
            wall_hit = True
            wall_x = tx
            wall_y = ty
            wall_dist = step
            if w.get("category") == "gun" or w.get("requires_ammo"):
                rico_sfx = pick_ricochet_sound(w)
            break

    # 2. ตรวจสอบการยิงโดนผู้เล่นหรือบอททีมตรงข้าม (ในกรวยเล็งยุทธวิธี +/- 26 องศา หรือระยะประชิด)
    can_pvp = (room.status == "playing" and not room.match_state.get("round_over"))
    candidate_hits = []

    if can_pvp:
        now_shot_t = time.time()
        for other_uname, other_p in list(room.players.items()):
            if other_uname == username or other_p.get("is_spectator"):
                continue
            if not (other_p.get("is_bot") or other_p.get("online") or (now_shot_t - other_p.get("last_seen", 0) < 60)) or other_p.get("map") != p["map"]:
                continue
            if other_p.get("team") == p.get("team"):
                continue  # กระสุนผ่านเพื่อนร่วมทีม ไม่ทำดาเมจพวกเดียวกัน
            if not (other_p.get("alive", True) and other_p.get("hp", 0) > 0):
                continue

            dx = other_p["x"] - p["x"]
            dy = other_p["y"] - p["y"]
            dist = math.hypot(dx, dy)
            if dist > w_range:
                continue

            # ถ้าระยะประชิด (dist <= 1.5) ยิงโดนแน่นอน 100%, หรืออยู่ในกรวยเล็งยุทธวิธี +/- 42 องศา
            if dist <= 1.5:
                in_cone = True
            else:
                t_angle = math.degrees(math.atan2(dx, dy)) % 360
                diff = abs((t_angle - p.get("angle", 0) + 180) % 360 - 180)
                in_cone = (diff <= 42.0) or (dist <= 3.5 and (abs(dx) <= 1.8 if p.get("angle", 0) in (0, 180) else abs(dy) <= 1.8))
            if not in_cone:
                continue

            # ตรวจสอบว่ามีกำแพงขวางระหว่างผู้ยิงกับเป้าหมายหรือไม่
            can_see, _, _ = has_clear_line_of_sight(p["map"], p["x"], p["y"], other_p["x"], other_p["y"])
            if not can_see:
                continue

            candidate_hits.append((dist, "player", other_p))

    # 3. ตรวจสอบการยิงโดนหุ่นซ้อมรบ
    for t in room.targets:
        if not t.get("alive", True) or t.get("hp", 0) <= 0:
            continue
        dx = t["x"] - p["x"]
        dy = t["y"] - p["y"]
        dist = math.hypot(dx, dy)
        if dist > w_range:
            continue

        if dist <= 1.5:
            in_cone = True
        else:
            t_angle = math.degrees(math.atan2(dx, dy)) % 360
            diff = abs((t_angle - p.get("angle", 0) + 180) % 360 - 180)
            in_cone = (diff <= 42.0) or (dist <= 3.5 and (abs(dx) <= 1.8 if p.get("angle", 0) in (0, 180) else abs(dy) <= 1.8))
        if not in_cone:
            continue

        can_see, _, _ = has_clear_line_of_sight(p["map"], p["x"], p["y"], t["x"], t["y"])
        if not can_see:
            continue

        candidate_hits.append((dist, "target", t))

    # เลือกว่าโดนเป้าหมายหรือกำแพงอันไหนอยู่ใกล้กว่ากัน
    if candidate_hits:
        candidate_hits.sort(key=lambda x: x[0])
        best_dist, best_type, best_entity = candidate_hits[0]
        if best_dist <= wall_dist:
            hit_entity = best_entity
            hit_type = best_type
            hit_dist = max(1, int(round(best_dist)))
            wall_hit = False

    if wall_hit and rico_sfx:
        emit("spatial_event", {
            "type": "ricochet",
            "actor": username,
            "x": wall_x,
            "y": wall_y,
            "sfx": rico_sfx,
        }, to=room_channel, include_self=False)

    effective_dist = hit_dist if hit_entity else (wall_dist if wall_hit else w["range"])
    shot = calculate_combat_shot(w, effective_dist)
    dmg = shot["damage"]
    is_crit = shot["is_crit"]
    travel_delay_ms = shot["travel_delay_ms"]
    crit_txt = " [คริติคอล!]" if is_crit else ""

    hit_msg = ""
    leveled_up = False
    level_msg = ""

    if hit_type == "target" and hit_entity:
        hit_entity["hp"] = max(0, hit_entity["hp"] - dmg)
        hit_exp = max(5, dmg // 15)
        if hit_entity["hp"] <= 0:
            hit_entity["alive"] = False
            hit_entity["respawn_at"] = time.time() + 4.0
            p["kills"] += 1
            kill_exp = hit_entity.get("exp_reward", 60) + hit_exp
            leveled_up, level_msg = award_player_exp(p, kill_exp)
            hit_msg = f"ทำลาย {hit_entity['name']} สำเร็จ!{crit_txt} (ระยะ {hit_dist} ก้าว, ดาเมจ {dmg}, +{kill_exp} EXP)"
        else:
            leveled_up, level_msg = award_player_exp(p, hit_exp)
            hit_msg = f"ยิงโดน {hit_entity['name']}{crit_txt} ระยะ {hit_dist} ก้าว ดาเมจ {dmg}! (เหลือ HP {hit_entity['hp']}/{hit_entity['max_hp']}, +{hit_exp} EXP)"

        if level_msg:
            hit_msg = f"{hit_msg} | {level_msg}"

        emit("spatial_event", {
            "type": "hit",
            "actor": username,
            "x": hit_entity["x"],
            "y": hit_entity["y"],
            "sfx": hit_sfx,
        }, to=room_channel)

    elif hit_type == "player" and hit_entity:
        hit_entity["hp"] = max(0, hit_entity["hp"] - dmg)
        target_uname = hit_entity["username"]
        hit_exp = max(10, dmg // 12)
        record_sensory_event(
            room, username, p.get("team", ""), p["x"], p["y"],
            "teammate_downed" if hit_entity["hp"] <= 0 else "teammate_damaged"
        )

        # หากอาวุธมีค่า sprite สูง (ลูกซอง/ระเบิด has_spread) จะกระจายลูกปรายโดนศัตรูทีมตรงข้ามที่ยืนติดกันในรัศมี 1 ช่อง
        if shot["has_spread"] and shot["splash_damage"] > 0:
            for other_u, other_enemy in list(room.players.items()):
                if other_u != target_uname and other_enemy.get("team") != p.get("team") and other_enemy.get("alive", True):
                    if abs(other_enemy["x"] - hit_entity["x"]) <= 1 and abs(other_enemy["y"] - hit_entity["y"]) <= 1:
                        other_tile = get_tile(p["map"], other_enemy["x"], other_enemy["y"], 0)
                        if not other_tile or other_tile.get("where") == "wall":
                            continue
                        if not has_clear_line_of_sight(p["map"], hit_entity["x"], hit_entity["y"], other_enemy["x"], other_enemy["y"])[0]:
                            continue
                        other_enemy["hp"] = max(0, other_enemy["hp"] - shot["splash_damage"])
                        if other_enemy["hp"] <= 0:
                            other_enemy["alive"] = False
                            other_enemy["downed_at"] = time.time()
                            other_enemy["deaths"] = other_enemy.get("deaths", 0) + 1
                            p["kills"] += 1
                            hit_exp += 120

        if hit_entity["hp"] <= 0:
            # ล้มลงนอนตาย/หมดสติที่พิกัดเดิม รอครบ 1 นาทีจึงจะชุบด้วยปุ่ม Enter ได้!
            hit_entity["alive"] = False
            hit_entity["downed_at"] = time.time()
            hit_entity["deaths"] = hit_entity.get("deaths", 0) + 1
            p["kills"] += 1
            kill_exp = 150 + hit_exp
            leveled_up, level_msg = award_player_exp(p, kill_exp)

            dropped = room.spawn_drop(hit_entity["x"], hit_entity["y"], is_boss=False)
            hit_msg = (
                f"สังหาร {target_uname} ({hit_entity.get('team_name', '')}) ล้มลงที่พิกัด ({hit_entity['x']}, {hit_entity['y']})!{crit_txt} "
                f"(ระยะ {hit_dist} ก้าว, ดาเมจ {dmg}, +{kill_exp} EXP | ดรอป {dropped['name']})"
            )
            if level_msg:
                hit_msg = f"{hit_msg} | {level_msg}"

            is_first_blood = False
            if not room.match_state.get("first_blood"):
                room.match_state["first_blood"] = username
                is_first_blood = True

            death_sfx = pick_death_scream_sfx()
            emit("spatial_event", {
                "type": "player_downed",
                "room_id": room.id,
                "victim": target_uname,
                "victim_team": hit_entity.get("team"),
                "attacker": username,
                "is_first_blood": is_first_blood,
                "x": hit_entity["x"],
                "y": hit_entity["y"],
                "sfx": hit_sfx,
                "death_sfx": death_sfx,
                "msg": f"ทหาร {target_uname} ({hit_entity.get('team_name', '')}) ถูก {username} ยิงล้มลงที่พิกัด ({hit_entity['x']}, {hit_entity['y']})! (เพื่อนร่วมทีมสามารถเดินไปกด Enter ที่พิกัดนั้นเพื่อชุบชีวิตได้)"
            }, to=room_channel)

            victim_sid = get_room_user_sid(room.id, target_uname)
            if victim_sid:
                socketio.emit("victim_downed", {
                    "room_id": room.id,
                    "attacker": username,
                    "x": hit_entity["x"],
                    "y": hit_entity["y"],
                    "damage": dmg,
                    "death_sfx": death_sfx,
                }, to=victim_sid)

            # ตรวจสอบทันทีว่าทีมตรงข้ามตายหมดทุกคนหรือยัง
            w_team_hit, victory_msg = handle_victory_if_any(p["map"], room_id=room.id)
            if victory_msg:
                hit_msg = f"{hit_msg} | {victory_msg}"
            elif not w_team_hit:
                check_hq_radio_after_down(room, hit_entity.get("team"), is_first_blood=is_first_blood, killer_username=username)
        else:
            emit_caster_to_spectators(room, "firefight", delay_ms=250)
            leveled_up, level_msg = award_player_exp(p, hit_exp)
            hit_msg = f"ยิงโดน {target_uname}{crit_txt} ระยะ {hit_dist} ก้าว ดาเมจ {dmg}! (เหลือ HP {hit_entity['hp']}/{hit_entity['max_hp']}, +{hit_exp} EXP)"
            if level_msg:
                hit_msg = f"{hit_msg} | {level_msg}"
            emit("spatial_event", {
                "type": "player_damaged",
                "room_id": room.id,
                "victim": target_uname,
                "attacker": username,
                "damage": dmg,
                "hp": hit_entity["hp"],
                "max_hp": hit_entity["max_hp"],
                "x": hit_entity["x"],
                "y": hit_entity["y"],
                "sfx": hit_sfx,
            }, to=room_channel)

            victim_sid = get_room_user_sid(room.id, target_uname)
            if victim_sid:
                socketio.emit("victim_damaged", {
                    "room_id": room.id,
                    "attacker": username,
                    "damage": dmg,
                    "hp": hit_entity["hp"],
                    "max_hp": hit_entity["max_hp"],
                    "x": hit_entity["x"],
                    "y": hit_entity["y"]
                }, to=victim_sid)

    emit("fire_result", {
        "fired": True,
        "current_slot": p["current_slot"],
        "slot_data": w,
        "fire_sfx": fire_sfx,
        "hit_sfx": hit_sfx if hit_entity else "",
        "rico_sfx": rico_sfx if wall_hit else "",
        "wall_hit": wall_hit,
        "wall_x": wall_x,
        "wall_y": wall_y,
        "wall_dist": wall_dist,
        "travel_delay_ms": travel_delay_ms,
        "hit_msg": hit_msg,
        "leveled_up": leveled_up,
        "level": p["level"],
        "exp": p["exp"],
        "max_exp": p["max_exp"],
        "hp": p["hp"],
        "max_hp": p["max_hp"],
        "is_held": is_held
    })

    broadcast_world_sync(room_id=room.id)


@socketio.on("equip_armory_weapon")
def on_equip_armory_weapon(data):
    emit("weapon_state", {
        "sfx": "error_beep.ogg",
        "msg": "ระบบคลังแสงอาวุธถูกนำออกแล้ว กรุณาเดินเก็บปืน กระสุน และถุงเลือดตามพื้นในสมรภูมิ"
    })


@socketio.on("resupply_all")
def on_resupply_all(data=None):
    emit("weapon_state", {
        "sfx": "error_beep.ogg",
        "msg": "ระบบคลังแสงอาวุธถูกนำออกแล้ว กรุณาเดินเก็บปืน กระสุน และถุงเลือดตามพื้นในสมรภูมิ"
    })


@socketio.on("send_chat")
def on_send_chat(data):
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not p or not room:
        return
    username = p["username"]
    room_channel = f"room_{room.id}"
    raw_msg = str(data.get("message", "")).strip()
    if not raw_msg:
        return
    channel = str(data.get("channel", "team")).strip().lower()
    if channel not in ("global", "map", "team"):
        channel = "team"

    # รองรับการพิมพ์นำหน้าด้วย /all /โลก /map /พื้นที่ /team /ทีม เพื่อสลับช่องทางอัตโนมัติ
    if raw_msg.startswith("/all ") or raw_msg.startswith("/โลก "):
        channel = "global"
        raw_msg = raw_msg.split(" ", 1)[1].strip()
    elif raw_msg.startswith("/map ") or raw_msg.startswith("/พื้นที่ "):
        channel = "map"
        raw_msg = raw_msg.split(" ", 1)[1].strip()
    elif raw_msg.startswith("/team ") or raw_msg.startswith("/ทีม "):
        channel = "team"
        raw_msg = raw_msg.split(" ", 1)[1].strip()

    msg = sanitize_chat_text(raw_msg, max_len=200)
    if not msg:
        return

    # ป้องกันสแปมข้อความแชท (สูงสุด 6 ข้อความต่อ 4 วินาทีต่อผู้เล่น)
    now_chat = time.time()
    recent_ts = [ts for ts in p.get("_chat_ts", []) if now_chat - ts < 4.0]
    if len(recent_ts) >= 6:
        p["_chat_ts"] = recent_ts
        return
    recent_ts.append(now_chat)
    p["_chat_ts"] = recent_ts

    if p.get("is_spectator") and channel == "team":
        channel = "map"

    user_map = p.get("map", getattr(room, "map_name", "mission_base.txt"))
    user_team = p.get("team", "alpha")
    if channel == "team":
        sfx = "chat_team.ogg"
    elif channel == "map":
        sfx = "chat_map.ogg"
    else:
        sfx = "chat.ogg"

    # จัดรูปแบบข้อความตามที่กำหนด:
    # team saygar: สู้ๆ
    # โลก pat: สวัสดีทุกคน
    # พื้นที่ ผู้กอง: รวมพล
    if channel == "team":
        formatted = f"team {username}: {msg[:200]}"
    elif channel == "global":
        formatted = f"โลก {username}: {msg[:200]}"
    elif channel == "map":
        formatted = f"พื้นที่ {username}: {msg[:200]}"
    else:
        formatted = f"ระบบ: {msg[:200]}"

    # บันทึกลงประวัติแชทของห้อง
    entry = room.add_chat_message(
        sender=username,
        channel=channel,
        message=msg[:200],
        team=user_team,
        map_name=user_map,
        audio_sfx=sfx
    )

    payload = {
        "id": entry["id"],
        "room_id": room.id,
        "room_name": room.name,
        "channel": channel,
        "team": user_team,
        "map": user_map,
        "sender_user": username,
        "sender": username,
        "formatted": formatted,
        "message": msg[:200],
        "time": entry["time"],
        "sfx": sfx,
        "x": p["x"],
        "y": p["y"]
    }

    # ส่งตามสิทธิ์ของช่องอย่างเคร่งครัด:
    # 1. โลก (global): ส่งให้ผู้เล่นที่ออนไลน์อยู่ทั้งเกมส์ (ทุกห้อง / ทุกแม็ป)
    # 2. พื้นที่ (map): ส่งให้ผู้เล่นทุกคนที่อยู่ในห้องและแผนที่เดียวกัน
    # 3. ทีม (team): ส่งให้เฉพาะเพื่อนร่วมทีมเดียวกันในห้องเดียวกัน (ทหาร alpha และ ผู้ก่อการร้าย bravo แยกกันเด็ดขาด)
    sender_sid = getattr(request, "sid", None) if has_request_context() else None

    if channel == "global":
        socketio.emit("chat_broadcast", payload)
    elif channel == "map":
        target_sids = set()
        if sender_sid:
            target_sids.add(sender_sid)
        for uname, pl in list(room.players.items()):
            if pl.get("is_bot"):
                continue
            if pl.get("map") == user_map:
                sid = get_room_user_sid(room.id, uname)
                if sid:
                    target_sids.add(sid)
        with STATE_LOCK:
            for sid, s_rid in list(SID_TO_ROOM.items()):
                if s_rid == room.id:
                    s_user = SID_TO_USER.get(sid)
                    pl = room.players.get(s_user) if s_user else None
                    if pl and pl.get("map") == user_map:
                        target_sids.add(sid)
        for sid in target_sids:
            emit("chat_broadcast", payload, to=sid)
    elif channel == "team":
        target_sids = set()
        if sender_sid and not p.get("is_spectator"):
            target_sids.add(sender_sid)
        for uname, pl in list(room.players.items()):
            if pl.get("is_bot") or pl.get("is_spectator"):
                continue
            if pl.get("team") == user_team:
                sid = get_room_user_sid(room.id, uname)
                if sid:
                    target_sids.add(sid)
        with STATE_LOCK:
            for sid, s_rid in list(SID_TO_ROOM.items()):
                if s_rid == room.id:
                    s_user = SID_TO_USER.get(sid)
                    pl = room.players.get(s_user) if s_user else None
                    if pl and not pl.get("is_spectator") and pl.get("team") == user_team:
                        target_sids.add(sid)
        for sid in target_sids:
            emit("chat_broadcast", payload, to=sid)


# ==========================================================
# 5.5 ระบบ Real-Time Voice Chat (24,000 Hz PCM Stream — พัฒนาจากสถาปัตยกรรม ff_projects)
#     รองรับ 2 ช่อง: team (ส่งเฉพาะเพื่อนร่วมทีม ปลอดภัยไม่รั่ว), map (เสียง 3 มิติทั้งห้อง)
# ==========================================================
_VOICE_RECIPIENTS_CACHE = {}
_VOICE_CACHE_TTL_SEC = 3.0


def _normalize_voice_channel(raw_ch):
    ch = str(raw_ch or "team").strip().lower()
    return ch if ch in ("team", "map") else "team"


def _resolve_voice_targets(room, sender_username, sender_team, sender_sid, channel, stream_id=None, force_refresh=False):
    """
    กำหนดปลายทางที่ควรได้รับแพ็กเก็ตเสียงอย่างแม่นยำและแคชต่อ stream_id:
    - map:  ส่งให้ทุกคนในห้อง/แผนที่เดียวกัน (รวมผู้ชม)
    - team: ส่งเฉพาะ SID ของสมาชิกฝ่ายเดียวกันในห้องนั้นเท่านั้น (ไม่ส่งให้ฝ่ายตรงข้าม!)
    """
    if channel == "map":
        return ("room", f"room_{room.id}")

    now = time.time()
    if stream_id and not force_refresh:
        cached = _VOICE_RECIPIENTS_CACHE.get(stream_id)
        if cached and (now - cached[1]) < _VOICE_CACHE_TTL_SEC:
            return ("sids", cached[0])

    target_sids = []
    seen = set()
    for uname, member in list(room.players.items()):
        if not member or uname == sender_username:
            continue
        if member.get("is_bot") or member.get("is_spectator"):
            continue
        if member.get("team") != sender_team:
            continue
        sid = get_room_user_sid(room.id, uname) or USER_TO_SID.get(uname)
        if sid and sid != sender_sid and sid not in seen:
            seen.add(sid)
            target_sids.append(sid)

    if stream_id:
        _VOICE_RECIPIENTS_CACHE[stream_id] = (target_sids, now)
        if len(_VOICE_RECIPIENTS_CACHE) > 512:
            cutoff = now - 60.0
            for k in [key for key, val in list(_VOICE_RECIPIENTS_CACHE.items()) if val[1] < cutoff]:
                _VOICE_RECIPIENTS_CACHE.pop(k, None)
    return ("sids", target_sids)


def _emit_voice_packet(event_name, payload, mode, target):
    if mode == "room" and target:
        emit(event_name, payload, to=target, include_self=False)
    elif mode == "sids" and target:
        for sid in target:
            emit(event_name, payload, to=sid)


@socketio.on("voice_stream_start")
def on_voice_stream_start(data):
    data = data or {}
    room, p = resolve_room_and_player(data)
    if not p or not room:
        return
    stream_id = data.get("stream_id")
    if not stream_id:
        return
    username = p["username"]
    team_id = p.get("team", "alpha")
    channel = _normalize_voice_channel(data.get("channel", "team"))
    if p.get("is_spectator") and channel == "team":
        channel = "map"
    payload = {
        "room_id": room.id,
        "stream_id": stream_id,
        "sender": username,
        "sender_sid": request.sid,
        "team": team_id,
        "channel": channel,
        "x": data.get("x", p.get("x", 50)),
        "y": data.get("y", p.get("y", 16)),
    }
    mode, target = _resolve_voice_targets(room, username, team_id, request.sid, channel, stream_id=stream_id, force_refresh=True)
    _emit_voice_packet("voice_stream_start", payload, mode, target)


@socketio.on("voice_stream_chunk")
def on_voice_stream_chunk(data):
    data = data or {}
    room, p = resolve_room_and_player(data)
    if not p or not room:
        return
    stream_id = data.get("stream_id")
    chunk = data.get("chunk")
    if not stream_id or not chunk:
        return
    username = p["username"]
    team_id = p.get("team", "alpha")
    channel = _normalize_voice_channel(data.get("channel", "team"))
    if p.get("is_spectator") and channel == "team":
        channel = "map"
    payload = {
        "room_id": room.id,
        "stream_id": stream_id,
        "sender": username,
        "sender_sid": request.sid,
        "team": team_id,
        "channel": channel,
        "chunk": chunk,
        "x": data.get("x", p.get("x", 50)),
        "y": data.get("y", p.get("y", 16)),
    }
    mode, target = _resolve_voice_targets(room, username, team_id, request.sid, channel, stream_id=stream_id, force_refresh=False)
    _emit_voice_packet("voice_stream_chunk", payload, mode, target)


@socketio.on("voice_stream_stop")
def on_voice_stream_stop(data):
    data = data or {}
    room, p = resolve_room_and_player(data)
    if not p or not room:
        return
    stream_id = data.get("stream_id")
    if not stream_id:
        return
    username = p["username"]
    team_id = p.get("team", "alpha")
    channel = _normalize_voice_channel(data.get("channel", "team"))
    if p.get("is_spectator") and channel == "team":
        channel = "map"
    payload = {
        "room_id": room.id,
        "stream_id": stream_id,
        "sender": username,
        "sender_sid": request.sid,
        "team": team_id,
        "channel": channel,
    }
    mode, target = _resolve_voice_targets(room, username, team_id, request.sid, channel, stream_id=stream_id, force_refresh=False)
    _VOICE_RECIPIENTS_CACHE.pop(stream_id, None)
    _emit_voice_packet("voice_stream_stop", payload, mode, target)


# ==========================================================
# 6. ระบบ AI Bot ยุทธวิธีอัจฉริยะและเป็นธรรมชาติ
# ==========================================================
def is_tile_occupied_by_other(room, nx, ny, exclude_username):
    """ตรวจสอบว่ามีผู้เล่นหรือบอทอื่นที่ยังมีชีวิตยืนอยู่ที่พิกัด (nx, ny) หรือไม่ เพื่อป้องกันการยืนทับซ้อนกัน"""
    if not room or not getattr(room, "players", None):
        return False
    for p in list(room.players.values()):
        if p.get("username") != exclude_username and p.get("alive", True) and p.get("hp", 0) > 0:
            if p.get("x") == nx and p.get("y") == ny:
                return True
    return False


def step_bot_towards(bot, target_x, target_y, room=None):
    """ให้บอทก้าวเดินเข้าหาพิกัดเป้าหมาย 1 ช่องโดยใช้เส้นทางที่สั้นที่สุด (A*) และหลีกเลี่ยงกำแพงและการเดินทับซ้อนกัน"""
    if bot["x"] == target_x and bot["y"] == target_y:
        # หากยืนอยู่ทับจุดเดียวกับเป้าหมาย ให้ก้าวฉากออกมา 1 ช่องที่ไม่ชนกำแพงและไม่มีคนยืนอยู่
        for ang, (dx, dy) in [(0, (0, 1)), (90, (1, 0)), (180, (0, -1)), (270, (-1, 0))]:
            nx, ny = bot["x"] + dx, bot["y"] + dy
            tile = get_tile(bot["map"], nx, ny, 0)
            if tile and tile.get("where") != "wall" and not is_tile_occupied_by_other(room, nx, ny, bot["username"]):
                bot["x"] = nx
                bot["y"] = ny
                bot["angle"] = ang
                return True
        return False

    step_info = find_next_step_bfs(bot["map"], bot["x"], bot["y"], target_x, target_y)
    if not step_info:
        return False
    nx, ny, ang = step_info
    tile = get_tile(bot["map"], nx, ny, 0)
    if not tile or tile.get("where") == "wall":
        return False

    # ตรวจสอบว่ามีผู้เล่นหรือบอทอื่นยืนขวางช่องเป้าหมาย (nx, ny) อยู่หรือไม่ เพื่อป้องกันการรวมกลุ่มยืนทับกัน
    if is_tile_occupied_by_other(room, nx, ny, bot["username"]):
        alt_found = False
        side_angles = [(ang - 90) % 360, (ang + 90) % 360]
        random.shuffle(side_angles)
        for sang in side_angles:
            sdx, sdy = get_direction_delta(sang)
            alt_x, alt_y = bot["x"] + sdx, bot["y"] + sdy
            alt_tile = get_tile(bot["map"], alt_x, alt_y, 0)
            if alt_tile and alt_tile.get("where") != "wall" and not is_tile_occupied_by_other(room, alt_x, alt_y, bot["username"]):
                nx, ny, ang = alt_x, alt_y, sang
                tile = alt_tile
                alt_found = True
                break
        if not alt_found:
            return False

    bot["x"] = nx
    bot["y"] = ny
    bot["angle"] = ang
    bot["last_move_time"] = time.time()
    step_sfx = resolve_step_sound(tile.get("sfx", "concrete.ogg"))
    room_channel = f"room_{bot.get('room_id', 'default')}"
    socketio.emit("spatial_event", {
        "type": "footstep",
        "actor": bot["username"],
        "x": bot["x"],
        "y": bot["y"],
        "sfx": step_sfx,
    }, to=room_channel)
    if room is not None:
        record_sensory_event(room, bot["username"], bot.get("team", ""), bot["x"], bot["y"], "footstep")
    return True


def step_bot_tactical_strafe(bot, threat_x, threat_y, room=None):
    """ให้บอทก้าวฉากหลบวิถีกระสุนหรือถอยหาที่กำบังอย่างเป็นธรรมชาติ โดยไม่เดินชนหรือทับคนอื่น"""
    candidates = []
    for ang, (dx, dy) in [(0, (0, 1)), (90, (1, 0)), (180, (0, -1)), (270, (-1, 0))]:
        nx, ny = bot["x"] + dx, bot["y"] + dy
        tile = get_tile(bot["map"], nx, ny, 0)
        if not tile or tile.get("where") == "wall":
            continue
        if is_tile_occupied_by_other(room, nx, ny, bot["username"]):
            continue
        not_aligned = (nx != threat_x and ny != threat_y)
        dist_from_threat = abs(nx - threat_x) + abs(ny - threat_y)
        score = (20 if not_aligned else 0) + min(12, dist_from_threat) + random.uniform(0, 4)
        candidates.append((score, nx, ny, ang, tile))

    if not candidates:
        return False
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, nx, ny, ang, tile = candidates[0]
    bot["x"] = nx
    bot["y"] = ny
    bot["angle"] = ang
    bot["last_move_time"] = time.time()
    step_sfx = resolve_step_sound(tile.get("sfx", "concrete.ogg"))
    room_channel = f"room_{bot.get('room_id', 'default')}"
    socketio.emit("spatial_event", {
        "type": "footstep",
        "actor": bot["username"],
        "x": bot["x"],
        "y": bot["y"],
        "sfx": step_sfx,
    }, to=room_channel)
    if room is not None:
        record_sensory_event(room, bot["username"], bot.get("team", ""), bot["x"], bot["y"], "footstep")
    return True


def bot_try_pickup_ground_item(bot, room=None):
    """บอทสำรวจและเก็บอาวุธ แม็กกาซีน หรือถุงเลือดที่ตกอยู่บนพื้นในช่องที่ยืนอยู่"""
    if room:
        items_here = room.get_active_ground_items(bot["x"], bot["y"])
    else:
        items_here = get_active_ground_items(bot["x"], bot["y"])
    if not items_here:
        return False

    room_channel = f"room_{bot.get('room_id', 'default')}"
    bot_lvl = bot.get("level", 1)
    for item in items_here:
        if item["type"] == "weapon":
            wid = item["weapon_id"]
            cfg = get_weapon_config(wid)
            req_lvl = cfg.get("lvl", 1)
            if req_lvl > bot_lvl:
                continue
            empty_slot_key = next((k for k in ["3", "4", "5", "6"] if bot["slots"][k].get("empty")), None)
            if empty_slot_key:
                new_s = build_populated_slot(
                    int(empty_slot_key),
                    wid,
                    chamber_ammo=item.get("chamber_ammo", cfg["max_ammo"]),
                    reserve_ammo=item.get("reserve_ammo", cfg["max_ammo"] * 2),
                )
                bot["slots"][empty_slot_key] = new_s
                bot["current_slot"] = empty_slot_key
                item["active"] = False
                if item.get("is_world_spawn"):
                    item["respawn_at"] = time.time() + 45.0
                socketio.emit("spatial_event", {
                    "type": "pickup",
                    "actor": bot["username"],
                    "x": bot["x"],
                    "y": bot["y"],
                    "sfx": new_s["draw_sfx"],
                }, to=room_channel)
                if room and int(req_lvl or 1) >= 4 and room.status == "playing":
                    emit_caster_to_spectators(room, "high_tier_loot", delay_ms=250)
                return True
        elif item["type"] == "magazine":
            btype = item["bullet_type"]
            for k in ["2", "3", "4", "5", "6"]:
                s = bot["slots"].get(k, {})
                if not s.get("empty") and s.get("requires_ammo") and s.get("bullet_type") == btype:
                    s["reserve_ammo"] += int(item["total_rounds"])
                    item["active"] = False
                    if item.get("is_world_spawn"):
                        item["respawn_at"] = time.time() + 35.0
                    socketio.emit("spatial_event", {
                        "type": "pickup_ammo",
                        "actor": bot["username"],
                        "x": bot["x"],
                        "y": bot["y"],
                        "sfx": "getbullet.ogg",
                    }, to=room_channel)
                    return True
        elif item["type"] == "blood_bag":
            if int(bot.get("blood_bags", 0) or 0) < 4:
                bot["blood_bags"] = int(bot.get("blood_bags", 0) or 0) + 1
                item["active"] = False
                if item.get("is_world_spawn"):
                    item["respawn_at"] = time.time() + 40.0
                socketio.emit("spatial_event", {
                    "type": "pickup_blood_bag",
                    "actor": bot["username"],
                    "x": bot["x"],
                    "y": bot["y"],
                    "sfx": "get.ogg",
                }, to=room_channel)
                return True
    return False


def bot_select_best_weapon(bot, target_dist=12):
    """ให้บอทเลือกสลับใช้อาวุธในสล็อตที่เลเวลบอทถึงเกณฑ์แล้วและเหมาะสมกับระยะศัตรู"""
    best_slot = "1"
    best_score = -1
    bot_lvl = bot.get("level", 1)
    for k in ["2", "3", "4", "5", "6", "1"]:
        s = bot["slots"].get(k)
        if not s or s.get("empty"):
            continue
        if s.get("lvl", 1) > bot_lvl:
            continue
        if s.get("requires_ammo") and s.get("chamber_ammo", 0) <= 0 and s.get("reserve_ammo", 0) <= 0:
            continue
        w_range = s.get("range", 2)
        in_range_bonus = 250 if w_range >= target_dist else -100
        ammo_ready_bonus = 80 if (not s.get("requires_ammo") or s.get("chamber_ammo", 0) > 0) else 0
        score = s.get("atk", 50) + in_range_bonus + ammo_ready_bonus
        if score > best_score:
            best_score = score
            best_slot = k
    bot["current_slot"] = best_slot
    return bot["slots"][best_slot]


def _start_bot_reload(bot, w, now, room=None):
    """สั่งให้บอทบรรจุกระสุนปืนพร้อมส่งเสียงรีโหลด 3 มิติ (reload.ogg) ให้ผู้เล่นรอบข้างได้ยินอย่างสมจริง"""
    reload_sec = max(1.6, min(3.5, w.get("reload_ms", 2200) / 1000.0))
    bot["is_reloading"] = True
    bot["reload_end_time"] = now + reload_sec
    bot["aiming_at"] = None
    bot["burst_shots"] = 0
    room_channel = f"room_{bot.get('room_id', 'default')}"
    socketio.emit("spatial_event", {
        "type": "reload",
        "actor": bot["username"],
        "x": bot["x"],
        "y": bot["y"],
        "sfx": w.get("reload_sfx", "reload.ogg"),
    }, to=room_channel)
    if room is not None:
        record_sensory_event(room, bot["username"], bot.get("team", ""), bot["x"], bot["y"], "reload")


def _emit_bot_spatial(room, payload):
    socketio.emit("spatial_event", payload, to=f"room_{room.id}")


def _emit_bot_team_radio(room, bot, msg: str):
    """ส่งข้อความวิทยุทีมสั้นๆ ของบอทให้เฉพาะเพื่อนร่วมทีมเดียวกันในห้องนั้น (แยกทีมทหาร/ผู้ก่อการร้าย 100%)"""
    if not room or not bot or not msg:
        return
    team = bot.get("team")
    if team not in ("alpha", "bravo"):
        return
    uname = bot["username"]
    entry = room.add_chat_message(
        sender=uname,
        channel="team",
        message=msg[:200],
        team=team,
        map_name=bot.get("map", getattr(room, "map_name", "mission_base.txt")),
        audio_sfx="chat_team.ogg",
    )
    payload = {
        "id": entry["id"],
        "room_id": room.id,
        "room_name": room.name,
        "channel": "team",
        "team": team,
        "map": bot.get("map", getattr(room, "map_name", "mission_base.txt")),
        "sender_user": uname,
        "sender": uname,
        "formatted": f"team {uname}: {msg[:200]}",
        "message": msg[:200],
        "time": entry["time"],
        "sfx": "chat_team.ogg",
        "x": bot.get("x", 50),
        "y": bot.get("y", 50),
    }
    target_sids = set()
    for m_name, pl in list(room.players.items()):
        if pl.get("is_bot") or pl.get("is_spectator"):
            continue
        if pl.get("team") == team:
            sid = get_room_user_sid(room.id, m_name)
            if sid:
                target_sids.add(sid)
    with STATE_LOCK:
        for sid, s_rid in list(SID_TO_ROOM.items()):
            if s_rid == room.id:
                s_user = SID_TO_USER.get(sid)
                pl = room.players.get(s_user) if s_user else None
                if pl and not pl.get("is_bot") and not pl.get("is_spectator") and pl.get("team") == team:
                    target_sids.add(sid)
    for sid in target_sids:
        socketio.emit("chat_broadcast", payload, to=sid)


def emit_hq_radio_to_team(room, team_id: str, event: str, delay_ms: int = 0):
    """
    ส่งเสียงวิทยุศูนย์บัญชาการเฉพาะผู้เล่นคนจริงในทีมที่กำหนด (แยกฝั่งทหาร/ผู้ก่อการร้าย 100%)
    เล่นที่ความดัง 25% (HQ_RADIO_VOLUME = 0.25) และคุมคูลดาวน์ไม่ให้พูดซ้อน
    """
    if not room or room.id in ("command_hq", "default") or team_id not in ("alpha", "bravo"):
        return False
    if not can_trigger_hq_radio(room, team_id, event):
        return False
    clip = pick_hq_radio_clip(team_id, event, sounds_dir=SOUNDS_DIR)
    if not clip:
        return False

    payload = {
        "room_id": room.id,
        "team": team_id,
        "event": event,
        "clip_id": clip["clip_id"],
        "sfx": clip["sfx"],
        "text": clip["text"],
        "vol": HQ_RADIO_VOLUME,
        "delay_ms": max(0, int(delay_ms or 0)),
        "available": bool(clip.get("available", False)),
    }

    target_sids = set()
    # รับประกันว่าผู้กดออกคำสั่งเอง (request.sid) หากอยู่ทีมเดียวกันจะได้รับเสียงวิทยุด้วย 100%
    if has_request_context() and getattr(request, "sid", None):
        caller_sid = request.sid
        caller_u = SID_TO_USER.get(caller_sid)
        caller_pl = room.players.get(caller_u) if caller_u else None
        if caller_pl and not caller_pl.get("is_spectator") and caller_pl.get("team") == team_id:
            target_sids.add(caller_sid)
    for m_name, pl in list(room.players.items()):
        if pl.get("is_bot") or pl.get("is_spectator"):
            continue
        if pl.get("team") == team_id:
            sid = get_room_user_sid(room.id, m_name)
            if sid:
                target_sids.add(sid)
    with STATE_LOCK:
        for sid, s_rid in list(SID_TO_ROOM.items()):
            if s_rid == room.id:
                s_user = SID_TO_USER.get(sid)
                pl = room.players.get(s_user) if s_user else None
                if pl and not pl.get("is_bot") and not pl.get("is_spectator") and pl.get("team") == team_id:
                    target_sids.add(sid)

    for sid in target_sids:
        try:
            socketio.emit("hq_radio_voice", payload, to=sid)
        except Exception:
            pass
    return bool(target_sids)


def emit_hq_radio_to_player(room, target_player: dict, event: str, delay_ms: int = 0):
    """
    ส่งเสียงวิทยุศูนย์บัญชาการเฉพาะผู้เล่นคนใดคนหนึ่งโดยตรง (เช่น เตือนเฉพาะคนที่กำลังถูกฝ่ายตรงข้ามแทรค!)
    ความดัง 25% (HQ_RADIO_VOLUME = 0.25) พร้อมคูลดาวน์รายบุคคล
    """
    if not room or not target_player or room.id in ("command_hq", "default"):
        return False
    if target_player.get("is_bot") or target_player.get("is_spectator"):
        return False
    team_id = target_player.get("team")
    uname = target_player.get("username")
    if team_id not in ("alpha", "bravo") or not uname:
        return False
    if not can_trigger_hq_radio_for_player(room, uname, event):
        return False
    clip = pick_hq_radio_clip(team_id, event, sounds_dir=SOUNDS_DIR)
    if not clip:
        return False

    payload = {
        "room_id": room.id,
        "team": team_id,
        "target_username": uname,
        "event": event,
        "clip_id": clip["clip_id"],
        "sfx": clip["sfx"],
        "text": clip["text"],
        "vol": HQ_RADIO_VOLUME,
        "delay_ms": max(0, int(delay_ms or 0)),
        "available": bool(clip.get("available", False)),
    }

    target_sids = set()
    sid = get_room_user_sid(room.id, uname)
    if sid:
        target_sids.add(sid)
    with STATE_LOCK:
        for s_id, s_rid in list(SID_TO_ROOM.items()):
            if s_rid == room.id and SID_TO_USER.get(s_id) == uname:
                target_sids.add(s_id)

    for s_id in target_sids:
        try:
            socketio.emit("hq_radio_voice", payload, to=s_id)
        except Exception:
            pass
    return bool(target_sids)


@socketio.on("track_target")
def on_track_target(data=None):
    """เมื่อผู้เล่นแทรคเป้าหมายที่เป็นผู้เล่นฝ่ายตรงข้าม ให้ส่งเสียงวิทยุเตือนเฉพาะเป้าหมายคนนั้น (คูลดาวน์ 25 วิ)"""
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not room or not p or room.id in ("command_hq", "default") or room.status != "playing":
        return
    if is_round_locked(room) or p.get("is_spectator") or not p.get("alive", True):
        return
    target_name = str(data.get("target_username") or "").strip()
    if not target_name or target_name == p["username"]:
        return
    target_p = room.players.get(target_name)
    if not target_p or target_p.get("is_bot") or target_p.get("is_spectator"):
        return
    if not target_p.get("alive", True) or target_p.get("hp", 0) <= 0:
        return
    if target_p.get("team") not in ("alpha", "bravo") or target_p.get("team") == p.get("team"):
        return
    emit_hq_radio_to_player(room, target_p, "being_tracked", delay_ms=250)


def _emit_team_order_update_to_team(room, team_id: str, order_info: dict, msg: str, ai_count: int = 0, human_count: int = 0):
    """ส่งข้อมูลอัปเดตคำสั่งทีมเฉพาะผู้เล่นคนจริงในทีมเดียวกัน (ห้ามรั่วข้ามฝั่ง)"""
    payload = {
        "room_id": room.id,
        "team": team_id,
        "order_info": order_info,
        "ai_count": ai_count,
        "human_count": human_count,
        "msg": msg,
    }
    target_sids = set()
    # รับประกันว่าผู้กดออกคำสั่งเอง (request.sid) หากอยู่ทีมเดียวกันจะได้รับเสียงวิทยุด้วย 100%
    if has_request_context() and getattr(request, "sid", None):
        caller_sid = request.sid
        caller_u = SID_TO_USER.get(caller_sid)
        caller_pl = room.players.get(caller_u) if caller_u else None
        if caller_pl and not caller_pl.get("is_spectator") and caller_pl.get("team") == team_id:
            target_sids.add(caller_sid)
    for m_name, pl in list(room.players.items()):
        if pl.get("is_bot") or pl.get("is_spectator"):
            continue
        if pl.get("team") == team_id:
            sid = get_room_user_sid(room.id, m_name)
            if sid:
                target_sids.add(sid)
    with STATE_LOCK:
        for s_id, s_rid in list(SID_TO_ROOM.items()):
            if s_rid == room.id:
                s_user = SID_TO_USER.get(s_id)
                pl = room.players.get(s_user) if s_user else None
                if pl and not pl.get("is_bot") and not pl.get("is_spectator") and pl.get("team") == team_id:
                    target_sids.add(s_id)
    for s_id in target_sids:
        try:
            socketio.emit("team_order_updated", payload, to=s_id)
        except Exception:
            pass


@socketio.on("team_quick_order")
def on_team_quick_order(data=None):
    """
    ระบบคำสั่งด่วนยุทธวิธีของทีม (กด B ระหว่างรบ — 6 คำสั่ง):
    - ผู้เล่นคนจริงทุกคนในทีมเดียวกัน: ได้รับเสียงวิทยุศูนย์บัญชาการ (25%) + ข้อความแจ้งเตือนแผนทีม (ไม่ยึดการควบคุมคนจริงเด็ดขาด!)
    - บอทแท้ (is_bot) และผู้เล่นที่หลุดจนโดนบอท AI ควบคุมแทน (bot_takeover): ปฏิบัติตามคำสั่งยุทธวิธีทันที!
    """
    data = data if isinstance(data, dict) else {}
    room, p = resolve_room_and_player(data)
    if not room or not p or room.id in ("command_hq", "default") or room.status != "playing":
        emit("team_order_result", {"success": False, "sfx": "error_beep.ogg", "msg": "ใช้คำสั่งด่วนได้เฉพาะระหว่างกำลังปฏิบัติการในสมรภูมิเท่านั้น"})
        return
    if is_round_locked(room):
        emit_round_lockout(room, p, kind="action")
        return
    if p.get("is_spectator") or p.get("team") not in ("alpha", "bravo"):
        emit("team_order_result", {"success": False, "sfx": "error_beep.ogg", "msg": "ผู้ชมไม่สามารถออกคำสั่งยุทธวิธีได้"})
        return

    my_team = p["team"]
    team_leader = get_team_leader(room, my_team)
    if team_leader and p["username"] != team_leader:
        emit("team_order_result", {
            "success": False,
            "sfx": "error_beep.ogg",
            "msg": f"เฉพาะหัวหน้าฝั่งของคุณ ({team_leader}) เท่านั้นที่สามารถสั่งการบอทด้วยปุ่ม B ได้"
        })
        return
    order_type = str(data.get("order") or "").strip().lower()
    target_name = str(data.get("target_username") or "").strip()

    if order_type not in VALID_TEAM_ORDERS:
        emit("team_order_result", {"success": False, "sfx": "error_beep.ogg", "msg": "คำสั่งด่วนไม่ถูกต้อง"})
        return

    target_p = None
    if order_type == "focus_target":
        target_p = room.players.get(target_name)
        if (
            not target_p
            or target_p.get("is_spectator")
            or target_p.get("team") == my_team
            or not target_p.get("alive", True)
            or target_p.get("hp", 0) <= 0
        ):
            emit("team_order_result", {"success": False, "sfx": "error_beep.ogg", "msg": "ไม่พบเป้าหมายฝ่ายตรงข้ามที่ยังมีชีวิตอยู่"})
            return

    with room.lock:
        ok, res = set_team_order(room, my_team, order_type, p["username"], target_username=target_name)
        if not ok:
            emit("team_order_result", {"success": False, "sfx": "error_beep.ogg", "msg": str(res)})
            return
        order_info = res

        # นับจำนวนบอท/ผู้เล่นที่บอทคุมแทน กับจำนวนคนจริงในทีม (เพื่อแจ้งสถานะได้ชัดเจน)
        ai_units = [
            pl for pl in room.players.values()
            if pl.get("team") == my_team
            and not pl.get("is_spectator")
            and pl.get("alive", True)
            and (pl.get("is_bot") or pl.get("bot_takeover"))
        ]
        human_units = [
            pl for pl in room.players.values()
            if pl.get("team") == my_team
            and not pl.get("is_spectator")
            and (not pl.get("is_bot"))
            and (not pl.get("bot_takeover"))
            and pl.get("online", True)
        ]

    ai_cnt = len(ai_units)
    human_cnt = len(human_units)
    order_label = order_info["label"]
    if ai_cnt > 0:
        notice_msg = f"วิทยุคำสั่งทีมจาก {p['username']}: {order_label} (หน่วย AI {ai_cnt} นายรับคำสั่งปฏิบัติการ)"
    else:
        notice_msg = f"วิทยุคำสั่งทีมจาก {p['username']}: {order_label} (แจ้งเตือนเพื่อนร่วมทีมทุกคนแล้ว)"

    # 1. ส่งเสียงวิทยุศูนย์บัญชาการ (ความดัง 25%) เฉพาะเพื่อนร่วมทีมเดียวกันทุกคน (รวมตัวผู้สั่งการเองด้วย)
    radio_ev = TEAM_ORDER_RADIO_EVENT.get(order_type, "order_normal")
    emit_hq_radio_to_team(room, my_team, radio_ev, delay_ms=160)

    # 2. ส่งอัปเดตสถานะแผนทีม + ข้อความสั้นเฉพาะทีมเดียวกัน
    _emit_team_order_update_to_team(room, my_team, order_info, notice_msg, ai_count=ai_cnt, human_count=human_cnt)

    # 3. หากเป็นคำสั่งโจมตีเป้าหมายและเป้าหมายเป็นคนจริง -> แจ้งเตือนวิทยุ being_tracked ให้เป้าหมายระวังตัวด้วย!
    if order_type == "focus_target" and target_p and not target_p.get("is_bot"):
        emit_hq_radio_to_player(room, target_p, "being_tracked", delay_ms=350)

    # 4. เสียงพากย์ Esports รายงานแผนการรบของทีมให้ผู้ชม (Spectators)
    caster_order_map = {
        "rescue": "help_ally",
        "evade": "evade",
        "focus_target": "focus_target",
        "regroup": "regroup",
        "hold": "regroup",
    }
    caster_ord_key = caster_order_map.get(order_type)
    if caster_ord_key:
        emit_caster_to_spectators(room, f"order_{my_team}_{caster_ord_key}", delay_ms=250)

    emit("team_order_result", {
        "success": True,
        "order_info": order_info,
        "ai_count": ai_cnt,
        "human_count": human_cnt,
        "msg": notice_msg,
    })
    broadcast_world_sync(room_id=room.id, force=True)


def emit_caster_to_spectators(room, event_type: str, delay_ms: int = 0) -> bool:
    """ส่งเสียงพากย์สด Esports เฉพาะผู้ชม (Spectators) ในห้องนั้นเท่านั้น (ไม่รบกวนผู้เล่นจริง)"""
    if not room or not event_type:
        return False
    spectator_names = [
        uname for uname, pl in list(room.players.items())
        if pl and pl.get("is_spectator") and pl.get("online", True)
    ]
    if not spectator_names:
        return False
    spectator_sids = []
    for uname in spectator_names:
        sid = get_room_user_sid(room.id, uname)
        if sid:
            spectator_sids.append(sid)
    if not spectator_sids:
        return False
    if not can_trigger_caster(room, event_type):
        return False
    clip = pick_caster_clip(room, event_type, SOUNDS_DIR)
    if not clip:
        return False
    payload = {
        "room_id": room.id,
        "event": event_type,
        "clip_id": clip["clip_id"],
        "sfx": clip["sfx"],
        "text": clip["text"],
        "voice": clip.get("voice", "Puck"),
        "priority": clip["priority"],
        "priority_level": int(clip.get("priority_level", 1) or 1),
        "volume": float(clip.get("volume", CASTER_DEFAULT_VOLUME)),
        "delay_ms": max(0, int(delay_ms or 0)),
    }
    for sid in spectator_sids:
        try:
            socketio.emit("caster_voice", payload, to=sid)
        except Exception:
            pass
    return True


def check_caster_dead_air(room):
    """
    Dead-Air Watchdog: ตรวจสอบห้องที่มีผู้ชมออนไลน์อยู่
    - ช่วงพัก 30 วิระหว่างรอบ: พากย์สรุปสถานการณ์คะแนน 1 ครั้งไม่ให้เงียบเหงา
    - ช่วงกำลังรบ: หากไม่มีเสียงพากย์เกิน 12–15 วินาที ให้วิเคราะห์สถานการณ์จริงในสนามแล้วพากย์เติมทันที
    """
    if not room or room.id in ("command_hq", "default") or room.status != "playing":
        return
    has_spec = any(
        pl and pl.get("is_spectator") and pl.get("online", True)
        for pl in list(room.players.values())
    )
    if not has_spec:
        return

    now = time.time()
    ms = room.match_state or {}

    # 1. ช่วงพักระหว่างรอบ (Intermission 30s) -> พากย์วิเคราะห์ 1 ครั้งช่วงเหลือ 10–22 วินาที
    if ms.get("round_over"):
        if ms.get("match_over"):
            return
        next_at = float(ms.get("next_round_at", 0.0) or 0.0)
        rem = next_at - now
        st = get_caster_room_state(room)
        if not st.get("intermission_spoken") and 10.0 <= rem <= 22.5:
            a_w = int(ms.get("alpha_wins", 0) or 0)
            b_w = int(ms.get("bravo_wins", 0) or 0)
            ev = "intermission_tied" if a_w == b_w else "intermission_lead"
            if emit_caster_to_spectators(room, ev, delay_ms=150):
                st["intermission_spoken"] = True
        return

    # 2. ช่วงกำลังรบ -> เช็คระยะเวลาที่เงียบ (Dead Air)
    silence_sec, target_gap = get_caster_silence_info(room, now)
    if silence_sec < target_gap:
        return

    alpha_alive = [
        m for m in get_team_members(room.players, "alpha")
        if m.get("alive", True) and m.get("hp", 0) > 0
    ]
    bravo_alive = [
        m for m in get_team_members(room.players, "bravo")
        if m.get("alive", True) and m.get("hp", 0) > 0
    ]
    if not alpha_alive or not bravo_alive:
        return

    # คำนวณระยะห่างที่ใกล้ที่สุดระหว่างทั้งสองฝ่าย ณ ตอนนี้
    min_dist = 999
    for a in alpha_alive:
        ax, ay = int(a.get("x", 0)), int(a.get("y", 0))
        for b in bravo_alive:
            d = abs(ax - int(b.get("x", 0))) + abs(ay - int(b.get("y", 0)))
            if d < min_dist:
                min_dist = d

    st = get_caster_room_state(room)
    round_elapsed = max(0.0, now - float(st.get("round_start_ts", now) or now))

    # เลือกเหตุการณ์อ่านเกมให้ตรงกับสภาพสนามจริงที่สุด
    candidates = []
    if min_dist <= 14:
        candidates.append("proximity")
    if round_elapsed <= 22.0 and len(alpha_alive) >= 4 and len(bravo_alive) >= 4:
        candidates.append("early_loot")
    if len(alpha_alive) == len(bravo_alive):
        candidates.append("standoff")
    else:
        candidates.append("hunt_tension")
    # เพิ่มตัวสำรองกรณีตัวหลักติดคูลดาวน์
    for fallback_ev in ("standoff", "hunt_tension", "proximity"):
        if fallback_ev not in candidates:
            candidates.append(fallback_ev)

    for ev in candidates:
        if emit_caster_to_spectators(room, ev, delay_ms=150):
            break


def check_hq_radio_after_down(room, victim_team: str, is_first_blood: bool = False, killer_username: str = ""):
    """ตรวจจำนวนผู้รอดชีวิตหลังมีคนล้ม เพื่อส่งวิทยุศูนย์บัญชาการ + เสียงพากย์ Esports คู่ดูโอให้ผู้ชม"""
    if not room or victim_team not in ("alpha", "bravo") or room.status != "playing":
        return
    if (room.match_state or {}).get("round_over"):
        return
    alpha_alive = sum(1 for m in get_team_members(room.players, "alpha") if m.get("alive", True) and m.get("hp", 0) > 0)
    bravo_alive = sum(1 for m in get_team_members(room.players, "bravo") if m.get("alive", True) and m.get("hp", 0) > 0)
    alive_cnt = alpha_alive if victim_team == "alpha" else bravo_alive
    other_team = "bravo" if victim_team == "alpha" else "alpha"
    if alive_cnt == 1:
        emit_hq_radio_to_team(room, victim_team, "last_man", delay_ms=650)
        emit_hq_radio_to_team(room, other_team, "enemy_last", delay_ms=650)
    elif alive_cnt >= 2:
        emit_hq_radio_to_team(room, victim_team, "ally_down", delay_ms=550)

    is_double_kill = record_killer_for_double_kill(room, killer_username) if killer_username else False
    takedown_ev = "alpha_takedown" if victim_team == "bravo" else "bravo_takedown"

    # เสียงพากย์สด Esports สำหรับผู้ชมตามลำดับความสำคัญ (ถ้าตัวหลักใช้ไปแล้วจะไหลลงมาพากย์ takedown ทันที!)
    spoken = False
    if alpha_alive == 1 and bravo_alive == 1:
        spoken = emit_caster_to_spectators(room, "duel_1v1", delay_ms=600)
    if not spoken and is_double_kill:
        spoken = emit_caster_to_spectators(room, "double_kill", delay_ms=500)
    if not spoken and is_first_blood:
        spoken = emit_caster_to_spectators(room, "first_blood", delay_ms=550)
    if not spoken and alpha_alive == 1 and victim_team == "alpha":
        spoken = emit_caster_to_spectators(room, "alpha_last_man", delay_ms=650)
    if not spoken and bravo_alive == 1 and victim_team == "bravo":
        spoken = emit_caster_to_spectators(room, "bravo_last_man", delay_ms=650)
    if not spoken and alpha_alive - bravo_alive >= 2 and bravo_alive >= 1:
        spoken = emit_caster_to_spectators(room, "alpha_advantage", delay_ms=650)
    if not spoken and bravo_alive - alpha_alive >= 2 and alpha_alive >= 1:
        spoken = emit_caster_to_spectators(room, "bravo_advantage", delay_ms=650)
    if not spoken and alpha_alive >= 1 and bravo_alive >= 1:
        emit_caster_to_spectators(room, takedown_ev, delay_ms=450)


def check_disconnect_bot_takeovers(target_room=None):
    """
    ตรวจสอบผู้เล่นคนจริงที่ขาดการติดต่อเกิน 60 วินาที (BOT_TAKEOVER_SEC) ในห้องที่กำลังแข่งขัน
    เพื่อให้บอท AI เข้ามาควบคุมตัวละครแทนชั่วคราว จนกว่าเจ้าของตัวละครจะเชื่อมต่อกลับเข้ามา
    """
    now = time.time()
    rooms = [target_room] if target_room is not None else ROOM_MANAGER.get_all_rooms()
    lanes = ["west", "center", "east"]
    activated_any = []

    for room in rooms:
        if not room or room.id in ("command_hq", "default") or room.status != "playing":
            continue
        if (room.match_state or {}).get("match_over"):
            continue
        room_changed = False
        events_to_emit = []
        with room.lock:
            for uname, p in list(room.players.items()):
                if p.get("is_bot") or p.get("is_spectator") or p.get("bot_takeover"):
                    continue
                is_online = bool(p.get("online", True))
                disc_at = float(p.get("disconnected_at", 0.0) or 0.0)
                last_seen = float(p.get("last_seen", 0.0) or 0.0)

                should_takeover = False
                if not is_online:
                    ref_ts = disc_at if disc_at > 0 else last_seen
                    if ref_ts > 0 and (now - ref_ts) >= BOT_TAKEOVER_SEC:
                        should_takeover = True
                else:
                    # กรณีสายหลุดแบบเงียบ (ไม่ได้รับ event disconnect และไม่มี heartbeat เกิน 75 วินาที)
                    if last_seen > 0 and (now - last_seen) >= (BOT_TAKEOVER_SEC + 15.0):
                        p["online"] = False
                        p["disconnected_at"] = last_seen
                        should_takeover = True

                if not should_takeover:
                    continue

                p["bot_takeover"] = True
                p["bot_takeover_at"] = now
                p["room_id"] = room.id
                if not p.get("preferred_lane"):
                    p["preferred_lane"] = random.choice(lanes)
                p["burst_shots"] = 0
                p["aiming_at"] = None
                p["next_action_at"] = now + random.uniform(0.3, 0.8)
                t_name = p.get("team_name") or TEAM_INFO.get(p.get("team", "alpha"), {}).get("name", "หน่วยรบพิเศษ")
                msg = (
                    f"ทหาร {uname} ({t_name}) ขาดการติดต่อครบ 1 นาทีแล้ว — "
                    f"บอท AI เข้าควบคุมตัวละครแทนชั่วคราว (เมื่อกลับเข้ามาจะคืนการควบคุมทันที)"
                )
                events_to_emit.append({
                    "type": "bot_takeover_started",
                    "room_id": room.id,
                    "actor": uname,
                    "team": p.get("team"),
                    "team_name": t_name,
                    "x": p.get("x", 50),
                    "y": p.get("y", 50),
                    "sfx": "radio.ogg",
                    "msg": msg,
                })
                activated_any.append((room.id, uname))
                room_changed = True

        for ev in events_to_emit:
            socketio.emit("spatial_event", ev, to=f"room_{room.id}")
        if room_changed:
            broadcast_world_sync(room_id=room.id, force=True)

    return activated_any


def bot_ai_tick_for_room(room):
    if ROOM_MANAGER.get_room(room.id) is None:
        return
    with room.lock:
        _bot_ai_tick_for_room_locked(room)


def _bot_ai_tick_for_room_locked(room):
    now = time.time()
    room_channel = f"room_{room.id}"

    # ตรวจสอบว่าห้องกำลังเล่นอยู่หรือไม่ (ห้องบัญชาการทหาร หรือห้องที่อยู่ในสถานะ waiting สำรวจแผนที่ จะไม่ประมวลผลการต่อสู้ของบอท)
    if room.id == "command_hq" or room.status != "playing":
        return

    # ตรวจสอบผู้เล่นที่ขาดการติดต่อครบ 60 วินาที เพื่อให้บอท AI เข้าควบคุมแทนทันที
    check_disconnect_bot_takeovers(room)

    # หากจบรอบแล้ว ให้หยุดประมวลผลการต่อสู้และการเคลื่อนที่ของบอททันที เพื่อรอเริ่มรอบถัดไป
    if room.match_state.get("round_over"):
        return

    # หากห้องไม่มีผู้เล่นจริงอยู่เลย (ยกเว้นห้องสาธิตบอท 4v4 ที่ยังมีผู้ชมออนไลน์อยู่) ให้หยุดประมวลผล AI ชั่วคราวเพื่อประหยัด CPU
    r_counts = room.get_counts()
    if r_counts["players"] == 0 and not (getattr(room, "is_bot_demo", False) and r_counts["spectators"] > 0):
        return

    bots = [
        p for p in list(room.players.values())
        if (p.get("is_bot") or p.get("bot_takeover"))
        and not p.get("is_spectator")
        and p.get("alive", True)
        and p.get("hp", 0) > 0
    ]
    if not bots:
        return

    ensure_room_ai_state(room)
    if any(not b.get("ai_role") for b in bots):
        assign_bot_roles(room)

    # ในห้องสาธิตบอท 4v4 (is_bot_demo): ให้บอทสลับแผนยุทธวิธีตามสถานการณ์จริงเป็นระยะ เพื่อให้ผู้ชมได้ลุ้นและฟังเสียงพากย์แผนรบ
    if getattr(room, "is_bot_demo", False):
        if not hasattr(room, "_demo_order_ts"):
            room._demo_order_ts = {"alpha": now + 10.0, "bravo": now + 18.0}
        for tid in ("alpha", "bravo"):
            if now >= room._demo_order_ts.get(tid, 0.0):
                members_t = get_team_members(room.players, tid)
                opp_t = "bravo" if tid == "alpha" else "alpha"
                opp_members = get_team_members(room.players, opp_t)
                my_alive = [m for m in members_t if m.get("alive", True) and m.get("hp", 0) > 0]
                my_downed = [m for m in members_t if not m.get("alive", True)]
                opp_alive = [m for m in opp_members if m.get("alive", True) and m.get("hp", 0) > 0]
                chosen_ord = None
                chosen_target = ""
                chosen_caster_key = None
                if len(my_alive) == 1 and len(opp_alive) >= 2:
                    chosen_ord = "evade"
                    chosen_caster_key = "evade"
                elif my_downed and len(my_alive) >= 2:
                    chosen_ord = "rescue"
                    chosen_caster_key = "help_ally"
                elif len(my_alive) >= len(opp_alive) + 1 and len(opp_alive) >= 1:
                    chosen_ord = "focus_target"
                    chosen_target = opp_alive[0].get("username", "")
                    chosen_caster_key = random.choice(["all_out", "focus_target"])
                elif len(my_alive) >= 2 and random.random() < 0.35:
                    if opp_alive and random.random() < 0.5:
                        chosen_ord = "focus_target"
                        chosen_target = random.choice(opp_alive).get("username", "")
                        chosen_caster_key = "all_out"
                    else:
                        chosen_ord = "regroup"
                        chosen_caster_key = "regroup"
                room._demo_order_ts[tid] = now + random.uniform(32.0, 48.0)
                if chosen_ord:
                    ok_d, _ = set_team_order(
                        room, tid, chosen_ord, f"หัวหน้าบอท-{tid}",
                        target_username=chosen_target, bypass_cooldown=True
                    )
                    if ok_d and chosen_caster_key:
                        emit_caster_to_spectators(room, f"order_{tid}_{chosen_caster_key}", delay_ms=250)

    any_action = False
    for bot in bots:
        bot["room_id"] = room.id
        # อัปเดต last_seen เฉพาะบอทแท้เท่านั้น (ห้ามทับ last_seen ของผู้เล่นคนจริงที่ถูกบอทควบคุมแทน เพื่อไม่ให้รบกวนระบบล้างห้องร้าง)
        if bot.get("is_bot"):
            bot["last_seen"] = now

        enemy_team = "bravo" if bot["team"] == "alpha" else "alpha"
        enemies = [
            e for e in get_team_members(room.players, enemy_team)
            if e.get("alive", True) and e.get("hp", 0) > 0 and (e.get("is_bot") or e.get("bot_takeover") or e.get("online", True))
        ]

        # ตรวจสอบการรีโหลดกระสุนของบอทที่กำลังดำเนินการอยู่ (หากยืนโล่งกลางดงกระสุนขณะรีโหลด ให้ถอยเข้าหลังกำบังได้!)
        if bot.get("is_reloading"):
            if now >= bot.get("reload_end_time", 0):
                bot["is_reloading"] = False
                cur_s = bot["slots"].get(bot["current_slot"], bot["slots"]["2"])
                if not cur_s.get("empty") and cur_s.get("requires_ammo"):
                    needed = cur_s["max_ammo"] - cur_s["chamber_ammo"]
                    take = min(needed, cur_s.get("reserve_ammo", 0))
                    cur_s["chamber_ammo"] += take
                    cur_s["reserve_ammo"] = max(0, cur_s.get("reserve_ammo", 0) - take)
                any_action = True
            else:
                if now >= bot.get("next_action_at", 0.0) and enemies:
                    bot["next_action_at"] = now + random.uniform(0.32, 0.55)
                    vis_now, _, _ = update_bot_perception(room, bot, enemies, now)
                    if vis_now:
                        cov = find_cover_tile(room, bot, vis_now, is_tile_occupied_by_other, max_radius=3)
                        if cov and step_bot_towards(bot, cov[0], cov[1], room=room):
                            any_action = True
                continue

        # จังหวะตัดสินใจเฉพาะตัวของบอทแต่ละนาย
        if now < bot.get("next_action_at", 0.0):
            continue
        bot["next_action_at"] = now + random.uniform(0.28, 0.52)

        team_mates = get_team_members(room.players, bot["team"])
        all_downed_mates = [
            m for m in team_mates
            if m["username"] != bot["username"] and not m.get("alive", True)
        ]
        downed_mates = [
            m for m in all_downed_mates
            if (now - m.get("downed_at", 0.0)) >= REVIVE_COOLDOWN_SEC
        ]

        # 1. หากยืนอยู่ทับตำแหน่งเพื่อนร่วมทีมที่นอนหมดสติครบ 1 นาทีแล้ว -> ชุบชีวิตเพื่อนทันที!
        same_tile_downed = [m for m in downed_mates if m["x"] == bot["x"] and m["y"] == bot["y"]]
        if same_tile_downed:
            for mate in same_tile_downed:
                mate["alive"] = True
                mate["downed_at"] = 0.0
                mate["hp"] = int(round(mate["max_hp"] * 0.70))
                r_sid = get_room_user_sid(room.id, mate["username"])
                if r_sid:
                    socketio.emit("victim_revived", {
                        "room_id": room.id,
                        "reviver": bot["username"],
                        "x": bot["x"],
                        "y": bot["y"]
                    }, to=r_sid)
            bot["revives"] = bot.get("revives", 0) + len(same_tile_downed)
            rev_names = ", ".join(m["username"] for m in same_tile_downed)
            reviver_label = f"บอท AI ({bot['username']})" if bot.get("bot_takeover") else f"บอท {bot['username']}"
            socketio.emit("spatial_event", {
                "type": "player_revived",
                "room_id": room.id,
                "reviver": bot["username"],
                "reviver_team": bot.get("team", "alpha"),
                "revived_list": [m["username"] for m in same_tile_downed],
                "x": bot["x"],
                "y": bot["y"],
                "sfx": "revive.ogg",
                "msg": f"{reviver_label} ชุบชีวิตเพื่อนร่วมทีม ({rev_names}) ที่พิกัด ({bot['x']}, {bot['y']}) สำเร็จ!",
            }, to=room_channel)
            emit_caster_to_spectators(room, "revive", delay_ms=400)
            any_action = True
            continue

        # 2. หากเดินผ่านไอเทมปืน แม็กกาซีน หรือถุงเลือดบนพื้น ให้เก็บเข้าตัวอัตโนมัติ
        if bot_try_pickup_ground_item(bot, room=room):
            any_action = True

        if not enemies:
            bot["aiming_at"] = None
            continue

        # อ่านคำสั่งด่วนยุทธวิธีของทีมปัจจุบัน (มีผลเฉพาะบอทแท้และผู้เล่นที่โดนบอทคุมแทนเท่านั้น)
        team_order_info = get_team_order(room, bot["team"])
        active_order = team_order_info.get("order", "normal")
        focus_enemy = None
        if active_order == "focus_target":
            f_name = team_order_info.get("target", "")
            cand_f = room.players.get(f_name) if f_name else None
            if cand_f and cand_f.get("alive", True) and cand_f.get("hp", 0) > 0 and cand_f.get("team") == enemy_team:
                focus_enemy = cand_f
            else:
                # เป้าหมายล้มหรือออกไปแล้ว -> ตัดกลับสถานการณ์ปกติอัตโนมัติ!
                ok_rst, rst_info = set_team_order(room, bot["team"], "normal", "ศูนย์บัญชาการ", bypass_cooldown=True)
                if ok_rst:
                    _emit_team_order_update_to_team(
                        room, bot["team"], rst_info,
                        f"เป้าหมาย ({f_name or 'ศัตรู'}) ถูกกำจัดแล้ว! ทุกหน่วยกลับสู่สถานการณ์ปกติ"
                    )
                active_order = "normal"

        # 3. ระบบการรับรู้เชิงประสาทสัมผัส (มองเห็น LOS + ได้ยินเสียงปืน/ฝีเท้า/รีโหลด/ฮีล + ข่าวกรองเพื่อน — ไม่มี Wallhack)
        visible_enemies, remembered_targets, newly_spotted = update_bot_perception(room, bot, enemies, now)
        if newly_spotted is not None and active_order != "evade":
            maybe_bot_radio_callout(
                room, bot, "spotted", _emit_bot_team_radio,
                ex=newly_spotted["x"], ey=newly_spotted["y"], dedupe=newly_spotted["username"]
            )

        # 3.1 ข้อ 1: ถอยหลบหลังกำบังและกดใช้ถุงเลือดเติมเลือดตัวเอง (เมื่อ HP < 42% และมีถุงเลือด)
        prev_bot_hp = int(bot.get("hp", 0) or 0)
        if bot_try_self_heal(
            room, bot, visible_enemies, now,
            _emit_bot_spatial, step_bot_towards, is_tile_occupied_by_other, _emit_bot_team_radio
        ):
            if int(bot.get("hp", 0) or 0) > prev_bot_hp and prev_bot_hp <= int(bot.get("max_hp", 1000) * 0.35):
                emit_caster_to_spectators(room, "clutch_heal", delay_ms=250)
            any_action = True
            continue

        # เลือกระยะเป้าหมายที่รับรู้ได้จริงเพื่อเลือกอาวุธที่เหมาะสมที่สุด
        if visible_enemies:
            nearest_perceived = visible_enemies[0]
            nearest_perceived_dist = abs(nearest_perceived["x"] - bot["x"]) + abs(nearest_perceived["y"] - bot["y"])
        elif remembered_targets:
            nearest_perceived = None
            nearest_perceived_dist = remembered_targets[0][0]
        else:
            nearest_perceived = None
            nearest_perceived_dist = 14
        w = bot_select_best_weapon(bot, nearest_perceived_dist)

        # 3.2 การบรรจุกระสุนอย่างเป็นธรรมชาติ (หากเปิดเผยตัวอยู่จะพยายามถอยหลังกำบังก่อนรีโหลด)
        if w.get("requires_ammo"):
            max_ammo = max(1, w.get("max_ammo", 15))
            c_ammo = w.get("chamber_ammo", 0)
            r_ammo = w.get("reserve_ammo", 0)
            if c_ammo <= 0 and r_ammo <= 0:
                w["reserve_ammo"] = max_ammo * 2
                _start_bot_reload(bot, w, now, room=room)
                any_action = True
                continue
            elif c_ammo <= 0:
                if r_ammo > 0:
                    if visible_enemies:
                        cov = find_cover_tile(room, bot, visible_enemies, is_tile_occupied_by_other, max_radius=2)
                        if cov:
                            step_bot_towards(bot, cov[0], cov[1], room=room)
                    _start_bot_reload(bot, w, now, room=room)
                    any_action = True
                    continue
                else:
                    bot["current_slot"] = "1"
                    w = bot["slots"]["1"]
            elif c_ammo <= max(2, int(max_ammo * 0.25)) and r_ammo > 0:
                has_immediate_los = any(
                    (abs(e["x"] - bot["x"]) + abs(e["y"] - bot["y"]) <= w.get("range", 14))
                    for e in visible_enemies
                )
                if not has_immediate_los or random.random() < 0.35:
                    _start_bot_reload(bot, w, now, room=room)
                    any_action = True
                    continue

        # 4. การเล็งยิงปะทะเฉพาะศัตรูที่มองเห็นจริง (LOS) + โผล่ยิงสลับหลบมุม (Peek & Cover)
        # หมายเหตุ: หากอยู่ในโหมด "หลบหนีเอาชีวิตรอด (evade)" จะยิงสวนเฉพาะตอนจวนตัวระยะประชิด <= 9 ก้าวเท่านั้น
        fired_this_tick = False
        aimed_this_tick = False
        w_range = w.get("range", 14)

        cur_aim_target = bot.get("aiming_at")
        target_enemies = list(visible_enemies)
        if active_order == "evade":
            target_enemies = [e for e in target_enemies if (abs(e["x"] - bot["x"]) + abs(e["y"] - bot["y"])) <= 9]
        if active_order == "focus_target" and focus_enemy:
            target_enemies.sort(key=lambda e: (0 if e["username"] == focus_enemy["username"] else 1, abs(e["x"] - bot["x"]) + abs(e["y"] - bot["y"])))
        elif cur_aim_target:
            target_enemies.sort(key=lambda e: 0 if e["username"] == cur_aim_target else 1)

        for enemy in target_enemies:
            can_see, dist, los_angle = has_clear_line_of_sight(bot["map"], bot["x"], bot["y"], enemy["x"], enemy["y"])
            if not can_see or dist > w_range:
                continue

            edx_aim = enemy["x"] - bot["x"]
            edy_aim = enemy["y"] - bot["y"]
            bot["angle"] = math.degrees(math.atan2(edx_aim, edy_aim)) % 360

            if bot.get("aiming_at") != enemy["username"]:
                bot["aiming_at"] = enemy["username"]
                bot["aim_ready_at"] = now + random.uniform(0.38, 0.62)
                bot["burst_shots"] = 0
                aimed_this_tick = True
                any_action = True
                break

            aim_ready = float(bot.get("aim_ready_at") or 0.0)
            next_fire = float(bot.get("next_fire_at") or 0.0)
            if now < aim_ready or now < next_fire:
                # Peek & Cover: ช่วงพักแรงดีดปืนหลังยิงชุด (next_fire) หากมีกำบังข้างตัว 1 ช่อง ให้ก้าวหลบมุมได้!
                if now >= aim_ready and now < next_fire and (next_fire - now) >= 0.45 and w.get("requires_ammo"):
                    peek_cov = find_cover_tile(room, bot, visible_enemies, is_tile_occupied_by_other, max_radius=1)
                    if peek_cov and random.random() < 0.55:
                        step_bot_towards(bot, peek_cov[0], peek_cov[1], room=room)
                aimed_this_tick = True
                any_action = True
                break

            if w.get("requires_ammo"):
                w["chamber_ammo"] = max(0, w["chamber_ammo"] - 1)
            fire_sfx = random.choice(w["fire_sounds"]) if w.get("fire_sounds") else "beretta_m9_pistol.ogg"
            hit_sfx = random.choice(w["hit_sounds"]) if w.get("hit_sounds") else "revolverhit.ogg"

            socketio.emit("spatial_event", {
                "type": "gunshot",
                "actor": bot["username"],
                "x": bot["x"],
                "y": bot["y"],
                "angle": bot.get("angle", 0),
                "range": w.get("range", 12),
                "sfx": fire_sfx,
            }, to=room_channel)
            record_sensory_event(room, bot["username"], bot.get("team", ""), bot["x"], bot["y"], "gunshot")

            fx, fy = get_direction_delta(bot["angle"])
            ray_hit_enemy = None
            ray_hit_dist = 0
            ray_wall_hit = False
            ray_wall_x, ray_wall_y = bot["x"] + fx * w_range, bot["y"] + fy * w_range
            ray_wall_dist = w_range

            # 1. เช็คจุดกระทบกำแพงตามแนวแกนตรงของบอท
            for step in range(1, w_range + 1):
                wx = bot["x"] + (fx * step)
                wy = bot["y"] + (fy * step)
                tile = get_tile(bot["map"], wx, wy, 0)
                if not tile or tile.get("where") == "wall":
                    ray_wall_hit = True
                    ray_wall_dist = step
                    ray_wall_x, ray_wall_y = wx, wy
                    break

            # 2. ค้นหาศัตรูในกรวยเล็งยิงของบอท (+/- 42 องศา หรือระยะประชิด)
            bot_candidate_hits = []
            for other_e in visible_enemies:
                if not (other_e.get("alive", True) and other_e.get("hp", 0) > 0):
                    continue
                edx = other_e["x"] - bot["x"]
                edy = other_e["y"] - bot["y"]
                edist = math.hypot(edx, edy)
                if edist > w_range:
                    continue
                if edist <= 1.5:
                    in_cone = True
                else:
                    et_angle = math.degrees(math.atan2(edx, edy)) % 360
                    ediff = abs((et_angle - bot.get("angle", 0) + 180) % 360 - 180)
                    in_cone = (ediff <= 42.0) or (edist <= 3.5 and (abs(edx) <= 1.8 if bot.get("angle", 0) in (0, 180) else abs(edy) <= 1.8))
                if not in_cone:
                    continue
                can_see, _, _ = has_clear_line_of_sight(bot["map"], bot["x"], bot["y"], other_e["x"], other_e["y"])
                if not can_see:
                    continue
                bot_candidate_hits.append((edist, other_e))

            if bot_candidate_hits:
                bot_candidate_hits.sort(key=lambda x: x[0])
                best_edist, best_enemy = bot_candidate_hits[0]
                if best_edist <= ray_wall_dist:
                    ray_hit_enemy = best_enemy
                    ray_hit_dist = max(1, int(round(best_edist)))
                    ray_wall_hit = False

            if ray_wall_hit and not ray_hit_enemy:
                rico_sfx = pick_ricochet_sound(w)
                socketio.emit("spatial_event", {
                    "type": "ricochet",
                    "actor": bot["username"],
                    "x": ray_wall_x,
                    "y": ray_wall_y,
                    "sfx": rico_sfx,
                }, to=room_channel)
            elif ray_hit_enemy:
                hit_prob = compute_fair_hit_probability(w, ray_hit_dist, ray_hit_enemy, now)
                if random.random() < hit_prob:
                    shot = calculate_combat_shot(w, ray_hit_dist)
                    dmg = max(35, int(shot["damage"] * 0.75))
                    ray_hit_enemy["hp"] = max(0, ray_hit_enemy["hp"] - dmg)
                    record_sensory_event(
                        room, bot["username"], bot.get("team", ""), bot["x"], bot["y"],
                        "teammate_downed" if ray_hit_enemy["hp"] <= 0 else "teammate_damaged"
                    )
                    if ray_hit_enemy["hp"] <= 0:
                        ray_hit_enemy["alive"] = False
                        ray_hit_enemy["downed_at"] = now
                        ray_hit_enemy["deaths"] = ray_hit_enemy.get("deaths", 0) + 1
                        bot["kills"] = bot.get("kills", 0) + 1
                        bot["aiming_at"] = None
                        award_player_exp(bot, 150)
                        room.spawn_drop(ray_hit_enemy["x"], ray_hit_enemy["y"], is_boss=False)
                        is_first_blood = False
                        if not room.match_state.get("first_blood"):
                            room.match_state["first_blood"] = bot["username"]
                            is_first_blood = True
                        attacker_label = f"{bot['username']} (บอท AI แทน)" if bot.get("bot_takeover") else bot["username"]
                        death_sfx = pick_death_scream_sfx()
                        socketio.emit("spatial_event", {
                            "type": "player_downed",
                            "room_id": room.id,
                            "victim": ray_hit_enemy["username"],
                            "victim_team": ray_hit_enemy.get("team"),
                            "attacker": bot["username"],
                            "is_first_blood": is_first_blood,
                            "x": ray_hit_enemy["x"],
                            "y": ray_hit_enemy["y"],
                            "sfx": hit_sfx,
                            "death_sfx": death_sfx,
                            "msg": f"ทหาร {ray_hit_enemy['username']} ({ray_hit_enemy.get('team_name', '')}) ถูก {attacker_label} ยิงล้มลงที่พิกัด ({ray_hit_enemy['x']}, {ray_hit_enemy['y']})! (เพื่อนร่วมทีมกด Enter ที่พิกัดนั้นเพื่อชุบชีวิตได้)"
                        }, to=room_channel)

                        victim_sid = get_room_user_sid(room.id, ray_hit_enemy["username"])
                        if victim_sid:
                            socketio.emit("victim_downed", {
                                "room_id": room.id,
                                "attacker": bot["username"],
                                "x": ray_hit_enemy["x"],
                                "y": ray_hit_enemy["y"],
                                "damage": dmg,
                                "death_sfx": death_sfx,
                            }, to=victim_sid)

                        w_team_bot, _ = handle_victory_if_any(bot["map"], room_id=room.id)
                        if not w_team_bot:
                            check_hq_radio_after_down(room, ray_hit_enemy.get("team"), is_first_blood=is_first_blood, killer_username=bot["username"])
                    else:
                        emit_caster_to_spectators(room, "firefight", delay_ms=250)
                        socketio.emit("spatial_event", {
                            "type": "player_damaged",
                            "room_id": room.id,
                            "victim": ray_hit_enemy["username"],
                            "attacker": bot["username"],
                            "damage": dmg,
                            "hp": ray_hit_enemy["hp"],
                            "max_hp": ray_hit_enemy["max_hp"],
                            "x": ray_hit_enemy["x"],
                            "y": ray_hit_enemy["y"],
                            "sfx": hit_sfx,
                        }, to=room_channel)

                        victim_sid = get_room_user_sid(room.id, ray_hit_enemy["username"])
                        if victim_sid:
                            socketio.emit("victim_damaged", {
                                "room_id": room.id,
                                "attacker": bot["username"],
                                "damage": dmg,
                                "hp": ray_hit_enemy["hp"],
                                "max_hp": ray_hit_enemy["max_hp"],
                                "x": ray_hit_enemy["x"],
                                "y": ray_hit_enemy["y"]
                            }, to=victim_sid)
                else:
                    rico_sfx = pick_ricochet_sound(w)
                    socketio.emit("spatial_event", {
                        "type": "ricochet",
                        "actor": bot["username"],
                        "x": ray_hit_enemy["x"],
                        "y": ray_hit_enemy["y"],
                        "sfx": rico_sfx,
                    }, to=room_channel)

            bot["burst_shots"] = bot.get("burst_shots", 0) + 1
            base_delay = max(0.35, w.get("delay_ms", 300) / 1000.0)
            if bot["burst_shots"] >= random.randint(2, 3):
                bot["burst_shots"] = 0
                bot["next_fire_at"] = now + base_delay + random.uniform(0.65, 1.25)
            else:
                bot["next_fire_at"] = now + base_delay + random.uniform(0.15, 0.40)

            fired_this_tick = True
            any_action = True
            break

        if fired_this_tick or aimed_this_tick:
            continue

        bot["aiming_at"] = None

        # 4.1 รักษาระยะต่อสู้ตามประเภทอาวุธที่ถือ (สไนเปอร์/ไรเฟิลรักษาระยะห่าง, ปืนสั้น/ลูกซองเข้าใกล้)
        min_pref_dist, _ = get_preferred_combat_distance(w)
        if visible_enemies and w.get("requires_ammo"):
            closest_vis = visible_enemies[0]
            vis_dist = abs(closest_vis["x"] - bot["x"]) + abs(closest_vis["y"] - bot["y"])
            if vis_dist <= min_pref_dist:
                if vis_dist <= max(3, min_pref_dist - 1) or random.random() < 0.65:
                    if step_bot_tactical_strafe(bot, closest_vis["x"], closest_vis["y"], room=room):
                        any_action = True
                        continue

        # 5. หากบาดเจ็บหนัก และไม่มีถุงเลือดแล้ว แต่ยังเห็นศัตรู -> ถอยหาที่กำบังหลังกำแพง
        if bot.get("hp", 1000) < bot.get("max_hp", 1000) * 0.35 and visible_enemies:
            cov = find_cover_tile(room, bot, visible_enemies, is_tile_occupied_by_other, max_radius=4)
            if cov and step_bot_towards(bot, cov[0], cov[1], room=room):
                any_action = True
                continue
            if step_bot_tactical_strafe(bot, visible_enemies[0]["x"], visible_enemies[0]["y"], room=room):
                any_action = True
                continue

        # 5.5 คำสั่งด่วน: หลบหนีเอาชีวิตรอด (evade) -> กระจายวิ่งไปมุมรอบนอกคนละทิศ หลบกำบังและหนีห่างจากศัตรู
        if active_order == "evade":
            if visible_enemies:
                cov = find_cover_tile(room, bot, visible_enemies, is_tile_occupied_by_other, max_radius=4)
                if cov and step_bot_towards(bot, cov[0], cov[1], room=room):
                    any_action = True
                    continue
            ev_x, ev_y = pick_best_evade_destination(room, bot, enemies)
            if abs(ev_x - bot["x"]) + abs(ev_y - bot["y"]) > 2:
                if step_bot_towards(bot, ev_x, ev_y, room=room):
                    any_action = True
                    continue
            if maybe_bot_corner_check(bot, now):
                any_action = True
            continue

        # 6. ข้อ 3: ระบบชุบชีวิตอัจฉริยะ (Smart Pre-Revive Staging)
        # หากได้รับคำสั่งด่วน "เข้าช่วยเพื่อน (rescue)" -> ขยายระยะค้นหาชุบชีวิตทั้งแผนที่และเริ่มเข้าเตรียมชุบตั้งแต่เหลือ <= 35 วิ!
        ai_role = bot.get("ai_role", "assault")
        if active_order == "rescue":
            revive_pre_window = 35.0
            revive_search_dist = 999
        else:
            revive_pre_window = 15.0 if ai_role == "medic" else 8.0
            revive_search_dist = 32 if ai_role == "medic" else 20
        revive_candidates = []
        for m in all_downed_mates:
            rem_wait = max(0.0, REVIVE_COOLDOWN_SEC - (now - float(m.get("downed_at", 0.0) or 0.0)))
            mdist = abs(m["x"] - bot["x"]) + abs(m["y"] - bot["y"])
            if rem_wait <= revive_pre_window and mdist <= revive_search_dist:
                corpse_guarded = any(
                    (abs(e["x"] - m["x"]) + abs(e["y"] - m["y"]) <= 9)
                    for e in visible_enemies
                )
                if not corpse_guarded or active_order == "rescue":
                    prio = (0 if not m.get("is_bot") else 1, 0 if rem_wait <= 0 else 1, mdist)
                    revive_candidates.append((prio, rem_wait, m))
        if revive_candidates:
            revive_candidates.sort(key=lambda x: x[0])
            _, rem_wait, target_mate = revive_candidates[0]
            if rem_wait <= 4.0:
                maybe_bot_radio_callout(
                    room, bot, "reviving", _emit_bot_team_radio,
                    mate_name=target_mate["username"], dedupe=target_mate["username"]
                )
            dist_to_mate = abs(target_mate["x"] - bot["x"]) + abs(target_mate["y"] - bot["y"])
            if rem_wait > 0 and dist_to_mate <= 1:
                maybe_bot_corner_check(bot, now)
                any_action = True
                continue
            if step_bot_towards(bot, target_mate["x"], target_mate["y"], room=room):
                any_action = True
                continue

        # 6.2 คำสั่งด่วน: เข้าช่วยเพื่อน (rescue) กรณีไม่มีคนล้ม -> รีบวิ่งไปช่วยเพื่อนร่วมทีมที่กำลังปะทะหรือเลือดน้อยที่สุด!
        if active_order == "rescue":
            alive_allies = [
                m for m in team_mates
                if m["username"] != bot["username"] and m.get("alive", True) and m.get("hp", 0) > 0
            ]
            if alive_allies:
                def _ally_danger_key(m):
                    hp_ratio = float(m.get("hp", 1000)) / max(1.0, float(m.get("max_hp", 1000)))
                    nearest_e_d = min((abs(m["x"] - e["x"]) + abs(m["y"] - e["y"]) for e in enemies), default=99)
                    return (0 if not m.get("is_bot") else 1, hp_ratio < 0.85 and 0 or 1, nearest_e_d, hp_ratio)
                ally_need = min(alive_allies, key=_ally_danger_key)
                if abs(ally_need["x"] - bot["x"]) + abs(ally_need["y"] - bot["y"]) > 3:
                    if step_bot_towards(bot, ally_need["x"], ally_need["y"], room=room):
                        any_action = True
                        continue

        # 6.3 คำสั่งด่วน: รวมพลตามฉันมา (regroup) -> วิ่งไปรวมตัวคุ้มกันรอบผู้สั่งการ (หรือช่วยชุบหากผู้สั่งล้ม)
        if active_order == "regroup":
            issuer_p = room.players.get(team_order_info.get("issuer", ""))
            if issuer_p and issuer_p["username"] != bot["username"] and issuer_p.get("team") == bot["team"]:
                dist_issuer = abs(issuer_p["x"] - bot["x"]) + abs(issuer_p["y"] - bot["y"])
                if not issuer_p.get("alive", True) or dist_issuer > 4:
                    if step_bot_towards(bot, issuer_p["x"], issuer_p["y"], room=room):
                        any_action = True
                        continue
                else:
                    if maybe_bot_corner_check(bot, now):
                        any_action = True
                    continue

        # 6.4 คำสั่งด่วน: ตั้งรับคุมพื้นที่ (hold) -> เข้าที่กำบังใกล้จุดยืนแล้วดักซุ่มเฝ้ามุม ไม่เดินบุก
        if active_order == "hold":
            h_anchor = bot.get("hold_anchor") or (bot["x"], bot["y"])
            bot["hold_anchor"] = h_anchor
            if abs(h_anchor[0] - bot["x"]) + abs(h_anchor[1] - bot["y"]) > 3:
                if step_bot_towards(bot, h_anchor[0], h_anchor[1], room=room):
                    any_action = True
                    continue
            if maybe_bot_corner_check(bot, now):
                any_action = True
            continue

        # 6.5 คำสั่งด่วน: โจมตีเป้าหมายที่กำหนด (focus_target) -> บุกตีโอบจากหลายเลนเข้าใส่เป้าหมายนั้นพร้อมกัน!
        if active_order == "focus_target" and focus_enemy:
            lane = bot.get("preferred_lane", "center")
            lane_x = 24 if lane == "west" else (76 if lane == "east" else 50)
            if ai_role == "flanker" and ((bot["y"] < 38 and focus_enemy["y"] > 52) or (bot["y"] > 62 and focus_enemy["y"] < 48)):
                if step_bot_towards(bot, lane_x, 50, room=room):
                    any_action = True
                    continue
            if step_bot_towards(bot, focus_enemy["x"], focus_enemy["y"], room=room):
                any_action = True
                continue

        # 7. หากกระสุนสำรองเหลือน้อย -> แวะเก็บแม็กกาซีนใกล้ตัว (<= 14 ก้าว)
        needed_bullet_types = {
            bot["slots"][k].get("bullet_type")
            for k in ["2", "3", "4", "5", "6"]
            if not bot["slots"][k].get("empty")
            and bot["slots"][k].get("requires_ammo")
            and bot["slots"][k].get("reserve_ammo", 0) <= bot["slots"][k].get("max_ammo", 15)
        }
        if needed_bullet_types and not visible_enemies:
            nearby_mags = [
                it for it in room.get_active_ground_items()
                if it["type"] == "magazine"
                and it.get("bullet_type") in needed_bullet_types
                and (abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]) <= 14)
            ]
            if nearby_mags:
                best_mag = min(nearby_mags, key=lambda it: abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]))
                if step_bot_towards(bot, best_mag["x"], best_mag["y"], room=room):
                    any_action = True
                    continue

        # 7.5 เก็บถุงเลือดบนพื้นหากถุงเลือดเหลือน้อย (<= 1 ถุง) หรือเลือดต่ำกว่า 65%
        if not visible_enemies and (int(bot.get("blood_bags", 0) or 0) <= 1 or bot.get("hp", 1000) < bot.get("max_hp", 1000) * 0.65):
            if int(bot.get("blood_bags", 0) or 0) < 4:
                nearby_bags = [
                    it for it in room.get_active_ground_items()
                    if it["type"] == "blood_bag"
                    and (abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]) <= 12)
                ]
                if nearby_bags:
                    best_bag = min(nearby_bags, key=lambda it: abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]))
                    if step_bot_towards(bot, best_bag["x"], best_bag["y"], room=room):
                        any_action = True
                        continue

        # 8. หากมีปืนที่เลเวลบอทใช้ได้ตกอยู่ใกล้ตัว (<= 10 ก้าว) และบอทยังมีสล็อตว่าง ให้แวะเดินไปเก็บปืนก่อน
        has_empty_slot = any(bot["slots"][k].get("empty") for k in ["3", "4", "5", "6"])
        if has_empty_slot and not visible_enemies:
            bot_lvl = bot.get("level", 1)
            nearby_weapons = [
                it for it in room.get_active_ground_items()
                if it["type"] == "weapon"
                and it.get("lvl", 1) <= bot_lvl
                and (abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]) <= 10)
            ]
            if nearby_weapons:
                best_item = min(nearby_weapons, key=lambda it: abs(it["x"] - bot["x"]) + abs(it["y"] - bot["y"]))
                if step_bot_towards(bot, best_item["x"], best_item["y"], room=room):
                    any_action = True
                    continue

        # 9. การเคลื่อนที่เชิงยุทธวิธี (ตามความทรงจำเสียง/สายตา -> หมอสนามตามคุ้มกันผู้เล่นคนจริง -> ลาดตระเวน + เช็กมุม)
        lane = bot.get("preferred_lane", "center")
        lane_x = 24 if lane == "west" else (76 if lane == "east" else 50)

        if remembered_targets:
            # เดินเข้าตรวจสอบ/ตีโอบจุดล่าสุดที่ได้ยินเสียงหรือเห็นศัตรู (ไม่มี Wallhack รู้ตำแหน่งเรียลไทม์หลังกำแพง)
            _, _, mem_info = remembered_targets[0]
            tx, ty = mem_info["x"], mem_info["y"]
            if ai_role == "flanker" and ((bot["y"] < 38 and ty > 52) or (bot["y"] > 62 and ty < 48)):
                if step_bot_towards(bot, lane_x, 50, room=room):
                    any_action = True
                    continue
            if step_bot_towards(bot, tx, ty, room=room):
                any_action = True
                continue

        # บอทหมอสนาม (medic): หากไม่มีภัยเฉพาะหน้าและมีผู้เล่นคนจริงในทีมออนไลน์อยู่ ให้ตามคุ้มกันแบบรักษาระยะ 6-12 ก้าว
        if ai_role == "medic":
            alive_humans = [
                m for m in team_mates
                if (not m.get("is_bot")) and m.get("online", False) and m.get("alive", True) and m["username"] != bot["username"]
            ]
            if alive_humans:
                vip = min(alive_humans, key=lambda h: abs(h["x"] - bot["x"]) + abs(h["y"] - bot["y"]))
                vip_dist = abs(vip["x"] - bot["x"]) + abs(vip["y"] - bot["y"])
                if vip_dist > 10:
                    if vip_dist <= 22:
                        maybe_bot_radio_callout(room, bot, "escort", _emit_bot_team_radio, human_name=vip["username"], dedupe=vip["username"])
                    if step_bot_towards(bot, vip["x"], vip["y"], room=room):
                        any_action = True
                        continue

        # ช่วงสงบ (ยังไม่เห็น/ได้ยินศัตรู): มีจังหวะหยุดเช็กมุม (Corner Check) หรือลาดตระเวนตามเลนอย่างเป็นธรรมชาติ
        if maybe_bot_corner_check(bot, now):
            any_action = True
            continue

        patrol_x, patrol_y = pick_patrol_target(room, bot, enemies, now)
        if step_bot_towards(bot, patrol_x, patrol_y, room=room):
            any_action = True

    if any_action:
        broadcast_world_sync(room_id=room.id)


def bot_ai_tick():
    global _BOT_LAST_ERROR
    for room in ROOM_MANAGER.get_all_rooms():
        try:
            bot_ai_tick_for_room(room)
        except Exception as e:
            import traceback
            _BOT_LAST_ERROR = f"bot_ai_tick({getattr(room, 'id', '?')}): {e}"
            traceback.print_exc()


def check_round_transitions():
    """
    ตรวจสอบการนับถอยหลัง 30 วินาที ของทุกห้องที่กำลังแข่งขันอยู่
    เมื่อครบกำหนดเวลา ให้เริ่มรอบใหม่ (รอบ 2-5) โดยอัตโนมัติ ส่งเสียงวิทยุและข้อความแจ้งเตือนชัดเจน 100%
    """
    now = time.time()
    for room in ROOM_MANAGER.get_all_rooms():
        if room.id in ("command_hq", "default") or room.status != "playing":
            continue
        with STATE_LOCK:
            ms = room.match_state
            if not (
                ms.get("round_over")
                and not ms.get("match_over")
                and ms.get("next_round_at", 0) > 0
                and now >= ms.get("next_round_at", 0)
            ):
                continue
            # สั่งรีเซ็ตสถานะและเพิ่มรอบการแข่งขัน +1
            reset_msg = room.reset_round(increment_round=True)
            reset_room_ai_memory(room)
            reset_room_hq_radio_state(room)
            reset_room_caster_state(room)
            room_channel = f"room_{room.id}"
            r_num = ms.get("round_num", 1)
            max_r = ms.get("max_rounds", 5)
            a_w = ms.get("alpha_wins", 0)
            b_w = ms.get("bravo_wins", 0)
            clean_msg = (
                f"เริ่มการแข่งขันรอบที่ {r_num} จาก {max_r} รอบ! "
                f"สกอร์ ทหาร {a_w} ต่อ {b_w} ผู้ก่อการร้าย! ประจำตำแหน่ง!"
            )
            sync_players = {
                uname: {
                    "username": pl["username"],
                    "team": pl.get("team"),
                    "team_name": pl.get("team_name"),
                    "is_bot": pl.get("is_bot", False),
                    "alive": pl.get("alive", True),
                    "hp": pl.get("hp", 1000),
                    "max_hp": pl.get("max_hp", 1000),
                    "x": pl["x"],
                    "y": pl["y"],
                    "angle": pl["angle"],
                    "slots": pl.get("slots", {}),
                    "blood_bags": pl.get("blood_bags", 10),
                }
                for uname, pl in list(room.players.items())
            }
            event_payload = {
                "type": "round_started",
                "room_id": room.id,
                "room_status": "playing",
                "round_num": r_num,
                "max_rounds": max_r,
                "alpha_wins": a_w,
                "bravo_wins": b_w,
                "round_over": False,
                "match_over": False,
                "next_round_at": 0.0,
                "round_remaining_sec": 0,
                "sfx": "round_start.wav",
                "x": 50,
                "y": 50,
                "msg": clean_msg,
                "sync_all_players": sync_players,
            }
        socketio.emit("spatial_event", event_payload, to=room_channel)
        if room.id == "default":
            socketio.emit("spatial_event", event_payload, to="mission_base.txt")
        broadcast_world_sync(room_id=room.id)
        emit_hq_radio_to_team(room, "alpha", "round_start", delay_ms=1100)
        emit_hq_radio_to_team(room, "bravo", "round_start", delay_ms=1100)
        is_decider = (r_num >= max_r) or (a_w == 2 and b_w == 2)
        if is_decider:
            round_caster_ev = "final_round"
        elif a_w >= 2 and b_w < 2:
            round_caster_ev = "match_point_alpha"
        elif b_w >= 2 and a_w < 2:
            round_caster_ev = "match_point_bravo"
        else:
            round_caster_ev = "round_start"
        emit_caster_to_spectators(room, round_caster_ev, delay_ms=950)


@socketio.on("heartbeat")
def on_heartbeat(data=None):
    data = data if isinstance(data, dict) else {}
    req_room_id = (data.get("room_id") or SID_TO_ROOM.get(request.sid) or session.get("room_id") or "command_hq").strip()
    req_username = (data.get("username") or SID_TO_USER.get(request.sid) or session.get("username") or "").strip()
    client_status = (data.get("room_status") or "").strip()

    if not req_username:
        return

    # ตรวจสอบว่าห้องสมรภูมิยังมีอยู่จริงหรือไม่
    if req_room_id not in ("command_hq", "default"):
        room = ROOM_MANAGER.get_room(req_room_id)
        if not room:
            emit("room_not_found", {"room_id": req_room_id, "fallback": "command_hq"})
            return
    else:
        room = ROOM_MANAGER.get_or_create_room(req_room_id, name="ห้องบัญชาการทหาร")

    # ซ่อมแซมการเป็นสมาชิก Socket Room อัตโนมัติ (ป้องกันบางคนหลุดออกจาก room channel แล้วไม่ได้รับ match_started!)
    prev_sid_room = SID_TO_ROOM.get(request.sid)
    if prev_sid_room != room.id:
        if prev_sid_room:
            try:
                leave_room(f"room_{prev_sid_room}")
            except Exception:
                pass
        join_room(f"room_{room.id}")
    else:
        # รับประกันว่าอยู่ใน room channel เสมอ
        join_room(f"room_{room.id}")

    bind_socket_to_room(request.sid, room.id, req_username)

    p = room.players.get(req_username) or get_or_create_player(req_username, room_id=room.id)
    if p:
        mark_player_online(room, p, notify_takeover_release=True)
        if getattr(room, "is_bot_demo", False) and p.get("is_spectator"):
            room.touch()

    ms = room.match_state or {}
    emit("heartbeat_ack", {
        "room_id": room.id,
        "room_status": room.status,
        "team": p.get("team") if p else None,
        "team_name": p.get("team_name") if p else None,
        "round_over": bool(ms.get("round_over", False)),
        "match_over": bool(ms.get("match_over", False)),
        "next_round_at": float(ms.get("next_round_at", 0.0) or 0.0),
        "round_remaining_sec": get_round_remaining_sec(room),
    })

    # หากสถานะบนหน้าจอผู้เล่นไม่ตรงกับสถานะจริงบนเซิร์ฟเวอร์ (เช่น หน้าจอยังค้าง waiting แต่เกมเริ่ม playing แล้ว)
    # ให้ส่ง world_sync ชุดเต็มไปปลดล็อกให้ทันที!
    if client_status and client_status != room.status:
        emit("world_sync", build_world_sync_payload(room))
    ensure_bot_background_loop()


def _bot_background_loop():
    global _BOT_LOOP_TICKS, _BOT_LAST_TICK_TS, _BOT_LAST_ERROR
    last_clean = time.time()
    last_sync = time.time()
    while True:
        time.sleep(0.35)
        now = time.time()
        _BOT_LOOP_TICKS += 1
        _BOT_LAST_TICK_TS = now

        # 1. ตรวจสอบการเปลี่ยนรอบอัตโนมัติ (พักรอบ 30 วินาที) สำหรับทุกห้องที่กำลังแข่งขัน
        try:
            check_round_transitions()
        except Exception as e:
            import traceback
            _BOT_LAST_ERROR = f"check_round_transitions: {e}"
            traceback.print_exc()

        # 2. ล้างห้องค้าง / ห้องร้าง / ห้องผีสิงอัตโนมัติทุกๆ 30 วินาที
        if now - last_clean >= 30.0:
            last_clean = now
            try:
                ROOM_MANAGER.clean_idle_rooms()
            except Exception as e:
                import traceback
                _BOT_LAST_ERROR = f"clean_idle_rooms: {e}"
                traceback.print_exc()

        # 3. ตรวจสอบการเกิดใหม่ของหุ่นเป้าซ้อมยิงและไอเทมในทุกห้อง
        try:
            for r in ROOM_MANAGER.get_all_rooms():
                r.check_target_respawns()
        except Exception as e:
            import traceback
            _BOT_LAST_ERROR = f"check_target_respawns: {e}"
            traceback.print_exc()

        # 4. ส่ง world_sync ประจำทุกๆ 1.5 วินาที ให้ทุกห้องที่กำลังเล่น เพื่อการแทรคที่แม่นยำและเรียลไทม์เสมอ + Dead-Air Watchdog เสียงพากย์ผู้ชม
        if now - last_sync >= 1.5:
            last_sync = now
            try:
                for r in ROOM_MANAGER.get_all_rooms():
                    if r.status == "playing":
                        broadcast_world_sync(room_id=r.id)
                        check_caster_dead_air(r)
            except Exception as e:
                import traceback
                _BOT_LAST_ERROR = f"broadcast_world_sync: {e}"
                traceback.print_exc()

        # 5. ตรวจสอบผู้เล่นที่ขาดการติดต่อเกิน 60 วินาที ให้บอท AI เข้าควบคุมแทนชั่วคราว และประมวลผล AI บอทสำหรับทุกห้อง
        try:
            check_disconnect_bot_takeovers()
        except Exception as e:
            import traceback
            _BOT_LAST_ERROR = f"check_disconnect_bot_takeovers: {e}"
            traceback.print_exc()
        try:
            bot_ai_tick()
        except Exception as e:
            import traceback
            _BOT_LAST_ERROR = f"bot_ai_tick: {e}"
            traceback.print_exc()


ensure_bot_background_loop()


if __name__ == "__main__":
    import traceback
    print("=" * 65)
    print("เซิร์ฟเวอร์เกม 'ปฏิบัติการ ล่าฆ่า บ้า โหด' (โหมดทีม 4v4 + ชุบชีวิต + AI Bot)")
    print(f"โหลดดัชนีไฟล์เสียงทั้งหมด: {len(_AUDIO_MANIFEST)} ไฟล์ (เสียงแฉลบ rico: {len(_BULLET_RICO_POOL)} ไฟล์)")
    print(f"โหลดฐานข้อมูลอาวุธจาก weapon.svr: {len(WEAPON_MASTER_DB)} รายการ (Level 1-5)")
    print(f"วางไอเทมปืนและแม็กกาซีนตามพื้น: {len(GROUND_ITEMS)} จุดทั่วสมรภูมิ")
    port = int(os.environ.get("PORT", 5000))
    print(f"เปิดเบราว์เซอร์เข้าเล่นได้ที่: http://localhost:{port}")
    print("=" * 65)
    try:
        socketio.run(app, host="0.0.0.0", port=port, debug=False, allow_unsafe_werkzeug=True)
    except Exception as e:
        print(f"CRITICAL SERVER EXCEPTION: {e}")
        traceback.print_exc()
