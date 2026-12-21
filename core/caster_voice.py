"""
ระบบเสียงพากย์สดการแข่งขัน Esports คู่ดูโอ (Duo Casters: Puck + Aoede) สำหรับโหมดผู้ชม (Spectator Mode Only)
- สคริปต์ภาษาไทย 64 คลิป สลับเสียงนักพากย์ชาย (Play-by-Play) และนักวิเคราะห์หญิง (Color Caster) รับส่งกันอย่างเป็นธรรมชาติ
- ใช้ระบบ Shuffle Bag ห้ามวนประโยคเดิมซ้ำจนกว่าจะเล่นครบสำรับ + สลับคนพากย์อัตโนมัติ
- มีระบบ Dead Air Watchdog คอยเติมจังหวะพากย์อ่านเกมเมื่อสนามเงียบเกิน 12–15 วินาที
"""
import os
import random
import time

CASTER_SUBDIR = "caster"
CASTER_DEFAULT_VOLUME = 0.65

_CASTER_STYLE_HYPE = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสดๆ อย่างมืออาชีพ น้ำเสียงตื่นเต้น มีพลัง สนุกเร้าใจ "
    "จังหวะพูดกระชับเป็นธรรมชาติเหมือนนักพากย์ชายจริงในสนามแข่ง ไม่ต้องอ่านเครื่องหมายวรรคตอน"
)
_CASTER_STYLE_TACTICAL = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสดๆ น้ำเสียงชัดเจน กระฉับกระเฉง ตื่นเต้นพอดี "
    "กำลังวิเคราะห์จังหวะเกมให้ผู้ชมฟังแบบเป็นธรรมชาติ"
)
_CASTER_STYLE_CLIMAX = (
    "พากย์การแข่งขันอีสปอร์ตช่วงไคลแมกซ์สำคัญ น้ำเสียงลุ้นระทึก ตื่นเต้นสุดขีด ทรงพลัง "
    "เหมือนวินาทีตัดสินแชมป์ในสนามจริง"
)
_CASTER_STYLE_ANALYST = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสไตล์นักพากย์หญิงคู่ดูโอ น้ำเสียงสดใส คมชัด กระฉับกระเฉง เป็นธรรมชาติ "
    "กำลังอ่านเกมและวิเคราะห์สถานการณ์สดๆ ให้ท่านผู้ชมฟังแบบสนุกน่าติดตาม ไม่ต้องอ่านเครื่องหมายวรรคตอน"
)
_CASTER_STYLE_ANALYST_HYPE = (
    "พากย์การแข่งขันอีสปอร์ตภาษาไทยสไตล์นักพากย์หญิงคู่ดูโอช่วงจังหวะลุ้นระทึก น้ำเสียงตื่นเต้น สนุก มีพลัง "
    "กระชับเหมือนถ่ายทอดสดงานแข่งจริง ไม่ต้องอ่านเครื่องหมายวรรคตอน"
)

