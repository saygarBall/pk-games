"""
Tactical Human-like Bot AI Engine for 'ปฏิบัติการ ล่าฆ่า บ้า โหด'
Implements:
  1. Cover Retreat & Self-Heal (uses blood bags behind wall cover + picks up ground blood bags)
  2. Sensory AI (LOS + Sound Hearing radius for gunfire/footsteps/reload/heal + Last-Known Memory + Patrol)
  3. Squad Roles (assault / flanker / medic) + Human Buddy Escort + Smart Pre-Revive Staging
  4. Natural, Strictly Throttled Tactical Team Radio Callouts (zero spam)
  5. Human-like Movement, Peek-and-Cover, Weapon-Range Spacing, Corner Checks & Moving-Target Accuracy Fairness
"""
import math
import random
import time

from core.game_map import get_tile, get_direction_delta, get_direction_name, MAP_WIDTH, MAP_HEIGHT
from core.team_match import has_clear_line_of_sight, get_team_members, REVIVE_COOLDOWN_SEC

# Sensory hearing radii (in map tiles/steps)
SOUND_HEAR_RADIUS = {
    "gunshot": 36.0,
    "reload": 16.0,
    "heal": 14.0,
    "footstep": 12.0,
    "teammate_damaged": 45.0,
    "teammate_downed": 50.0,
}

MEMORY_TTL_SEC = 14.0
SENSORY_LOG_TTL_SEC = 18.0
SENSORY_LOG_MAX = 48

# Strict anti-spam cooldowns for bot team radio callouts
TEAM_RADIO_COOLDOWN_SEC = 16.0
BOT_RADIO_COOLDOWN_SEC = 24.0
RADIO_KIND_COOLDOWN_SEC = 24.0
TEAM_ORDER_COOLDOWN_SEC = 5.0

VALID_TEAM_ORDERS = ("normal", "rescue", "focus_target", "evade", "regroup", "hold")
TEAM_ORDER_LABELS = {
    "normal": "สถานการณ์ปกติ",
    "rescue": "เข้าช่วยเพื่อน",
    "focus_target": "โจมตีเป้าหมาย",
    "evade": "หลบหนีเอาชีวิตรอด",
    "regroup": "รวมพลตามฉันมา",
    "hold": "ตั้งรับคุมพื้นที่",
}
TEAM_ORDER_RADIO_EVENT = {
    "normal": "order_normal",
    "rescue": "order_rescue",
    "focus_target": "order_focus",
    "evade": "order_evade",
    "regroup": "order_regroup",
    "hold": "order_hold",
}

# มุมรอบนอกแผนที่สำหรับโหมด "หลบหนีเอาชีวิตรอด" (กระจายบอทไปคนละทิศ ไม่เกาะกลุ่ม)
PERIMETER_EVADE_ANCHORS = [
    (12, 16),
    (88, 16),
    (12, 84),
    (88, 84),
    (12, 50),
    (88, 50),
]

# Tactical patrol anchor points per lane (for mission_base.txt 100x100)
LANE_PATROL_WAYPOINTS = {
    "west": [(24, 34), (24, 50), (24, 66), (34, 50)],
    "center": [(50, 36), (50, 50), (50, 64), (44, 50), (56, 50)],
    "east": [(76, 34), (76, 50), (76, 66), (66, 50)],
}


def ensure_room_ai_state(room):
    if not hasattr(room, "_bot_sensory_events") or room._bot_sensory_events is None:
        room._bot_sensory_events = []
    if not hasattr(room, "_team_radio_last_ts") or room._team_radio_last_ts is None:
        room._team_radio_last_ts = {"alpha": 0.0, "bravo": 0.0}
    if not hasattr(room, "_team_radio_kind_ts") or room._team_radio_kind_ts is None:
        room._team_radio_kind_ts = {"alpha": {}, "bravo": {}}
    if not hasattr(room, "_team_intel") or room._team_intel is None:
        room._team_intel = {"alpha": {}, "bravo": {}}
    if not hasattr(room, "_team_orders") or room._team_orders is None:
        room._team_orders = {
            "alpha": {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0},
            "bravo": {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0},
        }


