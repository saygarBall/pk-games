"""
HQ Command Radio Voice System (ระบบเสียงวิทยุสื่อสารจากศูนย์บัญชาการ)
- แยกช่องสัญญาณตามทีม 100% (ทหาร Alpha และ ผู้ก่อการร้าย Bravo ได้ยินเฉพาะฝั่งของตนเอง)
- รองรับการแจ้งเตือนเฉพาะบุคคลเมื่อถูกฝ่ายตรงข้ามแทรคตำแหน่ง (being_tracked)
- สคริปต์ภาษาไทยเป็นธรรมชาติ โทนเสียงตื่นเต้นเร้าใจ ปลุกใจกลางสมรภูมิ
- เล่นที่ความดัง 25% (0.25) พร้อมคิวป้องกันเสียงวิทยุซ้อนทับกัน
"""
import os
import random
import time

HQ_RADIO_VOLUME = 0.25
HQ_RADIO_SUBDIR = "hq_radio"

# สคริปต์เสียงวิทยุศูนย์บัญชาการ (โทนตื่นเต้น เร่งเร้า ดุดัน ปลุกใจกลางสนามรบจริง!)
HQ_RADIO_SCRIPTS = {
    # ================= ฝั่งทหาร (หน่วยรบพิเศษ - Alpha HQ) =================
    "alpha_round_start_1": {
        "team": "alpha",
        "event": "round_start",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาหน่วยรบพิเศษชายไทยที่ตื่นเต้น ฮึกเหิม กระชับ เร่งจังหวะ เหมือนกำลังตะโกนสั่งบุกผ่านวิทยุสื่อสารกลางสนามรบจริง ใส่อารมณ์ตื่นตัวเต็มที่",
        "text": "นี่คือเสียงจากศูนย์บัญชาการ! ปฏิบัติการเริ่มแล้วทุกหน่วย บุกเข้าพื้นที่ได้เลย โปรดระวังตัวด้วย!",
    },
    "alpha_round_start_2": {
        "team": "alpha",
        "event": "round_start",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาหน่วยรบพิเศษชายไทยที่ตื่นเต้น เร้าใจ มีพลัง ปลุกขวัญลูกน้อง จังหวะกระชับฉับไวผ่านวิทยุทหาร",
        "text": "ศูนย์บัญชาการถึงทุกนาย! ลุยได้ทันที ตรวจเช็กแนวปะทะข้างหน้าให้ดี อย่าเปิดช่องว่างเด็ดขาด!",
    },
    "alpha_ally_down": {
        "team": "alpha",
        "event": "ally_down",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่เร่งด่วน ตื่นเต้น ตกใจจริงจัง จังหวะเร็วกระชับเหมือนเหตุฉุกเฉินกลางสนามรบ",
        "text": "ด่วน! เพื่อนร่วมทีมถูกยิงล้มลงแล้ว หน่วยที่อยู่ใกล้รีบเคลียร์ทางเข้าไปชุบชีวิตเดี๋ยวนี้!",
    },
    "alpha_last_man": {
        "team": "alpha",
        "event": "last_man",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นเต้นกดดันสุดขีด ลุ้นระทึกและปลุกใจสุดพลัง เหมือนนาทีตัดสินชีวิตกลางสนามรบ",
        "text": "ฟังให้ดี! ฝั่งเราเหลือคุณเพียงคนเดียวแล้ว ฝากด้วยนะ! ตั้งสติให้มั่น แล้วพลิกเกมกลับมาให้ได้!",
    },
    "alpha_enemy_last": {
        "team": "alpha",
        "event": "enemy_last",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นเต้นสะใจ ฮึกเหิม เร่งเครื่องบุกปิดเกมเต็มกำลัง",
        "text": "เยี่ยมมาก! ศัตรูเหลือคนสุดท้ายแล้ว บีบวงล้อมเข้าไปปิดเกมเดี๋ยวนี้เลย!",
    },
    "alpha_being_tracked": {
        "team": "alpha",
        "event": "being_tracked",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นตัว เร่งด่วน ลุ้นระทึก เตือนภัยฉุกเฉินจังหวะเร็วผ่านวิทยุ",
        "text": "ระวังตัวด้วย! ตอนนี้คุณตกเป็นเป้าหมายของฝ่ายตรงข้ามแล้ว รีบขยับหาที่กำบังด่วน!",
    },
    "alpha_round_win": {
        "team": "alpha",
        "event": "round_win",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นเต้นดีใจสุดขีด ฮึกเหิม ชื่นชมลูกทีมอย่างมีพลัง",
        "text": "สุดยอดมากทุกนาย! เคลียร์พื้นที่รอบนี้สำเร็จอย่างสวยงาม เตรียมอาวุธให้พร้อมลุยรอบต่อไป!",
    },
    "alpha_round_lose": {
        "team": "alpha",
        "event": "round_lose",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่เข้มข้น ดุดัน ปลุกใจให้ฮึดสู้สุดกำลัง ไม่ยอมแพ้",
        "text": "รอบนี้เราพลาดท่าไปนิดเดียว! อย่าเพิ่งท้อ ตั้งแนวใหม่ รอบหน้าจัดหนักเอาคืนให้ได้!",
    },
    "alpha_order_normal": {
        "team": "alpha",
        "event": "order_normal",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นตัว ชัดเจน กระชับ มีพลังผ่านวิทยุสนามรบ",
        "text": "ศูนย์บัญชาการรับทราบ! ยกเลิกแผนพิเศษ ทุกหน่วยกลับสู่แผนรบปกติ ลุยตามสถานการณ์ได้!",
    },
    "alpha_order_rescue": {
        "team": "alpha",
        "event": "order_rescue",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่เร่งด่วน ตื่นเต้น จริงจัง จังหวะเร็วฉับไวผ่านวิทยุ",
        "text": "คำสั่งด่วนจากศูนย์บัญชาการ! ทุกหน่วยรีบเข้าช่วยเหลือและชุบชีวิตเพื่อนร่วมทีมเดี๋ยวนี้!",
    },
    "alpha_order_focus": {
        "team": "alpha",
        "event": "order_focus",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ฮึกเหิม เด็ดขาด เร้าใจ สั่งบุกโจมตีเต็มกำลัง",
        "text": "ล็อกเป้าหมายแล้ว! ทุกหน่วยระดมกำลังเข้าจู่โจมเป้าหมายที่กำหนดทันที อย่าปล่อยให้รอด!",
    },
    "alpha_order_evade": {
        "team": "alpha",
        "event": "order_evade",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นเต้นเร่งด่วน สั่งถอยฉุกเฉินอย่างเฉียบขาด",
        "text": "สั่งถอยฉุกเฉิน! กระจายกำลังหลบหนีไปตามแนวรอบนอก เอาชีวิตรอดไว้ก่อนเดี๋ยวนี้!",
    },
    "alpha_order_regroup": {
        "team": "alpha",
        "event": "order_regroup",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่กระชับ ฮึกเหิม สั่งรวมพลคุ้มกันอย่างมีพลัง",
        "text": "ทุกหน่วยรวมพล! รีบเคลื่อนกำลังไปรวมตัวคุ้มกันผู้สั่งการเดี๋ยวนี้เลย!",
    },
    "alpha_order_hold": {
        "team": "alpha",
        "event": "order_hold",
        "voice": "Charon",
        "style": "พูดด้วยน้ำเสียงผู้บังคับบัญชาทหารชายไทยที่ตื่นตัว หนักแน่น สั่งตั้งรับซุ่มโจมตีอย่างมีวินัย",
        "text": "คำสั่งตั้งรับ! เข้าที่กำบังคุมพื้นที่และดักรอศัตรู อย่าเพิ่งบุกผลีผลาม!",
    },

    # ================= ฝั่งผู้ก่อการร้าย (Bravo Command) =================
    "bravo_round_start_1": {
        "team": "bravo",
        "event": "round_start",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้น ดุดัน เร่งเร้า จังหวะเร็วเข้มข้นเหมือนประกาศเตือนภัยบุกรุกกลางฐานทัพผ่านวิทยุวอ",
        "text": "เฮ้ย! มีผู้บุกรุกเข้ามาในเขตเราแล้ว! ทุกคนคว้าปืนเตรียมปะทะ โปรดระวังตัวด้วย!",
    },
    "bravo_round_start_2": {
        "team": "bravo",
        "event": "round_start",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นเดือดดาล ฮึกเหิม กระตุ้นลูกน้องให้พุ่งออกไปสู้เต็มที่",
        "text": "พวกทหารมันบุกเข้ามาแล้วโว้ย! ออกไปถล่มพวกมันให้ยับ อย่าให้เหลือรอดแม้แต่คนเดียว!",
    },
    "bravo_ally_down": {
        "team": "bravo",
        "event": "ally_down",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นเร่งรีบ เดือดดาล กดดัน จังหวะเร็วฉับไว",
        "text": "บ้าเอ๊ย! พวกเราโดนยิงร่วงไปหนึ่งคนแล้ว ใครอยู่ใกล้รีบยิงคุ้มกันแล้วไปดึงมันขึ้นมาด่วน!",
    },
    "bravo_last_man": {
        "team": "bravo",
        "event": "last_man",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นลุ้นระทึกสุดขีด กดดันแต่ฮึกเหิม ฝากความหวังเฮือกสุดท้าย",
        "text": "เฮ้ย! ฝั่งเราเหลือแกเพียงคนเดียวแล้ว ฝากด้วยนะ! อย่าให้พวกมันรอดออกไปได้เด็ดขาด!",
    },
    "bravo_enemy_last": {
        "team": "bravo",
        "event": "enemy_last",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นสะใจ ฮึกเหิม เร่งเครื่องไล่ล่าปิดฉาก",
        "text": "ฮ่าๆ พวกมันเหลือแค่ตัวเดียวแล้ว! รีบไล่ล่าเก็บมันให้จบเกมเดี๋ยวนี้!",
    },
    "bravo_being_tracked": {
        "team": "bravo",
        "event": "being_tracked",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นตระหนกเร่งด่วน เตือนภัยเฉียบพลัน จังหวะเร็วกระชับผ่านวอ",
        "text": "ระวังตัวด้วย! ตอนนี้แกตกเป็นเป้าหมายของพวกทหารแล้ว มันกำลังแทรคตำแหน่งอยู่ รีบหลบเร็ว!",
    },
    "bravo_round_win": {
        "team": "bravo",
        "event": "round_win",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นสะใจสุดขีด เฮลั่น ฮึกเหิม",
        "text": "สะใจโว้ย! กวาดพวกมันเกลี้ยงยกทีมเลยรอบนี้ เติมกระสุนให้เต็ม เตรียมซัดรอบต่อไป!",
    },
    "bravo_round_lose": {
        "team": "bravo",
        "event": "round_lose",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่เดือดดาล ฮึดสู้ ปลุกใจให้เอาคืนแบบดุเดือด",
        "text": "หนอยแน่ รอบนี้เสียท่าให้พวกมันจนได้! รอบหน้าอย่าออมมือ เอาคืนให้สาสม!",
    },
    "bravo_order_normal": {
        "team": "bravo",
        "event": "order_normal",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่กระชับ ดุดัน ตื่นตัวผ่านวิทยุวอ",
        "text": "ยกเลิกคำสั่ง! แยกย้ายลุยตามสัญชาตญาณเดิมได้เลย จัดการพวกมันซะ!",
    },
    "bravo_order_rescue": {
        "team": "bravo",
        "event": "order_rescue",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ตื่นเต้นเร่งรีบ เดือดดาล สั่งลุยไปช่วยพวกเดียวกัน",
        "text": "เฮ้ย! รีบวิ่งไปช่วยพวกเราที่กำลังโดนรุมหรือล้มอยู่เดี๋ยวนี้ อย่าทิ้งเพื่อน!",
    },
    "bravo_order_focus": {
        "team": "bravo",
        "event": "order_focus",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่ดุดันสะใจ ฮึกเหิมสุดขีด สั่งรุมถล่มเป้าหมาย",
        "text": "ล็อกหัวมันไว้แล้ว! พวกเราทั้งหมดรุมเข้าไปขยี้เป้าหมายนั้นให้เละเดี๋ยวนี้!",
    },
    "bravo_order_evade": {
        "team": "bravo",
        "event": "order_evade",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่เร่งด่วนตื่นตัว สั่งกระจายตัวหนีเอาตัวรอด",
        "text": "แยกย้ายหนีไปคนละทางตามรอบนอกเลย! เอาชีวิตรอดไว้ก่อน อย่าเพิ่งไปแลก!",
    },
    "bravo_order_regroup": {
        "team": "bravo",
        "event": "order_regroup",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่เร่งเร้า ฮึกเหิม เรียกลูกน้องมารวมกลุ่ม",
        "text": "มารวมตัวกันเร็ว! รีบวิ่งไปรวมพลคุ้มกันหัวหน้าเดี๋ยวนี้เลย!",
    },
    "bravo_order_hold": {
        "team": "bravo",
        "event": "order_hold",
        "voice": "Fenrir",
        "style": "พูดด้วยน้ำเสียงหัวหน้ากลุ่มติดอาวุธชายไทยที่เจ้าเล่ห์ เข้มข้น สั่งซุ่มดักรอศัตรู",
        "text": "หยุดบุกก่อน! หาที่ซุ่มตั้งรับคุมพื้นที่ไว้ รอพวกมันเดินเข้ามาติดกับ!",
    },
}