CASTER_SCRIPTS = {
    # =========================================================================
    # 1. เปิดฉากรอบ, Match Point & รอบตัดสิน
    # =========================================================================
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
    "round_start_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เอาล่ะค่ะท่านผู้ชม เริ่มรอบใหม่กันแล้ว มาลุ้นกันว่าแผนรอบนี้ฝั่งไหนจะเฉียบกว่ากัน!",
    },
    "final_round": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "เอาล่ะครับท่านผู้ชม เข้าสู่รอบตัดสินชะตาแล้วครับ! แต้มนี้พลาดไม่ได้แม้แต่ก้าวเดียว มาลุ้นกันครับ!",
    },
    "match_point_alpha": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "เอาล่ะครับท่านผู้ชม! รอบนี้คือแมตช์พอยต์ของหน่วยรบพิเศษ ขออีกแค่แต้มเดียวจะปิดเกมคว้าแชมป์ทันที!",
    },
    "match_point_bravo": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เข้าสู่แมตช์พอยต์ของฝ่ายผู้ก่อการร้ายแล้วค่ะท่านผู้ชม! หน่วยรบพิเศษห้ามพลาดแม้แต่นิดเดียว!",
    },

    # =========================================================================
    # 2. First Blood, ยิงล้มกลางรอบ, Double Kill & ปะทะเดือด
    # =========================================================================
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
    "first_blood_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เปิดศพแรกของรอบเรียบร้อยแล้วค่ะ! จังหวะนี้ทำให้รูปเกมเริ่มขยับทันที!",
    },
    "first_blood_4": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เฟิร์สต์บลัดมาแล้วครับ! เปิดแผลแรกได้อย่างรวดเร็ว!",
    },
    "first_blood_5": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เปิดแผลแรกได้สวยมากค่ะ! ฝ่ายหนึ่งเสียคนแรกไปแล้ว เกมเดือดขึ้นทันที!",
    },

    # ยิงล้มกลางรอบ (Mid-Round Takedowns)
    "alpha_takedown_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ร่วงไปอีกหนึ่งครับ! หน่วยรบพิเศษยิงคมมาก เก็บงานไปได้อีกคน!",
    },
    "alpha_takedown_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "โดนเข้าไปเต็มๆ ครับ! ฝ่ายทหารสอยศัตรูล้มลงไปอีกหนึ่งนายแล้ว!",
    },
    "alpha_takedown_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "จังหวะนี้หน่วยรบพิเศษคุมมุมได้ดีกว่าชัดเจนเลยค่ะ เก็บเพิ่มไปอีกหนึ่งคน!",
    },
    "alpha_takedown_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "หน่วยรบพิเศษเก็บไปอีกหนึ่งนายแล้วค่ะ! แม่นยำมากจังหวะนี้!",
    },
    "alpha_takedown_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ยิงร่วงไปอีกคนครับ! ฝ่ายทหารไล่บี้ไม่ปล่อยเลย!",
    },
    "alpha_takedown_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "คมมากค่ะ! หน่วยรบพิเศษยิงสอยฝ่ายตรงข้ามร่วงลงไปอีกหนึ่งแล้ว!",
    },
    "bravo_takedown_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เอาคืนมาได้ครับ! ฝ่ายผู้ก่อการร้ายยิงสวนจนทหารล้มลงไปอีกหนึ่ง!",
    },
    "bravo_takedown_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ร่วงลงไปแล้วครับ! ฝ่ายผู้ก่อการร้ายดักยิงจังหวะนี้เฉียบขาดจริงๆ!",
    },
    "bravo_takedown_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ฝ่ายผู้ก่อการร้ายไม่ยอมง่ายๆ ค่ะ สวนกลับเก็บหน่วยรบพิเศษลงไปได้อีกหนึ่งราย!",
    },
    "bravo_takedown_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ฝ่ายผู้ก่อการร้ายสอยคืนไปอีกหนึ่งค่ะ! แลกกันหมัดต่อหมัดเลย!",
    },
    "bravo_takedown_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ร่วงไปอีกนายครับ! ผู้ก่อการร้ายสวนกลับได้เจ็บแสบมาก!",
    },
    "bravo_takedown_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ฝ่ายผู้ก่อการร้ายดักจังหวะนี้แม่นมากค่ะ เก็บหน่วยรบพิเศษลงไปได้อีกหนึ่งคน!",
    },

    # Double Kill / Hot Streak
    "double_kill_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "โอ้โห! สองศพติดครับท่านผู้ชม! ยิงโหดมาก จังหวะนี้หยุดไม่อยู่แล้วครับ!",
    },
    "double_kill_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ดับเบิลคิลสวยๆ เลยค่ะท่านผู้ชม! ฟอร์มร้อนแรงพลิกโมเมนตัมให้ทีมทันที!",
    },
    "double_kill_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "สองรายซ้อนครับท่านผู้ชม! เก็บคู่ไปแบบเหนือชั้นจริงๆ!",
    },
    "double_kill_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "โอ้โห เก็บสองคนติดกันเลยค่ะ! จังหวะนี้โหดมาก!",
    },

    # ปะทะเดือด (7 คลิปสลับ 2 เสียง)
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
    "firefight_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "สาดกระสุนใส่กันไม่ยั้งเลยครับตอนนี้ เสียงปืนดังสนั่นไปทั้งเกาะ!",
    },
    "firefight_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ปะทะกันดุเดือดมากค่ะ ทั้งสองฝั่งแลกเลือดกันหนักไม่มีใครถอยเลย!",
    },
    "firefight_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "นัวกันแล้วครับท่านผู้ชม! กระสุนปลิวว่อน มาดูกันว่าใครจะยืนหยัดอยู่ได้!",
    },
    "firefight_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เปิดฉากยิงปะทะกันสนั่นเลยค่ะตอนนี้! กระสุนสวนกันไปมาดุเดือดมาก!",
    },
    "firefight_7": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เจอกันจังๆ แล้วค่ะท่านผู้ชม! ทั้งสองฝั่งสาดกระสุนใส่กันไม่ยั้ง!",
    },
    "firefight_8": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "โอ้โห เสียงปืนดังถี่มากค่ะตอนนี้! ทั้งสองฝั่งบวกกันกลางสนามไม่มีใครยอมถอยเลย!",
    },
    "firefight_9": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "แลกกระสุนกันเดือดสุดๆ ค่ะท่านผู้ชม! ช็อตนี้ใครคุมเป้าได้นิ่งกว่าชนะแน่นอน!",
    },

    # =========================================================================
    # 3. ชุบชีวิตพลิกเกม, เติมเลือดเฉียดตาย & อาวุธระดับสูง
    # =========================================================================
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
    "revive_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ดึงเพื่อนกลับขึ้นมาได้ทันเวลาพอดีเลยค่ะ! ช็อตนี้มีค่ามากสำหรับทีม!",
    },
    "revive_4": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ไม่ทิ้งกันครับ! ชุบชีวิตเพื่อนร่วมทีมกลับมาลุยต่อได้สำเร็จ!",
    },
    "revive_5": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ชุบเพื่อนขึ้นมาทันเวลาพอดีเลยค่ะ! แรงกำลังกลับมาเต็มสูบอีกครั้ง!",
    },
    "revive_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ช่วยดึงเพื่อนฟื้นกลับมาลุยต่อได้แล้วค่ะ! ทีมเวิร์คยอดเยี่ยมมาก!",
    },
    "revive_7": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "โอ้โห กล้ามากค่ะ! วิ่งฝ่าอันตรายเข้ามาดึงเพื่อนกลับขึ้นมายืนได้สำเร็จ!",
    },
    "clutch_heal_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "เฉียดตายจริงๆ ครับ! เลือดเกือบหมดหลอดแต่ยังดึงถุงเลือดยื้อชีวิตกลับมาได้!",
    },
    "clutch_heal_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "เอาตัวรอดได้สวยมากค่ะ รีบเติมเลือดฟื้นสภาพกลับมาพร้อมสู้ต่อทันที!",
    },
    "clutch_heal_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "รอดหวุดหวิดครับท่านผู้ชม! ปั๊มเลือดสวนกลับมาได้ทันแบบเส้นยาแดงผ่าแปด!",
    },
    "clutch_heal_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "เกือบไม่รอดแล้วค่ะเมื่อกี้ แต่ยังรีบกดถุงเลือดยื้อชีวิตกลับมาได้ทันเวลา!",
    },
    "high_tier_loot_1": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "มีนักรบคว้าอาวุธหนักระดับสูงขึ้นมาครอบครองได้แล้วค่ะ จังหวะปะทะต่อจากนี้อันตรายมาก!",
    },
    "high_tier_loot_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ได้ของแรงแล้วครับ! อาวุธระดับท็อปอยู่ในมือพร้อมลุยเต็มพิกัด!",
    },

    # =========================================================================
    # 4. โมเมนต์บีบหัวใจ (Last Man / 1v1) & ความได้เปรียบ
    # =========================================================================
    "alpha_last_man": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "หน่วยรบพิเศษเหลือเพียงนายเดียวแล้วครับท่านผู้ชม! มาลุ้นกันครับว่าจะพลิกสถานการณ์กลับมาได้หรือไม่!",
    },
    "alpha_last_man_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "หน่วยรบพิเศษเหลือแค่คนเดียวแล้วค่ะท่านผู้ชม! ต้องลุ้นหนักเลยว่าจะแบกทีมรอดได้ไหม!",
    },
    "bravo_last_man": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "ฝ่ายผู้ก่อการร้ายเหลือคนสุดท้ายแล้วครับ สถานการณ์กดดันสุดๆ เลยตอนนี้!",
    },
    "bravo_last_man_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ฝ่ายผู้ก่อการร้ายเหลือคนสุดท้ายแล้วค่ะ! ความหวังทั้งหมดอยู่ที่นายนี้คนเดียว!",
    },
    "duel_1v1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_CLIMAX,
        "text": "เอาล่ะครับท่านผู้ชม หนึ่งต่อหนึ่งแล้วครับ! ดวลเดี่ยวตัวต่อตัวตัดสินชะตาของรอบนี้ มาลุ้นกันเลยครับ!",
    },
    "duel_1v1_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "หนึ่งต่อหนึ่งแล้วค่ะท่านผู้ชม! วินาทีวัดใจ ใครคมกว่าก็เก็บแต้มนี้ไปเลย!",
    },
    "alpha_advantage": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ตอนนี้หน่วยรบพิเศษกุมความได้เปรียบและกำลังไล่กดดันอย่างเต็มที่ครับ!",
    },
    "alpha_advantage_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ตอนนี้รูปเกมเทมาทางหน่วยรบพิเศษชัดเจนเลยค่ะ จำนวนคนได้เปรียบมาก!",
    },
    "bravo_advantage": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ฝ่ายผู้ก่อการร้ายคุมจังหวะเกมไว้ได้หมดแล้วครับตอนนี้!",
    },
    "bravo_advantage_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ฝ่ายผู้ก่อการร้ายคุมความได้เปรียบไว้ในมือหมดแล้วค่ะตอนนี้ กดดันหนักมาก!",
    },

    # =========================================================================
    # 5. Dead Air Watchdog (อ่านเกมสดเมื่อสนามเงียบ ไม่มีเดตแอร์)
    # =========================================================================
    "early_loot_1": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ช่วงต้นรอบทั้งสองทีมกำลังเร่งกระจายกำลังค้นหาอาวุธและเสบียงกันอยู่ค่ะ ยังคุมเชิงรอดูจังหวะ",
    },
    "early_loot_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ตอนนี้ต่างฝ่ายต่างเร่งฟาร์มของเตรียมพร้อมกันเต็มที่ครับ อีกไม่นานน่าจะได้เห็นการปะทะแรก!",
    },
    "early_loot_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ช่วงเปิดเกมแบบนี้ปืนดีๆ กับถุงเลือดสำคัญมากครับ ใครฟาร์มของครบก่อนก็พร้อมเปิดไฟต์ได้ก่อนเลย",
    },
    "early_loot_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ต่างฝ่ายต่างแยกกันเดินกวาดของตามจุดต่างๆ ค่ะ ยังไม่รีบปะทะเพราะอยากเตรียมอาวุธให้พร้อมที่สุดก่อน",
    },
    "proximity_1": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "ระวังครับท่านผู้ชม! ทั้งสองฝั่งขยับเข้ามาใกล้กันมากแล้ว น่าจะมีจังหวะปะทะในอีกไม่กี่วินาทีครับ!",
    },
    "proximity_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ระยะห่างบีบเข้ามาใกล้กันสุดๆ แล้วค่ะ มาลุ้นกันว่าใครจะเปิดฉากยิงก่อน!",
    },
    "proximity_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "จ่อหน้ากันแล้วครับตอนนี้! หายใจรดต้นคอกันเลย เตรียมรับแรงกระแทก!",
    },
    "proximity_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "อุ๊ย ใกล้กันมากแล้วค่ะท่านผู้ชม! เดินอีกไม่กี่ก้าวได้เจอกันจังๆ แน่นอน ลุ้นสุดๆ ค่ะ",
    },
    "proximity_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เริ่มได้กลิ่นปะทะแล้วครับ! ระยะห่างแทบไม่เหลือแล้ว เตรียมดูช็อตดวลเดือดได้เลย",
    },
    "proximity_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ขยับบีบวงเข้ามาชนกันแล้วค่ะ ตรงจุดนี้ใครหันปากกระบอกปืนทันก่อนได้เปรียบเต็มๆ!",
    },
    "standoff_1": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "สถานการณ์ยังสูสีมากค่ะ จำนวนคนยังเท่ากันเป๊ะ ไม่มีใครยอมพลาดก่อนเลย",
    },
    "standoff_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เกมตึงมากครับท่านผู้ชม ต่างฝ่ายต่างอ่านทางกันอย่างระมัดระวัง พลาดนิดเดียวมีสิทธิ์ร่วงทันที!",
    },
    "standoff_3": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "จังหวะนี้เป็นการชิงไหวชิงพริบกันล้วนๆ ค่ะ ใครคุมพื้นที่ได้เปรียบกว่าจะเป็นฝ่ายชนะ!",
    },
    "standoff_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "เงียบกันไปพักนึงเลยค่ะตอนนี้ แต่บอกเลยว่าความเงียบแบบนี้นี่แหละ น่ากลัวที่สุด เพราะทั้งสองฝั่งกำลังฟังเสียงฝีเท้ากันอยู่",
    },
    "standoff_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ดูจากการขยับแล้วไม่มีใครอยากเดินสุ่มสี่สุ่มห้าเลยครับ ต่างฝ่ายต่างคุมจังหวะรอดักจังหวะพลาดของอีกฝั่ง",
    },
    "standoff_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ตรงนี้วัดความนิ่งล้วนๆ เลยค่ะท่านผู้ชม ใครใจร้อนโผล่ออกมาก่อนมีสิทธิ์โดนสวนร่วงได้เลย",
    },
    "standoff_7": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "บรรยากาศบนเกาะตอนนี้ตึงเปรี๊ยะเลยครับ เหมือนพายุก่อนฝนตก รอแค่เสียงปืนนัดแรกดังขึ้นเท่านั้น",
    },
    "standoff_8": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ทั้งสองทีมเล่นกันรัดกุมมากค่ะ มีการคุมมุมและค่อยๆ เดินเช็กพื้นที่ทีละก้าวเลย",
    },
    "hunt_tension_1": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ฝ่ายที่ได้เปรียบกำลังไล่บีบพื้นที่เข้ามาเรื่อยๆ ค่ะ ฝั่งเสียเปรียบต้องหาจังหวะดักสวนให้ได้!",
    },
    "hunt_tension_2": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เกมกำลังกดดันสุดขีดครับ ฝั่งที่เป็นรองต้องใช้ทุกเหลี่ยมมุมเพื่อเอาตัวรอดและพลิกเกม!",
    },
    "hunt_tension_3": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ถึงจำนวนคนจะเป็นรองแต่ก็ยังประมาทไม่ได้นะครับ เกมนี้ยิงแม่นๆ แค่ไม่กี่นัดก็พลิกสถานการณ์ได้เหมือนกัน",
    },
    "hunt_tension_4": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ฝั่งที่คนเยอะกว่ากำลังเดินหน้าบีบพื้นที่กดดันเต็มที่เลยค่ะ ต้องดูว่าฝั่งที่เป็นรองจะหาเหลี่ยมดักยิงสวนได้ไหม",
    },
    "hunt_tension_5": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "ตอนนี้คนน้อยกว่าต้องเล่นแบบใจเย็นสุดๆ ครับ คอยฟังเสียงแล้วชิงจังหวะยิงก่อนให้ได้",
    },
    "hunt_tension_6": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "เกมยังเปิดกว้างอยู่นะคะ ถ้าเก็บคืนได้สักหนึ่งหรือสองคน โมเมนตัมกลับมาสูสีได้ทันทีเลยค่ะ",
    },

    # =========================================================================
    # 6. จบรอบ, ช่วงพักระหว่างรอบ & ประกาศแชมป์
    # =========================================================================
    "alpha_round_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "จบรอบครับ! หน่วยรบพิเศษเก็บชัยชนะในรอบนี้ไปได้อย่างสวยงาม!",
    },
    "alpha_round_win_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ปิดรอบได้เฉียบขาดมากค่ะ! หน่วยรบพิเศษบวกสกอร์เพิ่มไปอีกหนึ่งแต้ม!",
    },
    "bravo_round_win": {
        "voice": "Puck",
        "style": _CASTER_STYLE_HYPE,
        "text": "จบรอบครับ! ฝ่ายผู้ก่อการร้ายกวาดเรียบ เก็บแต้มนี้ไปครองได้สำเร็จ!",
    },
    "bravo_round_win_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST_HYPE,
        "text": "ฝ่ายผู้ก่อการร้ายโชว์ฟอร์มโหด เก็บชัยชนะในรอบนี้ไปครองได้สำเร็จค่ะ!",
    },
    "intermission_tied": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "พักหายใจกันสักครู่ค่ะท่านผู้ชม สกอร์ตอนนี้เบียดกันสูสีมาก รอบหน้าต้องมาลุ้นกันต่อว่าใครจะแก้เกมได้ดีกว่า!",
    },
    "intermission_lead": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "เดือดจริงๆ ครับรอบที่ผ่านมา ตอนนี้มีฝั่งขึ้นนำแล้ว มาดูกันว่ารอบต่อไปอีกฝ่ายจะงัดแผนไหนมาแก้เกมครับ!",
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

    # =========================================================================
    # 7. รายงานคำสั่งด่วนยุทธวิธี (แยกฝั่ง ทหาร / ผู้ก่อการร้าย)
    # =========================================================================
    "order_alpha_help_ally": {
        "voice": "Puck",
        "style": _CASTER_STYLE_TACTICAL,
        "text": "หัวหน้าหน่วยรบพิเศษสั่งเร่งเข้าช่วยและชุบชีวิตเพื่อนร่วมทีมแล้วครับ!",
    },
    "order_alpha_help_ally_2": {
        "voice": "Aoede",
        "style": _CASTER_STYLE_ANALYST,
        "text": "ฝั่งหน่วยรบพิเศษส่งสัญญาณสั่งทีมเร่งเข้าไปช่วยเพื่อนที่ล้มอยู่แล้วค่ะ!",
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
    "round_start": ["round_start_1", "round_start_2", "round_start_3"],
    "final_round": ["final_round"],
    "match_point_alpha": ["match_point_alpha"],
    "match_point_bravo": ["match_point_bravo"],
    "first_blood": ["first_blood_1", "first_blood_2", "first_blood_3", "first_blood_4", "first_blood_5"],
    "alpha_takedown": ["alpha_takedown_1", "alpha_takedown_2", "alpha_takedown_3", "alpha_takedown_4", "alpha_takedown_5", "alpha_takedown_6"],
    "bravo_takedown": ["bravo_takedown_1", "bravo_takedown_2", "bravo_takedown_3", "bravo_takedown_4", "bravo_takedown_5", "bravo_takedown_6"],
    "double_kill": ["double_kill_1", "double_kill_2", "double_kill_3", "double_kill_4"],
    "firefight": ["firefight_1", "firefight_2", "firefight_3", "firefight_4", "firefight_5", "firefight_6", "firefight_7", "firefight_8", "firefight_9"],
    "revive": ["revive_1", "revive_2", "revive_3", "revive_4", "revive_5", "revive_6", "revive_7"],
    "clutch_heal": ["clutch_heal_1", "clutch_heal_2", "clutch_heal_3", "clutch_heal_4"],
    "high_tier_loot": ["high_tier_loot_1", "high_tier_loot_2"],
    "alpha_last_man": ["alpha_last_man", "alpha_last_man_2"],
    "bravo_last_man": ["bravo_last_man", "bravo_last_man_2"],
    "duel_1v1": ["duel_1v1", "duel_1v1_2"],
    "alpha_advantage": ["alpha_advantage", "alpha_advantage_2"],
    "bravo_advantage": ["bravo_advantage", "bravo_advantage_2"],
    "early_loot": ["early_loot_1", "early_loot_2", "early_loot_3", "early_loot_4"],
    "proximity": ["proximity_1", "proximity_2", "proximity_3", "proximity_4", "proximity_5", "proximity_6"],
    "standoff": ["standoff_1", "standoff_2", "standoff_3", "standoff_4", "standoff_5", "standoff_6", "standoff_7", "standoff_8"],
    "hunt_tension": ["hunt_tension_1", "hunt_tension_2", "hunt_tension_3", "hunt_tension_4", "hunt_tension_5", "hunt_tension_6"],
    "alpha_round_win": ["alpha_round_win", "alpha_round_win_2"],
    "bravo_round_win": ["bravo_round_win", "bravo_round_win_2"],
    "intermission_tied": ["intermission_tied"],
    "intermission_lead": ["intermission_lead"],
    "alpha_match_win": ["alpha_match_win"],
    "bravo_match_win": ["bravo_match_win"],
    "order_alpha_help_ally": ["order_alpha_help_ally", "order_alpha_help_ally_2"],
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

# ลำดับความสำคัญ 4 ระดับ (เลขสูงกว่าตัดเสียงเลขต่ำกว่าทันที!):
# Level 1 = วิเคราะห์สถานการณ์ รูปเกม กันเดตแอร์ (ถูกตัดโดย Level 2, 3, 4 ทันที)
# Level 2 = เหตุการณ์สำคัญต้องแจ้งทันที: ปะทะเดือด, ชุบชีวิตเพื่อน, คนล้ม/ตาย, 1v1, Double Kill (ตัด Level 1 ทันที)
# Level 3 = หัวหน้าแต่ละฝ่ายใช้คำสั่งด่วนยุทธวิธี (ตัด Level 1 และ 2 ทันที)
# Level 4 = จบรอบ / จบแมตช์ / เปิดรอบสำคัญ (สูงสุด ตัด Level 1, 2 และ 3 ทันที)
CASTER_EVENT_LEVEL = {
    # Level 4: จบรอบ, ประกาศแชมป์, เปิดรอบ/รอบตัดสิน/Match Point
    "alpha_match_win": 4,
    "bravo_match_win": 4,
    "alpha_round_win": 4,
    "bravo_round_win": 4,
    "final_round": 4,
    "match_point_alpha": 4,
    "match_point_bravo": 4,
    "round_start": 4,

    # Level 3: หัวหน้าแต่ละฝ่ายใช้คำสั่งด่วนยุทธวิธี
    "order_alpha_help_ally": 3,
    "order_bravo_help_ally": 3,
    "order_alpha_evade": 3,
    "order_bravo_evade": 3,
    "order_alpha_all_out": 3,
    "order_bravo_all_out": 3,
    "order_alpha_focus_target": 3,
    "order_bravo_focus_target": 3,
    "order_alpha_regroup": 3,
    "order_bravo_regroup": 3,

    # Level 2: จุดปะทะ, ชุบชีวิตเพื่อน, คนล้มลงหรือตาย
    "firefight": 2,
    "revive": 2,
    "first_blood": 2,
    "alpha_takedown": 2,
    "bravo_takedown": 2,
    "double_kill": 2,
    "alpha_last_man": 2,
    "bravo_last_man": 2,
    "duel_1v1": 2,

    # Level 1: วิเคราะห์สถานการณ์ รูปเกม และกันเดตแอร์
    "early_loot": 1,
    "proximity": 1,
    "standoff": 1,
    "hunt_tension": 1,
    "alpha_advantage": 1,
    "bravo_advantage": 1,
    "high_tier_loot": 1,
    "clutch_heal": 1,
    "intermission_tied": 1,
    "intermission_lead": 1,
}

# คง CASTER_EVENT_PRIORITY ไว้เพื่อความเข้ากันได้ย้อนหลัง
CASTER_EVENT_PRIORITY = {
    ev: ("high" if lv >= 4 else ("medium" if lv >= 2 else "low"))
    for ev, lv in CASTER_EVENT_LEVEL.items()
}

# คูลดาวน์กระชับสไตล์ถ่ายทอดสดจริง ไม่เงียบยาวและไม่ถี่จนรก
CASTER_EVENT_COOLDOWN = {
    "firefight": 10.0,
    "alpha_takedown": 5.0,
    "bravo_takedown": 5.0,
    "double_kill": 10.0,
    "clutch_heal": 14.0,
    "high_tier_loot": 18.0,
    "alpha_advantage": 20.0,
    "bravo_advantage": 20.0,
    "revive": 6.0,
    "alpha_last_man": 25.0,
    "bravo_last_man": 25.0,
    "duel_1v1": 25.0,
    "first_blood": 25.0,
    "early_loot": 24.0,
    "proximity": 14.0,
    "standoff": 14.0,
    "hunt_tension": 14.0,
    "intermission_tied": 25.0,
    "intermission_lead": 25.0,
}

# Dead-Air Watchdog: ถ้าสนามเงียบเกินช่วงนี้ นักพากย์จะอ่านเกมสดอัตโนมัติ
DEAD_AIR_MIN_SEC = 11.5
DEAD_AIR_MAX_SEC = 14.5

_ROOM_CASTER_STATE = {}


def reset_room_caster_state(room, preserve_bags: bool = True):
    """รีเซ็ตสถานะคูลดาวน์ประจำรอบ โดยเก็บ Shuffle Bag ไว้ข้ามรอบเพื่อไม่ให้รอบถัดไปวนคำเดิมซ้ำ"""
    rid = getattr(room, "id", str(room))
    prev = _ROOM_CASTER_STATE.get(rid) or {}
    now = time.time()
    _ROOM_CASTER_STATE[rid] = {
        "last_any_ts": 0.0,
        "last_level": 0,
        "last_event_type": "",
        "round_start_ts": now,
        "last_event_ts": {},
        "last_clip": dict(prev.get("last_clip") or {}) if preserve_bags else {},
        "bags": dict(prev.get("bags") or {}) if preserve_bags else {},
        "last_voice": prev.get("last_voice", "") if preserve_bags else "",
        "round_once": set(),
        "next_dead_air_gap": random.uniform(DEAD_AIR_MIN_SEC, DEAD_AIR_MAX_SEC),
        "intermission_spoken": False,
        "kill_streaks": {},
    }


def _get_state(room):
    rid = getattr(room, "id", str(room))
    st = _ROOM_CASTER_STATE.get(rid)
    if st is None:
        reset_room_caster_state(room, preserve_bags=False)
        st = _ROOM_CASTER_STATE[rid]
    return st


def get_caster_silence_info(room, now: float = None):
    """คืนค่าระยะเวลาที่ไม่มีเสียงพากย์ (วินาที) และเกณฑ์เดตแอร์รอบถัดไป"""
    now = time.time() if now is None else now
    st = _get_state(room)
    ref_ts = st["last_any_ts"] if st["last_any_ts"] > 0 else st.get("round_start_ts", now)
    return max(0.0, now - ref_ts), float(st.get("next_dead_air_gap", DEAD_AIR_MIN_SEC))


def record_killer_for_double_kill(room, killer_username: str, now: float = None) -> bool:
    """ตรวจจับ Double Kill (คนเดิมยิงล้มติดกัน 2 รายภายใน 14 วินาที)"""
    if not room or not killer_username:
        return False
    now = time.time() if now is None else now
    st = _get_state(room)
    streaks = st.setdefault("kill_streaks", {})
    prev_ts = float(streaks.get(killer_username, 0.0) or 0.0)
    streaks[killer_username] = now
    return prev_ts > 0 and (now - prev_ts) <= 14.0


def can_trigger_caster(room, event_type: str, now: float = None) -> bool:
    """
    คุมจังหวะเสียงพากย์ด้วยระบบ 4 ระดับ (Level 1 < Level 2 < Level 3 < Level 4):
    - หากมีเหตุการณ์ระดับสูงกว่าเข้ามา (เช่น Level 2 เข้ามาระหว่าง Level 1 หรือ Level 4 ตัด Level 1-3)
      จะทะลุคูลดาวน์ระยะห่างทันที เพื่อให้ฝั่งไคลเอนต์หยุดเสียงระดับต่ำกว่าแล้วพากย์เหตุการณ์สำคัญทันที!
    - หากระดับเท่ากันหรือต่ำกว่า จะคุมระยะห่างให้พอดีไม่ทับกัน
    """
    if not room or event_type not in CASTER_EVENT_MAP:
        return False
    now = time.time() if now is None else now
    st = _get_state(room)
    level = int(CASTER_EVENT_LEVEL.get(event_type, 1))
    last_level = int(st.get("last_level", 0) or 0)
    elapsed = now - float(st.get("last_any_ts", 0.0) or 0.0)

    # เหตุการณ์ที่ควรพากย์เพียงครั้งเดียวต่อรอบ
    once_events = {
        "first_blood",
        "duel_1v1",
        "alpha_last_man",
        "bravo_last_man",
        "alpha_advantage",
        "bravo_advantage",
        "early_loot",
    }
    if event_type in once_events and event_type in st["round_once"]:
        return False

    # ตรวจสอบการแทรกคิว (Preemption) และ Duo-Overlap ใน Level 2:
    # 1) ระดับใหม่สูงกว่าระดับเดิมที่เพิ่งเล่น -> ผ่านทันทีเพื่อหยุดเสียงระดับต่ำกว่า
    # 2) Level 2 ชน Level 2 ที่เป็นคนละเหตุการณ์ (เช่น คนล้ม + ชุบชีวิต / ปะทะ + คนล้ม) -> ผ่านได้หลังห่าง >= 0.75s
    #    เพื่อให้เสียงผู้ชาย (ซ้าย) กับเสียงผู้หญิง (ขวา) รับส่งพากย์ซ้อนกันได้โดยไม่ตัดช็อตสำคัญทิ้ง!
    is_preempting = (level > last_level) and (elapsed < 7.5)
    is_l2_co_cast = (
        level == 2
        and last_level == 2
        and event_type != st.get("last_event_type", "")
        and elapsed >= 0.75
    )
    if not is_preempting and not is_l2_co_cast:
        min_gap_by_level = {1: 8.0, 2: 3.0, 3: 1.8, 4: 0.4}
        min_gap = min_gap_by_level.get(level, 5.0)
        if elapsed < min_gap:
            return False

    ev_cd = CASTER_EVENT_COOLDOWN.get(event_type, 2.0 if level >= 3 else 5.0)
    last_ev = st["last_event_ts"].get(event_type, 0.0)
    if (now - last_ev) < ev_cd:
        return False

    st["last_any_ts"] = now
    st["prev_any_ts"] = now - elapsed
    st["prev_level"] = last_level
    st["last_level"] = level
    st["last_event_type"] = event_type
    st["last_event_ts"][event_type] = now
    st["next_dead_air_gap"] = random.uniform(DEAD_AIR_MIN_SEC, DEAD_AIR_MAX_SEC)
    if event_type in once_events:
        st["round_once"].add(event_type)
    return True


def pick_caster_clip(room, event_type: str, sounds_dir: str):
    """
    เลือกไฟล์เสียงพากย์ .ogg ด้วยระบบ Shuffle Bag + Duo-Voice Alternation (ห้ามวนซ้ำเสียงเดิมถี่):
    - เล่นจนหมดสำรับก่อนค่อยสับใหม่ เพื่อไม่ให้เสียงผู้หญิงหรือเสียงผู้ชายพูดซ้ำประโยคเดิมบ่อย
    - หากเป็น Level 2 ที่เกิดซ้อนใกล้ๆ กับ Level 2 ก่อนหน้า (< 6 วิ) จะเลือกเสียงตรงข้าม (Puck <-> Aoede)
      โดยหลีกเลี่ยงคลิปเดิมที่เพิ่งใช้ล่าสุดในเหตุการณ์นั้นด้วย
    """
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

    avail_map = dict(avail)
    st = _get_state(room)
    bags = st.setdefault("bags", {})
    bag = [cid for cid in (bags.get(event_type) or []) if cid in avail_map]
    prev_cid = st["last_clip"].get(event_type)

    if not bag:
        bag = list(avail_map.keys())
        random.shuffle(bag)
        # ป้องกันจบรอบสำรับเก่าแล้วเปิดสำรับใหม่ด้วยคลิปเดิมทันที
        if len(bag) > 1 and prev_cid and bag[0] == prev_cid:
            bag.append(bag.pop(0))

    last_voice = st.get("last_voice", "")
    level = int(CASTER_EVENT_LEVEL.get(event_type, 1))
    now = time.time()
    prev_any_gap = now - float(st.get("prev_any_ts", 0.0) or 0.0)
    is_close_l2_overlap = (level == 2 and int(st.get("prev_level", 0) or 0) == 2 and prev_any_gap < 6.0)
    picked_idx = None

    # พยายามสลับเสียงนักพากย์คู่ดูโอ (Puck <-> Aoede) จากในสำรับที่ยังไม่ถูกเล่น (ห้ามซ้ำคลิปเดิม!)
    if last_voice and len(bag) >= 1:
        for idx, cid in enumerate(bag):
            v = (CASTER_SCRIPTS.get(cid) or {}).get("voice", "")
            if v and v != last_voice and (cid != prev_cid or len(bag) == 1):
                picked_idx = idx
                break

    if picked_idx is not None:
        cid = bag.pop(picked_idx)
    elif is_close_l2_overlap and last_voice:
        # เฉพาะกรณี Level 2 เกิดซ้อนกันใน < 6 วิเท่านั้นที่ดึงเสียงตรงข้ามจากนอกสำรับ เพื่อไม่ให้พูดซ้ำตอนปกติ
        opp_cands = [
            c for c in avail_map.keys()
            if (CASTER_SCRIPTS.get(c) or {}).get("voice", "") not in ("", last_voice)
        ]
        opp_fresh = [c for c in opp_cands if c != prev_cid] or opp_cands
        if opp_fresh:
            cid = random.choice(opp_fresh)
            if cid in bag:
                bag.remove(cid)
        else:
            cid = bag.pop(0)
    else:
        cid = bag.pop(0)

    bags[event_type] = bag
    rel = avail_map[cid]
    st["last_clip"][event_type] = cid
    meta = CASTER_SCRIPTS.get(cid, {})
    st["last_voice"] = meta.get("voice", "")
    return {
        "clip_id": cid,
        "sfx": rel,
        "text": meta.get("text", ""),
        "voice": meta.get("voice", "Puck"),
        "priority": CASTER_EVENT_PRIORITY.get(event_type, "low"),
        "priority_level": level,
        "volume": CASTER_DEFAULT_VOLUME,
        "event": event_type,
    }
