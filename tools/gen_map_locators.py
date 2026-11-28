# -*- coding: utf-8 -*-
"""
从 mod 重绘的 map_data/provinces.png 自动生成 gfx/map/map_object_data 全套定位器文件。

背景（原版锚定体系分析结论）：
  - mod 复用原版省份 ID 空间（definition.csv 与原版一致），provinces.png 同尺寸(9216x4608)重绘地理。
  - 3D 实体（建筑/军队/围攻/战斗/商埠/活动）的位置锚定在 gfx/map/map_object_data/*.txt，
    实例的 id = 省份 ID，position 为世界坐标：
        x = 像素x + 0.5
        z = 图高 - 像素y - 0.5   （南北翻转，已用原版冰岛/罗马定位器反向验证）
        y = 0（引擎按 clamp_to_water_level 贴地）
  - map_data/positions.txt 是 AUH 扩图前的遗留死数据（default.map 中被注释），一律不使用。
  - 原版各文件的头部字段（name/render_pass/clamp_to_water_level/generated_content/layer）
    原样提取复用，防游戏版本漂移；原版实例中的 id=0 空省哨兵块原样保留。

生成口径（以原版实测为准）：
  - building/special_building/entrepot/siege/activities   <- 仅"男爵省"（landed_titles 绑定的省份，
    原版=11494 绑定/11490 锚，荒地/河流等未绑定省不生成建筑锚；陆地集 = 原版 ∪ mod 头衔绑定）
  - combat/player_stack/other_stack/stack                 <- 除湖以外的全部已绘制省
    （原版本就含海省 id 与 id=0 哨兵，宁多勿缺）

锚点算法（每省）：
  1. 亚像素质心（bincount 求和）；
  2. bbox 裁剪内做游程+并查集连通域标记，取最大连通域重算质心（防御断岛/飞地把质心拉出主体）；
  3. 若质心像素不属于本省（凹形省），钳制到最大连通域中离质心最近的像素；
  4. 旋转一律单位四元数（原版有朝向，重点城市后续可在地图编辑器手调）。

用法示例：
  python tools/gen_map_locators.py                    # 全量生成 + 报告 + overlay
  python tools/gen_map_locators.py --dry-run          # 只算不写定位器（报告/overlay 照常）
  python tools/gen_map_locators.py --only building_locators,combat_locators
  python tools/gen_map_locators.py --only-ids 10905,10073
  python tools/gen_map_locators.py --only-ids @ids.txt --land-mode titles

依赖：numpy、pillow（pip install numpy pillow）
退出码：0 正常；1 硬错误（输入缺失/结构非法）；2 存在需要人工跟进的软问题（如陆地省漏画）
"""
import argparse
import csv
import gc
import glob
import json
import os
import re
import sys
import time

try:
    import numpy as np
except ImportError:
    print("缺少 numpy，请先执行：C:/Python313/python -m pip install numpy pillow", file=sys.stderr)
    sys.exit(1)

try:
    from PIL import Image, ImageDraw
except ImportError:
    print("缺少 pillow，请先执行：C:/Python313/python -m pip install numpy pillow", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# 路径常量（沿用 tools/province_history.py 的规范）
# ---------------------------------------------------------------------------
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir) if os.path.basename(current_dir) == 'tools' else current_dir

DEFAULT_GAME_DIR = r"G:\CK3\Crusader Kings III\game"
DEFAULT_MOD_DIR = os.path.join(project_root, "TheAshenGoldenAge")
DEFAULT_OUT_DIR = os.path.join(DEFAULT_MOD_DIR, "gfx", "map", "map_object_data")
DEFAULT_REPORT_DIR = os.path.join(project_root, "tools", "output")

VANILLA_MAP_OBJECT_DIR = os.path.join("gfx", "map", "map_object_data")

# 建筑类文件（原版每文件 11490 实例 = 全部男爵省；荒地/河流省无建筑锚）
LAND_FILES = ("building_locators", "special_building_locators", "entrepot_locators",
              "siege_locators", "activities")
# 单位类文件（原版实例 id 覆盖男爵省 + 海省等，含 id=0 哨兵）
UNIT_FILES = ("combat_locators", "player_stack_locators", "other_stack_locators", "stack_locators")
ALL_FILES = LAND_FILES + UNIT_FILES

TINY_PROVINCE_PIXELS = 50      # 低于此像素数标记 tiny
FRAGMENTED_RATIO = 0.80        # 最大连通域占比低于此值标记 fragmented