def reset_room_ai_memory(room):
    """ล้างความทรงจำเสียง/ตำแหน่งศัตรู และรีเซ็ตคำสั่งทีมกลับเป็นสถานการณ์ปกติเมื่อเริ่มรอบใหม่"""
    if not room:
        return
    room._bot_sensory_events = []
    room._team_radio_last_ts = {"alpha": 0.0, "bravo": 0.0}
    room._team_radio_kind_ts = {"alpha": {}, "bravo": {}}
    room._team_intel = {"alpha": {}, "bravo": {}}
    room._team_orders = {
        "alpha": {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0},
        "bravo": {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0},
    }
    for p in list(room.players.values()):
        p["known_enemies"] = {}
        p["patrol_target"] = None
        p["cover_peek_until"] = 0.0
        p["last_radio_ts"] = 0.0
        p["escort_announced"] = False
        p["evade_anchor"] = None
        p["hold_anchor"] = None
    assign_bot_roles(room)


def get_team_order(room, team_id: str) -> dict:
    if not room or team_id not in ("alpha", "bravo"):
        return {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0}
    ensure_room_ai_state(room)
    return dict(room._team_orders.get(team_id) or {"order": "normal", "issuer": "", "target": "", "label": TEAM_ORDER_LABELS["normal"], "set_at": 0.0})


def _find_walkable_near(map_name: str, tx: int, ty: int, radius: int = 4):
    tile = get_tile(map_name, tx, ty, 0)
    if tile and tile.get("where") != "wall":
        return (tx, ty)
    for r in range(1, radius + 1):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if abs(dx) + abs(dy) != r:
                    continue
                nx, ny = max(2, min(MAP_WIDTH - 2, tx + dx)), max(2, min(MAP_HEIGHT - 2, ty + dy))
                t = get_tile(map_name, nx, ny, 0)
                if t and t.get("where") != "wall":
                    return (nx, ny)
    return (tx, ty)


def set_team_order(room, team_id: str, order_type: str, issuer_username: str, target_username: str = "", bypass_cooldown: bool = False):
    """
    ตั้งค่าคำสั่งด่วนยุทธวิธีของทีม (มีผลเฉพาะบอทแท้ is_bot และผู้เล่นที่ถูกบอทควบคุมแทน bot_takeover เท่านั้น
    ห้ามไปควบคุมผู้เล่นคนจริงที่ออนไลน์อยู่เด็ดขาด — คนจริงจะรับแค่เสียงวิทยุและข้อความแจ้งเตือน)
    คืนค่า (ok, reason_or_order_dict)
    """
    if not room or team_id not in ("alpha", "bravo"):
        return False, "ไม่พบทีมที่ต้องการสั่งการ"
    if order_type not in VALID_TEAM_ORDERS:
        return False, "ไม่รู้จักคำสั่งยุทธวิธีนี้"
    ensure_room_ai_state(room)
    now = time.time()
    prev = room._team_orders.get(team_id) or {}
    if not bypass_cooldown and (now - float(prev.get("set_at", 0.0) or 0.0)) < TEAM_ORDER_COOLDOWN_SEC:
        rem = max(1, int(math.ceil(TEAM_ORDER_COOLDOWN_SEC - (now - float(prev.get("set_at", 0.0) or 0.0)))))
        return False, f"เพิ่งออกคำสั่งทีมไป โปรดรออีก {rem} วินาที"

    label = TEAM_ORDER_LABELS[order_type]
    if order_type == "focus_target" and target_username:
        label = f"โจมตีเป้าหมาย: {target_username}"

    order_info = {
        "order": order_type,
        "issuer": issuer_username or "",
        "target": target_username or "",
        "label": label,
        "set_at": now,
    }
    room._team_orders[team_id] = order_info

    # กำหนดจุดหมายเฉพาะตัวให้เฉพาะบอทแท้ (is_bot) และผู้เล่นที่หลุดจนโดนบอทคุมแทน (bot_takeover)
    ai_units = [
        p for p in room.players.values()
        if (p.get("is_bot") or p.get("bot_takeover"))
        and not p.get("is_spectator")
        and p.get("team") == team_id
    ]
    ai_units.sort(key=lambda u: u.get("username", ""))
    anchors = list(PERIMETER_EVADE_ANCHORS)
    random.shuffle(anchors)
    for idx, u in enumerate(ai_units):
        if order_type == "evade":
            raw_a = anchors[idx % len(anchors)]
            u["evade_anchor"] = _find_walkable_near(u.get("map", "mission_base.txt"), raw_a[0], raw_a[1])
            u["hold_anchor"] = None
        elif order_type == "hold":
            u["hold_anchor"] = (u.get("x", 50), u.get("y", 50))
            u["evade_anchor"] = None
        else:
            u["evade_anchor"] = None
            u["hold_anchor"] = None

    return True, order_info


