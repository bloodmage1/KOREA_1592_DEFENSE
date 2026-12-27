#!/usr/bin/env python3
"""
1592 Pre-Reclamation Busanjinseong (부산진성 전투, 1592.04.13-14) 3D Battlefield Builder
--------------------------------------------------------------------------------------
Combines centered real Korean satellite DEM elevations around Busanjinseong / Jeungsan /
Jaseongdae / Dongcheon (`lat: 35.1342, lon: 129.0545` from `godot/data/maps/01_busanjin_map.json`)
with 1592 historical pre-reclamation hydrography (`부산진지도` / `동래부순절도` 고증):
  1. NW-N: 증산(甑山, ~130m) & 수정산 granite massif (`ROCK +4.0m`) + western 증산 우회 산길 고지 (`HIGH_GROUND +2.5m` + dual `RAMP`s)
  2. N-Center: 1592 초기 부산진성 본성 (`HIGH_GROUND +2.5m`, 좌천동 정공단 산록) with 남문(4-tile RAMP) + 좌우 치성, 동문(2-tile RAMP), 서문(2-tile RAMP)
  3. Center-SW: 성 밖 해안 민가 마을 · 수군 선소(船滄) · 동래 가도 · 한국 적송림 (`GROUND 0.0m` + `FOREST` + veins)
  4. SE Peninsula: 자성대(子城臺) 해안 돌출 구릉 (`HIGH_GROUND +2.5m` + NW `RAMP`), surrounded on 3 sides by Busanpo sea & Dongcheon estuary
  5. East & South: 동천(東川) 하구 물길 (with 2 shallow fords 여울) & 매립 전 깊숙한 옛 부산포(釜山浦) 바다 (`WATER -0.4m`) + 고니시 1번대 상륙 백사장

Outputs `data/busanjin_1592_map.json` (`120x120` authoritative grid, ramps, initial fortress walls, village buildings, garrison, and 4 historical wave vectors) and verifies 100% ramp-aware 4-connected BFS reachability.
"""

from collections import deque
import json
import math
import os

GROUND = 0
WATER = 1
ROCK = 2
FOREST = 3
STONE_VEIN = 4
IRON_VEIN = 5
OIL_POOL = 6
HIGH_GROUND = 7
RAMP = 8
UPPER_HIGH_GROUND = 9
UPPER_RAMP = 10

W, H = 120, 120


def bilinear_sample(grid, u, v):
    rows = len(grid)
    cols = len(grid[0])
    u = max(0.0, min(cols - 1.001, u))
    v = max(0.0, min(rows - 1.001, v))
    x0, z0 = int(math.floor(u)), int(math.floor(v))
    x1, z1 = min(cols - 1, x0 + 1), min(rows - 1, z0 + 1)
    fx, fz = u - x0, v - z0
    h00 = float(grid[z0][x0])
    h10 = float(grid[z0][x1])
    h01 = float(grid[z1][x0])
    h11 = float(grid[z1][x1])
    return (h00 * (1 - fx) + h10 * fx) * (1 - fz) + (h01 * (1 - fx) + h11 * fx) * fz