def fail(msg):
    print(f"[硬错误] {msg}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# 输入解析
# ---------------------------------------------------------------------------
def parse_definition(path):
    """解析 definition.csv：id;r;g;b;name;x。返回 (defs, dup_ids, dup_colors)。"""
    defs = {}
    dup_ids, dup_colors = [], []
    color_owner = {}
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(";")]
            if len(parts) < 5:
                continue
            try:
                pid, r, g, b = int(parts[0]), int(parts[1]), int(parts[2]), int(parts[3])
            except ValueError:
                continue
            if pid in defs:
                dup_ids.append(pid)
                continue
            key = (r, g, b)
            if key in color_owner:
                dup_colors.append((pid, color_owner[key], key))
                continue
            color_owner[key] = pid
            defs[pid] = {"r": r, "g": g, "b": b, "name": parts[4]}
    return defs, dup_ids, dup_colors


def parse_default_map(path):
    """解析 default.map 的 sea_zones/lakes（RANGE/LIST 两种写法）。"""
    sea, lakes = set(), set()
    rx = re.compile(r"(sea_zones|lakes)\s*=\s*(RANGE|LIST)\s*\{\s*([\d\s]+?)\s*\}")
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        for line in f:
            line = line.split("#", 1)[0]
            m = rx.search(line)
            if not m:
                continue
            nums = [int(x) for x in m.group(3).split()]
            if not nums:
                continue
            target = sea if m.group(1) == "sea_zones" else lakes
            if m.group(2) == "RANGE":
                target.update(range(nums[0], nums[-1] + 1))
            else:
                target.update(nums)
    return sea, lakes


def parse_titles_provinces(titles_dir):
    """收集 landed_titles 里绑定的所有 province = N。"""
    rx = re.compile(r"\bprovince\s*=\s*(\d+)")
    ids = set()
    for fn in glob.glob(os.path.join(titles_dir, "*.txt")):
        with open(fn, encoding="utf-8-sig", errors="replace") as f:
            ids.update(int(m.group(1)) for m in rx.finditer(f.read()))
    return ids


# ---------------------------------------------------------------------------
# 像素分析
# ---------------------------------------------------------------------------
def load_packed_colors(png_path):
    """读取 provinces.png 为按 R<<16|G<<8|B 打包的 int32 矩阵 (h, w)。"""
    img = Image.open(png_path)
    if img.mode != "RGB":
        img = img.convert("RGB")
    arr = np.asarray(img, dtype=np.uint8)
    h, w = arr.shape[:2]
    packed = ((arr[:, :, 0].astype(np.int32) << 16)
              | (arr[:, :, 1].astype(np.int32) << 8)
              | arr[:, :, 2].astype(np.int32))
    del arr
    gc.collect()
    return packed, h, w


def build_province_map(packed, defs, h, w):
    """颜色 -> 省份 id 查表映射。返回 (prov, unknown_top)。prov: int32, -1=未知颜色。"""
    lut = np.full(1 << 24, -1, dtype=np.int32)
    colors = np.array([d["r"] << 16 | d["g"] << 8 | d["b"] for d in defs.values()], dtype=np.int32)
    ids = np.array(list(defs.keys()), dtype=np.int32)
    lut[colors] = ids
    lut[0] = 0   # (0,0,0) 一律归空省 id=0（原版惯例：id 0 与黑色占位省 12946 共用此色）
    prov = lut[packed]

    unknown_top = []
    unk_mask = prov < 0
    unk_count = int(unk_mask.sum())
    if unk_count:
        vals, cnts = np.unique(packed[unk_mask], return_counts=True)
        order = np.argsort(-cnts)
        for idx in order[:20]:
            v = int(vals[idx])
            unknown_top.append({"rgb": ((v >> 16) & 255, (v >> 8) & 255, v & 255),
                                "pixels": int(cnts[idx])})
    del lut, unk_mask
    gc.collect()
    return prov, unk_count, unknown_top