def pick_best_evade_destination(room, bot, enemies):
    """เลือกจุดหลบหนีรอบนอกแผนที่ที่ห่างจากศัตรูมากที่สุด (แต่ละบอทกระจายคนละมุม)"""
    anchor = bot.get("evade_anchor")
    if anchor and enemies:
        # ถ้าศัตรูอยู่ใกล้จุดหนีเดิม (< 14 ก้าว) ให้เปลี่ยนไปมุมรอบนอกที่ห่างศัตรูที่สุดทันที
        min_d = min(abs(anchor[0] - e["x"]) + abs(anchor[1] - e["y"]) for e in enemies)
        if min_d < 14:
            best_a = max(
                PERIMETER_EVADE_ANCHORS,
                key=lambda pt: min(abs(pt[0] - e["x"]) + abs(pt[1] - e["y"]) for e in enemies)
            )
            anchor = _find_walkable_near(bot.get("map", "mission_base.txt"), best_a[0], best_a[1])
            bot["evade_anchor"] = anchor
    if not anchor:
        if enemies:
            best_a = max(
                PERIMETER_EVADE_ANCHORS,
                key=lambda pt: min(abs(pt[0] - e["x"]) + abs(pt[1] - e["y"]) for e in enemies)
            )
        else:
            best_a = random.choice(PERIMETER_EVADE_ANCHORS)
        anchor = _find_walkable_near(bot.get("map", "mission_base.txt"), best_a[0], best_a[1])
        bot["evade_anchor"] = anchor
    return anchor


def record_sensory_event(room, actor: str, team: str, x: int, y: int, kind: str, radius: float = None):
    """บันทึกเสียงหรือเหตุการณ์ในแผนที่ให้บอทรับรู้ตามระยะได้ยินจริง (ไม่มี Wallhack)"""
    if not room or room.id in ("command_hq", "default") or room.status != "playing":
        return
    if team not in ("alpha", "bravo"):
        return
    ensure_room_ai_state(room)
    now = time.time()
    rad = float(radius if radius is not None else SOUND_HEAR_RADIUS.get(kind, 14.0))
    events = room._bot_sensory_events
    events.append({
        "ts": now,
        "actor": actor,
        "team": team,
        "x": int(x),
        "y": int(y),
        "kind": kind,
        "radius": rad,
    })
    # ตัดเหตุการณ์เก่าเกินเวลาออก
    cutoff = now - SENSORY_LOG_TTL_SEC
    if len(events) > SENSORY_LOG_MAX or (events and events[0]["ts"] < cutoff):
        room._bot_sensory_events = [ev for ev in events if ev["ts"] >= cutoff][-SENSORY_LOG_MAX:]


