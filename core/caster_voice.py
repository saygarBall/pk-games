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

    # ปะทะเดือด (5 คลิปสลับ 2 เสียง)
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
    "match_point_alpha": ["match_point_alpha"],
    "match_point_bravo": ["match_point_bravo"],
    "first_blood": ["first_blood_1", "first_blood_2", "first_blood_3", "first_blood_4"],
    "alpha_takedown": ["alpha_takedown_1", "alpha_takedown_2", "alpha_takedown_3"],
    "bravo_takedown": ["bravo_takedown_1", "bravo_takedown_2", "bravo_takedown_3"],
    "double_kill": ["double_kill_1", "double_kill_2"],
    "firefight": ["firefight_1", "firefight_2", "firefight_3", "firefight_4", "firefight_5"],
    "revive": ["revive_1", "revive_2", "revive_3", "revive_4"],
    "clutch_heal": ["clutch_heal_1", "clutch_heal_2", "clutch_heal_3"],
    "high_tier_loot": ["high_tier_loot_1", "high_tier_loot_2"],
    "alpha_last_man": ["alpha_last_man"],
    "bravo_last_man": ["bravo_last_man"],
    "duel_1v1": ["duel_1v1"],
    "alpha_advantage": ["alpha_advantage"],
    "bravo_advantage": ["bravo_advantage"],
    "early_loot": ["early_loot_1", "early_loot_2"],
    "proximity": ["proximity_1", "proximity_2", "proximity_3"],
    "standoff": ["standoff_1", "standoff_2", "standoff_3"],
    "hunt_tension": ["hunt_tension_1", "hunt_tension_2"],
    "alpha_round_win": ["alpha_round_win", "alpha_round_win_2"],
    "bravo_round_win": ["bravo_round_win", "bravo_round_win_2"],
    "intermission_tied": ["intermission_tied"],
    "intermission_lead": ["intermission_lead"],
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
    "match_point_alpha": "high",
    "match_point_bravo": "high",
    "round_start": "high",
    "duel_1v1": "high",
    "alpha_last_man": "high",
    "bravo_last_man": "high",
    "double_kill": "high",
    "first_blood": "high",
    "alpha_takedown": "medium",
    "bravo_takedown": "medium",
    "revive": "medium",
    "clutch_heal": "medium",
    "high_tier_loot": "medium",
    "intermission_tied": "medium",
    "intermission_lead": "medium",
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
    "early_loot": "low",
    "proximity": "low",
    "standoff": "low",
    "hunt_tension": "low",
}

# คูลดาวน์กระชับสไตล์ถ่ายทอดสดจริง ไม่เงียบยาวและไม่ถี่จนรก
CASTER_EVENT_COOLDOWN = {
    "firefight": 10.0,
    "alpha_takedown": 5.5,
    "bravo_takedown": 5.5,
    "double_kill": 10.0,
    "clutch_heal": 14.0,
    "high_tier_loot": 18.0,
    "alpha_advantage": 20.0,
    "bravo_advantage": 20.0,
    "revive": 7.0,
    "alpha_last_man": 25.0,
    "bravo_last_man": 25.0,
    "duel_1v1": 25.0,
    "first_blood": 25.0,
    "early_loot": 28.0,
    "proximity": 16.0,
    "standoff": 18.0,
    "hunt_tension": 18.0,
    "intermission_tied": 25.0,
    "intermission_lead": 25.0,
}

# Dead-Air Watchdog: ถ้าสนามเงียบเกินช่วงนี้ นักพากย์จะอ่านเกมสดอัตโนมัติ
DEAD_AIR_MIN_SEC = 12.0
DEAD_AIR_MAX_SEC = 15.0

_ROOM_CASTER_STATE = {}


def reset_room_caster_state(room, preserve_bags: bool = True):
    """รีเซ็ตสถานะคูลดาวน์ประจำรอบ โดยเก็บ Shuffle Bag ไว้ข้ามรอบเพื่อไม่ให้รอบถัดไปวนคำเดิมซ้ำ"""
    rid = getattr(room, "id", str(room))
    prev = _ROOM_CASTER_STATE.get(rid) or {}
    now = time.time()
    _ROOM_CASTER_STATE[rid] = {
        "last_any_ts": 0.0,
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
    """คุมจังหวะเสียงพากย์ให้ไหลลื่นกระชับ ไม่เงียบนานและไม่ถี่จนรก"""
    if not room or event_type not in CASTER_EVENT_MAP:
        return False
    now = time.time() if now is None else now
    st = _get_state(room)
    prio = CASTER_EVENT_PRIORITY.get(event_type, "medium")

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

    # ระยะห่างขั้นต่ำระหว่างเสียงพากย์ใดๆ (กระชับขึ้น: high=1.2s, medium=3.5s, low=6.5s)
    min_gap = 1.2 if prio == "high" else (3.5 if prio == "medium" else 6.5)
    if (now - st["last_any_ts"]) < min_gap:
        return False

    ev_cd = CASTER_EVENT_COOLDOWN.get(event_type, 5.0 if prio == "medium" else 2.0)
    last_ev = st["last_event_ts"].get(event_type, 0.0)
    if (now - last_ev) < ev_cd:
        return False

    st["last_any_ts"] = now
    st["last_event_ts"][event_type] = now
    st["next_dead_air_gap"] = random.uniform(DEAD_AIR_MIN_SEC, DEAD_AIR_MAX_SEC)
    if event_type in once_events:
        st["round_once"].add(event_type)
    return True


def pick_caster_clip(room, event_type: str, sounds_dir: str):
    """
    เลือกไฟล์เสียงพากย์ .ogg ด้วยระบบ Shuffle Bag + Duo-Voice Alternation:
    - ไม่เล่นคลิปเดิมซ้ำจนกว่าจะเล่นครบทุกคลิปในเหตุการณ์นั้น
    - หากในสำรับมีเสียงนักพากย์อีกคน (Puck <-> Aoede) จะสลับคนพากย์ให้รับส่งกันอย่างเป็นธรรมชาติ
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

    if not bag:
        bag = list(avail_map.keys())
        random.shuffle(bag)
        prev_cid = st["last_clip"].get(event_type)
        # ป้องกันจบรอบสำรับเก่าแล้วเปิดสำรับใหม่ด้วยคลิปเดิมทันที
        if len(bag) > 1 and prev_cid and bag[0] == prev_cid:
            bag.append(bag.pop(0))

    # สลับเสียงนักพากย์คู่ดูโอ (Puck <-> Aoede) หากในสำรับที่เหลือมีอีกเสียงให้เลือก
    last_voice = st.get("last_voice", "")
    picked_idx = 0
    if last_voice and len(bag) > 1:
        for idx, cid in enumerate(bag):
            v = (CASTER_SCRIPTS.get(cid) or {}).get("voice", "")
            if v and v != last_voice:
                picked_idx = idx
                break

    cid = bag.pop(picked_idx)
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
        "priority": CASTER_EVENT_PRIORITY.get(event_type, "medium"),
        "volume": CASTER_DEFAULT_VOLUME,
        "event": event_type,
    }
