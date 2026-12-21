"""
ระบบเสียงพากย์สดการแข่งขัน Esports สำหรับโหมดผู้ชม (Spectator Mode Only)
- สคริปต์ภาษาไทยสไตล์นักพากย์การแข่งขันจริง (ตื่นเต้น กระชับ เป็นธรรมชาติ ไม่รก)
- มีระบบจัดลำดับความสำคัญ (high / medium / low) และคูลดาวน์ต่อห้องเพื่อไม่ให้พากย์ถี่หรือทับกัน
"""
import os
import random
import time

CASTER_SUBDIR = "caster"
CASTER_DEFAULT_VOLUME = 0.65

_CASTER_STYLE_HYPE = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสดๆ อย่างมืออาชีพ น้ำเสียงตื่นเต้น มีพลัง สนุกเร้าใจ "
    "จังหวะพูดกระชับเป็นธรรมชาติเหมือนนักพากย์จริงในสนามแข่ง ไม่ต้องอ่านเครื่องหมายวรรคตอน"
)
_CASTER_STYLE_TACTICAL = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสดๆ น้ำเสียงชัดเจน กระฉับกระเฉง ตื่นเต้นพอดี "
    "กำลังวิเคราะห์จังหวะเกมให้ผู้ชมฟังแบบเป็นธรรมชาติ"
)
_CASTER_STYLE_CLIMAX = (
    "พากย์การแข่งขันอีสปอร์ตช่วงไคลแมกซ์สำคัญ น้ำเสียงลุ้นระทึก ตื่นเต้นสุดขีด ทรงพลัง "
    "เหมือนวินาทีตัดสินแชมป์ในสนามจริง"
)

