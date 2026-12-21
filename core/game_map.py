import os
import sys
from collections import deque


GAME_MAP = {}
MAP_WIDTH = 100
MAP_HEIGHT = 100

# สถานที่สำคัญบนแผนที่ 100x100 สำหรับระบบแทรคสถานที่ (ปุ่ม V)
MAP_LANDMARKS = [
    {"id": "alpha_base", "name": "ฐานทัพฝ่ายเรา (ทีมอัลฟ่า - ศูนย์บัญชาการทิศใต้)", "x": 50, "y": 15},
    {"id": "alpha_armory", "name": "คลังแสงและจุดเติมกระสุนฐานทัพฝ่ายเรา (ทิศใต้)", "x": 46, "y": 14},
    {"id": "alpha_gate", "name": "ประตูหน้าฐานทัพฝ่ายเรา (ทางออกสู่ป่าทิศใต้)", "x": 50, "y": 22},
    {"id": "south_beach", "name": "ชายหาดและโขดหินริมทะเลทิศใต้", "x": 50, "y": 8},
    {"id": "west_beach", "name": "ชายหาดริมทะเลฝั่งตะวันตก", "x": 9, "y": 50},
    {"id": "east_beach", "name": "ชายหาดริมทะเลฝั่งตะวันออก", "x": 91, "y": 50},
    {"id": "south_forest", "name": "แนวป่าดงดิบเชิงเขาทิศใต้", "x": 50, "y": 32},
    {"id": "west_canyon", "name": "ช่องเขาป่าลึกฝั่งตะวันตก", "x": 28, "y": 50},
    {"id": "center_valley", "name": "ใจกลางหุบเขาป่าลึก (จุดปะทะหลักกลางเกาะ)", "x": 50, "y": 50},
    {"id": "east_canyon", "name": "ช่องเขาป่าลึกฝั่งตะวันออก", "x": 72, "y": 50},
    {"id": "north_forest", "name": "แนวป่าดงดิบเชิงเขาทิศเหนือ", "x": 50, "y": 68},
    {"id": "bravo_gate", "name": "ประตูหน้าฐานทัพของเขา (ทางเข้าฐานทิศเหนือ)", "x": 50, "y": 78},
    {"id": "bravo_base", "name": "ฐานทัพของเขา (ทีมบราโว่ - ป้อมปราการทิศเหนือ)", "x": 50, "y": 85},
    {"id": "bravo_armory", "name": "คลังแสงฐานทัพทิศเหนือ", "x": 54, "y": 86},
    {"id": "north_beach", "name": "ชายหาดและโขดหินริมทะเลทิศเหนือ", "x": 50, "y": 92},
]


def get_project_root():
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_map_path(map_name):
    base_dir = get_project_root()
    maps_dir = os.path.join(base_dir, "maps")
    os.makedirs(maps_dir, exist_ok=True)
    return os.path.join(maps_dir, map_name)


