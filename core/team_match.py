import time
import math
import random
from core.game_map import get_tile, get_direction_delta, get_direction_name
from core.weapon_system import calculate_combat_shot
from core.loot_system import spawn_enemy_drop

MAX_TEAM_SIZE = 4
REVIVE_COOLDOWN_SEC = 60.0
ROUND_INTERMISSION_SEC = 30.0

TEAM_INFO = {
    "alpha": {
        "id": "alpha",
        "name": "หน่วยรบพิเศษ (สัญลักษณ์ สีเขียว)",
        "short_name": "รบพิเศษ",
        "badge": "หน่วยรบพิเศษ",
        "symbol": "เขียว",
        "color": "#22c55e",
        "color_name": "สีเขียว",
        "spawn_points": [(48, 16), (50, 16), (52, 16), (50, 18)],
        "default_angle": 0,    # หันหน้าไปทางทิศเหนือ (+Y)
        "description": "ฝ่ายจู่โจมยุทธวิธีพิเศษ สัญลักษณ์สีเขียว ฐานทัพทิศใต้",
    },
    "bravo": {
        "id": "bravo",
        "name": "ผู้ก่อการร้าย (สัญลักษณ์ สีดำ)",
        "short_name": "ผู้ก่อการร้าย",
        "badge": "ผู้ก่อการร้าย",
        "symbol": "ดำ",
        "color": "#18181b",
        "color_name": "สีดำ",
        "spawn_points": [(48, 84), (50, 84), (52, 84), (50, 82)],
        "default_angle": 180,  # หันหน้าไปทางทิศใต้ (-Y)
        "description": "ฝ่ายกองกำลังติดอาวุธ สัญลักษณ์สีดำ ฐานทัพทิศเหนือ",
    },
    "spectator": {
        "id": "spectator",
        "name": "ผู้ชมการต่อสู้",
        "short_name": "ผู้ชม",
        "badge": "ผู้ชม",
        "symbol": "ผู้ชม",
        "color": "#94a3b8",
        "color_name": "สีเทา",
        "spawn_points": [(50, 50)],
        "default_angle": 0,
        "description": "โหมดรับชมการต่อสู้ จุดศูนย์กลางแผนที่ (50, 50)",
    },
    "command": {
        "id": "command",
        "name": "ห้องบัญชาการทหาร (ศูนย์กลาง)",
        "short_name": "ศูนย์บัญชาการ",
        "badge": "ห้องบัญชาการทหาร",
        "symbol": "ศูนย์กลาง",
        "color": "#38bdf8",
        "color_name": "สีฟ้าคราม",
        "spawn_points": [(13, 12), (12, 12), (14, 12), (13, 11)],
        "default_angle": 0,
        "description": "ศูนย์บัญชาการยุทธการและฝึกซ้อมทางทหาร",
    },
}

MAX_MATCH_ROUNDS = 5

MATCH_STATE = {
    "round_num": 1,
    "max_rounds": MAX_MATCH_ROUNDS,
    "alpha_wins": 0,
    "bravo_wins": 0,
    "round_over": False,
    "match_over": False,
    "winner_team": None,
    "match_winner": None,
    "next_round_at": 0.0,
}

BOT_CALLSIGNS_ALPHA = [
    "รบพิเศษ-คอมมานโด-1",
    "รบพิเศษ-ซีล-2",
    "รบพิเศษ-สไนเปอร์-3",
    "รบพิเศษ-รีคอน-4",
]

BOT_CALLSIGNS_BRAVO = [
    "ผู้ก่อการร้าย-ฟีนิกซ์-1",
    "ผู้ก่อการร้าย-ไซเบอร์-2",
    "ผู้ก่อการร้าย-แรนเจอร์-3",
    "ผู้ก่อการร้าย-วอร์ลอร์ด-4",
]

BOT_WEAPONS_POOL = [
    ("beretta_m9_pistol", 1),
]