# ลำดับความสำคัญและคูลดาวน์ (วินาที) เพื่อไม่ให้เสียงวิทยุพูดซ้อนหรือถี่เกินไป
EVENT_COOLDOWN_SEC = {
    "round_start": 5.0,
    "ally_down": 18.0,
    "last_man": 25.0,
    "enemy_last": 25.0,
    "being_tracked": 25.0,
    "round_win": 4.0,
    "round_lose": 4.0,
    "order_normal": 4.0,
    "order_rescue": 4.0,
    "order_focus": 4.0,
    "order_evade": 4.0,
    "order_regroup": 4.0,
    "order_hold": 4.0,
}


def get_radio_rel_path(clip_id: str) -> str:
    return f"{HQ_RADIO_SUBDIR}/{clip_id}.ogg"


def get_clip_ids_for_event(team: str, event: str):
    return [
        cid for cid, meta in HQ_RADIO_SCRIPTS.items()
        if meta["team"] == team and meta["event"] == event
    ]


def pick_hq_radio_clip(team: str, event: str, sounds_dir: str = None):
    """
    เลือกคลิปเสียงวิทยุสำหรับทีมและเหตุการณ์ที่ระบุ
    คืนค่า dict {clip_id, sfx, text, vol, available} หรือ None
    """
    if team not in ("alpha", "bravo"):
        return None
    candidates = get_clip_ids_for_event(team, event)
    if not candidates:
        return None

    available_ids = []
    if sounds_dir:
        for cid in candidates:
            full_path = os.path.join(sounds_dir, HQ_RADIO_SUBDIR, f"{cid}.ogg")
            if os.path.isfile(full_path) and os.path.getsize(full_path) > 512:
                available_ids.append(cid)

    chosen_id = random.choice(available_ids if available_ids else candidates)
    meta = HQ_RADIO_SCRIPTS[chosen_id]
    return {
        "clip_id": chosen_id,
        "team": team,
        "event": event,
        "sfx": get_radio_rel_path(chosen_id),
        "text": meta["text"],
        "vol": HQ_RADIO_VOLUME,
        "available": bool(available_ids),
    }