def assign_bot_roles(room):
    """กำหนดบทบาทให้บอทในแต่ละทีมอย่างสมดุล (medic, flanker, assault)"""
    if not room:
        return
    role_order = ["medic", "flanker", "assault", "assault"]
    lane_for_role = {
        "medic": "center",
        "flanker": random.choice(["west", "east"]),
        "assault": "center",
    }
    for team_id in ("alpha", "bravo"):
        bots = [
            p for p in room.players.values()
            if (p.get("is_bot") or p.get("bot_takeover"))
            and not p.get("is_spectator")
            and p.get("team") == team_id
        ]
        bots.sort(key=lambda b: b.get("username", ""))
        flanker_lanes = ["west", "east"]
        random.shuffle(flanker_lanes)
        flank_idx = 0
        for idx, b in enumerate(bots):
            role = role_order[idx % len(role_order)]
            b["ai_role"] = role
            if role == "flanker":
                b["preferred_lane"] = flanker_lanes[flank_idx % 2]
                flank_idx += 1
            elif not b.get("preferred_lane"):
                b["preferred_lane"] = lane_for_role.get(role, "center")


def _cardinal_thai_dir(from_x: int, from_y: int, to_x: int, to_y: int) -> str:
    dx = to_x - from_x
    dy = to_y - from_y
    if abs(dx) >= abs(dy):
        return "ทิศตะวันออก" if dx >= 0 else "ทิศตะวันตก"
    return "ทิศเหนือ" if dy >= 0 else "ทิศใต้"


def maybe_bot_radio_callout(room, bot, kind: str, emit_team_chat_fn, **kwargs) -> bool:
    """
    ส่งข้อความวิทยุทีมสั้นๆ ที่เป็นธรรมชาติของบอท พร้อมตัวคุมความถี่เข้มงวดไม่ให้รกแชทหรือรบกวน Screen Reader
    - จำกัดสูงสุด 1 ข้อความต่อทีม ทุกๆ 16 วินาที
    - บอทแต่ละตัวพูดห่างกันอย่างน้อย 24 วินาที
    - พูดเฉพาะเมื่อมีผู้เล่นคนจริงออนไลน์อยู่ในทีมเดียวกันเท่านั้น
    """
    if not room or not bot or not emit_team_chat_fn:
        return False
    team = bot.get("team")
    if team not in ("alpha", "bravo"):
        return False

    # พูดเฉพาะเมื่อมีผู้เล่นคนจริงออนไลน์ในทีมเดียวกัน
    has_online_human = any(
        (not m.get("is_bot")) and (not m.get("is_spectator")) and m.get("online", False)
        for m in room.players.values()
        if m.get("team") == team
    )
    if not has_online_human:
        return False

    ensure_room_ai_state(room)
    now = time.time()

    # Team-wide anti-spam gate
    if now - room._team_radio_last_ts.get(team, 0.0) < TEAM_RADIO_COOLDOWN_SEC:
        return False
    # Per-bot anti-spam gate
    if now - float(bot.get("last_radio_ts", 0.0) or 0.0) < BOT_RADIO_COOLDOWN_SEC:
        return False
    # Per-kind anti-spam gate (prevent repeating same type of callout rapidly)
    kind_key = f"{kind}:{kwargs.get('dedupe', '')}"
    last_kind_ts = room._team_radio_kind_ts[team].get(kind_key, 0.0)
    if now - last_kind_ts < RADIO_KIND_COOLDOWN_SEC:
        return False

    msg = ""
    if kind == "spotted":
        ex, ey = kwargs.get("ex", bot["x"]), kwargs.get("ey", bot["y"])
        d_th = _cardinal_thai_dir(bot["x"], bot["y"], ex, ey)
        templates = [
            f"พบข้าศึกทาง{d_th} แถวพิกัด ({ex}, {ey}) ระวังตัวด้วย",
            f"เห็นฝั่งตรงข้ามอยู่ทาง{d_th} ({ex}, {ey}) กำลังเข้าปะทะ",
            f"มีศัตรูโผล่ทาง{d_th} พิกัด ({ex}, {ey}) ครับ",
        ]
        msg = random.choice(templates)
    elif kind == "reviving":
        mate = kwargs.get("mate_name", "เพื่อน")
        templates = [
            f"กำลังวิ่งไปช่วยชุบ {mate} นะ คุ้มกันให้ที",
            f"เห็น {mate} ล้มอยู่ เดี๋ยวผมเข้าไปชุบให้",
            f"รอแป๊บ {mate} กำลังรีบเข้าไปช่วย!",
        ]
        msg = random.choice(templates)
    elif kind == "healing":
        if random.random() > 0.45:
            return False
        templates = [
            "บาดเจ็บหนัก ขอหลบหลังกำบังเติมเลือดแป๊บนะ",
            "เลือดเหลือน้อย ขอถอยไปปฐมพยาบาลก่อน",
        ]
        msg = random.choice(templates)
    elif kind == "escort":
        human_name = kwargs.get("human_name", "หัวหน้า")
        if bot.get("escort_announced"):
            return False
        bot["escort_announced"] = True
        templates = [
            f"เดี๋ยวผมตามคุ้มกันหลังให้ครับ {human_name}",
            f"ลุยเลย {human_name} ผมช่วยระวังมุมให้",
        ]
        msg = random.choice(templates)
    else:
        return False

    room._team_radio_last_ts[team] = now
    room._team_radio_kind_ts[team][kind_key] = now
    bot["last_radio_ts"] = now
    try:
        emit_team_chat_fn(room, bot, msg)
        return True
    except Exception:
        return False