def get_team_members(players_dict, team_id):
    now = time.time()
    members = []
    for uname, p in list(players_dict.items()):
        if p.get("is_spectator") or p.get("team") != team_id:
            continue
        # สมาชิกคือบอท, ผู้เล่นคนจริงที่บอทควบคุมแทน, ผู้เล่นที่ออนไลน์ หรือเพิ่งออฟไลน์ไม่เกิน 10 นาที (600 วินาที)
        if p.get("is_bot") or p.get("bot_takeover") or p.get("online") or (now - p.get("last_seen", 0) < 600):
            members.append(p)
    return members


def pick_balanced_team(players_dict):
    alpha_count = len(get_team_members(players_dict, "alpha"))
    bravo_count = len(get_team_members(players_dict, "bravo"))
    if alpha_count <= bravo_count and alpha_count < MAX_TEAM_SIZE:
        return "alpha"
    if bravo_count < MAX_TEAM_SIZE:
        return "bravo"
    return "alpha"


def get_spawn_coords(team_id, slot_idx=0):
    t_info = TEAM_INFO.get(team_id, TEAM_INFO["alpha"])
    pts = t_info.get("spawn_points") or [(50, 50)]
    sx, sy = pts[int(slot_idx) % len(pts)]
    return sx, sy, t_info.get("default_angle", 0)


def check_team_elimination_victory(players_dict, match_state=None):
    state = MATCH_STATE if match_state is None else match_state
    if state.get("round_over"):
        return None, ""

    state.setdefault("alpha_wins", 0)
    state.setdefault("bravo_wins", 0)
    state.setdefault("round_num", 1)
    state.setdefault("max_rounds", MAX_MATCH_ROUNDS)

    alpha_members = get_team_members(players_dict, "alpha")
    bravo_members = get_team_members(players_dict, "bravo")

    if not alpha_members or not bravo_members:
        return None, ""

    alpha_alive = [p for p in alpha_members if p.get("alive", True) and p.get("hp", 0) > 0]
    bravo_alive = [p for p in bravo_members if p.get("alive", True) and p.get("hp", 0) > 0]

    round_winner = None
    if len(alpha_alive) == 0 and len(bravo_alive) > 0:
        round_winner = "bravo"
        state["bravo_wins"] += 1
    elif len(bravo_alive) == 0 and len(alpha_alive) > 0:
        round_winner = "alpha"
        state["alpha_wins"] += 1
    elif len(alpha_alive) == 0 and len(bravo_alive) == 0:
        round_winner = "draw"

    if not round_winner:
        return None, ""

    state["round_over"] = True
    state["winner_team"] = round_winner
    cur_round = state.get("round_num", 1)
    max_rounds = state.get("max_rounds", MAX_MATCH_ROUNDS)

    is_match_over = (cur_round >= max_rounds)
    state["match_over"] = is_match_over

    w_name = TEAM_INFO[round_winner]["name"] if round_winner in ("alpha", "bravo") else "เสมอกันทั้งสองฝ่าย"
    loser_name = (
        TEAM_INFO["bravo"]["name"] if round_winner == "alpha"
        else (TEAM_INFO["alpha"]["name"] if round_winner == "bravo" else "ทั้งสองฝ่าย")
    )
    loser_total = len(bravo_members) if round_winner == "alpha" else (len(alpha_members) if round_winner == "bravo" else len(alpha_members) + len(bravo_members))
    surv_count = len(bravo_alive) if round_winner == "bravo" else (len(alpha_alive) if round_winner == "alpha" else 0)
    win_total = len(bravo_members) if round_winner == "bravo" else (len(alpha_members) if round_winner == "alpha" else 0)
    state["winner_team_name"] = w_name

    if is_match_over:
        state["next_round_at"] = 0.0
        state["match_over_at"] = time.time()
        if state["alpha_wins"] > state["bravo_wins"]:
            state["match_winner"] = "alpha"
        elif state["bravo_wins"] > state["alpha_wins"]:
            state["match_winner"] = "bravo"
        else:
            state["match_winner"] = "draw"

        m_win_name = (
            TEAM_INFO[state["match_winner"]]["name"]
            if state["match_winner"] in ("alpha", "bravo")
            else "เสมอกันทั้งสองฝ่าย"
        )
        msg = (
            f"{loser_name} ถูกกำจัดหมดทีม (0/{loser_total} นาย)! "
            f"การแข่งขันครบ {max_rounds} รอบสิ้นสุดลงแล้ว! {m_win_name} เป็นผู้ชนะเลิศของสมรภูมิ! "
            f"(ผลสกอร์สุดท้าย: ทหาร {state['alpha_wins']} - {state['bravo_wins']} ผู้ก่อการร้าย)"
        )
        state["last_victory_msg"] = msg
        return round_winner, msg
    else:
        # ยังไม่ครบ 5 รอบ ให้ตั้งเวลาเริ่มรอบถัดไปอัตโนมัติใน 30 วินาที
        state["next_round_at"] = time.time() + ROUND_INTERMISSION_SEC
        msg = (
            f"{loser_name} ถูกกำจัดหมดทีม (0/{loser_total} นาย)! "
            f"จบรอบที่ {cur_round}/{max_rounds}: {w_name} เป็นฝ่ายชนะรอบนี้! "
            f"(เหลือผู้รอดชีวิต {surv_count}/{win_total} นาย | สกอร์ ทหาร {state['alpha_wins']} - {state['bravo_wins']} ผู้ก่อการร้าย) "
            f"| เตรียมเริ่มรอบที่ {cur_round + 1} ในอีก 30 วินาที..."
        )
        state["last_victory_msg"] = msg
        return round_winner, msg