def reset_room_hq_radio_state(room):
    """รีเซ็ตสถานะการแจ้งเตือนวิทยุประจำรอบ (เช่น last_man / enemy_last / being_tracked จะได้ทำงานใหม่ในรอบถัดไป)"""
    if not room:
        return
    room._hq_radio_state = {
        "last_sent": {"alpha": {}, "bravo": {}},
        "player_last_sent": {},  # (username, event) -> timestamp
        "last_man_announced": {"alpha": False, "bravo": False},
        "enemy_last_announced": {"alpha": False, "bravo": False},
    }


def _ensure_room_radio_state(room):
    if not hasattr(room, "_hq_radio_state") or not isinstance(room._hq_radio_state, dict):
        reset_room_hq_radio_state(room)
    return room._hq_radio_state


def can_trigger_hq_radio(room, team: str, event: str, now: float = None) -> bool:
    if not room or team not in ("alpha", "bravo"):
        return False
    st = _ensure_room_radio_state(room)
    now_t = time.time() if now is None else now
    if event == "last_man" and st["last_man_announced"].get(team):
        return False
    if event == "enemy_last" and st["enemy_last_announced"].get(team):
        return False
    last_ts = st["last_sent"].get(team, {}).get(event, 0.0)
    cd = EVENT_COOLDOWN_SEC.get(event, 10.0)
    if now_t - last_ts < cd:
        return False
    st["last_sent"].setdefault(team, {})[event] = now_t
    if event == "last_man":
        st["last_man_announced"][team] = True
    elif event == "enemy_last":
        st["enemy_last_announced"][team] = True
    return True


def can_trigger_hq_radio_for_player(room, username: str, event: str, now: float = None) -> bool:
    """คูลดาวน์ระดับรายบุคคล (เช่น being_tracked ไม่ให้เด้งเตือนถี่เกินทุก 25 วินาทีต่อคน)"""
    if not room or not username:
        return False
    st = _ensure_room_radio_state(room)
    now_t = time.time() if now is None else now
    p_map = st.setdefault("player_last_sent", {})
    key = (username, event)
    cd = EVENT_COOLDOWN_SEC.get(event, 20.0)
    if now_t - float(p_map.get(key, 0.0) or 0.0) < cd:
        return False
    p_map[key] = now_t
    return True
