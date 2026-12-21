import os
import sys
import random


def get_project_root():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BULLET_THAI_NAMES = {
    "none": "ไม่ใช้กระสุน",
    "no_bullet": "ไม่ใช้กระสุน",
    "9mm_ammo": "กระสุน 9 มม.",
    ".357_magnum": "กระสุน .357 แม็กนั่ม",
    "5.56mm_ammo": "กระสุน 5.56 มม.",
    "7.62mm_ammo": "กระสุน 7.62 มม.",
    ".50_bmg": "กระสุนสไนเปอร์ .50 BMG",
    "12_gauge_ammo": "กระสุนลูกซอง 12 เกจ",
    ".45_acp": "กระสุน .45 ACP",
    ".308_winchester": "กระสุนไรเฟิล .308 วินเชสเตอร์",
    "12.7mm_ammo": "กระสุนกลหนัก 12.7 มม.",
    "dart_ammo": "ลูกดอกยาสลบ",
    "rocket_ammo": "ลูกจรวด RPG",
    "laser_ammo": "เซลล์พลังงานเลเซอร์",
    "cannon_ammo": "กระสุนปืนใหญ่",
    "grenade": "ลูกระเบิด 40 มม.",
    "arrow": "ลูกธนูยุทธวิธี",
}

# ความจุมาตรฐานต่อ 1 แม็กกาซีนของกระสุนแต่ละชนิด (เมื่อตกตามพื้นเป็นแม็กกาซีน)
MAGAZINE_DEFAULT_ROUNDS = {
    "9mm_ammo": 15,
    ".357_magnum": 6,
    "12_gauge_ammo": 6,
    "5.56mm_ammo": 30,
    "7.62mm_ammo": 30,
    ".50_bmg": 5,
    ".45_acp": 12,
    ".308_winchester": 10,
    "12.7mm_ammo": 50,
    "rocket_ammo": 2,
    "laser_ammo": 20,
    "cannon_ammo": 2,
    "grenade": 3,
    "arrow": 10,
    "dart_ammo": 5,
}


