import time
import uuid
import random
from core.weapon_system import WEAPON_MASTER_DB, BULLET_THAI_NAMES, MAGAZINE_DEFAULT_ROUNDS

GROUND_ITEMS = []


def create_weapon_ground_item(x: int, y: int, weapon_id: str, chamber_ammo=None, reserve_mags=2, is_world_spawn=False):
    info = WEAPON_MASTER_DB.get(weapon_id, WEAPON_MASTER_DB["beretta_m9_pistol"])
    max_ammo = info.get("max_ammo", 0)
    req_ammo = info.get("requires_ammo", False)
    c_ammo = (max_ammo if req_ammo else 0) if chamber_ammo is None else chamber_ammo
    r_ammo = (max_ammo * reserve_mags) if req_ammo else 0
    lvl = info.get("lvl", 1)

    return {
        "uid": str(uuid.uuid4())[:8],
        "type": "weapon",
        "weapon_id": weapon_id,
        "name": f"{info['thai_name']} (Lv.{lvl})",
        "lvl": lvl,
        "x": int(x),
        "y": int(y),
        "chamber_ammo": c_ammo,
        "reserve_ammo": r_ammo,
        "active": True,
        "is_world_spawn": is_world_spawn,
        "respawn_at": 0.0,
    }


def create_magazine_ground_item(x: int, y: int, bullet_type: str, mag_count: int = 2, is_world_spawn=False):
    b_thai = BULLET_THAI_NAMES.get(bullet_type, bullet_type)
    rounds_per_mag = MAGAZINE_DEFAULT_ROUNDS.get(bullet_type, 15)
    total_rounds = rounds_per_mag * mag_count

    return {
        "uid": str(uuid.uuid4())[:8],
        "type": "magazine",
        "bullet_type": bullet_type,
        "bullet_thai": b_thai,
        "mag_count": int(mag_count),
        "rounds_per_mag": rounds_per_mag,
        "total_rounds": total_rounds,
        "name": f"แม็กกาซีน{b_thai} ({mag_count} แม็ก / {total_rounds} นัด)",
        "x": int(x),
        "y": int(y),
        "active": True,
        "is_world_spawn": is_world_spawn,
        "respawn_at": 0.0,
    }


def create_blood_bag_ground_item(x: int, y: int, heal_min=200, heal_max=400, is_world_spawn=False):
    heal = random.randint(heal_min, heal_max)
    return {
        "uid": str(uuid.uuid4())[:8],
        "type": "blood_bag",
        "name": f"ถุงเลือด (ฟื้นฟู {heal} HP)",
        "heal_amount": heal,
        "x": int(x),
        "y": int(y),
        "active": True,
        "is_world_spawn": is_world_spawn,
        "respawn_at": 0.0,
    }