def compute_stats(prov, max_id, w):
    """
    向量化统计每个已绘制省份的像素数/质心/外接框，并产出按 id 分组的像素坐标切片。

    实现：valid 像素的 (id, x, y) 做 argsort 分组，组边界用 searchsorted，
    组内 min/max 用 reduceat，组切片（sorted_x/sorted_y + starts/ends）供连通域阶段直接取用。
    """
    flat = prov.ravel()
    valid = flat >= 0
    ids_v = flat[valid]
    fidx = np.flatnonzero(valid)
    xs = (fidx % w).astype(np.int32)
    ys = (fidx // w).astype(np.int32)
    del fidx, valid, flat

    n = max_id + 1
    counts = np.bincount(ids_v, minlength=n)
    # bincount 权重需要浮点，这里临时升精度（瞬时内存，用完即释放）
    sum_x = np.bincount(ids_v, weights=xs.astype(np.float64), minlength=n)
    sum_y = np.bincount(ids_v, weights=ys.astype(np.float64), minlength=n)

    order = np.argsort(ids_v)
    sorted_ids = ids_v[order]
    sorted_x = xs[order]
    sorted_y = ys[order]
    del ids_v, xs, ys, order
    gc.collect()

    painted = np.flatnonzero(counts > 0).astype(np.int64)
    starts = np.searchsorted(sorted_ids, painted)
    ends = np.searchsorted(sorted_ids, painted, side="right")
    min_x = np.minimum.reduceat(sorted_x, starts)
    max_x = np.maximum.reduceat(sorted_x, starts)
    min_y = np.minimum.reduceat(sorted_y, starts)
    max_y = np.maximum.reduceat(sorted_y, starts)
    del sorted_ids
    gc.collect()

    return {"counts": counts, "sum_x": sum_x, "sum_y": sum_y, "painted": painted,
            "starts": starts, "ends": ends,
            "min_x": min_x, "max_x": max_x, "min_y": min_y, "max_y": max_y,
            "sorted_x": sorted_x, "sorted_y": sorted_y}


def largest_cc(mask):
    """
    2D bool 裁剪块的连通域标记（4 连通，游程 + 并查集）。

    返回 (分量数, 最大分量像素数, 最大分量质心 (cy, cx) 或 None, 最大分量游程数组)。
    游程数组为 (rows, x0, x1) 三元组（x1 为开区间端点，局部坐标）。
    """
    h, w = mask.shape
    if not mask.any():
        return 0, 0, None, None

    # 逐行游程提取（向量化）：padded 首尾各补一列哨兵
    padded = np.zeros((h, w + 2), dtype=np.int8)
    padded[:, 1:-1] = mask
    d = np.diff(padded, axis=1)
    s_rows, s_cols = np.nonzero(d == 1)    # 游程起点（原列 = s_cols）
    e_rows, e_cols = np.nonzero(d == -1)   # 游程终点（开区间，原列 = e_cols）
    run_row = s_rows.astype(np.int64)
    run_x0 = s_cols.astype(np.int64)
    run_x1 = e_cols.astype(np.int64)
    n_runs = len(run_row)
    if n_runs == 0:
        return 0, 0, None, None

    # 并查集（Python 侧 union，最后指针倍增收敛，避免逐 run find）
    parent = list(range(n_runs))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    # 行边界索引：run_row 行内有序（nonzero 行优先）
    row_bounds = np.searchsorted(run_row, np.arange(h + 1))
    prev_s, prev_e = 0, 0
    for r in range(h):
        s, e = int(row_bounds[r]), int(row_bounds[r + 1])
        if s == e:
            continue
        # 与上一行游程区间求交并 union（双指针）
        i, j = prev_s, s
        while i < prev_e and j < e:
            if run_x0[i] < run_x1[j] and run_x0[j] < run_x1[i]:
                ra, rb = find(i), find(j)
                if ra != rb:
                    parent[rb] = ra
            if run_x1[i] <= run_x1[j]:
                i += 1
            else:
                j += 1
        prev_s, prev_e = s, e

    # 指针倍增收敛到根
    roots = np.array(parent, dtype=np.int64)
    while True:
        nxt = roots[roots]
        if np.array_equal(nxt, roots):
            break
        roots = nxt

    uniq, inv = np.unique(roots, return_inverse=True)
    run_len = (run_x1 - run_x0).astype(np.float64)
    sizes = np.bincount(inv, weights=run_len)
    best = int(np.argmax(sizes))
    best_size = float(sizes[best])

    # 最大分量质心：run 平均 x = (x0 + x1 - 1) / 2，按长度加权
    mean_x = (run_x0 + run_x1 - 1) * 0.5
    sel = inv == best
    cx = float((np.bincount(inv, weights=run_len * mean_x)[best]) / best_size)
    cy = float((np.bincount(inv, weights=run_len * run_row.astype(np.float64))[best]) / best_size)

    return len(uniq), int(round(best_size)), (cy, cx), (run_row[sel], run_x0[sel], run_x1[sel])


def nearest_pixel_on_runs(runs, target_row, target_col):
    """在游程集合（像素并集）上找离 (target_row, target_col) 最近的像素。"""
    rows, x0s, x1s = runs
    best = None
    best_d2 = None
    for r, x0, x1 in zip(rows.tolist(), x0s.tolist(), x1s.tolist()):
        px = x0 if target_col < x0 else (x1 - 1 if target_col >= x1 else target_col)
        d2 = (r - target_row) * (r - target_row) + (px - target_col) * (px - target_col)
        if best_d2 is None or d2 < best_d2:
            best_d2 = d2
            best = (r, px)
    return best


def refine_anchor(prov, pid, bbox, stats):
    """
    计算省份 pid 的最终锚点（整图像素坐标 float, (cx, cy)）与标记。

    返回 dict: cx, cy, pixel_count, cc_count, largest_ratio, clamped, fragmented, tiny
    """
    oy, ox, my, mx = bbox           # min_y, min_x, max_y, max_x
    count = int(stats["counts"][pid])

    raw_cx = stats["sum_x"][pid] / count
    raw_cy = stats["sum_y"][pid] / count

    mask = prov[oy:my + 1, ox:mx + 1] == pid
    cc_count, best_size, (lcy, lcx), runs = largest_cc(mask)

    ratio = best_size / count if count else 0.0
    fragmented = cc_count > 1 and ratio < FRAGMENTED_RATIO
    tiny = count < TINY_PROVINCE_PIXELS

    # 主体精化：多分量时用最大连通域质心
    if cc_count > 1 and lcy is not None:
        cx, cy = ox + lcx, oy + lcy
    else:
        cx, cy = raw_cx, raw_cy

    # 质心入域钳制：落到本省像素外则移到最大连通域最近像素
    clamped = False
    iy, ix = int(round(cy)), int(round(cx))
    if not (0 <= iy < prov.shape[0] and 0 <= ix < prov.shape[1]) or prov[iy, ix] != pid:
        if runs is not None:
            r, px = nearest_pixel_on_runs(runs, iy - oy, ix - ox)
            cx, cy = ox + px, oy + r
            clamped = True
        else:
            # 兜底：理论上 painted 省必有像素，走到这里说明实现有洞，直接报错
            fail(f"省份 {pid} 找不到任何像素（内部错误）")

    return {"cx": cx, "cy": cy, "raw_cx": raw_cx, "raw_cy": raw_cy,
            "pixel_count": count, "cc_count": cc_count, "largest_ratio": ratio,
            "clamped": clamped, "fragmented": fragmented, "tiny": tiny}


# ---------------------------------------------------------------------------
# 原版模板
# ---------------------------------------------------------------------------
def read_locator_template(vanilla_path):
    """
    提取原版定位器文件的 (头部模板, id=0 哨兵块或 None)。

    头部 = 文件开头到 'instances={' 行（含），原样复用；
    id=0 哨兵 = 实例中 id=0 的块原文（stack/combat 等文件里存在）。
    """
    with open(vanilla_path, encoding="utf-8-sig") as f:
        text = f.read().replace("\r\n", "\n")
    lines = text.split("\n")
    header_end = None
    for i, ln in enumerate(lines):
        if ln.strip() == "instances={":
            header_end = i
            break
    if header_end is None:
        fail(f"原版模板解析失败（找不到 instances={{）：{vanilla_path}")
    header = "\n".join(lines[:header_end + 1]) + "\n"

    inst_lines = lines[header_end + 1:]
    id0_block = None
    cur = None
    for ln in inst_lines:
        st = ln.strip()
        if cur is None:
            if st == "{":
                cur = [ln]
        else:
            cur.append(ln)
            if st == "}":
                if any(l.strip().startswith("id=0") for l in cur):
                    id0_block = "\n".join(cur) + "\n"
                cur = None
                if id0_block is not None:
                    break
    return header, id0_block


def instance_block(pid, wx, wz):
    """渲染单个实例块，字节布局与原版一致（Tab 缩进、%.6f 浮点、LF）。"""
    return ("\t\t{\n"
            f"\t\t\tid={pid}\n"
            f"\t\t\tposition={{ {wx:.6f} 0.000000 {wz:.6f} }}\n"
            "\t\t\trotation={ 0.000000 0.000000 0.000000 1.000000 }\n"
            "\t\t\tscale={ 1.000000 1.000000 1.000000 }\n"
            "\t\t}\n")


def write_locator_file(out_path, name, header, id0_block, anchors, id_list):
    parts = [header]
    if id0_block:
        parts.append(id0_block)
    for pid in id_list:
        a = anchors[pid]
        parts.append(instance_block(pid, a["wx"], a["wz"]))
    parts.append("\t}\n}\n")
    with open(out_path, "w", encoding="utf-8-sig", newline="\n") as f:
        f.write("".join(parts))


# ---------------------------------------------------------------------------
# 报告
# ---------------------------------------------------------------------------
def write_reports(report_dir, meta, records, issues):
    os.makedirs(report_dir, exist_ok=True)
    json_path = os.path.join(report_dir, "map_locators_report.json")
    csv_path = os.path.join(report_dir, "map_locators_report.csv")

    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"meta": meta, "issues": issues, "provinces": records}, f,
                  ensure_ascii=False, indent=1)

    with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
        wcsv = csv.writer(f)
        wcsv.writerow(["id", "name", "kind", "pixel_count", "cc_count", "largest_ratio",
                       "cx_px", "cy_px", "world_x", "world_z", "flags"])
        for rec in records:
            wcsv.writerow([rec["id"], rec["name"], rec["kind"], rec["pixel_count"],
                           rec["cc_count"], f"{rec['largest_ratio']:.3f}",
                           f"{rec['cx']:.2f}", f"{rec['cy']:.2f}",
                           f"{rec['wx']:.3f}", f"{rec['wz']:.3f}",
                           "|".join(rec["flags"])])
    return json_path, csv_path