WEAPON_MASTER_DB = {
    "knife": {
        "thai_name": "มีดจู่โจมทางยุทธวิธี (Combat Knife)",
        "category": "melee",
        "requires_ammo": False,
        "max_ammo": 0,
        "reload_ms": 0,
        "delay_ms": 450,
        "mode": "norm",
        "atk": 115,
        "range": 2,
        "sprite": 10,
        "lvl": 1,
        "min_dmg": 98,
        "max_dmg": 132,
        "bullet_type": "none",
        "bullet_thai": "ไม่ใช้กระสุน",
        "sound_prefix": "knife",
    },
    "beretta_m9_pistol": {
        "thai_name": "ปืนพกสั้น Beretta M9",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 15,
        "reload_ms": 2500,
        "delay_ms": 300,
        "mode": "norm",
        "atk": 145,
        "range": 12,
        "sprite": 18,
        "lvl": 1,
        "min_dmg": 123,
        "max_dmg": 167,
        "bullet_type": "9mm_ammo",
        "bullet_thai": "กระสุน 9 มม.",
        "sound_prefix": "beretta_m9_pistol",
    },
    "glock_17_pistol": {
        "thai_name": "ปืนพกสั้น Glock 17",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 17,
        "reload_ms": 2200,
        "delay_ms": 200,
        "mode": "norm",
        "atk": 135,
        "range": 12,
        "sprite": 18,
        "lvl": 1,
        "min_dmg": 115,
        "max_dmg": 155,
        "bullet_type": "9mm_ammo",
        "bullet_thai": "กระสุน 9 มม.",
        "sound_prefix": "glock_17_pistol",
    },
    "sword": {
        "thai_name": "ดาบคาตานะหน่วยรบพิเศษ (Tactical Sword)",
        "category": "melee",
        "requires_ammo": False,
        "max_ammo": 0,
        "reload_ms": 0,
        "delay_ms": 400,
        "mode": "norm",
        "atk": 200,
        "range": 2,
        "sprite": 15,
        "lvl": 1,
        "min_dmg": 170,
        "max_dmg": 230,
        "bullet_type": "none",
        "bullet_thai": "ไม่ใช้กระสุน",
        "sound_prefix": "sword",
    },
    "ruger_security_6_revolver": {
        "thai_name": "ปืนพกลูกโม่ Ruger Security-6 (.357 Magnum)",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 6,
        "reload_ms": 2000,
        "delay_ms": 400,
        "mode": "norm",
        "atk": 285,
        "range": 14,
        "sprite": 22,
        "lvl": 1,
        "min_dmg": 242,
        "max_dmg": 328,
        "bullet_type": ".357_magnum",
        "bullet_thai": "กระสุน .357 แม็กนั่ม",
        "sound_prefix": "ruger_security_6_revolver",
    },
    "colt_python_revolver": {
        "thai_name": "ปืนพกลูกโม่ Colt Python .357",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 6,
        "reload_ms": 2000,
        "delay_ms": 400,
        "mode": "norm",
        "atk": 310,
        "range": 14,
        "sprite": 24,
        "lvl": 1,
        "min_dmg": 264,
        "max_dmg": 357,
        "bullet_type": ".357_magnum",
        "bullet_thai": "กระสุน .357 แม็กนั่ม",
        "sound_prefix": "colt_python_revolver",
    },
    "shotgun": {
        "thai_name": "ปืนลูกซองสนาม Combat Shotgun",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 6,
        "reload_ms": 2600,
        "delay_ms": 600,
        "mode": "norm",
        "atk": 410,
        "range": 8,
        "sprite": 28,
        "lvl": 1,
        "min_dmg": 349,
        "max_dmg": 472,
        "bullet_type": "12_gauge_ammo",
        "bullet_thai": "กระสุนลูกซอง 12 เกจ",
        "sound_prefix": "shotgun",
    },
    "mossberg500": {
        "thai_name": "ปืนลูกซองปั๊มแอคชั่น Mossberg 500",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 7,
        "reload_ms": 2800,
        "delay_ms": 700,
        "mode": "norm",
        "atk": 435,
        "range": 8,
        "sprite": 30,
        "lvl": 1,
        "min_dmg": 370,
        "max_dmg": 500,
        "bullet_type": "12_gauge_ammo",
        "bullet_thai": "กระสุนลูกซอง 12 เกจ",
        "sound_prefix": "mossberg500",
    },
    "mp5_machine_pistol": {
        "thai_name": "ปืนกลมือ HK MP5",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 30,
        "reload_ms": 2500,
        "delay_ms": 150,
        "mode": "auto",
        "atk": 165,
        "range": 13,
        "sprite": 22,
        "lvl": 1,
        "min_dmg": 140,
        "max_dmg": 190,
        "bullet_type": "9mm_ammo",
        "bullet_thai": "กระสุน 9 มม.",
        "sound_prefix": "mp5_machine_pistol",
    },
    "saiga_12_5_round_shotgun": {
        "thai_name": "ปืนลูกซองกึ่งอัตโนมัติ Saiga-12",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 5,
        "reload_ms": 2000,
        "delay_ms": 600,
        "mode": "norm",
        "atk": 420,
        "range": 8,
        "sprite": 32,
        "lvl": 3,
        "min_dmg": 357,
        "max_dmg": 483,
        "bullet_type": "12_gauge_ammo",
        "bullet_thai": "กระสุนลูกซอง 12 เกจ",
        "sound_prefix": "saiga_12_5_round_shotgun",
    },
    "m4a1_assault_rifle": {
        "thai_name": "ปืนเล็กยาวจู่โจม M4A1 Carbine",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 30,
        "reload_ms": 3200,
        "delay_ms": 180,
        "mode": "auto",
        "atk": 220,
        "range": 16,
        "sprite": 28,
        "lvl": 3,
        "min_dmg": 187,
        "max_dmg": 253,
        "bullet_type": "5.56mm_ammo",
        "bullet_thai": "กระสุน 5.56 มม.",
        "sound_prefix": "m4a1_assault_rifle",
    },
    "m16_assault_rifle": {
        "thai_name": "ปืนเล็กยาวจู่โจม M16A4",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 30,
        "reload_ms": 3000,
        "delay_ms": 200,
        "mode": "auto",
        "atk": 225,
        "range": 17,
        "sprite": 28,
        "lvl": 3,
        "min_dmg": 191,
        "max_dmg": 259,
        "bullet_type": "5.56mm_ammo",
        "bullet_thai": "กระสุน 5.56 มม.",
        "sound_prefix": "m16_assault_rifle",
    },
    "ak47_assault_rifle": {
        "thai_name": "ปืนเล็กยาวจู่โจม AK-47",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 30,
        "reload_ms": 3500,
        "delay_ms": 200,
        "mode": "auto",
        "atk": 260,
        "range": 16,
        "sprite": 30,
        "lvl": 3,
        "min_dmg": 221,
        "max_dmg": 299,
        "bullet_type": "7.62mm_ammo",
        "bullet_thai": "กระสุน 7.62 มม.",
        "sound_prefix": "ak47_assault_rifle",
    },
    "famas": {
        "thai_name": "ปืนเล็กยาวจู่โจมฝรั่งเศส FAMAS",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 25,
        "reload_ms": 2900,
        "delay_ms": 130,
        "mode": "auto",
        "atk": 210,
        "range": 16,
        "sprite": 28,
        "lvl": 3,
        "min_dmg": 179,
        "max_dmg": 242,
        "bullet_type": "5.56mm_ammo",
        "bullet_thai": "กระสุน 5.56 มม.",
        "sound_prefix": "famas",
    },
    "blz83_portable_machine_gun": {
        "thai_name": "ปืนกลเบาสนาม BLZ-83",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 50,
        "reload_ms": 3800,
        "delay_ms": 180,
        "mode": "auto",
        "atk": 280,
        "range": 16,
        "sprite": 35,
        "lvl": 4,
        "min_dmg": 238,
        "max_dmg": 322,
        "bullet_type": "5.56mm_ammo",
        "bullet_thai": "กระสุน 5.56 มม.",
        "sound_prefix": "blz83_portable_machine_gun",
    },
    "m24_sniper_rifle": {
        "thai_name": "ปืนซุ่มยิงลูกเลื่อน M24 Sniper",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 5,
        "reload_ms": 2000,
        "delay_ms": 1200,
        "mode": "norm",
        "atk": 780,
        "range": 22,
        "sprite": 42,
        "lvl": 4,
        "min_dmg": 663,
        "max_dmg": 897,
        "bullet_type": "7.62mm_ammo",
        "bullet_thai": "กระสุน 7.62 มม.",
        "sound_prefix": "m24_sniper_rifle",
    },
    "svd": {
        "thai_name": "ปืนซุ่มยิงกึ่งอัตโนมัติ SVD Dragunov",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 10,
        "reload_ms": 2600,
        "delay_ms": 900,
        "mode": "norm",
        "atk": 680,
        "range": 21,
        "sprite": 40,
        "lvl": 4,
        "min_dmg": 578,
        "max_dmg": 782,
        "bullet_type": "7.62mm_ammo",
        "bullet_thai": "กระสุน 7.62 มม.",
        "sound_prefix": "svd",
    },
    "barrett_m82_sniper_rifle": {
        "thai_name": "ปืนซุ่มยิงทำลายล้างสูง Barrett M82 (.50 BMG)",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 5,
        "reload_ms": 3000,
        "delay_ms": 1500,
        "mode": "norm",
        "atk": 1150,
        "range": 25,
        "sprite": 50,
        "lvl": 5,
        "min_dmg": 978,
        "max_dmg": 1323,
        "bullet_type": ".50_bmg",
        "bullet_thai": "กระสุนสไนเปอร์ .50 BMG",
        "sound_prefix": "barrett_m82_sniper_rifle",
    },
    "m134_minigun": {
        "thai_name": "ปืนกลหนักหกลำกล้อง M134 Minigun",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 100,
        "reload_ms": 5000,
        "delay_ms": 120,
        "mode": "auto",
        "atk": 320,
        "range": 16,
        "sprite": 48,
        "lvl": 5,
        "min_dmg": 272,
        "max_dmg": 368,
        "bullet_type": "7.62mm_ammo",
        "bullet_thai": "กระสุน 7.62 มม.",
        "sound_prefix": "m134_minigun",
    },
    "browning_m2_heavy_50_cal_machinegun": {
        "thai_name": "ปืนกลหนัก Browning M2 (.50 Cal)",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 80,
        "reload_ms": 4800,
        "delay_ms": 200,
        "mode": "auto",
        "atk": 480,
        "range": 20,
        "sprite": 50,
        "lvl": 5,
        "min_dmg": 408,
        "max_dmg": 552,
        "bullet_type": ".50_bmg",
        "bullet_thai": "กระสุนสไนเปอร์ .50 BMG",
        "sound_prefix": "browning_m2_heavy_50_cal_machinegun",
    },
    "rpg7": {
        "thai_name": "เครื่องยิงจรวดประทับบ่า RPG-7",
        "category": "gun",
        "requires_ammo": True,
        "max_ammo": 2,
        "reload_ms": 2500,
        "delay_ms": 2000,
        "mode": "norm",
        "atk": 1500,
        "range": 20,
        "sprite": 55,
        "lvl": 5,
        "min_dmg": 1275,
        "max_dmg": 1725,
        "bullet_type": "rocket_ammo",
        "bullet_thai": "ลูกจรวด RPG",
        "sound_prefix": "rpg7",
    },
}