def get_initial_ground_spawns():
    """
    สร้างรายการไอเทมปืน แม็กกาซีน และถุงเลือดเริ่มต้นสำหรับแต่ละสมรภูมิ 100x100
    """
    return [
        # 1. โซนฐานทัพฝ่ายเรา (ทีมอัลฟ่า y = 13..22) และชายหาดทิศใต้ — เน้นอาวุธ Lv.1 และถุงเลือด
        create_blood_bag_ground_item(49, 16, is_world_spawn=True),
        create_blood_bag_ground_item(51, 16, is_world_spawn=True),
        create_weapon_ground_item(47, 16, "beretta_m9_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(53, 16, "glock_17_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(47, 18, "glock_17_pistol", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(49, 18, "9mm_ammo", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(53, 18, "ruger_security_6_revolver", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(55, 18, ".357_magnum", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(45, 20, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(47, 20, "12_gauge_ammo", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(50, 20, "shotgun", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(53, 20, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(55, 20, "9mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(48, 22, "sword", reserve_mags=0, is_world_spawn=True),
        create_weapon_ground_item(50, 9, "colt_python_revolver", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(42, 11, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(58, 11, "mossberg500", reserve_mags=3, is_world_spawn=True),

        # 2. โซนป่าดงดิบเชิงเขาทิศใต้ (y = 25..37) — ผสมอาวุธ Lv.1 และอาวุธสนาม
        create_weapon_ground_item(44, 26, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(56, 26, "ruger_security_6_revolver", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(48, 27, "shotgun", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(52, 27, "12_gauge_ammo", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(40, 29, "colt_python_revolver", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(60, 29, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(46, 33, "m4a1_assault_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(48, 33, "5.56mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(54, 33, "ak47_assault_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(52, 33, "7.62mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(35, 30, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(65, 30, "shotgun", reserve_mags=3, is_world_spawn=True),

        # 3. โซนหุบเขาป่าลึกกลางเกาะ (y = 40..60: ช่องเขาตะวันตก, ใจกลางหุบเขา, ช่องเขาตะวันออก)
        create_weapon_ground_item(24, 46, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(28, 48, "blz83_portable_machine_gun", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(28, 52, "5.56mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(76, 46, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(72, 48, "m24_sniper_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(72, 52, "7.62mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(48, 48, "colt_python_revolver", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(50, 50, "barrett_m82_sniper_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(48, 50, ".50_bmg", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(52, 50, "m134_minigun", reserve_mags=2, is_world_spawn=True),
        create_weapon_ground_item(50, 52, "rpg7", reserve_mags=2, is_world_spawn=True),
        create_magazine_ground_item(50, 48, "rocket_ammo", mag_count=3, is_world_spawn=True),

        # 4. โซนป่าดงดิบเชิงเขาทิศเหนือ (y = 63..75)
        create_weapon_ground_item(44, 65, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(56, 65, "shotgun", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(46, 67, "m4a1_assault_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(48, 67, "5.56mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(54, 67, "ak47_assault_rifle", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(52, 67, "7.62mm_ammo", mag_count=4, is_world_spawn=True),
        create_weapon_ground_item(48, 73, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(52, 73, "ruger_security_6_revolver", reserve_mags=3, is_world_spawn=True),

        # 5. โซนฐานทัพของเขา (ทีมบราโว่ y = 78..88) และชายหาดทิศเหนือ
        create_weapon_ground_item(47, 81, "glock_17_pistol", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(49, 81, "9mm_ammo", mag_count=3, is_world_spawn=True),
        create_weapon_ground_item(53, 81, "mp5_machine_pistol", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(45, 80, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(50, 80, "shotgun", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(53, 84, "ruger_security_6_revolver", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(47, 84, "colt_python_revolver", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(55, 80, "12_gauge_ammo", mag_count=3, is_world_spawn=True),
    ]


COMMAND_HQ_TARGETS = [
    {"id": "dummy_hq_1", "name": "หุ่นเป้าซ้อมยิงระยะใกล้ (เป้าที่ 1)", "x": 20, "y": 8, "hp": 400, "max_hp": 400, "exp_reward": 50, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_2", "name": "หุ่นเป้าซ้อมยิงระยะใกล้ (เป้าที่ 2)", "x": 20, "y": 12, "hp": 400, "max_hp": 400, "exp_reward": 50, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_3", "name": "หุ่นเป้าซ้อมยิงระยะกลาง (เป้าที่ 3)", "x": 22, "y": 10, "hp": 600, "max_hp": 600, "exp_reward": 80, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_4", "name": "หุ่นเป้าซ้อมยิงระยะกลาง (เป้าที่ 4)", "x": 22, "y": 14, "hp": 600, "max_hp": 600, "exp_reward": 80, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_5", "name": "หุ่นเป้าซ้อมยิงระยะไกลเกราะหนา (เป้าที่ 5)", "x": 23, "y": 16, "hp": 1000, "max_hp": 1000, "exp_reward": 120, "is_dummy": True, "alive": True, "respawn_at": 0},
]


def get_command_hq_ground_spawns():
    """
    สร้างรายการไอเทมปืน กระสุน และเวชภัณฑ์ที่วางในห้องบัญชาการทหารและสนามซ้อมยิง
    """
    return [
        # โซนคลังแสงและชั้นวางอาวุธ (Armory Zone x=5..8, y=5..10)
        create_weapon_ground_item(5, 5, "knife", is_world_spawn=True),
        create_weapon_ground_item(6, 5, "beretta_m9_pistol", reserve_mags=4, is_world_spawn=True),
        create_weapon_ground_item(7, 5, "glock_17_pistol", reserve_mags=4, is_world_spawn=True),
        create_weapon_ground_item(8, 5, "colt_python_revolver", reserve_mags=4, is_world_spawn=True),
        create_magazine_ground_item(6, 6, "9mm_ammo", mag_count=4, is_world_spawn=True),
        create_magazine_ground_item(7, 6, ".357_magnum", mag_count=4, is_world_spawn=True),

        create_weapon_ground_item(5, 7, "mossberg500", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(6, 7, "saiga_12_5_round_shotgun", reserve_mags=3, is_world_spawn=True),
        create_magazine_ground_item(7, 7, "12_gauge_ammo", mag_count=4, is_world_spawn=True),

        create_weapon_ground_item(5, 8, "mp5_machine_pistol", reserve_mags=4, is_world_spawn=True),
        create_weapon_ground_item(6, 8, "m4a1_assault_rifle", reserve_mags=4, is_world_spawn=True),
        create_weapon_ground_item(7, 8, "ak47_assault_rifle", reserve_mags=4, is_world_spawn=True),
        create_magazine_ground_item(5, 9, "5.56mm_ammo", mag_count=4, is_world_spawn=True),
        create_magazine_ground_item(6, 9, "7.62mm_ammo", mag_count=4, is_world_spawn=True),

        create_weapon_ground_item(7, 9, "m24_sniper_rifle", reserve_mags=4, is_world_spawn=True),
        create_weapon_ground_item(8, 9, "barrett_m82_sniper_rifle", reserve_mags=3, is_world_spawn=True),
        create_weapon_ground_item(5, 10, "rpg7", reserve_mags=2, is_world_spawn=True),

        # โซนเวชภัณฑ์ (Medical Zone x=5..7, y=18..20)
        create_blood_bag_ground_item(5, 18, is_world_spawn=True),
        create_blood_bag_ground_item(6, 18, is_world_spawn=True),
        create_blood_bag_ground_item(7, 18, is_world_spawn=True),
        create_blood_bag_ground_item(5, 19, is_world_spawn=True),
        create_blood_bag_ground_item(6, 19, is_world_spawn=True),

        # แนวยิงซ้อมรบ (Firing Range Line x=16, y=7..17)
        create_magazine_ground_item(16, 7, "9mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 9, "5.56mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 11, "7.62mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 13, "12_gauge_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 15, ".308_winchester", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 17, ".50_bmg", mag_count=3, is_world_spawn=True),
    ]


def init_world_ground_items():
    """
    วางอาวุธปืนและแม็กกาซีนกระสุนกระจายทั่วแผนที่เกาะ 100x100:
    - รอบฐานทัพฝ่ายเรา (ทิศใต้), ชายหาด, ป่าเชิงเขา, ช่องเขาซ้าย/ขวา, ใจกลางหุบเขาป่าลึก, และฐานทัพฝ่ายตรงข้าม (ทิศเหนือ)
    """
    global GROUND_ITEMS
    if GROUND_ITEMS:
        return
    GROUND_ITEMS.extend(get_initial_ground_spawns())


def check_ground_item_respawns(items_list=None):
    now = time.time()
    target_items = GROUND_ITEMS if items_list is None else items_list
    for item in target_items:
        if not item["active"] and item.get("is_world_spawn") and item.get("respawn_at", 0) > 0:
            if now >= item["respawn_at"]:
                item["active"] = True
                item["respawn_at"] = 0.0


def get_active_ground_items(x=None, y=None, items_list=None):
    target_items = GROUND_ITEMS if items_list is None else items_list
    check_ground_item_respawns(target_items)
    if x is not None and y is not None:
        return [it for it in target_items if it["active"] and it["x"] == int(x) and it["y"] == int(y)]
    return [it for it in target_items if it["active"]]


def spawn_enemy_drop(x: int, y: int, is_boss=False, items_list=None):
    target_items = GROUND_ITEMS if items_list is None else items_list
    roll = random.random()
    if is_boss:
        drop_w = random.choice(["barrett_m82_sniper_rifle", "rpg7", "m134_minigun"])
        item = create_weapon_ground_item(x, y, drop_w, reserve_mags=3, is_world_spawn=False)
    else:
        if roll < 0.30:
            item = create_blood_bag_ground_item(x, y, heal_min=200, heal_max=400, is_world_spawn=False)
        elif roll < 0.65:
            drop_w = random.choice([
                "ruger_security_6_revolver",
                "mossberg500",
                "mp5_machine_pistol",
                "m4a1_assault_rifle",
                "ak47_assault_rifle",
                "saiga_12_5_round_shotgun",
            ])
            item = create_weapon_ground_item(x, y, drop_w, reserve_mags=2, is_world_spawn=False)
        else:
            btype = random.choice(["9mm_ammo", ".357_magnum", "12_gauge_ammo", "5.56mm_ammo", "7.62mm_ammo", ".50_bmg"])
            item = create_magazine_ground_item(x, y, btype, mag_count=random.randint(1, 3), is_world_spawn=False)
    target_items.append(item)
    return item