def reset_new_round(players_dict, match_state=None, increment_round=True):
    state = MATCH_STATE if match_state is None else match_state
    if increment_round:
        state["round_num"] = state.get("round_num", 1) + 1
    state["round_over"] = False
    state["match_over"] = False
    state["winner_team"] = None
    state["winner_team_name"] = ""
    state["last_victory_msg"] = ""
    state["next_round_at"] = 0.0
    state["match_over_at"] = 0.0

    now_t = time.time()
    # ฟื้นฟูสถานะ HP, กระสุน, เลือด, และเคลียร์สถานะหมดสติของผู้เล่นและบอททุกคน
    for uname, p in list(players_dict.items()):
        if p.get("is_spectator"):
            continue
        max_hp = max(1, int(p.get("max_hp", 1000) or 1000))
        p["max_hp"] = max_hp
        p["hp"] = max_hp
        p["alive"] = True
        p["downed_at"] = 0.0
        p["is_reloading"] = False
        p["reload_end_time"] = 0.0
        p["aiming_at"] = None
        p["last_fire_time"] = 0.0
        if p.get("is_bot") or p.get("bot_takeover"):
            p["next_action_at"] = now_t + random.uniform(1.2, 2.4)
        for s in p.get("slots", {}).values():
            if not s.get("empty") and s.get("requires_ammo"):
                m_ammo = max(1, int(s.get("max_ammo", 30) or 30))
                s["chamber_ammo"] = m_ammo
                if int(s.get("reserve_ammo", 0) or 0) < m_ammo * 3:
                    s["reserve_ammo"] = m_ammo * 4

    # นำผู้เล่นและบอททุกคนกลับไปยังฐานทัพประจำทีม พร้อมกระจายเลนบุกยุทธวิธี (West, Center, East)
    lane_distribution = ["west", "center", "east", "center"]
    team_members = {"alpha": [], "bravo": []}
    for uname, p in list(players_dict.items()):
        if p.get("is_spectator"):
            continue
        tid = p.get("team")
        if tid not in team_members:
            tid = "alpha"
            p["team"] = tid
        team_members[tid].append(p)

    for team_id in ("alpha", "bravo"):
        members = team_members[team_id]
        # ผู้เล่นคนจริงอยู่จุดเกิดหลัก (idx 0..) ตามด้วยบอท AI
        members.sort(key=lambda m: 1 if m.get("is_bot") else 0)
        for idx, p in enumerate(members):
            sx, sy, s_angle = get_spawn_coords(team_id, idx)
            p["x"] = sx
            p["y"] = sy
            p["angle"] = s_angle
            p["alive"] = True
            p["hp"] = max(1, int(p.get("max_hp", 1000) or 1000))
            p["downed_at"] = 0.0
            p["is_reloading"] = False
            p["reload_end_time"] = 0.0
            p["aiming_at"] = None
            p["last_fire_time"] = 0.0
            if not p.get("is_bot") and p.get("online", True):
                p["bot_takeover"] = False
                p["bot_takeover_at"] = 0.0
            if p.get("is_bot") or p.get("bot_takeover"):
                p["preferred_lane"] = lane_distribution[idx % len(lane_distribution)]
                p["burst_shots"] = 0
                p["next_action_at"] = now_t + random.uniform(1.2, 2.4)

    alpha_cnt = len(team_members["alpha"])
    bravo_cnt = len(team_members["bravo"])
    max_rounds = state.get("max_rounds", MAX_MATCH_ROUNDS)
    return (
        f"เริ่มการรบรอบที่ {state['round_num']}/{max_rounds}! "
        f"(หน่วยรบพิเศษ {alpha_cnt} นาย ปะทะ ผู้ก่อการร้าย {bravo_cnt} นาย | "
        f"สกอร์ ทหาร {state['alpha_wins']} - {state['bravo_wins']} ผู้ก่อการร้าย)"
    )