def generate_default_military_map(map_path):
    """
    สร้างแผนที่เกาะปฏิบัติการลับขนาด 100x100 ช่อง:
    - รอบนอกสุด: ทะเลลึกและเกลียวคลื่นล้อมรอบเกาะ
    - ถัดเข้ามา: ชายหาดทรายและแนวโขดหินชายทะเลรอบทิศ
    - ทิศใต้ (y=12..22): ฐานทัพของเรา (ทีมอัลฟ่า)
    - ทิศเหนือ (y=78..88): ฐานทัพของเขา (ทีมบราโว่)
    - โซนถัดจากฐาน: ป่าดงดิบชายฝั่ง
    - โซนกลางเกาะ (y=39..61): ป่าลึกและหุบเขาหินสูงชัน พร้อมช่องเขา 3 เส้นทางหลัก
    """
    lines = []
    width, height = MAP_WIDTH, MAP_HEIGHT

    for y in range(1, height + 1):
        for x in range(1, width + 1):
            # 1. ทะเลลึกล้อมรอบเกาะ (ขอบแผนที่ 1..5 และ 96..100 + มุมโค้งธรรมชาติ)
            dist_edge = min(x - 1, width - x, y - 1, height - y)
            corner_dist = min(
                (x - 1) + (y - 1),
                (width - x) + (y - 1),
                (x - 1) + (height - y),
                (width - x) + (height - y),
            )
            if dist_edge < 5 or corner_dist < 12:
                lines.append(f"{x}:{y}:0:ทะเลลึกและเกลียวคลื่นรอบเกาะปฏิบัติการลับ:wall:wall.ogg:night.ogg:blue\n")
                continue

            # 2. ชายหาดและแนวชายทะเลล้อมรอบเกาะ (ระยะขอบ 5..10)
            if dist_edge < 10 or corner_dist < 18:
                if (x + y) % 19 == 0 and not (46 <= x <= 54):
                    lines.append(f"{x}:{y}:0:โขดหินริมชายหาด:wall:wall.ogg:night.ogg:darkgray\n")
                else:
                    lines.append(f"{x}:{y}:0:ชายหาดทรายและแนวคลื่นซัดฝั่งริมทะเล:where:sandstep1.ogg:night.ogg:gold\n")
                continue

            # 3. ฐานทัพของเรา (ทีมอัลฟ่า) ทางทิศใต้ (x=42..58, y=12..22)
            if 42 <= x <= 58 and 12 <= y <= 22:
                is_border = (x in (42, 58) or y in (12, 22))
                is_north_gate = (y == 22 and 48 <= x <= 52)
                is_south_gate = (y == 12 and 49 <= x <= 51)
                is_side_gate = (x in (42, 58) and 16 <= y <= 18)

                if is_border and not (is_north_gate or is_south_gate or is_side_gate):
                    lines.append(f"{x}:{y}:0:กำแพงบังเกอร์ฐานทัพฝ่ายเรา (ทีมอัลฟ่า):wall:wall.ogg:night.ogg:darkgray\n")
                elif is_north_gate:
                    lines.append(f"{x}:{y}:0:ประตูทางเข้า-ออกฐานทัพฝ่ายเรา (ทิศเหนือมุ่งสู่ป่า):where:metalstep1.ogg:night.ogg:gold\n")
                elif is_south_gate:
                    lines.append(f"{x}:{y}:0:ประตูด้านหลังฐานทัพ (ทิศใต้มุ่งสู่ชายหาด):where:sandstep1.ogg:night.ogg:gold\n")
                elif is_side_gate:
                    lines.append(f"{x}:{y}:0:ประตูด้านข้างฐานทัพมุ่งสู่แนวชายหาด:where:sandstep1.ogg:night.ogg:gold\n")
                elif x == 50 and y == 14:
                    lines.append(f"{x}:{y}:0:โต๊ะผู้บัญชาการฐานทัพฝ่ายเรา:commander:metalstep1.ogg:night.ogg:gold\n")
                elif x == 46 and y == 14:
                    lines.append(f"{x}:{y}:0:คลังแสงยุทธโธปกรณ์ฐานทัพฝ่ายเรา:armory:metalstep1.ogg:night.ogg:gold\n")
                else:
                    lines.append(f"{x}:{y}:0:ลานยุทธวิธีภายในฐานทัพฝ่ายเรา (ทีมอัลฟ่า):where:metalstep1.ogg:night.ogg:cream\n")
                continue

            # 4. ฐานทัพของเขา (ทีมบราโว่) ทางทิศเหนือ (x=42..58, y=78..88)
            if 42 <= x <= 58 and 78 <= y <= 88:
                is_border = (x in (42, 58) or y in (78, 88))
                is_south_gate = (y == 78 and 48 <= x <= 52)
                is_north_gate = (y == 88 and 49 <= x <= 51)
                is_side_gate = (x in (42, 58) and 82 <= y <= 84)

                if is_border and not (is_south_gate or is_north_gate or is_side_gate):
                    lines.append(f"{x}:{y}:0:กำแพงป้อมปราการฐานทัพของเขา (ทีมบราโว่):wall:wall.ogg:night.ogg:darkgray\n")
                elif is_south_gate:
                    lines.append(f"{x}:{y}:0:ประตูทางเข้า-ออกฐานทัพของเขา (ทิศใต้มุ่งสู่ป่า):where:metalstep1.ogg:night.ogg:crimson\n")
                elif is_north_gate:
                    lines.append(f"{x}:{y}:0:ประตูด้านหลังฐานทัพของเขา (ทิศเหนือมุ่งสู่ชายหาด):where:sandstep1.ogg:night.ogg:crimson\n")
                elif is_side_gate:
                    lines.append(f"{x}:{y}:0:ประตูด้านข้างฐานทัพของเขามุ่งสู่แนวชายหาด:where:sandstep1.ogg:night.ogg:crimson\n")
                elif x == 50 and y == 86:
                    lines.append(f"{x}:{y}:0:ศูนย์บัญชาการฐานทัพของเขา:objective:metalstep1.ogg:night.ogg:gold\n")
                elif x == 54 and y == 86:
                    lines.append(f"{x}:{y}:0:คลังแสงยุทธโธปกรณ์ฐานทัพทิศเหนือ:armory:metalstep1.ogg:night.ogg:gold\n")
                else:
                    lines.append(f"{x}:{y}:0:ลานภายในฐานทัพของเขา (ทีมบราโว่):where:metalstep1.ogg:night.ogg:gray\n")
                continue

            # 5. โซนป่าลึกและหุบเขาหินกลางเกาะ (y=39..61)
            if 39 <= y <= 61:
                # แนวสันเขาหินกั้นที่ y=39 และ y=61 เปิดช่องทางผ่านหุบเขา 3 ช่องทาง:
                # ช่องตะวันตก (25..31), ช่องกลาง (45..55), ช่องตะวันออก (69..75) และทางเดินเลียบชายหาด
                in_pass = (25 <= x <= 31) or (45 <= x <= 55) or (69 <= x <= 75) or (x < 16) or (x > 84)
                if y in (39, 61) and not in_pass:
                    lines.append(f"{x}:{y}:0:หน้าผาหินสูงชันกั้นแนวหุบเขาป่าลึก:wall:wall.ogg:night.ogg:darkgray\n")
                    continue

                # แนวผนังหุบเขาด้านใน (แบ่งช่องเขาแต่มีทางเชื่อมถึงกันตรงกลาง y=47..53)
                if (x in (37, 38, 62, 63)) and not (47 <= y <= 53):
                    lines.append(f"{x}:{y}:0:สันเขาหินและชะง่อนผาในป่าลึก:wall:wall.ogg:night.ogg:darkgray\n")
                    continue

                # โขดหินและต้นไม้ยักษ์เป็นที่กำบังในหุบเขา (เว้นทางเดินหลัก)
                if (x % 9 == 0 and y % 7 == 0) and not (47 <= x <= 53 and 47 <= y <= 53):
                    lines.append(f"{x}:{y}:0:โขดหินใหญ่และต้นไม้โบราณในหุบเขา:wall:wall.ogg:night.ogg:darkgreen\n")
                elif 46 <= x <= 54 and 46 <= y <= 54:
                    lines.append(f"{x}:{y}:0:ใจกลางหุบเขาป่าลึก (สมรภูมิหลักกลางเกาะ):where:weedstep1.ogg:night.ogg:darkgreen\n")
                else:
                    lines.append(f"{x}:{y}:0:ป่าลึกในหุบเขากลางเกาะ:where:weedstep1.ogg:night.ogg:darkgreen\n")
                continue

            # 6. โซนป่าดงดิบเชิงเขาและเส้นทางลาดตระเวน (โซนอื่นๆ บนเกาะ)
            if (x % 11 == 0 and y % 8 == 0) and not (46 <= x <= 54):
                lines.append(f"{x}:{y}:0:ต้นไม้ใหญ่และพุ่มไม้หนาทึบในป่า:wall:wall.ogg:night.ogg:darkgreen\n")
            elif 47 <= x <= 53:
                lines.append(f"{x}:{y}:0:เส้นทางเดินทัพหลักผ่านป่าชายฝั่ง:where:weedstep1.ogg:night.ogg:green\n")
            else:
                lines.append(f"{x}:{y}:0:ป่าดงดิบเชิงเขาและแนวแมกไม้:where:weedstep1.ogg:night.ogg:green\n")

    with open(map_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def generate_command_center_map(map_path):
    """
    สร้างแผนที่ห้องบัญชาการทหาร (Command Center / Headquarters) ขนาด 25x25 ช่อง:
    - ผนังคอนกรีตเสริมเกราะรอบนอก (x=1,25 หรือ y=1,25)
    - ศูนย์กลาง (x=13, y=13): โต๊ะวางแผนยุทธการและระบบสื่อสารออกปฏิบัติการ (กด Enter)
    - จุดเกิดผู้เล่น (x=13, y=12): ลานศูนย์บัญชาการยุทธการกลาง
    - โซนคลังแสงและชั้นวางอาวุธ (ทิศตะวันตก x=4..8, y=4..10)
    - โซนปฐมพยาบาลและเวชภัณฑ์ (ทิศตะวันตกเฉียงใต้ x=4..8, y=17..21)
    - โซนสนามซ้อมยิงยุทธวิธีและเป้าซ้อมยิง (ทิศตะวันออก x=16..24, y=4..22)
    """
    lines = []
    width, height = 25, 25
    for y in range(1, height + 1):
        for x in range(1, width + 1):
            is_border = (x == 1 or x == width or y == 1 or y == height)
            if is_border:
                lines.append(f"{x}:{y}:0:ผนังห้องบัญชาการทหารเสริมเกราะคอนกรีต:wall:wall.ogg:house.ogg:darkgray\n")
                continue

            # ศูนย์กลาง: โต๊ะวางแผนยุทธการออกปฏิบัติการ
            if x == 13 and y == 13:
                lines.append(f"{x}:{y}:0:โต๊ะวางแผนยุทธการและระบบสื่อสารออกปฏิบัติการ (กด Enter เพื่อเลือกทีม/สร้างทีมออกรบ):commander:concrete.ogg:night.ogg:gold\n")
                continue
            elif x == 13 and y == 12:
                lines.append(f"{x}:{y}:0:ลานศูนย์บัญชาการยุทธการกลาง (จุดรวมพลทหาร):where:concrete.ogg:night.ogg:gold\n")
                continue

            # โซนคลังแสง (West x=4..8, y=4..10)
            if 4 <= x <= 8 and 4 <= y <= 10:
                if y == 4 or x == 4:
                    lines.append(f"{x}:{y}:0:ชั้นวางอาวุธยุทธโธปกรณ์และตู้เก็บปืน:armory:concrete.ogg:night.ogg:gold\n")
                else:
                    lines.append(f"{x}:{y}:0:ลานคลังแสงและโต๊ะตรวจสภาพอาวุธ:where:concrete.ogg:night.ogg:darkgray\n")
                continue

            # โซนเวชภัณฑ์ (Southwest x=4..8, y=17..21)
            if 4 <= x <= 8 and 17 <= y <= 21:
                if y == 21 or x == 4:
                    lines.append(f"{x}:{y}:0:ตู้ยาและอุปกรณ์กู้ชีพประจำฐานทัพ:where:concrete.ogg:night.ogg:green\n")
                else:
                    lines.append(f"{x}:{y}:0:ลานปฐมพยาบาลและฟื้นฟูกำลังพล:where:concrete.ogg:night.ogg:green\n")
                continue

            # แนวยิงซ้อมรบ (Firing Range East x=16..24, y=4..22)
            if 16 <= x <= 24 and 4 <= y <= 22:
                if x == 24 or y == 4 or y == 22:
                    lines.append(f"{x}:{y}:0:แนวกำแพงเหล็กกันกระสุนลานซ้อมยิง:wall:wall.ogg:night.ogg:darkgray\n")
                elif x == 16:
                    lines.append(f"{x}:{y}:0:แนวกระสอบทรายและจุดยืนยิงซ้อมยุทธวิธี:where:concrete.ogg:night.ogg:darkgray\n")
                else:
                    lines.append(f"{x}:{y}:0:แนวยิงทดสอบอาวุธและวิถีกระสุน (ลานซ้อมยิง):where:concrete.ogg:night.ogg:gray\n")
                continue

            # ทางเดินหลักในห้องบัญชาการ
            lines.append(f"{x}:{y}:0:พื้นห้องบัญชาการทหาร:where:concrete.ogg:night.ogg:cream\n")

    with open(map_path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def load_map(map_name="command_center.txt"):
    global GAME_MAP
    if map_name in GAME_MAP:
        return True

    map_path = _resolve_map_path(map_name)
    need_regen = not os.path.exists(map_path)
    if not need_regen:
        try:
            with open(map_path, "r", encoding="utf-8") as f:
                content = f.read()
                line_count = content.count("\n")
            if map_name == "command_center.txt":
                if line_count < 500:
                    need_regen = True
            elif line_count < 9000 or "city.ogg" in content or "house.ogg" in content or "forest.ogg" in content or "metalstep" not in content:
                need_regen = True
        except Exception:
            need_regen = True

    if need_regen:
        if map_name == "command_center.txt":
            generate_command_center_map(map_path)
        else:
            generate_default_military_map(map_path)

    new_map = {}
    with open(map_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(":")
            if len(parts) >= 8:
                new_map[(int(parts[0]), int(parts[1]), int(parts[2]))] = {
                    "description": parts[3],
                    "where": parts[4],
                    "sfx": parts[5],
                    "ambient": parts[6],
                    "color": parts[7],
                    "open_until": 0,
                }
    GAME_MAP[map_name] = new_map
    return True


def get_tile(map_name, x, y, z=0):
    if map_name not in GAME_MAP:
        load_map(map_name)
    return GAME_MAP.get(map_name, {}).get((int(x), int(y), int(z)))


def get_direction_name(angle, short=False):
    directions = {
        0: "เหนือ",
        45: "ตะวันออกเฉียงเหนือ",
        90: "ตะวันออก",
        135: "ตะวันออกเฉียงใต้",
        180: "ใต้",
        225: "ตะวันตกเฉียงใต้",
        270: "ตะวันตก",
        315: "ตะวันตกเฉียงเหนือ",
    }
    name = directions.get(int(angle) % 360, "เหนือ")
    return name if short else f"ทิศ{name}"


def get_direction_delta(angle):
    a = int(round(float(angle))) % 360
    snapped = int(round(a / 45.0) * 45) % 360
    mapping = {
        0: (0, 1),
        45: (1, 1),
        90: (1, 0),
        135: (1, -1),
        180: (0, -1),
        225: (-1, -1),
        270: (-1, 0),
        315: (-1, 1),
    }
    return mapping.get(snapped, (0, 1))


def find_next_step_bfs(map_name, start_x, start_y, goal_x, goal_y):
    """
    ค้นหาก้าวถัดไปที่ดีที่สุดด้วย A* / Best-First Search บนแผนที่ 100x100
    คืนค่า (next_x, next_y, angle) หรือทิศทางที่ดีที่สุดหลบเลี่ยงกำแพง
    """
    import heapq

    sx, sy = int(start_x), int(start_y)
    gx, gy = int(goal_x), int(goal_y)
    if (sx, sy) == (gx, gy):
        return None

    def h(x, y):
        return abs(x - gx) + abs(y - gy)

    dirs = [
        (0, 1, 0),    # เหนือ
        (0, -1, 180), # ใต้
        (1, 0, 90),   # ตะวันออก
        (-1, 0, 270), # ตะวันตก
    ]
    if (sx + sy) % 2 == 1:
        dirs = [dirs[2], dirs[3], dirs[0], dirs[1]]

    # A* Priority Queue: (f_score, g_score, cx, cy, first_step)
    pq = [(h(sx, sy), 0, sx, sy, None)]
    visited = {(sx, sy)}
    best_fallback = None
    min_dist_to_goal = h(sx, sy)

    max_visits = 1200
    while pq and len(visited) < max_visits:
        f, d, cx, cy, first_step = heapq.heappop(pq)
        for dx, dy, ang in dirs:
            nx, ny = cx + dx, cy + dy
            if (nx, ny) in visited:
                continue
            tile = get_tile(map_name, nx, ny, 0)
            if not tile or tile.get("where") == "wall":
                continue
            step_info = first_step if first_step is not None else (nx, ny, ang)
            if (nx, ny) == (gx, gy):
                return step_info

            dist_g = h(nx, ny)
            if dist_g < min_dist_to_goal:
                min_dist_to_goal = dist_g
                best_fallback = step_info

            visited.add((nx, ny))
            heapq.heappush(pq, (d + 1 + dist_g, d + 1, nx, ny, step_info))

    if best_fallback:
        return best_fallback

    # Greedy 1-step fallback หากค้นหาเส้นทางระยะไกลไม่เจอ
    valid_steps = []
    for dx, dy, ang in dirs:
        nx, ny = sx + dx, sy + dy
        tile = get_tile(map_name, nx, ny, 0)
        if tile and tile.get("where") != "wall":
            valid_steps.append((h(nx, ny), (nx, ny, ang)))
    if valid_steps:
        valid_steps.sort(key=lambda x: x[0])
        return valid_steps[0][1]

    return None