def update_bot_perception(room, bot, active_enemies, now):
    """
    อัปเดตการรับรู้ของบอทจาก:
      1) การมองเห็นจริง (Line of Sight ในระยะสายตา)
      2) การได้ยินเสียง (เสียงปืน/ฝีเท้า/รีโหลด/ฮีล/เพื่อนโดนยิง)
      3) ข้อมูลข่าวกรองจากเพื่อนร่วมทีมที่เห็นศัตรูเมื่อไม่นานนี้
    คืนค่า (visible_enemies, remembered_targets)
    """
    ensure_room_ai_state(room)
    known = bot.setdefault("known_enemies", {})
    enemy_team = "bravo" if bot.get("team") == "alpha" else "alpha"
    enemy_by_name = {e["username"]: e for e in active_enemies}

    # 1. ลบความทรงจำที่หมดอายุหรือศัตรูล้มไปแล้ว
    for ename in list(known.keys()):
        mem = known[ename]
        if ename not in enemy_by_name or (now - mem.get("ts", 0.0)) > MEMORY_TTL_SEC:
            known.pop(ename, None)
            continue
        # หากบอทเดินไปถึงจุดที่จำไว้แล้วไม่เจอใคร ให้เคลียร์ความทรงจำจุดนั้น
        if not mem.get("direct", False):
            dist_to_mem = abs(mem["x"] - bot["x"]) + abs(mem["y"] - bot["y"])
            if dist_to_mem <= 2 and (now - mem.get("ts", 0.0)) > 1.2:
                known.pop(ename, None)

    # 2. การมองเห็นตรง (Direct Line of Sight)
    cur_slot = bot.get("slots", {}).get(str(bot.get("current_slot", "2")), {})
    sight_range = max(26, int(cur_slot.get("range", 14)) + 8)
    visible_enemies = []
    newly_spotted = None

    for e in active_enemies:
        dist_manhattan = abs(e["x"] - bot["x"]) + abs(e["y"] - bot["y"])
        if dist_manhattan > sight_range + 4:
            continue
        can_see, dist, _ = has_clear_line_of_sight(bot["map"], bot["x"], bot["y"], e["x"], e["y"])
        if can_see and dist <= sight_range:
            visible_enemies.append((dist, e))
            was_known_direct = known.get(e["username"], {}).get("direct", False)
            known[e["username"]] = {
                "x": e["x"],
                "y": e["y"],
                "ts": now,
                "direct": True,
                "source": "sight",
            }
            # แชร์ข่าวกรองให้ทีมเดียวกัน
            room._team_intel[bot["team"]][e["username"]] = {
                "x": e["x"],
                "y": e["y"],
                "ts": now,
                "spotter": bot["username"],
            }
            if not was_known_direct and newly_spotted is None:
                newly_spotted = e

    # 3. การได้ยินเสียงในระยะจริง (Auditory Perception)
    for ev in room._bot_sensory_events:
        if (now - ev["ts"]) > 8.0:
            continue
        if ev["team"] != enemy_team:
            continue
        actor = ev["actor"]
        if actor not in enemy_by_name:
            continue
        dist_ev = math.hypot(ev["x"] - bot["x"], ev["y"] - bot["y"])
        if dist_ev <= ev["radius"]:
            prev = known.get(actor)
            if not prev or ev["ts"] > prev.get("ts", 0.0):
                known[actor] = {
                    "x": ev["x"],
                    "y": ev["y"],
                    "ts": ev["ts"],
                    "direct": False,
                    "source": ev["kind"],
                }

    # 4. รับข่าวกรองจากเพื่อนร่วมทีมในระยะวิทยุ/สายตาใกล้เคียง (ภายใน 6 วินาที)
    team_intel = room._team_intel.get(bot["team"], {})
    for ename, info in list(team_intel.items()):
        if (now - info["ts"]) > 6.5 or ename not in enemy_by_name:
            team_intel.pop(ename, None)
            continue
        prev = known.get(ename)
        if not prev or info["ts"] > prev.get("ts", 0.0):
            known[ename] = {
                "x": info["x"],
                "y": info["y"],
                "ts": info["ts"],
                "direct": False,
                "source": "team_intel",
            }

    visible_enemies.sort(key=lambda item: item[0])
    remembered = [
        (abs(m["x"] - bot["x"]) + abs(m["y"] - bot["y"]), ename, m)
        for ename, m in known.items()
    ]
    remembered.sort(key=lambda item: item[0])
    return [e for _, e in visible_enemies], remembered, newly_spotted