def reset_match_state(players_dict, match_state=None, reset_inventory=False):
    state = MATCH_STATE if match_state is None else match_state
    state["round_num"] = 1
    state["max_rounds"] = MAX_MATCH_ROUNDS
    state["alpha_wins"] = 0
    state["bravo_wins"] = 0
    state["round_over"] = False
    state["match_over"] = False
    state["winner_team"] = None
    state["match_winner"] = None
    state["next_round_at"] = 0.0
    state["match_over_at"] = 0.0
    state["first_blood"] = None

    # Reset player match score stats
    for p in list(players_dict.values()):
        p["kills"] = 0
        p["deaths"] = 0
        p["revives"] = 0
        if reset_inventory:
            # รีเซ็ตอาวุธและเลเวลเฉพาะเมื่อจบครบ 5 รอบแล้วเริ่มแมตช์ใหม่โดยสมบูรณ์เท่านั้น
            try:
                import app as _app
                p["level"] = 1
                p["exp"] = 0
                p["max_exp"] = _app.get_exp_for_next_level(1)
                p["max_hp"] = 1000
                p["hp"] = 1000
                p["slots"] = _app.create_default_slots()
                p["current_slot"] = "1"
                p["ammo_pouch"] = {}
                p["blood_bags"] = 10
            except Exception:
                pass

    return reset_new_round(players_dict, match_state=state, increment_round=False)


def has_clear_line_of_sight(map_name, x1, y1, x2, y2):
    """
    ตรวจสอบว่ามีสิ่งกีดขวาง (กำแพง) ระหว่าง (x1, y1) ถึง (x2, y2) หรือไม่
    รองรับทั้งแนวแกนตรง แนวทแยง และแนวมุมเล็งยุทธวิธี (Bresenham Raycast)
    คืนค่า (can_see, dist, dominant_angle)
    """
    import math
    dist = int(math.hypot(x2 - x1, y2 - y1))
    if dist <= 0:
        return True, 0, 0

    # ตรวจสอบเส้นทางด้วย Bresenham Raycast
    dx = abs(x2 - x1)
    dy = abs(y2 - y1)
    sx = 1 if x1 < x2 else -1
    sy = 1 if y1 < y2 else -1
    err = dx - dy

    cur_x, cur_y = x1, y1
    while True:
        if cur_x == x2 and cur_y == y2:
            break
        e2 = 2 * err
        if e2 > -dy:
            err -= dy
            cur_x += sx
        if e2 < dx:
            err += dx
            cur_y += sy
        if cur_x == x2 and cur_y == y2:
            break
        tile = get_tile(map_name, cur_x, cur_y, 0)
        if not tile or tile.get("where") == "wall":
            return False, 0, 0

    # คำนวณทิศทางหันหน้าหลักที่เหมาะสมที่สุด (0=เหนือ, 90=ออก, 180=ใต้, 270=ตก)
    diff_x = x2 - x1
    diff_y = y2 - y1
    if abs(diff_y) >= abs(diff_x):
        angle = 0 if diff_y > 0 else 180
    else:
        angle = 90 if diff_x > 0 else 270

    return True, dist, angle