CASTER_SCRIPTS = {
    # 1. เปิดฉากรอบ & รอบตัดสิน
    "round_start_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เอาล่ะครับท่านผู้ชม เปิดฉากการปะทะแล้วครับ! ทั้งสองฝ่ายเริ่มเคลื่อนพลเข้าสู่สมรภูมิ!",
    },
    "round_start_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ศึกดวลเดือดเริ่มต้นขึ้นแล้ว มาดูกันครับท่านผู้ชมว่าฝ่ายไหนจะคุมพื้นที่กลางเกาะได้ก่อน!",
    },
    "final_round": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "เอาล่ะครับท่านผู้ชม เข้าสู่รอบตัดสินชะตาแล้วครับ! แต้มนี้พลาดไม่ได้แม้แต่ก้าวเดียว มาลุ้นกันครับ!",
    },

    # 2. First Blood & ปะทะเดือด
    "first_blood_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เฟิร์สต์บลัดครับ! เปิดแต้มแรกของรอบได้อย่างเฉียบขาดเลยทีเดียว!",
    },
    "first_blood_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "นัดแรกเข้าเป้าเต็มๆ ล้มลงไปก่อนหนึ่งนายแล้วครับ!",
    },
    "firefight_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เกิดการยิงปะทะกันอย่างดุเดือดกลางสมรภูมิแล้วครับตอนนี้!",
    },
    "firefight_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "โอ้โหครับท่านผู้ชม เสียงปืนดังสนั่นเลย ทั้งสองฝ่ายกำลังแลกกระสุนกันอย่างหนัก!",
    },

    # 3. ชุบชีวิตพลิกเกม
    "revive_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "สุดยอดครับท่านผู้ชม! ฝ่าดงกระสุนเข้ามาชุบเพื่อนร่วมทีมได้สำเร็จ เกมกลับมาลุ้นกันต่อแล้วครับ!",
    },
    "revive_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เพื่อนร่วมทีมฟื้นกลับมาสู้ต่อได้ทันเวลา เกมนี้ยังไม่จบง่ายๆ แน่นอนครับ!",
    },

    # 4. โมเมนต์บีบหัวใจ (Last Man / 1v1)
    "alpha_last_man": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "หน่วยรบพิเศษเหลือเพียงนายเดียวแล้วครับท่านผู้ชม! มาลุ้นกันครับว่าจะพลิกสถานการณ์กลับมาได้หรือไม่!",
    },
    "bravo_last_man": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "ฝ่ายผู้ก่อการร้ายเหลือคนสุดท้ายแล้วครับ สถานการณ์กดดันสุดๆ เลยตอนนี้!",
    },
    "duel_1v1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "เอาล่ะครับท่านผู้ชม หนึ่งต่อหนึ่งแล้วครับ! ดวลเดี่ยวตัวต่อตัวตัดสินชะตาของรอบนี้ มาลุ้นกันเลยครับ!",
    },

    # 5. ความได้เปรียบของทีม
    "alpha_advantage": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ตอนนี้หน่วยรบพิเศษกุมความได้เปรียบและกำลังไล่กดดันอย่างเต็มที่ครับ!",
    },
    "bravo_advantage": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายคุมจังหวะเกมไว้ได้หมดแล้วครับตอนนี้!",
    },

    # 6. จบรอบ & ประกาศแชมป์
    "alpha_round_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "จบรอบครับ! หน่วยรบพิเศษเก็บชัยชนะในรอบนี้ไปได้อย่างสวยงาม!",
    },
    "bravo_round_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "จบรอบครับ! ฝ่ายผู้ก่อการร้ายกวาดเรียบ เก็บแต้มนี้ไปครองได้สำเร็จ!",
    },
    "alpha_match_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "สิ้นเสียงปืนครับท่านผู้ชม! จบครบห้ารอบ หน่วยรบพิเศษคว้าแชมป์สมรภูมิไปครองอย่างยิ่งใหญ่ครับ!",
    },
    "bravo_match_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "สิ้นเสียงปืนครับท่านผู้ชม! จบครบห้ารอบ ฝ่ายผู้ก่อการร้ายคว้าชัยชนะเหนือสมรภูมิไปได้อย่างสมศักดิ์ศรีครับ!",
    },

    # 7. รายงานคำสั่งด่วนยุทธวิธี (แยกฝั่ง ทหาร / ผู้ก่อการร้าย)
    "order_alpha_help_ally": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "หัวหน้าหน่วยรบพิเศษสั่งเร่งเข้าช่วยและชุบชีวิตเพื่อนร่วมทีมแล้วครับ!",
    },
    "order_bravo_help_ally": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายสั่งระดมกำลังเข้าช่วยเพื่อนร่วมทีมที่กำลังลำบากแล้วครับ!",
    },
    "order_alpha_evade": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เอาล่ะครับท่านผู้ชม หน่วยรบพิเศษสั่งกระจายกำลังหลบหนีเพื่อเอาชีวิตรอด ยื้อเกมเต็มที่ครับ!",
    },
    "order_bravo_evade": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายสั่งถอนตัวกระจายกำลังหลบหนีเอาชีวิตรอดแล้วครับ!",
    },
    "order_alpha_all_out": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "หน่วยรบพิเศษสั่งบุกเต็มกำลังแล้วครับ เดินหน้ากดดันทุกทิศทาง!",
    },
    "order_bravo_all_out": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เอาล่ะครับท่านผู้ชม ฝ่ายผู้ก่อการร้ายสั่งเปิดเกมรุกบุกเต็มกำลังแล้วครับ เดือดแน่นอน!",
    },
    "order_alpha_focus_target": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "หน่วยรบพิเศษสั่งล็อกเป้าไล่ล่าศัตรูรายเดียวแล้วครับ ระวังตัวให้ดี!",
    },
    "order_bravo_focus_target": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายสั่งรุมล็อกเป้าหมายแล้วครับ กำลังบีบวงล้อมเข้ามา!",
    },
    "order_alpha_regroup": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "หน่วยรบพิเศษสั่งรวมพลตั้งแนวรับอย่างเหนียวแน่นแล้วครับ!",
    },
    "order_bravo_regroup": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายสั่งรวมกลุ่มตั้งรับ รอดักจังหวะสวนกลับครับ!",
    },
}

CASTER_EVENT_MAP = {
    "round_start": ["round_start_1", "round_start_2"],
    "final_round": ["final_round"],
    "first_blood": ["first_blood_1", "first_blood_2"],
    "firefight": ["firefight_1", "firefight_2"],
    "revive": ["revive_1", "revive_2"],
    "alpha_last_man": ["alpha_last_man"],
    "bravo_last_man": ["bravo_last_man"],
    "duel_1v1": ["duel_1v1"],
    "alpha_advantage": ["alpha_advantage"],
    "bravo_advantage": ["bravo_advantage"],
    "alpha_round_win": ["alpha_round_win"],
    "bravo_round_win": ["bravo_round_win"],
    "alpha_match_win": ["alpha_match_win"],
    "bravo_match_win": ["bravo_match_win"],
    "order_alpha_help_ally": ["order_alpha_help_ally"],
    "order_bravo_help_ally": ["order_bravo_help_ally"],
    "order_alpha_evade": ["order_alpha_evade"],
    "order_bravo_evade": ["order_bravo_evade"],
    "order_alpha_all_out": ["order_alpha_all_out"],
    "order_bravo_all_out": ["order_bravo_all_out"],
    "order_alpha_focus_target": ["order_alpha_focus_target"],
    "order_bravo_focus_target": ["order_bravo_focus_target"],
    "order_alpha_regroup": ["order_alpha_regroup"],
    "order_bravo_regroup": ["order_bravo_regroup"],
}