def is_tile_exposed_to_any(map_name: str, tx: int, ty: int, threats) -> bool:
    for e in threats:
        can_see, _, _ = has_clear_line_of_sight(map_name, tx, ty, e["x"], e["y"])
        if can_see:
            return True
    return False


def find_cover_tile(room, bot, threats, is_occupied_fn, max_radius: int = 4):
    """
    ค้นหาช่องเดินได้ใกล้ตัวที่หลบพ้นแนวสายตา (Line of Sight) ของศัตรูทั้งหมด
    เพื่อให้บอทถอยหลบหลังกำแพงไปเติมเลือด รีโหลด หรือโผล่ยิงสลับหลบมุม (Peek & Cover)
    """
    if not threats:
        return None
    bx, by = bot["x"], bot["y"]
    map_name = bot["map"]
    best_tile = None
    best_score = -9999.0

    for r in range(1, max_radius + 1):
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if abs(dx) + abs(dy) != r:
                    continue
                nx, ny = bx + dx, by + dy
                if nx < 1 or ny < 1 or nx >= MAP_WIDTH - 1 or ny >= MAP_HEIGHT - 1:
                    continue
                tile = get_tile(map_name, nx, ny, 0)
                if not tile or tile.get("where") == "wall":
                    continue
                if is_occupied_fn(room, nx, ny, bot["username"]):
                    continue
                if is_tile_exposed_to_any(map_name, nx, ny, threats):
                    continue
                # ให้คะแนนสูงกับที่กำบังที่อยู่ใกล้บอท (เข้าถึงเร็ว) และอยู่ห่างจากศัตรูพอเหมาะ
                min_threat_dist = min(abs(nx - e["x"]) + abs(ny - e["y"]) for e in threats)
                score = -r * 3.0 + min(12.0, min_threat_dist * 0.6)
                if score > best_score:
                    best_score = score
                    best_tile = (nx, ny)
        if best_tile is not None:
            return best_tile
    return best_tile


