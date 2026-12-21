import time
import uuid
import random
from core.weapon_system import WEAPON_MASTER_DB, BULLET_THAI_NAMES, MAGAZINE_DEFAULT_ROUNDS
from core.game_map import GAME_MAP, load_map

GROUND_ITEMS = []

_EXCLUDED_LOOT_WEAPONS = {
    "admingun",
    "wooden_boomerang",
    "bronze_boomerang",
    "silver_boomerang",
    "golden_boomerang",
    "broken_rifle",
    "taser",
    "dart_launcher",
    "fists",
    "feet",
}


def _get_clean_guns_by_level():
    """จัดกลุ่มปืนจริงทั้งหมดในฐานข้อมูลแยกตามเลเวล 1-5 (ตัดอาวุธแอดมิน/บูมเมอแรง/ชื่อซ้ำ)"""
    pools = {1: [], 2: [], 3: [], 4: [], 5: []}
    seen_lower = set()
    for wid, info in WEAPON_MASTER_DB.items():
        if not info or info.get("category") != "gun":
            continue
        low = wid.lower()
        if low in _EXCLUDED_LOOT_WEAPONS or low in seen_lower:
            continue
        seen_lower.add(low)
        lvl = max(1, min(5, int(info.get("lvl", 1) or 1)))
        pools[lvl].append(wid)
    return pools


def get_round_weapon_pool(round_num: int = 1):
    """
    กติกาการสุ่มปืนตามรอบการแข่งขัน:
    - รอบที่ 1: ปืน Level 1 และ Level 2 ครบทุกแบบ
    - รอบที่ 2: ปืน Level 3 และ Level 4 ครบทุกแบบ
    - รอบที่ 3, 4, 5: ปืนสุ่มครบทุกระดับ Level 1 ถึง Level 5 (รวมปืนหนัก Lv.4-5)
    """
    pools = _get_clean_guns_by_level()
    r = int(round_num or 1)
    if r <= 1:
        selected = pools[1] + pools[2]
    elif r == 2:
        selected = pools[3] + pools[4]
    else:
        selected = pools[1] + pools[2] + pools[3] + pools[4] + pools[5]
    return selected if selected else ["beretta_m9_pistol", "glock_17_pistol", "mp5_machine_pistol"]


def create_weapon_ground_item(x: int, y: int, weapon_id: str, chamber_ammo=None, reserve_mags=3, is_world_spawn=False):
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


def create_magazine_ground_item(x: int, y: int, bullet_type: str, mag_count: int = 3, is_world_spawn=False):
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


def create_blood_bag_ground_item(x: int, y: int, heal_min=240, heal_max=450, is_world_spawn=False):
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


def _collect_walkable_zones(map_name: str = "mission_base.txt"):
    """ดึงพิกัดเดินได้จริงทั้งหมดจากแผนที่และแบ่งเป็น 5 โซนยุทธวิธีเพื่อให้ของตกกระจายทั่วเกาะอย่างยุติธรรม"""
    if map_name not in GAME_MAP or not GAME_MAP.get(map_name):
        load_map(map_name)
    m = GAME_MAP.get(map_name) or {}

    zones = {
        "alpha_zone": [],   # รอบฐานฝ่ายเรา & ชายหาดใต้ (y = 8..24)
        "south_forest": [], # ป่าทิศใต้ (y = 25..39)
        "center_zone": [],  # หุบเขา & ช่องเขากลางเกาะ (y = 40..60)
        "north_forest": [], # ป่าทิศเหนือ (y = 61..75)
        "bravo_zone": [],   # รอบฐานฝ่ายตรงข้าม & ชายหาดเหนือ (y = 76..92)
    }

    for (x, y, z), tile in m.items():
        if z != 0:
            continue
        where = tile.get("where", "")
        if where == "wall":
            continue
        if x < 7 or x > 93 or y < 7 or y > 93:
            continue
        # เว้นจุดเกิดหลักของทั้ง 2 ฝ่ายไม่ให้ทับตัวผู้เล่นเป๊ะ
        if (48 <= x <= 52 and y in (16, 18, 82, 84)):
            continue
        if 8 <= y <= 24:
            zones["alpha_zone"].append((x, y))
        elif 25 <= y <= 39:
            zones["south_forest"].append((x, y))
        elif 40 <= y <= 60:
            zones["center_zone"].append((x, y))
        elif 61 <= y <= 75:
            zones["north_forest"].append((x, y))
        elif 76 <= y <= 92:
            zones["bravo_zone"].append((x, y))

    for z_list in zones.values():
        random.shuffle(z_list)
    return zones