def build_busanjin_1592():
    project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    dem_path = os.path.join(project_root, "godot", "data", "maps", "01_busanjin_map.json")
    with open(dem_path, "r", encoding="utf-8") as f:
        dem = json.load(f)
    h_dem = dem["height_grid_m"]

    # Centered sub-window around Busanjinseong (pixel 22.6, 35.3 in z12 tile 3516,1620):
    # x_dem in [15.0 .. 35.0], y_dem in [25.0 .. 45.0] (~2.5km x 2.5km real Busan topography)
    real_elev_m = [[0.0] * W for _ in range(H)]
    for z in range(H):
        for x in range(W):
            u = 15.0 + (x / (W - 1.0)) * 20.0
            v = 25.0 + (z / (H - 1.0)) * 20.0
            real_elev_m[z][x] = bilinear_sample(h_dem, u, v)

    terrain = [[GROUND] * W for _ in range(H)]
    ramps = []

    def stamp_rect(x0, z0, rw, rh, code, slope_dir=None):
        for zz in range(z0, z0 + rh):
            for xx in range(x0, x0 + rw):
                if 0 <= xx < W and 0 <= zz < H:
                    terrain[zz][xx] = code
        if code in (RAMP, UPPER_RAMP):
            ramps.append({
                "x": x0,
                "z": z0,
                "w": rw,
                "h": rh,
                "code": code,
                "upper": code == UPPER_RAMP,
                "slope_dir": slope_dir,
            })

    # =========================================================================
    # 1. RESTORE 1592 PRE-RECLAMATION BUSANPO BAY (부산포 내만) & DONGCHEON (동천)
    # =========================================================================
    for z in range(H):
        for x in range(W):
            # A. Deep pre-reclamation Busanpo Bay across South & Southeast
            # Historical coastline curves from SW rocky cape (x=10, z=92) inland to
            # Seonso landing beach (x=45, z=88), sweeps up into Jaseongdae SW cove (x=64, z=79),
            # wraps South of Jaseongdae (x=76, z=77), and meets Dongcheon estuary (x=85, z=76)!
            coast_z = 91.5
            if x < 24:
                coast_z = 88.0 + (24 - x) * 0.25
            elif x < 58:
                # Broad Busanpo landing bay (부산포 주 상륙 해안 백사장 at z=82..89)
                coast_z = 89.5 + 1.8 * math.sin((x - 24) * 0.14)
            elif x < 69:
                # Cove indenting west of Jaseongdae peninsula (선소~자성대 사이 포구)
                t = (x - 58) / 11.0
                coast_z = 89.0 - 7.5 * math.sin(t * math.pi)
            elif x <= 84:
                # Wrapping right around southern cliff/shore of Jaseongdae peninsula!
                coast_z = 77.5 + 1.2 * math.sin((x - 69) * 0.25)
            else:
                # Southeast open Busanpo harbor mouth
                coast_z = 75.5 + (x - 84) * 0.18

            if z >= coast_z:
                terrain[z][x] = WATER
                continue

            # B. Dongcheon River (동천/범천) flowing N -> S along x ~ 85..92 into Busanpo Bay
            river_center_x = 87.5 + 2.2 * math.sin(z * 0.085) + (z / 80.0) * 1.5
            river_half_w = 3.4 + (z / 76.0) * 2.2  # widens into estuary toward z=76
            if z < 78 and abs(x - river_center_x) <= river_half_w:
                terrain[z][x] = WATER
                continue

    # Carve 2 historical shallow fords/bridges across Dongcheon (동천 북여울 & 남여울 도하목)
    # so eastern flanking forces and Joseon scouts can cross at narrow defended bottlenecks!
    for z in range(23, 28):
        for x in range(81, 97):
            terrain[z][x] = GROUND
    for z in range(51, 56):
        for x in range(81, 98):
            terrain[z][x] = GROUND

    # =========================================================================
    # 2. NW-N BACKDROP: JEUNGSAN (증산 甑山) & SUJEONGSAN GRANITE MASSIF (ROCK +4.0m)
    #    driven directly by real satellite DEM elevations + historical ridge bounds
    # =========================================================================
    for z in range(H):
        for x in range(W):
            if terrain[z][x] == WATER:
                continue
            hm = real_elev_m[z][x]
            # North & Northwest mountain barrier behind Busanjinseong (증산·수정산·구봉산)
            is_nw_jeungsan = (
                (z <= 19 and x <= 66 and (hm >= 58.0 or z <= 13))
                or (x <= 18 and z <= 56 and (hm >= 55.0 or x <= 11))
                or (x <= 33 and z <= 25 and hm >= 68.0)
            )
            # Far East Hwangnyeongsan (황령산 서록, east of Dongcheon x >= 98)
            is_east_hwangnyeong = (
                x >= 100 and z <= 44 and hm >= 62.0 and not (48 <= z <= 58)
            )
            # SW coastal rocky headland (영선고개/좌천 해안 기암절벽)
            is_sw_cape = (x <= 10 and 60 <= z <= 91)

            if is_nw_jeungsan or is_east_hwangnyeong or is_sw_cape:
                terrain[z][x] = ROCK

    # Smooth single-tile rock holes/speckles
    for _ in range(2):
        for z in range(1, H - 1):
            for x in range(1, W - 1):
                if terrain[z][x] == ROCK:
                    nb = sum(1 for dx, dz in ((-1,0),(1,0),(0,-1),(0,1)) if terrain[z+dz][x+dx] == ROCK)
                    if nb <= 1:
                        terrain[z][x] = GROUND

    # =========================================================================
    # 3. JEUNGSAN WESTERN BYPASS RIDGE (증산 서측 우회 산길 고지, HIGH_GROUND +2.5m)
    #    Historical flanking route where Japanese arquebusiers climbed Jeungsan!
    # =========================================================================
    # Clear valley corridor around the western pass so units can march cleanly
    for z in range(25, 46):
        for x in range(19, 38):
            if terrain[z][x] == ROCK and z >= 26 and x >= 20:
                terrain[z][x] = GROUND

    # Elevated Jeungsan mid-slope shelf (x=22..29, z=27..35)
    stamp_rect(22, 27, 8, 9, HIGH_GROUND)
    # South ascent ramp from western coastal valley up onto Jeungsan shelf (x=24..25, z=36..37, slope '-Z' -> rises northward!)
    stamp_rect(24, 36, 2, 2, RAMP, slope_dir="-Z")
    # East descent ramp from Jeungsan shelf toward Busanjinseong West Gate (x=30..31, z=30..31, slope '-X' -> rises westward / descends east!)
    stamp_rect(30, 30, 2, 2, RAMP, slope_dir="-X")

    # =========================================================================
    # 4. 2-TIER BUSANJINSEONG FORTRESS:
    #    - Tier 1 Outer Fortress (외성 + 좌우 치성, HIGH_GROUND +2.5m)
    #    - Tier 2 Towering Royal Inner Citadel (본부 내성 아성, UPPER_HIGH_GROUND +5.5m)
    #    - Backed by Jeungsan Mountain Cliffs (증산 배후 암벽, ROCK +7.2m)
    # =========================================================================
    # Clear clean outer moat/apron around fortress walls first
    for z in range(20, 49):
        for x in range(34, 70):
            if z >= 21:
                terrain[z][x] = GROUND

    # Northern Jeungsan cliff directly backing the fortress north wall (z=14..20, x=36..66 -> ROCK +7.2m)
    stamp_rect(36, 14, 30, 7, ROCK)

    # Tier 1: Outer Fortress Terrace (x=38..64, z=21..42 -> 27 x 22 tiles at Y=+2.5m)
    stamp_rect(38, 21, 27, 22, HIGH_GROUND)
    # Protruding Left & Right Southern Bastions (서치성 & 동치성 flanking 진남문 at Y=+2.5m!)
    stamp_rect(40, 43, 8, 3, HIGH_GROUND)   # 서치성 (x=40..47, z=43..45)
    stamp_rect(54, 43, 8, 3, HIGH_GROUND)   # 동치성 (x=54..61, z=43..45)

    # Tier 2: Towering Inner Citadel (본부 초고지대 내성 아성, x=43..59, z=21..32 -> 17 x 12 tiles at Y=+5.5m!)
    stamp_rect(43, 21, 17, 12, UPPER_HIGH_GROUND)
    # Inner Citadel Royal Stone Staircase (내성 박석 계단 경사로: +2.5m outer courtyard z=33 -> +5.5m inner citadel z=30)
    stamp_rect(49, 31, 4, 2, UPPER_RAMP, slope_dir="-Z")

    # 3 Authentic Outer Fortress Gates (박석 RAMP connecting 0.0m <-> +2.5m):
    # (1) 남문 (진남문 - 4-tile wide main gate recessed between 서치성 and 동치성!)
    stamp_rect(48, 43, 1, 2, HIGH_GROUND)
    stamp_rect(53, 43, 1, 2, HIGH_GROUND)
    stamp_rect(49, 43, 4, 2, RAMP, slope_dir="-Z")

    # (2) 서문 (금루관 - 2-tile west gate into outer courtyard z=35..36)
    stamp_rect(36, 35, 2, 2, RAMP, slope_dir="+X")

    # (3) 동문 (진동문 - 2-tile east gate into outer courtyard z=35..36)
    stamp_rect(65, 35, 2, 2, RAMP, slope_dir="-X")

    # =========================================================================
    # 5. JASEONGDAE COASTAL PENINSULA OUTPOST (남동 자성대 해안 독립 구릉, +2.5m)
    # =========================================================================
    # Ensure dry peninsula neck connecting Jaseongdae to coastal village plain
    for z in range(60, 77):
        for x in range(65, 83):
            if terrain[z][x] == WATER and x <= 82 and z <= 75:
                terrain[z][x] = GROUND

    # Jaseongdae elevated coastal hill (x=70..81, z=63..74 -> 12 x 12 tiles at Y=+2.5m)
    stamp_rect(70, 63, 12, 12, HIGH_GROUND)
    # Northwest approach ramp onto Jaseongdae (x=68..69, z=67..68: x=67 is GROUND, x=70 is HIGH_GROUND -> '+X')
    stamp_rect(68, 67, 2, 2, RAMP, slope_dir="+X")

    # Re-carve crisp 3-sided sea embrace around Jaseongdae (SW cove, South sea, East Dongcheon mouth)
    for z in range(76, 90):
        for x in range(63, 86):
            if x >= 66 or z >= 81:
                terrain[z][x] = WATER
    for z in range(62, 77):
        for x in range(83, 94):
            terrain[z][x] = WATER

    # =========================================================================
    # 6. KOREAN RED PINE FORESTS (적송림) & NATURAL RESOURCE VEINS (GROUND 0.0m)
    # =========================================================================
    # Forests placed cleanly on GROUND(0.0m) along Jeungsan foothills, Dongnae road, and Dongcheon bank
    forest_patches = [
        (21, 47, 10, 8),   # 서남 증산 기슭 송림 1
        (24, 59, 8, 7),    # 서해안 선소 뒷숲
        (36, 51, 5, 5),    # 성 밖 민가 서측 마을 숲 (둔전·제재소 최적지!)
        (67, 40, 8, 7),    # 동문 밖 동천변 적송림
        (70, 11, 8, 8),    # 북동 동래 가도 송림
        (98, 28, 8, 9),    # 동천 건너 황령산 기슭 송림
        (98, 58, 9, 8),    # 동천 하구 동측 해송림
    ]
    for fx, fz, fw, fh in forest_patches:
        for zz in range(fz, fz + fh):
            for xx in range(fx, fx + fw):
                # Soft organic rounded corners on pine groves
                if (xx in (fx, fx + fw - 1)) and (zz in (fz, fz + fh - 1)):
                    continue
                if terrain[zz][xx] == GROUND:
                    terrain[zz][xx] = FOREST

    # Resource veins strictly on GROUND(0.0m)
    # 화강암 채석맥 (STONE_VEIN)
    stamp_rect(33, 40, 3, 3, STONE_VEIN)   # 서문 남측 증산 화강암 채석장 터
    stamp_rect(68, 24, 3, 3, STONE_VEIN)   # 동문 북측 채석맥
    stamp_rect(61, 58, 3, 3, STONE_VEIN)   # 자성대 진입로 화강암 노두
    # 철광맥 (IRON_VEIN)
    stamp_rect(32, 25, 3, 3, IRON_VEIN)    # 증산 철광맥
    stamp_rect(58, 50, 3, 3, IRON_VEIN)    # 성 남동 기슭 철장 터
    stamp_rect(74, 20, 3, 3, IRON_VEIN)    # 동래 가도 철광맥
    # 염초·유황 열수지 (OIL_POOL)
    stamp_rect(42, 62, 3, 3, OIL_POOL)     # 선소 해안 염초지
    stamp_rect(74, 52, 3, 3, OIL_POOL)     # 동천 하구 유황·염초 습지

    # =========================================================================
    # 7. INITIAL PRE-BUILT BUSANJINSEONG STONE RAMPARTS, BEACONS, VILLAGE & GARRISON
    # =========================================================================
    # Command Center: 부산진 첨사 본영 (조선 궁궐 정전, 4x4 perched on +5.5m UPPER_HIGH_GROUND at center (51, 27) -> top-left (49, 25))
    cc_spawn = {"x": 51, "z": 27}

    preplaced_buildings = []
    # Signal Beacons (봉수대) bridging command aura from +5.5m Inner Citadel -> +2.5m Outer Gate -> 0.0m Coastal Plain!
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 51, "z": 36})  # 외성 중정 봉수 (+2.5m)
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 51, "z": 42})  # 진남문 안쪽 봉수 (+2.5m)
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 51, "z": 49})  # 진남문 밖 돈대 축조 전초 봉수 (0.0m)
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 48, "z": 57})  # 성 밖 해안 민가 마을 봉수 (0.0m)
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 62, "z": 38})  # 동문 방어 봉수 (+2.5m)
    preplaced_buildings.append({"typeId": "tesla_tower", "x": 40, "z": 38})  # 서문 방어 봉수 (+2.5m)

    # Authentic Busanjinseong Granite Fortress Walls (내성 +5.5m 여장 & 외성 +2.5m 여장)
    wall_coords = set()
    # Inner Citadel (+5.5m) front battlements flanking the +2.5m -> +5.5m royal stone staircase (x=49..52 open!)
    for x in range(44, 49):
        wall_coords.add((x, 32))
    for x in range(53, 59):
        wall_coords.add((x, 32))
    # Southern 서치성 & 동치성 front battlements (z=45, x=40..47 and x=54..61) + side cheeks
    for x in range(40, 48):
        wall_coords.add((x, 45))
    for x in range(54, 62):
        wall_coords.add((x, 45))
    wall_coords.add((40, 44))
    wall_coords.add((40, 43))
    wall_coords.add((61, 44))
    wall_coords.add((61, 43))
    for x in (38, 39, 62, 63, 64):
        wall_coords.add((x, 42))
    # West wall along x=38 (leaving 서문 RAMP entrance at z=34..37 open!)
    for z in range(22, 42):
        if not (34 <= z <= 37):
            wall_coords.add((38, z))
    # East wall along x=64 (leaving 동문 RAMP entrance at z=34..37 open!)
    for z in range(22, 42):
        if not (34 <= z <= 37):
            wall_coords.add((64, z))

    for wx, wz in sorted(wall_coords):
        preplaced_buildings.append({"typeId": "wall_stone", "x": wx, "z": wz})

    # Outer Coastal Village (성 밖 민가 마을 & 선소 어살 막사)
    preplaced_buildings.append({"typeId": "tent", "x": 45, "z": 52})            # 성 밖 민가 움집 1
    preplaced_buildings.append({"typeId": "tent", "x": 53, "z": 53})            # 성 밖 민가 움집 2
    preplaced_buildings.append({"typeId": "hunter_cottage", "x": 41, "z": 56})  # 해안·송림 둔전 농막·어살

    # Initial Joseon Garrison (정발 첨사 수비대):
    # - 2 관군 장창·방패병 holding 진남문 (+2.5m)
    # - 4 조선 각궁수 manning 서치성·동치성 (+2.5m) & 본부 내성 (+5.5m, +3.5 range!)
    initial_units = [
        {"unit_id": "soldier", "x": 50, "z": 42},
        {"unit_id": "soldier", "x": 52, "z": 42},
        {"unit_id": "ranger", "x": 44, "z": 44},
        {"unit_id": "ranger", "x": 57, "z": 44},
        {"unit_id": "ranger", "x": 47, "z": 30},
        {"unit_id": "ranger", "x": 54, "z": 30},
    ]

    # =========================================================================
    # 8. HISTORICAL KONISHI YUKINAGA 1ST DIVISION LANDING ZONES & 20-WAVE ESCALATION
    # =========================================================================
    wave_spawn_edges = {
        "SOUTH": {
            "x": 48, "z": 84, "spread_radius": 6,
            "label": "남방 부산포 상륙해안"
        },
        "NORTH": {
            "x": 58, "z": 79, "spread_radius": 5,
            "label": "남동 자성대 포구 해안"
        },
        "EAST": {
            "x": 103, "z": 53, "spread_radius": 5,
            "label": "동방 동천 여울 도하로"
        },
        "WEST": {
            "x": 18, "z": 70, "spread_radius": 5,
            "label": "서방 증산 산길 우회로"
        },
    }

    # 20-Wave relentless landing schedule (every 36 ingame hours from Day 2 12:00 to Day 31 00:00)
    wave_plan = [
        # Phase I (Waves 1-4): 초기 상륙 척후 & 첫 조총 등장 -> 외곽 채석장 및 첫 석축 돈대(+2.5m) 성토기
        (1,  ["SOUTH"],                         {"walker": 22, "runner": 6,  "spitter": 0,  "chubby": 0}),
        (2,  ["SOUTH"],                         {"walker": 32, "runner": 10, "spitter": 4,  "chubby": 0}),
        (3,  ["NORTH"],                         {"walker": 40, "runner": 15, "spitter": 8,  "chubby": 0}),
        (4,  ["SOUTH", "NORTH"],                {"walker": 30, "runner": 14, "spitter": 7,  "chubby": 1}),
        # Phase II (Waves 5-10): 고니시 1번대 조총 본대 & 동천·증산 우회 -> 길목 석축 돈대 + 신기전 화차 포루 필수
        (5,  ["EAST"],                          {"walker": 52, "runner": 24, "spitter": 14, "chubby": 2}),
        (6,  ["SOUTH"],                         {"walker": 66, "runner": 32, "spitter": 18, "chubby": 3}),
        (7,  ["NORTH", "EAST"],                 {"walker": 46, "runner": 25, "spitter": 14, "chubby": 3}),
        (8,  ["WEST"],                          {"walker": 62, "runner": 35, "spitter": 20, "chubby": 4}),
        (9,  ["SOUTH", "NORTH"],                {"walker": 60, "runner": 32, "spitter": 18, "chubby": 4}),
        (10, ["SOUTH", "EAST", "WEST"],         {"walker": 55, "runner": 30, "spitter": 16, "chubby": 5}),
        # Phase III (Waves 11-15): 전면 공성 & 중갑 사무라이 돌격 -> 승자총통·맹화유 화통 포루 회전기
        (11, ["SOUTH"],                         {"walker": 105,"runner": 60, "spitter": 32, "chubby": 9}),
        (12, ["NORTH", "EAST"],                 {"walker": 75, "runner": 46, "spitter": 25, "chubby": 7}),
        (13, ["SOUTH", "WEST"],                 {"walker": 85, "runner": 52, "spitter": 28, "chubby": 9}),
        (14, ["NORTH", "EAST", "WEST"],         {"walker": 72, "runner": 45, "spitter": 24, "chubby": 8}),
        (15, ["SOUTH", "NORTH", "EAST", "WEST"],{"walker": 68, "runner": 44, "spitter": 22, "chubby": 8}),
        # Phase IV (Waves 16-20): 고니시 유키나가 전군 포위 총공세 -> 외곽 돈대 -> 외성(+2.5m) -> 본영 내성(+5.5m) 결전!
        (16, ["SOUTH", "NORTH"],                {"walker": 115,"runner": 78, "spitter": 36, "chubby": 12}),
        (17, ["EAST", "WEST"],                  {"walker": 125,"runner": 84, "spitter": 40, "chubby": 14}),
        (18, ["SOUTH", "NORTH", "EAST"],        {"walker": 108,"runner": 74, "spitter": 34, "chubby": 13}),
        (19, ["SOUTH", "EAST", "WEST"],         {"walker": 120,"runner": 85, "spitter": 38, "chubby": 16}),
        (20, ["SOUTH", "NORTH", "EAST", "WEST"],{"walker": 120,"runner": 85, "spitter": 30, "chubby": 15}),
    ]

    waves = []
    for w_idx, edges_list, comp in wave_plan:
        spawn_total_hours = 36 + (w_idx - 1) * 36  # Wave 1 at 36h (Day 2 12:00), +36h intervals -> Wave 20 at Day 31 00:00
        warn_total_hours = spawn_total_hours - 12
        spawn_day = (spawn_total_hours // 24) + 1
        spawn_hour = spawn_total_hours % 24
        warn_day = (warn_total_hours // 24) + 1
        warn_hour = warn_total_hours % 24
        w_entry = {
            "wave_index": w_idx,
            "warning_day": warn_day,
            "warning_hour": warn_hour,
            "spawn_day": spawn_day,
            "spawn_hour": spawn_hour,
            "edges": edges_list,
            "composition_per_edge": comp,
        }
        if w_idx == len(wave_plan):
            w_entry["is_final_wave"] = True
        waves.append(w_entry)

    # Ambient Japanese landing beachheads & advance scouts strictly along outer beaches & east of Dongcheon
    ambient_zones = [
        {"x_min": 24, "x_max": 62, "z_min": 76, "z_max": 87, "counts": {"walker": 95, "runner": 25, "spitter": 8, "chubby": 2}},
        {"x_min": 95, "x_max": 115, "z_min": 16, "z_max": 70, "counts": {"walker": 85, "runner": 30, "spitter": 10, "chubby": 5}},
        {"x_min": 13, "x_max": 23, "z_min": 65, "z_max": 84, "counts": {"walker": 45, "runner": 15, "spitter": 5, "chubby": 2}},
    ]

    # =========================================================================
    # 9. STRICT 3-TIER RAMP-AWARE 4-CONNECTED BFS VERIFICATION (MATCHES src/ai/elevation.js)
    # =========================================================================
    ramp_lookup = {}
    for r in ramps:
        for zz in range(r["z"], r["z"] + r["h"]):
            for xx in range(r["x"], r["x"] + r["w"]):
                ramp_lookup[(xx, zz)] = r

    def is_walkable(tx, tz):
        if not (0 <= tx < W and 0 <= tz < H):
            return False
        return terrain[tz][tx] in (
            GROUND, STONE_VEIN, IRON_VEIN, OIL_POOL, HIGH_GROUND, RAMP, UPPER_HIGH_GROUND, UPPER_RAMP
        )

    def level_of(code):
        if code == UPPER_HIGH_GROUND:
            return 4
        if code == UPPER_RAMP:
            return 3
        if code == HIGH_GROUND:
            return 2
        if code == RAMP:
            return 1
        return 0

    def can_step(x1, z1, x2, z2):
        if not is_walkable(x1, z1) or not is_walkable(x2, z2):
            return False
        t1, t2 = terrain[z1][x1], terrain[z2][x2]
        l1, l2 = level_of(t1), level_of(t2)
        if l1 == l2:
            if t1 in (RAMP, UPPER_RAMP) and t2 in (RAMP, UPPER_RAMP):
                return ramp_lookup[(x1, z1)]["slope_dir"] == ramp_lookup[(x2, z2)]["slope_dir"]
            return True
        if abs(l1 - l2) > 1:
            return False
        # One is a ramp (level 1 or 3) and the other is its adjacent flat tier (level 0/2 or 2/4)
        is_r1 = l1 in (1, 3)
        rx, rz = (x1, z1) if is_r1 else (x2, z2)
        ox, oz = (x2, z2) if is_r1 else (x1, z1)
        rl, ol = (l1, l2) if is_r1 else (l2, l1)
        sdir = ramp_lookup[(rx, rz)]["slope_dir"]
        dx, dz = ox - rx, oz - rz  # step direction FROM ramp TO neighbor
        if ol > rl:
            return (sdir == "+X" and dx == 1 and dz == 0) or (sdir == "-X" and dx == -1 and dz == 0) or (sdir == "+Z" and dz == 1 and dx == 0) or (sdir == "-Z" and dz == -1 and dx == 0)
        else:
            return (sdir == "+X" and dx == -1 and dz == 0) or (sdir == "-X" and dx == 1 and dz == 0) or (sdir == "+Z" and dz == -1 and dx == 0) or (sdir == "-Z" and dz == 1 and dx == 0)

    # BFS from Command Center (+5.5m Inner Citadel at 51, 27) across the entire 120x120 map
    visited = set()
    q = deque([(cc_spawn["x"], cc_spawn["z"])])
    visited.add((cc_spawn["x"], cc_spawn["z"]))
    while q:
        cx, cz = q.popleft()
        for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, nz = cx + dx, cz + dz
            if (nx, nz) not in visited and can_step(cx, cz, nx, nz):
                visited.add((nx, nz))
                q.append((nx, nz))

    checkpoints = {
        "CC_Inner_Citadel_5_5m": (cc_spawn["x"], cc_spawn["z"]),
        "Outer_Courtyard_2_5m": (51, 38),
        "South_Gate_Below_0m": (50, 46),
        "Outer_Village": (49, 55),
        "Jaseongdae_Summit": (75, 68),
        "Jeungsan_West_Shelf": (26, 31),
        "Wave_SOUTH_Busanpo_Beach": (wave_spawn_edges["SOUTH"]["x"], wave_spawn_edges["SOUTH"]["z"]),
        "Wave_NORTH_Jaseongdae_Cove": (wave_spawn_edges["NORTH"]["x"], wave_spawn_edges["NORTH"]["z"]),
        "Wave_EAST_Dongcheon_Ford": (wave_spawn_edges["EAST"]["x"], wave_spawn_edges["EAST"]["z"]),
        "Wave_WEST_Jeungsan_Flank": (wave_spawn_edges["WEST"]["x"], wave_spawn_edges["WEST"]["z"]),
    }
    for label, pt in checkpoints.items():
        if pt not in visited:
            raise RuntimeError(f"BFS connectivity FAILED for {label} at {pt}! terrain={terrain[pt[1]][pt[0]]}")

    payload = {
        "schema": "busanjin_1592_historical_v2_3tier_20waves",
        "battle_id": "01_busanjin",
        "name": "제1전투: 부산진성 전투 (1592.04.13~14)",
        "historical_note": "1592년 매립 전 고지도 해안선 + 본부 초고지대 내성(+5.5m) · 외성(+2.5m) · 외곽 석축 돈대 성토 · 20웨이브 상륙전",
        "grid_width": W,
        "grid_height": H,
        "elevations": {
            "UPPER_HIGH_GROUND": 5.5,
            "ROCK": 7.2,
        },
        "starting_resources": {
            "gold": 500,
            "wood": 30,
            "stone": 28,
            "iron": 10,
            "oil": 0,
        },
        "command_center_spawn": cc_spawn,
        "camera_initial_target": {"x": 51, "z": 39, "zoom": 0.82},
        "terrain_grid_120": terrain,
        "ramps": ramps,
        "preplaced_buildings": preplaced_buildings,
        "initial_units": initial_units,
        "wave_spawn_edges": wave_spawn_edges,
        "waves": waves,
        "ambient_zones": ambient_zones,
        "landmarks": [
            {"id": "jeungsan", "name": "증산(甑山)", "x": 28, "z": 16},
            {"id": "jeungsan_pass", "name": "증산 우회고지", "x": 26, "z": 31},
            {"id": "busanjinseong_inner", "name": "부산진성 내성 본영(+5.5m)", "x": 51, "z": 27},
            {"id": "busanjinseong_outer", "name": "부산진성 외성(+2.5m)", "x": 51, "z": 38},
            {"id": "jinnammun", "name": "진남문(남문)", "x": 51, "z": 44},
            {"id": "village", "name": "성밖 해안민가", "x": 49, "z": 55},
            {"id": "jaseongdae", "name": "자성대(子城臺)", "x": 75, "z": 68},
            {"id": "dongcheon", "name": "동천(東川)", "x": 88, "z": 42},
            {"id": "busanpo", "name": "부산포(釜山浦)", "x": 48, "z": 98},
        ],
    }

    out_path = os.path.join(project_root, "data", "busanjin_1592_map.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)

    # Print compact 60x30 ASCII topographical map for instant visual verification
    sym = {
        GROUND: ".",
        WATER: "~",
        ROCK: "^",
        FOREST: "T",
        STONE_VEIN: "S",
        IRON_VEIN: "I",
        OIL_POOL: "O",
        HIGH_GROUND: "#",
        RAMP: "=",
        UPPER_HIGH_GROUND: "@",
        UPPER_RAMP: "+",
    }
    print(f"[OK] Wrote {out_path} | Waves: {len(waves)} | Reachable walkable tiles: {len(visited)} | All {len(checkpoints)} checkpoints BFS-VERIFIED!")
    print("ASCII 1592 Busanjinseong Overview (N=top, S=bottom Busanpo Sea, W=left Jeungsan, E=right Dongcheon):")
    for z in range(0, H, 4):
        row = "".join(sym[terrain[z][x]] for x in range(0, W, 2))
        print(f"z={z:3d} | {row}")


if __name__ == "__main__":
    build_busanjin_1592()