def bot_try_self_heal(room, bot, visible_enemies, now, emit_spatial_fn, step_towards_fn, is_occupied_fn, emit_team_chat_fn):
    """
    ข้อ 1: บอทรู้จักถอยเข้าหลังกำแพงแล้วกดใช้ถุงเลือดเติมเลือดตัวเอง (พร้อมเสียง syringe.ogg 3 มิติ)
    คืนค่า True หากบอทดำเนินการถอยหาที่กำบังหรือกดฮีลในเทิร์นนี้
    """
    hp = int(bot.get("hp", 0) or 0)
    max_hp = max(1, int(bot.get("max_hp", 1000) or 1000))
    bags = int(bot.get("blood_bags", 0) or 0)
    if bags <= 0 or hp >= int(max_hp * 0.42):
        return False

    # คูลดาวน์การกดเติมเลือดของบอท 2.2 วินาที (สมจริง ไม่ปั๊มรัวเกินคน)
    if now - float(bot.get("last_heal_time", 0.0) or 0.0) < 2.2:
        return False

    exposed = bool(visible_enemies) and is_tile_exposed_to_any(bot["map"], bot["x"], bot["y"], visible_enemies)
    if exposed:
        cover = find_cover_tile(room, bot, visible_enemies, is_occupied_fn, max_radius=4)
        if cover:
            maybe_bot_radio_callout(room, bot, "healing", emit_team_chat_fn, dedupe=bot["username"])
            if step_towards_fn(bot, cover[0], cover[1], room=room):
                bot["aiming_at"] = None
                return True
        # หากเลือดวิกฤต (<22%) และไม่มีที่กำบังใกล้ๆ ให้กดฮีลฉุกเฉินเลย
        if hp >= int(max_hp * 0.22):
            return False

    # ปลอดภัยหลังกำบัง (หรือฉุกเฉิน) -> กดใช้ถุงเลือดทันที!
    heal_amt = random.randint(200, 400)
    bot["blood_bags"] = max(0, bags - 1)
    bot["hp"] = min(max_hp, hp + heal_amt)
    bot["last_heal_time"] = now
    bot["aiming_at"] = None
    bot["next_action_at"] = now + random.uniform(0.65, 1.05)

    emit_spatial_fn(room, {
        "type": "heal",
        "room_id": room.id,
        "actor": bot["username"],
        "x": bot["x"],
        "y": bot["y"],
        "sfx": "syringe.ogg",
    })
    record_sensory_event(room, bot["username"], bot.get("team", "alpha"), bot["x"], bot["y"], "heal")
    return True