def get_random_round_ground_spawns(round_num: int = 1, map_name: str = "mission_base.txt"):
    """
    สุ่มวางอาวุธปืน แม็กกาซีน และถุงเลือดจำนวนมากกระจายทั่วเกาะตามระดับของรอบการแข่งขัน:
    - รอบ 1: ปืน Lv.1-2 ครบหลากหลาย (36 กระบอก) + แม็กกาซีนตรงรุ่น (24 จุด) + ถุงเลือด (26 ถุง)
    - รอบ 2: ปืน Lv.3-4 ครบหลากหลาย (36 กระบอก) + แม็กกาซีนตรงรุ่น (24 จุด) + ถุงเลือด (26 ถุง)
    - รอบ 3-5: ปืนสุ่มครบ Lv.1-5 รวมปืนหนัก (42 กระบอก) + แม็กกาซีนตรงรุ่น (26 จุด) + ถุงเลือด (28 ถุง)
    """
    zones = _collect_walkable_zones(map_name)
    used_coords = set()

    def pop_coord(zone_key: str):
        z_list = zones.get(zone_key, [])
        while z_list:
            xy = z_list.pop()
            if xy not in used_coords:
                used_coords.add(xy)
                return xy
        # Fallback: หาจากโซนอื่นที่ยังเหลือ
        for alt_list in zones.values():
            while alt_list:
                xy = alt_list.pop()
                if xy not in used_coords:
                    used_coords.add(xy)
                    return xy
        return None

    r = int(round_num or 1)
    weapon_pool = list(get_round_weapon_pool(r))
    random.shuffle(weapon_pool)

    # จำนวนปืนต่อโซน (สมดุลทั้ง 2 ฐาน และจุดปะทะกลางเกาะ)
    if r >= 3:
        zone_weapon_plan = [
            ("alpha_zone", 8),
            ("south_forest", 8),
            ("center_zone", 10),
            ("north_forest", 8),
            ("bravo_zone", 8),
        ]
        zone_blood_plan = [
            ("alpha_zone", 6),
            ("south_forest", 5),
            ("center_zone", 6),
            ("north_forest", 5),
            ("bravo_zone", 6),
        ]
        zone_ammo_plan = [
            ("alpha_zone", 5),
            ("south_forest", 5),
            ("center_zone", 6),
            ("north_forest", 5),
            ("bravo_zone", 5),
        ]
    else:
        zone_weapon_plan = [
            ("alpha_zone", 7),
            ("south_forest", 7),
            ("center_zone", 8),
            ("north_forest", 7),
            ("bravo_zone", 7),
        ]
        zone_blood_plan = [
            ("alpha_zone", 5),
            ("south_forest", 5),
            ("center_zone", 6),
            ("north_forest", 5),
            ("bravo_zone", 5),
        ]
        zone_ammo_plan = [
            ("alpha_zone", 5),
            ("south_forest", 4),
            ("center_zone", 6),
            ("north_forest", 4),
            ("bravo_zone", 5),
        ]

    items = []
    spawned_bullet_types = []
    pool_idx = 0

    def next_weapon_id():
        nonlocal pool_idx, weapon_pool
        if not weapon_pool:
            return "beretta_m9_pistol"
        if pool_idx >= len(weapon_pool):
            random.shuffle(weapon_pool)
            pool_idx = 0
        wid = weapon_pool[pool_idx]
        pool_idx += 1
        return wid

    # 1. สุ่มวางอาวุธปืนตามโซนครบทุกชนิดของรอบนั้น
    for z_key, count in zone_weapon_plan:
        for _ in range(count):
            xy = pop_coord(z_key)
            if not xy:
                continue
            wid = next_weapon_id()
            info = WEAPON_MASTER_DB.get(wid, {})
            btype = info.get("bullet_type")
            if btype and btype not in ("none", "no_bullet"):
                spawned_bullet_types.append(btype)
            items.append(create_weapon_ground_item(xy[0], xy[1], wid, reserve_mags=3, is_world_spawn=True))

    # 2. สุ่มวางถุงเลือดจำนวนมากทั่วทั้ง 2 ฐานและป่ากลางเกาะ
    for z_key, count in zone_blood_plan:
        for _ in range(count):
            xy = pop_coord(z_key)
            if not xy:
                continue
            items.append(create_blood_bag_ground_item(xy[0], xy[1], heal_min=240, heal_max=450, is_world_spawn=True))

    # 3. สุ่มวางแม็กกาซีนกระสุนให้ตรงกับชนิดปืนที่ตกในรอบนี้
    ammo_pool = list(set(spawned_bullet_types)) or ["9mm_ammo", "5.56mm_ammo", "7.62mm_ammo", "12_gauge_ammo"]
    random.shuffle(ammo_pool)
    ammo_idx = 0
    for z_key, count in zone_ammo_plan:
        for _ in range(count):
            xy = pop_coord(z_key)
            if not xy:
                continue
            btype = ammo_pool[ammo_idx % len(ammo_pool)]
            ammo_idx += 1
            items.append(create_magazine_ground_item(xy[0], xy[1], btype, mag_count=random.randint(3, 4), is_world_spawn=True))

    return items


