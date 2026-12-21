import time
import uuid
import copy
import math
import hmac
import re
import random
import threading
from core.loot_system import (
    get_initial_ground_spawns,
    get_active_ground_items as _loot_get_active,
    spawn_enemy_drop as _loot_spawn_drop,
)
from core.team_match import (
    TEAM_INFO,
    MAX_TEAM_SIZE,
    get_team_members,
    get_spawn_coords,
    reset_new_round,
    check_team_elimination_victory,
    BOT_CALLSIGNS_ALPHA,
    BOT_CALLSIGNS_BRAVO,
)

_CTRL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_SCRIPT_TAG_RE = re.compile(r"<\s*script[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _sanitize_plain_text(val, max_len: int = 40, strip_quotes: bool = False) -> str:
    if val is None:
        return ""
    s = str(val)
    s = _SCRIPT_TAG_RE.sub("", s)
    s = _HTML_TAG_RE.sub("", s)
    s = _CTRL_CHARS_RE.sub(" ", s)
    if strip_quotes:
        s = re.sub(r"[<>\"'`]", "", s)
    else:
        s = s.replace("<", "").replace(">", "")
    return s.strip()[:max_len]

DEFAULT_TARGETS = [
    {"id": "dummy1", "name": "หุ่นฝึกซ้อมยุทธวิธี 1", "x": 54, "y": 18, "hp": 400, "max_hp": 400, "exp_reward": 60, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy2", "name": "หุ่นฝึกซ้อมยุทธวิธี 2", "x": 55, "y": 18, "hp": 400, "max_hp": 400, "exp_reward": 60, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy3", "name": "หุ่นฝึกซ้อมยุทธวิธี 3", "x": 56, "y": 18, "hp": 400, "max_hp": 400, "exp_reward": 60, "is_dummy": True, "alive": True, "respawn_at": 0},
]


class GameRoom:
    def __init__(self, room_id: str, name: str, password: str = "", creator: str = "ระบบ"):
        self.id = str(room_id).strip()[:64]
        clean_name = _sanitize_plain_text(name, max_len=40, strip_quotes=True)
        self.name = clean_name or f"สมรภูมิ {self.id}"
        clean_pwd = _CTRL_CHARS_RE.sub("", str(password or "")).strip()[:64]
        self.password = clean_pwd
        self.has_password = bool(self.password)
        clean_creator = _sanitize_plain_text(creator, max_len=24, strip_quotes=True)
        self.creator = clean_creator or "ระบบ"
        self.created_at = time.time()
        self.lock = threading.RLock()
        self.status = "waiting"  # "waiting" (รอผู้เข้าร่วม) หรือ "playing" (กำลังเล่น)
        self.players = {}        # username -> player dict
        self.team_registry = {}  # username -> "alpha" | "bravo" (จำฝั่งถาวรตลอดแมตช์ ป้องกันรีเฟรช/เน็ตหลุดแล้วย้ายฝั่งมั่ว)
        self.match_state = {
            "round_num": 1,
            "max_rounds": 5,
            "alpha_wins": 0,
            "bravo_wins": 0,
            "round_over": False,
            "match_over": False,
            "winner_team": None,
            "match_winner": None,
            "next_round_at": 0.0,
            "match_over_at": 0.0,
            "first_blood": None,
        }
        if self.id in ("command_hq", "default"):
            self.name = "ห้องบัญชาการทหาร"
            self.map_name = "command_center.txt"
            from core.loot_system import get_command_hq_ground_spawns, COMMAND_HQ_TARGETS
            self.ground_items = get_command_hq_ground_spawns()
            self.targets = copy.deepcopy(COMMAND_HQ_TARGETS)
            self.status = "command_hq"
        else:
            self.map_name = "mission_base.txt"
            self.ground_items = get_initial_ground_spawns()
            self.targets = copy.deepcopy(DEFAULT_TARGETS)
            self.status = "waiting"
        self.chat_history = []
        self.chat_counter = 0
        self.last_activity = time.time()
        self.is_bot_demo = False

    def add_chat_message(self, sender: str, channel: str, message: str, team: str = None, map_name: str = None, audio_sfx: str = None):
        with self.lock:
            self.chat_counter = getattr(self, "chat_counter", 0) + 1
            now_str = time.strftime("%H:%M")
            clean_sender = _sanitize_plain_text(sender, max_len=24, strip_quotes=True) or "ผู้เล่น"
            clean_msg = _sanitize_plain_text(message, max_len=200, strip_quotes=False)
            if channel == "team":
                formatted = f"team {clean_sender}: {clean_msg}"
            elif channel == "global":
                formatted = f"โลก {clean_sender}: {clean_msg}"
            elif channel == "map":
                formatted = f"พื้นที่ {clean_sender}: {clean_msg}"
            else:
                formatted = f"ระบบ: {clean_msg}"

            entry = {
                "id": self.chat_counter,
                "sender": clean_sender,
                "channel": channel,    # 'global', 'map', 'team', 'system'
                "team": team,
                "map": map_name,
                "message": clean_msg,
                "formatted": formatted,
                "time": now_str,
                "audio_sfx": audio_sfx
            }
            self.chat_history.append(entry)
            if len(self.chat_history) > 200:
                self.chat_history.pop(0)
            self.touch()
            return entry

    def touch(self):
        self.last_activity = time.time()

    def register_team(self, username: str, team_id: str):
        """บันทึกฝั่งที่ผู้เล่นเลือกไว้ถาวรในห้องนี้ ป้องกันการสุ่มย้ายฝั่งเมื่อรีเฟรชหรือเน็ตหลุด"""
        if username and team_id in ("alpha", "bravo"):
            self.team_registry[username] = team_id

    def get_registered_team(self, username: str):
        """ดึงฝั่งที่ผู้เล่นเคยลงทะเบียนไว้ในห้องนี้"""
        if not username:
            return None
        return self.team_registry.get(username)

    def get_counts(self):
        now = time.time()
        humans = 0
        bots = 0
        alpha_humans = 0
        bravo_humans = 0
        alpha_total = 0
        bravo_total = 0
        spectators = 0
        for p in list(self.players.values()):
            if p.get("is_spectator"):
                if p.get("online", True) and (now - p.get("last_seen", 0) < 120):
                    spectators += 1
                continue
            if p.get("is_bot"):
                bots += 1
                if p.get("team") == "alpha":
                    alpha_total += 1
                elif p.get("team") == "bravo":
                    bravo_total += 1
            elif not p.get("is_bot") and (p.get("online") or (now - p.get("last_seen", 0) < 600)):
                humans += 1
                if p.get("team") == "alpha":
                    alpha_humans += 1
                    alpha_total += 1
                elif p.get("team") == "bravo":
                    bravo_humans += 1
                    bravo_total += 1
        # ป้องกันตัวเลขนับเกินความจุ 4v4 (สูงสุด 4 คนต่อทีม)
        alpha_total = min(4, alpha_total)
        bravo_total = min(4, bravo_total)
        bots = max(0, min(8 - humans, bots))
        return {
            "players": humans,
            "bots": bots,
            "total": min(8, humans + bots),
            "spectators": spectators,
            "alpha": alpha_total,
            "bravo": bravo_total,
            "alpha_humans": min(4, alpha_humans),
            "bravo_humans": min(4, bravo_humans),
            "is_full": humans >= 8,
            "alpha_full": alpha_humans >= 4,
            "bravo_full": bravo_humans >= 4,
        }

    def check_password(self, pwd: str) -> bool:
        if not self.has_password:
            return True
        candidate = _CTRL_CHARS_RE.sub("", str(pwd or "")).strip()[:64]
        return hmac.compare_digest(candidate, self.password)

    def is_registered_fighter(self, username: str) -> bool:
        """ตรวจว่าผู้เล่นเป็นนักรบที่อยู่ในปฏิบัติการนี้อยู่แล้วหรือไม่ (เพื่ออนุญาตให้เชื่อมกลับเมื่อเน็ตหลุด แต่กันคนนอกเข้าแทรกระหว่างรบ)"""
        uname = str(username or "").strip()
        if not uname:
            return False
        pl = self.players.get(uname)
        if pl and not pl.get("is_bot") and not pl.get("is_spectator"):
            return True
        if self.get_registered_team(uname) in ("alpha", "bravo"):
            return True
        return False

    def to_summary_dict(self):
        counts = self.get_counts()
        ms = self.match_state or {}
        rem_sec = 0
        if ms.get("round_over") and not ms.get("match_over"):
            next_at = float(ms.get("next_round_at", 0.0) or 0.0)
            if next_at > 0:
                rem_sec = max(1, int(math.ceil(next_at - time.time())))
        fighters = set()
        for uname, pl in list(self.players.items()):
            if pl and not pl.get("is_bot") and not pl.get("is_spectator"):
                fighters.add(uname)
        for uname, tid in list((getattr(self, "team_registry", None) or {}).items()):
            if tid in ("alpha", "bravo"):
                fighters.add(uname)
        return {
            "id": self.id,
            "name": self.name,
            "has_password": self.has_password,
            "creator": self.creator,
            "status": self.status,
            "status_label": "กำลังปฏิบัติการ" if self.status == "playing" else "กำลังรอผู้เข้าร่วม",
            "player_count": counts["players"],
            "bot_count": counts["bots"],
            "total_count": counts["total"],
            "spectator_count": counts["spectators"],
            "is_full": counts["is_full"],
            "alpha_full": counts["alpha_full"],
            "bravo_full": counts["bravo_full"],
            "max_players": 8,
            "alpha_count": counts["alpha"],
            "bravo_count": counts["bravo"],
            "alpha_humans": counts["alpha_humans"],
            "bravo_humans": counts["bravo_humans"],
            "alpha_name": TEAM_INFO["alpha"]["name"],
            "bravo_name": TEAM_INFO["bravo"]["name"],
            "fighters": sorted(fighters),
            "round_num": ms.get("round_num", 1),
            "max_rounds": ms.get("max_rounds", 5),
            "round_over": bool(ms.get("round_over", False)),
            "match_over": bool(ms.get("match_over", False)),
            "round_remaining_sec": rem_sec,
            "created_at": self.created_at,
        }

    def get_active_ground_items(self, x=None, y=None):
        return _loot_get_active(x, y, items_list=self.ground_items)

    def spawn_ground_drop(self, x: int, y: int, is_boss: bool = False):
        r_num = int((self.match_state or {}).get("round_num", 1) or 1)
        return _loot_spawn_drop(x, y, is_boss=is_boss, items_list=self.ground_items, round_num=r_num)

    def spawn_drop(self, x: int, y: int, is_boss: bool = False):
        return self.spawn_ground_drop(x, y, is_boss=is_boss)

    def refresh_ground_items_for_round(self, round_num=None):
        """สุ่มวางปืน แม็กกาซีน และถุงเลือดชุดใหม่ทั่วแผนที่ตามระดับของรอบการแข่งขัน"""
        if self.id in ("command_hq", "default"):
            return
        r_num = int(round_num if round_num is not None else ((self.match_state or {}).get("round_num", 1) or 1))
        self.ground_items = get_initial_ground_spawns(round_num=r_num, map_name=self.map_name)

    def check_target_respawns(self):
        now = time.time()
        for t in self.targets:
            if not t.get("alive", True) and t.get("respawn_at", 0) > 0 and now >= t["respawn_at"]:
                t["alive"] = True
                t["hp"] = t["max_hp"]
                t["respawn_at"] = 0.0

    def reset_round(self, increment_round=True):
        if self.id in ("command_hq", "default"):
            self.status = "waiting"
            return "ห้องบัญชาการทหารเป็นพื้นที่ปลอดภัยและฝึกซ้อม ไม่สามารถเริ่มรอบการรบได้"
        self.touch()
        msg = reset_new_round(self.players, match_state=self.match_state, increment_round=increment_round)
        self.refresh_ground_items_for_round(self.match_state.get("round_num", 1))
        return msg

    def reset_match(self, reset_inventory=False):
        if self.id in ("command_hq", "default"):
            self.status = "waiting"
            return "ห้องบัญชาการทหารเป็นพื้นที่ปลอดภัยและฝึกซ้อม ไม่สามารถเริ่มแมตช์การรบได้"
        self.touch()
        from core.team_match import reset_match_state
        msg = reset_match_state(self.players, match_state=self.match_state, reset_inventory=reset_inventory)
        self.refresh_ground_items_for_round(1)
        return msg

    def check_victory(self):
        if self.id in ("command_hq", "default"):
            return None, ""
        return check_team_elimination_victory(self.players, match_state=self.match_state)

    def spawn_bot_for_team(self, team_id: str):
        """เพิ่มบอท AI เข้าสู่ทีมที่ระบุในห้องนี้ (ห้ามสร้างในห้องบัญชาการทหาร)"""
        if self.id in ("command_hq", "default"):
            return None, "ไม่สามารถเพิ่มบอทในห้องบัญชาการทหารได้ กรุณาสร้างปฏิบัติการก่อน"
        import app
        return app.spawn_bot_for_team(team_id, room_id=self.id)


class RoomManager:
    def __init__(self):
        self.rooms = {}
        self.lock = threading.Lock()
        self.on_room_removed = None

    def get_all_rooms(self):
        with self.lock:
            return list(self.rooms.values())

    def get_room(self, room_id: str):
        with self.lock:
            return self.rooms.get(str(room_id))

    def get_or_create_room(self, room_id: str, name: str = None, password: str = "", creator: str = "ผู้เล่น"):
        with self.lock:
            rid = str(room_id).strip()[:64]
            if rid in self.rooms:
                return self.rooms[rid]
            room = GameRoom(rid, name or f"ห้อง {rid}", password, creator)
            self.rooms[rid] = room
            return room

    def _normalize_room_name(self, name: str) -> str:
        clean = _sanitize_plain_text(name, max_len=40, strip_quotes=True)
        return re.sub(r"\s+", " ", clean).strip().lower()

    def is_room_name_taken(self, name: str, exclude_room_id: str = None) -> bool:
        norm = self._normalize_room_name(name)
        if not norm:
            return False
        if norm in ("command_hq", "default", "ห้องบัญชาการทหาร"):
            return True
        with self.lock:
            for rid, r in self.rooms.items():
                if rid in ("command_hq", "default"):
                    continue
                if exclude_room_id and rid == str(exclude_room_id):
                    continue
                if self._normalize_room_name(r.name) == norm:
                    return True
            return False

    def create_room(self, name: str, password: str = "", creator: str = "ผู้เล่น", room_id: str = None, allow_duplicate: bool = False):
        self.clean_idle_rooms()
        clean_name = _sanitize_plain_text(name, max_len=40, strip_quotes=True)
        norm_name = self._normalize_room_name(clean_name)
        if not norm_name:
            raise ValueError("EMPTY_ROOM_NAME")
        if norm_name in ("command_hq", "default", "ห้องบัญชาการทหาร"):
            raise ValueError("RESERVED_ROOM_NAME")

        with self.lock:
            if not allow_duplicate:
                for rid, r in self.rooms.items():
                    if rid in ("command_hq", "default"):
                        continue
                    if self._normalize_room_name(r.name) == norm_name:
                        raise ValueError("DUPLICATE_ROOM_NAME")

            if not room_id or str(room_id).strip() in ("command_hq", "default"):
                room_id = f"room_{uuid.uuid4().hex[:6]}"
                while room_id in self.rooms:
                    room_id = f"room_{uuid.uuid4().hex[:6]}"
            else:
                room_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(room_id).strip())[:40] or f"room_{uuid.uuid4().hex[:6]}"
                while room_id in self.rooms:
                    room_id = f"{room_id[:33]}_{uuid.uuid4().hex[:6]}"
            room = GameRoom(room_id, clean_name, password, creator)
            self.rooms[room_id] = room
            return room

    def list_rooms(self):
        # ทำความสะอาดห้องค้าง / ห้องร้าง / ห้องไม่มีคนเล่นก่อนคืนค่ารายชื่อห้องเสมอ
        self.clean_idle_rooms()
        with self.lock:
            # ไม่แสดงห้อง command_hq และ default ในรายชื่อห้องออกปฏิบัติการ (เพราะเป็นห้องศูนย์กลาง)
            res = [
                r.to_summary_dict() for r in self.rooms.values()
                if r.id not in ("command_hq", "default")
            ]
            res.sort(key=lambda x: -x["created_at"])
            return res

    def delete_room(self, room_id: str, reason: str = "explicit"):
        removed_room = None
        with self.lock:
            rid = str(room_id)
            if rid in self.rooms:
                removed_room = self.rooms.pop(rid)
        if removed_room is not None:
            cb = getattr(self, "on_room_removed", None)
            if callable(cb):
                try:
                    cb(removed_room, reason)
                except Exception:
                    pass
            return True
        return False

    def clean_idle_rooms(
        self,
        max_idle_sec: int = 600,
        waiting_offline_sec: int = 120,
        waiting_idle_sec: int = 900,
        match_over_idle_sec: int = 300,
    ):
        """
        ระบบกำจัดห้องร้างอัตโนมัติอัจฉริยะ (แยกตามสถานะห้อง และไม่นับผู้ชม spectator เป็นนักรบค้างห้อง):
        1. ห้องศูนย์กลาง (command_hq, default): ห้ามลบเด็ดขาด
        2. ห้องที่เพิ่งสร้างใหม่ (< 15 วินาที): ยังไม่ลบ เผื่อจังหวะผู้สร้างกำลังเข้าห้อง
        3. ห้องที่แข่งจบ 5/5 รอบแล้ว (match_over): หากไม่มีใครกดเริ่มใหม่เกิน 5 นาที (300 วิ) ลบอัตโนมัติแม้ยังเปิดแท็บค้างไว้
        4. ห้องรอเริ่ม (waiting):
           - ไม่มีนักรบคนจริงเหลือเลย (หรือมีแต่ผู้ชม/บอท) -> ลบทันที
           - ทุกคนออฟไลน์/ปิดแท็บเกิน 2 นาที (120 วิ) -> ลบทันที (คืนชื่อปฏิบัติการไว)
           - เปิดห้องรอทิ้งไว้เกิน 15 นาที (900 วิ) โดยไม่กดเริ่มรบ -> ลบอัตโนมัติ
        5. ห้องกำลังรบ (playing):
           - ไม่มีนักรบคนจริงเหลือเลยและว่างเกิน 60 วินาที -> ลบอัตโนมัติ
           - นักรบคนจริงทุกคนออฟไลน์/เน็ตหลุดเกิน max_idle_sec (10 นาที = 600 วิ) -> ลบอัตโนมัติ (ยังคงรองรับ F5/เน็ตสะดุดเต็ม 10 นาที)
        """
        removed_entries = []
        with self.lock:
            now = time.time()
            for rid, r in list(self.rooms.items()):
                if rid in ("command_hq", "default"):
                    # ล้างรายชื่อผู้เล่นที่ออฟไลน์ค้างในห้องบัญชาการทหารเกิน 15 นาที เพื่อไม่ให้สะสมในหน่วยความจำ
                    with r.lock:
                        r.status = "waiting"
                        stale_hq = [
                            u for u, pl in list(r.players.items())
                            if pl and (pl.get("is_bot") or (not pl.get("online", False) and (now - float(pl.get("last_seen", 0.0) or 0.0)) >= 900.0))
                        ]
                        for u in stale_hq:
                            r.players.pop(u, None)
                    continue

                room_age = now - r.created_at
                if room_age < 15.0:
                    continue

                idle_time = now - r.last_activity
                ms = getattr(r, "match_state", None) or {}
                players_vals = list(r.players.values())

                # นับเฉพาะผู้เล่นคนจริง (ไม่นับบอท AI และไม่นับผู้ชม spectator)
                human_fighters = [
                    p for p in players_vals
                    if not p.get("is_bot") and not p.get("is_spectator")
                ]
                online_spectators = [
                    p for p in players_vals
                    if p.get("is_spectator") and p.get("online", True) and (now - float(p.get("last_seen", 0.0) or 0.0) < 120.0)
                ]
                any_human_online = any(bool(p.get("online")) for p in human_fighters)
                latest_human_seen = max((float(p.get("last_seen", 0.0) or 0.0) for p in human_fighters), default=0.0)
                offline_elapsed = (now - latest_human_seen) if latest_human_seen > 0 else idle_time

                reason = None
                if getattr(r, "is_bot_demo", False):
                    # ห้องสาธิตบอท 4v4 สำหรับผู้ชม: อยู่ได้ตลอดตราบเท่าที่ยังมีผู้ชมออนไลน์ และลบทันทีหลังผู้ชมออกหมด 20 วิ
                    if not online_spectators and idle_time >= 20.0:
                        reason = "bot_demo_no_spectators"
                    elif ms.get("match_over"):
                        ended_at = float(ms.get("match_over_at", 0.0) or 0.0) or r.last_activity
                        if (now - ended_at) >= match_over_idle_sec:
                            reason = "match_over_timeout"
                elif ms.get("match_over"):
                    ended_at = float(ms.get("match_over_at", 0.0) or 0.0) or r.last_activity
                    if (now - ended_at) >= match_over_idle_sec:
                        reason = "match_over_timeout"
                    elif not human_fighters and idle_time >= 30.0:
                        reason = "match_over_empty"
                    elif (not any_human_online) and offline_elapsed >= waiting_offline_sec:
                        reason = "match_over_offline"
                elif r.status == "waiting":
                    if not human_fighters:
                        reason = "waiting_empty"
                    elif (not any_human_online) and offline_elapsed >= waiting_offline_sec:
                        reason = "waiting_offline_timeout"
                    elif idle_time >= waiting_idle_sec:
                        reason = "waiting_idle_timeout"
                else:
                    # status == "playing"
                    if not human_fighters and idle_time >= 60.0:
                        reason = "playing_empty"
                    elif (not any_human_online) and offline_elapsed >= max_idle_sec:
                        reason = "playing_offline_timeout"

                if reason:
                    removed_entries.append((self.rooms.pop(rid), reason))

        cb = getattr(self, "on_room_removed", None)
        if callable(cb):
            for room_obj, reason in removed_entries:
                try:
                    cb(room_obj, reason)
                except Exception:
                    pass
        return len(removed_entries)


ROOM_MANAGER = RoomManager()