def pick_patrol_target(room, bot, active_enemies, now):
    """
    เลือกจุดลาดตระเวนตามเลนและบทบาทเมื่อยังไม่ได้ยินหรือเห็นศัตรู
    - หากเงียบสงบเกิน 16 วินาที จะค่อยๆ ขยายพื้นที่ลาดตระเวนเข้าฝั่งตรงข้ามเพื่อไม่ให้เกมยืดเยื้อ
    """
    lane = bot.get("preferred_lane", "center")
    waypoints = list(LANE_PATROL_WAYPOINTS.get(lane, LANE_PATROL_WAYPOINTS["center"]))

    # เพิ่มจุดสำรวจเชิงรุกเข้าไปยังครึ่งแผนที่ฝั่งศัตรูตามทีมของบอท
    if bot.get("team") == "alpha":
        waypoints.append((50 if lane == "center" else (24 if lane == "west" else 76), 74))
    else:
        waypoints.append((50 if lane == "center" else (24 if lane == "west" else 76), 26))

    cur_target = bot.get("patrol_target")
    if cur_target:
        tx, ty = cur_target
        if abs(tx - bot["x"]) + abs(ty - bot["y"]) > 2:
            return cur_target

    # เลือกจุดใหม่ที่อยู่ห่างจากตำแหน่งปัจจุบันอย่างน้อย 8 ก้าว
    candidates = [wp for wp in waypoints if abs(wp[0] - bot["x"]) + abs(wp[1] - bot["y"]) >= 8]
    if not candidates:
        candidates = waypoints

    # หากเงียบนานเกิน 16 วินาที (ไม่มีใครปะทะเลย) และมีศัตรูยังมีชีวิตอยู่ ให้ลาดตระเวนเข้าไปใกล้โซนคร่าวๆ ของศัตรู (+-8 ก้าวแบบไม่แม่นเป๊ะ)
    last_combat_ts = max(
        (ev["ts"] for ev in getattr(room, "_bot_sensory_events", []) if ev["kind"] in ("gunshot", "teammate_damaged")),
        default=0.0,
    )
    if active_enemies and (now - last_combat_ts) > 16.0 and random.random() < 0.55:
        sample_e = random.choice(active_enemies)
        approx_x = max(8, min(MAP_WIDTH - 8, sample_e["x"] + random.randint(-8, 8)))
        approx_y = max(8, min(MAP_HEIGHT - 8, sample_e["y"] + random.randint(-8, 8)))
        tile = get_tile(bot["map"], approx_x, approx_y, 0)
        if tile and tile.get("where") != "wall":
            bot["patrol_target"] = (approx_x, approx_y)
            return bot["patrol_target"]

    chosen = random.choice(candidates)
    bot["patrol_target"] = chosen
    return chosen


def get_preferred_combat_distance(weapon: dict):
    """คืนช่วงระยะต่อสู้ที่เหมาะสม (min_dist, ideal_dist) ตามประเภทอาวุธที่บอทถืออยู่"""
    if not weapon or not weapon.get("requires_ammo"):
        return (1, 1)
    w_range = int(weapon.get("range", 12) or 12)
    if w_range >= 20:
        return (7, 14)   # สไนเปอร์ / ไรเฟิลระยะไกล: รักษาระยะห่าง
    if w_range >= 14:
        return (5, 10)   # ปืนไรเฟิลจู่โจม / ปืนกลเบา
    return (3, 7)        # ปืนพก / ลูกซอง / ปืนกลมือระยะประชิด


def compute_fair_hit_probability(weapon: dict, dist: float, enemy: dict, now: float) -> float:
    """
    คำนวณโอกาสยิงโดนอย่างเป็นธรรมและเป็นธรรมชาติ:
    - ลดความแม่นตามระยะทาง
    - หากเป้าหมายเพิ่งเคลื่อนที่ฉากหลบ (ภายใน 0.75 วิ) ลดความแม่นลง 16% เพื่อให้การหลบหลีกของผู้เล่นได้ผลจริง
    """
    base_prob = max(0.40, min(0.84, 0.86 - (dist * 0.022)))
    last_move = float(enemy.get("last_move_time", 0.0) or 0.0)
    if now - last_move < 0.75:
        base_prob *= 0.84
    # อาวุธประชิดในระยะ 1 ก้าวแม่นสูง
    if weapon and not weapon.get("requires_ammo") and dist <= 1.5:
        base_prob = max(base_prob, 0.82)
    return max(0.25, min(0.88, base_prob))


def maybe_bot_corner_check(bot, now) -> bool:
    """
    ข้อ 5: จังหวะหยุดเช็กมุม (Corner Check) สั้นๆ ขณะลาดตระเวนสงบ ทำให้บอทดูมีจังหวะคิดเหมือนคนเล่นจริง
    """
    if random.random() >= 0.11:
        return False
    turn_dir = random.choice([-90, 90])
    bot["angle"] = (int(bot.get("angle", 0)) + turn_dir) % 360
    bot["next_action_at"] = now + random.uniform(0.55, 0.95)
    return True