def get_initial_ground_spawns(round_num: int = 1, map_name: str = "mission_base.txt"):
    """สร้างรายการไอเทมเริ่มต้นแบบสุ่มตามรอบการแข่งขันสำหรับแต่ละสมรภูมิ 100x100"""
    return get_random_round_ground_spawns(round_num=round_num, map_name=map_name)


COMMAND_HQ_TARGETS = [
    {"id": "dummy_hq_1", "name": "หุ่นเป้าซ้อมยิงระยะใกล้ (เป้าที่ 1)", "x": 20, "y": 8, "hp": 400, "max_hp": 400, "exp_reward": 50, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_2", "name": "หุ่นเป้าซ้อมยิงระยะใกล้ (เป้าที่ 2)", "x": 20, "y": 12, "hp": 400, "max_hp": 400, "exp_reward": 50, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_3", "name": "หุ่นเป้าซ้อมยิงระยะกลาง (เป้าที่ 3)", "x": 22, "y": 10, "hp": 600, "max_hp": 600, "exp_reward": 80, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_4", "name": "หุ่นเป้าซ้อมยิงระยะกลาง (เป้าที่ 4)", "x": 22, "y": 14, "hp": 600, "max_hp": 600, "exp_reward": 80, "is_dummy": True, "alive": True, "respawn_at": 0},
    {"id": "dummy_hq_5", "name": "หุ่นเป้าซ้อมยิงระยะไกลเกราะหนา (เป้าที่ 5)", "x": 23, "y": 16, "hp": 1000, "max_hp": 1000, "exp_reward": 120, "is_dummy": True, "alive": True, "respawn_at": 0},
]


def get_command_hq_ground_spawns():
    """
    สร้างรายการไอเทมปืน กระสุน และถุงเลือดที่วางบนพื้นในห้องบัญชาการทหารและสนามซ้อมยิง (ให้เก็บตามพื้นเอง)
    """
    return [
        # อาวุธฝึกซ้อมวางบนพื้น (x=5..8, y=5..10)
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
        create_blood_bag_ground_item(7, 19, is_world_spawn=True),

        # แนวยิงซ้อมรบ (Firing Range Line x=16, y=7..17)
        create_magazine_ground_item(16, 7, "9mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 9, "5.56mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 11, "7.62mm_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 13, "12_gauge_ammo", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 15, ".308_winchester", mag_count=5, is_world_spawn=True),
        create_magazine_ground_item(16, 17, ".50_bmg", mag_count=3, is_world_spawn=True),
    ]


def init_world_ground_items():
    global GROUND_ITEMS
    if GROUND_ITEMS:
        return
    GROUND_ITEMS.extend(get_initial_ground_spawns(round_num=1))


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


def spawn_enemy_drop(x: int, y: int, is_boss=False, items_list=None, round_num: int = 1):
    target_items = GROUND_ITEMS if items_list is None else items_list
    roll = random.random()
    if is_boss:
        drop_w = random.choice(["barrett_m82_sniper_rifle", "rpg7", "m134_minigun"])
        item = create_weapon_ground_item(x, y, drop_w, reserve_mags=3, is_world_spawn=False)
    else:
        if roll < 0.45:
            item = create_blood_bag_ground_item(x, y, heal_min=240, heal_max=450, is_world_spawn=False)
        elif roll < 0.80:
            pool = get_round_weapon_pool(round_num)
            drop_w = random.choice(pool)
            item = create_weapon_ground_item(x, y, drop_w, reserve_mags=3, is_world_spawn=False)
        else:
            btype = random.choice(["9mm_ammo", ".357_magnum", "12_gauge_ammo", "5.56mm_ammo", "7.62mm_ammo", ".50_bmg"])
            item = create_magazine_ground_item(x, y, btype, mag_count=random.randint(2, 4), is_world_spawn=False)
    target_items.append(item)
    return item