def load_svr_databases():
    """
    อ่านข้อมูลจาก data/weapon.svr (รูปแบบ weapon_name=atk=range=sprite=lvl),
    data/weapon_delay.svr, และ data/bullet.svr แล้วอัปเดตลงใน WEAPON_MASTER_DB
    """
    base_dir = get_project_root()
    delay_db = {}
    bullet_db = {}
    weapon_svr_db = {}

    delay_path = os.path.join(base_dir, "data", "weapon_delay.svr")
    if os.path.exists(delay_path):
        try:
            with open(delay_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or "=" not in line:
                        continue
                    parts = line.split("=")
                    if len(parts) >= 3:
                        wname = parts[0].strip()
                        try:
                            d_ms = int(parts[1].strip())
                        except ValueError:
                            d_ms = 400
                        mode = parts[2].strip().lower()
                        delay_db[wname] = (d_ms, mode)
        except Exception:
            pass

    bullet_path = os.path.join(base_dir, "data", "bullet.svr")
    if os.path.exists(bullet_path):
        try:
            with open(bullet_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or "=" not in line:
                        continue
                    parts = line.split("=")
                    if len(parts) >= 2:
                        bullet_db[parts[0].strip()] = parts[1].strip()
        except Exception:
            pass

    weapon_svr_path = os.path.join(base_dir, "data", "weapon.svr")
    if os.path.exists(weapon_svr_path):
        try:
            with open(weapon_svr_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if not line or "=" not in line:
                        continue
                    parts = [p.strip() for p in line.split("=")]
                    # รูปแบบ: weapon_name=atk=range=sprite=lvl
                    if len(parts) >= 5:
                        wname = parts[0]
                        try:
                            atk = int(parts[1])
                            rng = int(parts[2])
                            sprite = int(parts[3])
                            lvl = max(1, min(5, int(parts[4])))
                        except ValueError:
                            continue
                        weapon_svr_db[wname] = {
                            "atk": atk,
                            "range": rng,
                            "sprite": sprite,
                            "lvl": lvl,
                        }
        except Exception:
            pass

    for wname, svr_vals in weapon_svr_db.items():
        atk = svr_vals["atk"]
        rng = svr_vals["range"]
        sprite = svr_vals["sprite"]
        lvl = svr_vals["lvl"]
        min_d = max(1, int(round(atk * 0.85)))
        max_d = max(min_d, int(round(atk * 1.15)))

        if wname in WEAPON_MASTER_DB:
            entry = WEAPON_MASTER_DB[wname]
            entry["atk"] = atk
            entry["range"] = rng
            entry["sprite"] = sprite
            entry["lvl"] = lvl
            entry["min_dmg"] = min_d
            entry["max_dmg"] = max_d
        else:
            btype = bullet_db.get(wname, "none")
            is_gun = (btype not in ("none", "no_bullet")) or (rng >= 5)
            d_ms, mode = delay_db.get(wname, (350 if is_gun else 450, "norm"))
            max_ammo = MAGAZINE_DEFAULT_ROUNDS.get(btype, 15 if is_gun else 0)
            if btype == "9mm_ammo" and mode == "auto":
                max_ammo = 30

            pretty_name = wname.replace("_", " ").title()
            prefix_label = "ปืน" if is_gun else "อาวุธประชิด"
            WEAPON_MASTER_DB[wname] = {
                "thai_name": f"{prefix_label} {pretty_name}",
                "category": "gun" if is_gun else "melee",
                "requires_ammo": bool(is_gun and btype not in ("none", "no_bullet")),
                "max_ammo": max_ammo if is_gun else 0,
                "reload_ms": 2500 if is_gun else 0,
                "delay_ms": d_ms,
                "mode": mode,
                "atk": atk,
                "range": rng,
                "sprite": sprite,
                "lvl": lvl,
                "min_dmg": min_d,
                "max_dmg": max_d,
                "bullet_type": btype,
                "bullet_thai": BULLET_THAI_NAMES.get(btype, btype),
                "sound_prefix": wname,
            }

    return delay_db, bullet_db, weapon_svr_db


def calculate_combat_shot(weapon_cfg: dict, hit_dist: int):
    """
    คำนวณผลลัพธ์การยิงจริงจากค่าทั้ง 3 ตัวใน weapon.svr:
      1. atk    -> คำนวณดาเมจพื้นฐาน (85% - 115% ของค่า atk)
      2. range  -> คำนวณระยะหวังผลสูงสุด และปรับแรงปะทะตามระยะห่างจริง (Distance Drop-off / Close-Range Bonus)
      3. sprite -> คำนวณ (ก) ความเร็ววิถีกระสุนตกกระทบเป้า/กำแพง (travel_delay_ms)
                        (ข) โอกาสติดคริติคอลเจาะเกราะ (crit_chance = sprite * 0.75%, แรงขึ้น 1.35 เท่า)
                        (ค) รัศมีการกระจายลูกปราย/แรงระเบิด (has_spread = True เมื่อ sprite >= 28 สำหรับลูกซอง/ระเบิด)
    """
    atk = int(weapon_cfg.get("atk", 100))
    max_rng = max(1, int(weapon_cfg.get("range", 10)))
    sprite = max(5, int(weapon_cfg.get("sprite", 15)))

    # 1. ดาเมจพื้นฐานจากค่า atk
    base_min = max(1, int(round(atk * 0.85)))
    base_max = max(base_min, int(round(atk * 1.15)))
    raw_dmg = random.randint(base_min, base_max)

    # 2. ปรับแรงปะทะตามระยะห่างเทียบกับค่า range
    dist = max(1, int(hit_dist or 1))
    ratio = dist / float(max_rng)
    if ratio <= 0.35:
        dist_mult = 1.10  # ระยะประชิดหวังผลเต็มที่ แรงขึ้น +10%
    elif ratio > 0.85:
        dist_mult = 0.90  # ปลายระยะหวังผล แรงปะทะลดลง -10%
    else:
        dist_mult = 1.00

    # 3. คำนวณโอกาสคริติคอลและความเร็วกระสุนจากค่า sprite
    crit_chance_pct = min(45.0, sprite * 0.75)
    is_crit = (random.uniform(0.0, 100.0) < crit_chance_pct)
    crit_mult = 1.35 if is_crit else 1.00

    final_dmg = max(1, int(round(raw_dmg * dist_mult * crit_mult)))

    # ความเร็วกระสุนเดินทางไปถึงเป้า/กำแพง (มิลลิวินาที): ยิ่ง sprite สูง กระสุนยิ่งพุ่งถึงเป้าเร็ว
    travel_delay_ms = max(25, min(360, int((dist * 520) / max(10, sprite))))

    # การกระจายตัวของลูกปราย/สะเก็ดระเบิด (Spread) สำหรับอาวุธลูกซองหรือระเบิดที่มีค่า sprite >= 28
    wid = (weapon_cfg.get("id") or "").lower()
    btype = (weapon_cfg.get("bullet_type") or "").lower()
    has_spread = (
        sprite >= 28
        and (
            btype in ("12_gauge_ammo", "rocket_ammo", "cannon_ammo", "grenade")
            or "shotgun" in wid
            or "rpg" in wid
            or "cannon" in wid
            or "bazooka" in wid
        )
    )
    splash_dmg = int(round(final_dmg * 0.5)) if has_spread else 0

    return {
        "damage": final_dmg,
        "is_crit": is_crit,
        "crit_chance_pct": round(crit_chance_pct, 1),
        "travel_delay_ms": travel_delay_ms,
        "has_spread": has_spread,
        "splash_damage": splash_dmg,
    }


load_svr_databases()