def build_overlay(prov, defs, kinds, anchors, max_id, out_path):
    """叠加图：陆地为按 id 伪随机灰阶，海/湖着色，陆地锚点画红点，问题省画环。"""
    h, w = prov.shape
    palette = np.zeros((max_id + 2, 3), dtype=np.uint8)
    palette[0] = (255, 0, 0)                      # 未知颜色
    for pid, d in defs.items():
        kind = kinds.get(pid, "land")
        idx = pid + 1
        if kind == "sea":
            palette[idx] = (25, 45, 90)
        elif kind == "lake":
            palette[idx] = (35, 110, 110)
        else:
            g = 40 + (pid * 97) % 180
            palette[idx] = (g, g, g)

    img = palette[prov + 1]                       # (h, w, 3) uint8
    pil = Image.fromarray(img)
    del img
    gc.collect()
    dr = ImageDraw.Draw(pil)
    for pid, a in anchors.items():
        if kinds.get(pid) in ("land", "barony"):
            # 注意：画点用像素坐标 (cx, cy)，不是世界坐标
            x, y = a["cx"], a["cy"]
            dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(255, 40, 40))
            if a.get("fragmented"):
                dr.ellipse([x - 6, y - 6, x + 6, y + 6], outline=(255, 0, 255), width=2)
            elif a.get("clamped"):
                dr.ellipse([x - 4, y - 4, x + 4, y + 4], outline=(255, 220, 0), width=2)
    pil.save(out_path)


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="从重绘的 provinces.png 生成全套地图定位器")
    parser.add_argument("--game", default=DEFAULT_GAME_DIR, help="原版 game 目录")
    parser.add_argument("--mod", default=DEFAULT_MOD_DIR, help="mod 根目录")
    parser.add_argument("--definition", default=None, help="definition.csv 路径（默认 mod/map_data）")
    parser.add_argument("--provinces", default=None, help="provinces.png 路径（默认 mod/map_data）")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="定位器输出目录")
    parser.add_argument("--report-dir", default=DEFAULT_REPORT_DIR, help="报告输出目录")
    parser.add_argument("--land-mode", choices=("titles", "defaultmap", "all"), default="titles",
                        help="建筑锚省份判定：titles（默认）=landed_titles 绑定（原版∪mod）；"
                             "defaultmap=default.map 海/湖取反；all=全部已绘制省")
    parser.add_argument("--only", default="", help="只生成指定文件（逗号分隔，如 building_locators,combat_locators）")
    parser.add_argument("--only-ids", default="", help="只生成指定省份锚点：id 逗号分隔或 @文件路径")
    parser.add_argument("--dry-run", action="store_true", help="只计算与出报告，不写定位器文件")
    parser.add_argument("--no-overlay", action="store_true", help="不生成叠加检查图")
    args = parser.parse_args()

    t0 = time.time()
    mod_dir = args.mod
    def_path = args.definition or os.path.join(mod_dir, "map_data", "definition.csv")
    prov_path = args.provinces or os.path.join(mod_dir, "map_data", "provinces.png")
    vanilla_def = os.path.join(args.game, "map_data", "definition.csv")
    vanilla_prov_png = os.path.join(args.game, "map_data", "provinces.png")
    vanilla_obj_dir = os.path.join(args.game, VANILLA_MAP_OBJECT_DIR)

    for p in (def_path, prov_path, vanilla_obj_dir):
        if not os.path.exists(p):
            fail(f"输入不存在：{p}")

    # ---- [1] definition.csv ----
    print(f"[1/6] 解析 definition.csv：{def_path}")
    defs, dup_ids, dup_colors = parse_definition(def_path)
    if dup_ids:
        fail(f"definition.csv 存在重复省份 id：{sorted(set(dup_ids))[:20]}（共 {len(dup_ids)} 行）")
    if dup_colors:
        bad = [c for c in dup_colors if c[2] != (0, 0, 0)]
        if bad:
            fail("definition.csv 存在重复颜色（会破坏像素映射）：" +
                 "; ".join(f"{a}->{b} {c}" for a, b, c in bad[:10]))
        print("      [提示] (0,0,0) 由空省 id=0 与黑色占位省共用（原版惯例），黑色像素一律按 id=0 处理")
    black_ids = {pid for pid, d in defs.items()
                 if (d["r"], d["g"], d["b"]) == (0, 0, 0) and pid != 0}
    ids_all = sorted(defs.keys())
    max_id = ids_all[-1]
    print(f"      省份定义 {len(defs)} 条，最大 id={max_id}")

    # ---- [2] 陆地/海洋判定 ----
    print(f"[2/6] 省份类型判定模式：{args.land_mode}")
    sea_set, lake_set = set(), set()
    dm_source = ""
    if args.land_mode in ("titles", "defaultmap"):
        mod_dm = os.path.join(mod_dir, "map_data", "default.map")
        vanilla_dm = os.path.join(args.game, "map_data", "default.map")
        dm_source = mod_dm if os.path.exists(mod_dm) else vanilla_dm
        if not os.path.exists(dm_source):
            fail(f"找不到 default.map（mod 与原版均无）：{vanilla_dm}")
        sea_set, lake_set = parse_default_map(dm_source)
        print(f"      default.map 来源：{dm_source}（sea={len(sea_set)} lakes={len(lake_set)}）")

    # ---- [3] 尺寸校验 + 像素读取 ----
    print(f"[3/6] 读取 provinces.png：{prov_path}")
    vw, vh = Image.open(vanilla_prov_png).size
    packed, h, w = load_packed_colors(prov_path)
    print(f"      mod 图 {w}x{h}，原版图 {vw}x{vh}")
    if (w, h) != (vw, vh):
        fail(f"provinces.png 尺寸 ({w}x{h}) 与原版 ({vw}x{vh}) 不一致——世界坐标换算与 heightmap 绑定原版图幅，禁止改尺寸")

    prov, unk_count, unknown_top = build_province_map(packed, defs, h, w)
    del packed
    gc.collect()
    if unk_count:
        print(f"      [警告] 有 {unk_count} 个像素颜色不在 definition 中，前 20：")
        for u in unknown_top:
            print(f"        rgb{u['rgb']} = {u['pixels']} px")

    # ---- [4] 统计 + 锚点 ----
    print("[4/6] 像素统计与锚点计算（质心 -> 最大连通域 -> 入域钳制）...")
    stats = compute_stats(prov, max_id, w)
    painted = [int(p) for p in stats["painted"] if int(p) != 0]   # id 0 为空省，跳过
    print(f"      已绘制省份 {len(painted)} 个（含海/湖）")

    # 头衔绑定：原版 ∪ mod（mod 移植复用原版 id 空间，两者并集即全部男爵省）
    bound_vanilla = parse_titles_provinces(os.path.join(args.game, "common", "landed_titles"))
    bound_mod = parse_titles_provinces(os.path.join(mod_dir, "common", "landed_titles"))
    bound = bound_vanilla | bound_mod
    print(f"      landed_titles 绑定：原版 {len(bound_vanilla)} + mod {len(bound_mod)}"
          f" → 并集 {len(bound)}")

    kinds = {}
    if args.land_mode == "titles":
        for pid in painted:
            if pid in bound:
                kinds[pid] = "barony"
            elif pid in lake_set:
                kinds[pid] = "lake"
            elif pid in sea_set:
                kinds[pid] = "sea"
            else:
                kinds[pid] = "waste"   # 荒地/河流等未绑定省：只进单位类文件
    elif args.land_mode == "defaultmap":
        for pid in painted:
            kinds[pid] = "lake" if pid in lake_set else ("sea" if pid in sea_set else "land")
    else:  # all
        for pid in painted:
            kinds[pid] = "land"

    anchors = {}
    t1 = time.time()
    for k, pid in enumerate(painted):
        bbox = (int(stats["min_y"][k]), int(stats["min_x"][k]),
                int(stats["max_y"][k]), int(stats["max_x"][k]))
        a = refine_anchor(prov, pid, bbox, stats)
        a["wx"] = a["cx"] + 0.5
        a["wz"] = h - a["cy"] - 0.5
        anchors[pid] = a
    print(f"      锚点计算完成（{time.time() - t1:.1f}s）")

    building_ids = [pid for pid in painted if kinds[pid] in ("land", "barony")]
    water_ids = [pid for pid in painted if kinds[pid] == "sea"]
    lake_ids = [pid for pid in painted if kinds[pid] == "lake"]
    waste_ids = [pid for pid in painted if kinds[pid] == "waste"]
    unit_ids = [pid for pid in painted if kinds[pid] != "lake"]
    print(f"      建筑锚省 {len(building_ids)} / 海 {len(water_ids)} / 湖 {len(lake_ids)}"
          f" / 荒地河流 {len(waste_ids)}（单位类文件用 {len(unit_ids)} 省）")

    # ---- [5] 软问题收集 ----
    def land_name(pid):
        return defs[pid]["name"] if pid in defs else f"#{pid}"

    painted_set = set(painted)
    if args.land_mode == "titles":
        # 男爵头衔绑定但图上没画 = 游戏必然出问题，最高优先级问题
        unpainted_land = sorted(p for p in bound if p not in painted_set and p not in black_ids)
        bound_water = sorted(p for p in bound if p in painted_set and kinds.get(p) in ("sea", "lake"))
        bound_not_land = []   # titles 模式下绑定省必然为 barony
    elif args.land_mode == "defaultmap":
        unpainted_land = sorted(p for p in defs if p != 0 and p not in black_ids
                                and p not in sea_set and p not in lake_set
                                and p not in painted_set)
        bound_water = sorted(p for p in bound if p in painted_set and kinds.get(p) in ("sea", "lake"))
        bound_not_land = []
    else:  # all：所有已绘制省都算陆地，无漏画概念
        unpainted_land, bound_water, bound_not_land = [], [], []
    fragmented_ids = [pid for pid, a in anchors.items() if a["fragmented"]]
    clamped_ids = [pid for pid, a in anchors.items() if a["clamped"]]
    tiny_ids = [pid for pid, a in anchors.items() if a["tiny"]]
    only_ids = set()

    if args.only_ids:
        raw = args.only_ids
        if raw.startswith("@"):
            with open(raw[1:], encoding="utf-8-sig") as f:
                only_ids = {int(x) for tok in f.read().replace(",", " ").split() if tok.strip()}
        else:
            only_ids = {int(x) for x in raw.replace(" ", "").split(",") if x}
        missing = sorted(pid for pid in only_ids if pid not in anchors)
        if missing:
            print(f"      [警告] --only-ids 中这些省在图上未绘制：{missing[:20]}")

    issues = {
        "unpainted_land_ids": unpainted_land,
        "unpainted_land_names": [land_name(p) for p in unpainted_land][:200],
        "unknown_color_pixels": unk_count,
        "unknown_color_top": unknown_top,
        "fragmented_ids": fragmented_ids[:500],
        "fragmented_count": len(fragmented_ids),
        "clamped_ids": clamped_ids[:500],
        "clamped_count": len(clamped_ids),
        "tiny_ids": tiny_ids[:500],
        "tiny_count": len(tiny_ids),
        "bound_not_painted": sorted(p for p in bound if p not in painted_set)[:500],
        "bound_sea_or_lake": bound_water[:200],
        "waste_count": len(waste_ids),
        "only_ids_not_painted": sorted(pid for pid in only_ids if pid not in anchors),
    }
    if unpainted_land:
        print(f"      [警告] {len(unpainted_land)} 个陆地省在图上没有任何像素（前 20）："
              f"{[land_name(p) for p in unpainted_land[:20]]}")

    # ---- [6] 写文件 + 报告 ----
    print("[5/6] 写出定位器文件...")
    wanted = set(args.only.replace(" ", "").split(",")) - {""} if args.only else set(ALL_FILES)
    bad = wanted - set(ALL_FILES)
    if bad:
        fail(f"--only 含未知文件名：{sorted(bad)}（可选：{', '.join(ALL_FILES)}）")
    os.makedirs(args.out, exist_ok=True)
    written = {}
    for name in ALL_FILES:
        if name not in wanted:
            continue
        vanilla_path = os.path.join(vanilla_obj_dir, name + ".txt")
        if not os.path.exists(vanilla_path):
            fail(f"原版模板缺失：{vanilla_path}")
        header, id0_block = read_locator_template(vanilla_path)
        cover = set(building_ids) if name in LAND_FILES else set(unit_ids)
        if only_ids:
            cover &= only_ids
        id_list = sorted(cover)
        out_path = os.path.join(args.out, name + ".txt")
        if not args.dry_run:
            write_locator_file(out_path, name, header, id0_block, anchors, id_list)
        written[name] = {"instances": len(id_list), "id0_sentinel": bool(id0_block),
                         "path": out_path}
        print(f"      {name}.txt：{len(id_list)} 实例（id0哨兵={'有' if id0_block else '无'}）"
              f"{' [dry-run 未写]' if args.dry_run else ''}")

    print("[6/6] 写出报告与叠加图...")
    records = []
    for pid in painted:
        a = anchors[pid]
        flags = []
        if a["fragmented"]:
            flags.append("fragmented")
        if a["clamped"]:
            flags.append("clamped")
        if a["tiny"]:
            flags.append("tiny")
        records.append({"id": pid, "name": defs[pid]["name"], "kind": kinds[pid],
                        "pixel_count": a["pixel_count"], "cc_count": a["cc_count"],
                        "largest_ratio": a["largest_ratio"],
                        "cx": a["cx"], "cy": a["cy"], "wx": a["wx"], "wz": a["wz"],
                        "flags": flags})
    meta = {
        "definition": def_path, "provinces_png": prov_path, "default_map": dm_source,
        "land_mode": args.land_mode, "png_size": [w, h],
        "painted_total": len(painted), "building_provinces": len(building_ids),
        "sea": len(water_ids), "lake": len(lake_ids), "waste": len(waste_ids),
        "files": written, "dry_run": args.dry_run,
        "elapsed_seconds": round(time.time() - t0, 1),
    }
    json_path, csv_path = write_reports(args.report_dir, meta, records, issues)
    print(f"      报告：{json_path}")
    print(f"           {csv_path}")
    if not args.no_overlay:
        overlay_path = os.path.join(args.report_dir, "map_locators_overlay.png")
        build_overlay(prov, defs, kinds, anchors, max_id, overlay_path)
        print(f"      叠加图：{overlay_path}")
    del prov
    gc.collect()

    # ---- 摘要 ----
    print("\n===== 摘要 =====")
    print(f"建筑锚省 {len(building_ids)}，单位类文件覆盖 {len(unit_ids)} 省"
          f"（海 {len(water_ids)} + 荒地河流 {len(waste_ids)}），湖 {len(lake_ids)}（不生成）")
    if bound_water:
        print(f"  [警告] {len(bound_water)} 个头衔绑定省被画成海/湖：{bound_water[:10]}")
    print(f"碎裂省(最大域占比<{FRAGMENTED_RATIO:.0%}) {len(fragmented_ids)} 个，"
          f"质心钳制 {len(clamped_ids)} 个，超小省(<{TINY_PROVINCE_PIXELS}px) {len(tiny_ids)} 个")
    if fragmented_ids[:15]:
        print(f"  碎裂省示例：{[land_name(p) for p in fragmented_ids[:15]]}")
    if clamped_ids[:15]:
        print(f"  钳制省示例：{[land_name(p) for p in clamped_ids[:15]]}")
    print(f"总耗时 {time.time() - t0:.1f}s")
    if unpainted_land:
        print("[结果] 存在男爵省漏画/头衔绑定问题（退出码 2）—— 详情见报告。")
        sys.exit(2)
    print("[结果] OK")


if __name__ == "__main__":
    main()