CASTER_EVENT_PRIORITY = {
    "alpha_match_win": "high",
    "bravo_match_win": "high",
    "alpha_round_win": "high",
    "bravo_round_win": "high",
    "final_round": "high",
    "round_start": "high",
    "duel_1v1": "high",
    "alpha_last_man": "high",
    "bravo_last_man": "high",
    "first_blood": "high",
    "revive": "medium",
    "order_alpha_help_ally": "medium",
    "order_bravo_help_ally": "medium",
    "order_alpha_evade": "medium",
    "order_bravo_evade": "medium",
    "order_alpha_all_out": "medium",
    "order_bravo_all_out": "medium",
    "order_alpha_focus_target": "medium",
    "order_bravo_focus_target": "medium",
    "order_alpha_regroup": "medium",
    "order_bravo_regroup": "medium",
    "firefight": "low",
    "alpha_advantage": "low",
    "bravo_advantage": "low",
}

CASTER_EVENT_COOLDOWN = {
    "firefight": 20.0,
    "alpha_advantage": 22.0,
    "bravo_advantage": 22.0,
    "revive": 8.0,
    "alpha_last_man": 30.0,
    "bravo_last_man": 30.0,
    "duel_1v1": 30.0,
    "first_blood": 25.0,
}

_ROOM_CASTER_STATE = {}


def reset_room_caster_state(room):
    rid = getattr(room, "id", str(room))
    _ROOM_CASTER_STATE[rid] = {
        "last_any_ts": 0.0,
        "last_event_ts": {},
        "last_clip": {},
        "round_once": set(),
    }


def _get_state(room):
    rid = getattr(room, "id", str(room))
    st = _ROOM_CASTER_STATE.get(rid)
    if st is None:
        reset_room_caster_state(room)
        st = _ROOM_CASTER_STATE[rid]
    return st


def can_trigger_caster(room, event_type: str, now: float = None) -> bool:
    """คุมจังหวะเสียงพากย์ไม่ให้ถี่หรือรกหู"""
    if not room or event_type not in CASTER_EVENT_MAP:
        return False
    now = time.time() if now is None else now
    st = _get_state(room)
    prio = CASTER_EVENT_PRIORITY.get(event_type, "medium")

    # เหตุการณ์ที่ควรพากย์เพียงครั้งเดียวต่อรอบ
    once_events = {"first_blood", "duel_1v1", "alpha_last_man", "bravo_last_man", "alpha_advantage", "bravo_advantage"}
    if event_type in once_events and event_type in st["round_once"]:
        return False

    # ระยะห่างขั้นต่ำระหว่างเสียงพากย์ใดๆ (high ทะลุได้ถ้าห่าง >= 1.2s)
    min_gap = 1.2 if prio == "high" else (4.5 if prio == "medium" else 9.0)
    if (now - st["last_any_ts"]) < min_gap:
        return False

    ev_cd = CASTER_EVENT_COOLDOWN.get(event_type, 6.0 if prio == "medium" else 2.0)
    last_ev = st["last_event_ts"].get(event_type, 0.0)
    if (now - last_ev) < ev_cd:
        return False

    st["last_any_ts"] = now
    st["last_event_ts"][event_type] = now
    if event_type in once_events:
        st["round_once"].add(event_type)
    return True


def pick_caster_clip(room, event_type: str, sounds_dir: str):
    """เลือกไฟล์เสียงพากย์ .ogg ที่มีอยู่จริงใน sounds/caster/ พร้อมข้อความสคริปต์"""
    cands = CASTER_EVENT_MAP.get(event_type)
    if not cands:
        return None
    avail = []
    for cid in cands:
        rel = f"{CASTER_SUBDIR}/{cid}.ogg"
        if os.path.isfile(os.path.join(sounds_dir, CASTER_SUBDIR, f"{cid}.ogg")):
            avail.append((cid, rel))
    if not avail:
        return None

    st = _get_state(room)
    prev = st["last_clip"].get(event_type)
    choices = [x for x in avail if x[0] != prev] or avail
    cid, rel = random.choice(choices)
    st["last_clip"][event_type] = cid
    meta = CASTER_SCRIPTS.get(cid, {})
    return {
        "clip_id": cid,
        "sfx": rel,
        "text": meta.get("text", ""),
        "priority": CASTER_EVENT_PRIORITY.get(event_type, "medium"),
        "volume": CASTER_DEFAULT_VOLUME,
        "event": event_type,
    }
