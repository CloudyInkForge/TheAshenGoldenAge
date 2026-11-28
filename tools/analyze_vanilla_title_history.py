"""扫描原版 history/titles,统计头衔历史文件的结构特征。

用法: python -I tools/analyze_vanilla_title_history.py [vanilla_history_dir]
默认目录: G:/CK3/Crusader Kings III/game/history/titles
"""
import os
import re
import sys
import glob
from collections import Counter, defaultdict

DEFAULT_DIR = "G:/CK3/Crusader Kings III/game/history/titles"

TITLE_DEF = re.compile(r"^([A-Za-z0-9_\-]+)\s*=\s*\{(?:\s*#.*)?$")
DATE_KEY = re.compile(r"^(-?\d+)(?:\.(\d+)\.(\d+))?\s*=\s*\{(.*)$")
CMD = re.compile(r"^([A-Za-z0-9_]+)(?::[A-Za-z0-9_]+)?\s*=")
ONE_LINE_VAL = re.compile(r"(\w+)\s*=\s*([^\s{}]+)")

ORPHANS = []  # 无头衔包裹的日期块 (file, date)
BAD7671 = []  # 7671.1.1 原版笔误所在文件


def parse_file(path, base):
    titles = []
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        lines = f.readlines()
    title = None
    date = None
    depth = 0
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        opens = line.count("{")
        closes = line.count("}")
        depth_after = depth + opens - closes

        if depth == 0:
            m = TITLE_DEF.match(line)
            if m:
                title = m.group(1)
                titles.append((title, []))
                date = None

        elif depth == 1:
            m = DATE_KEY.match(line)
            if m:
                y_, m_, d_ = m.group(1), m.group(2) or "1", m.group(3) or "1"
                date = f"{y_}.{m_}.{d_}"
                y, mo, dy = int(y_), int(m_), int(d_)
                if (y, mo, dy) == (7671, 1, 1):
                    BAD7671.append(os.path.relpath(path, base))
                inner = ONE_LINE_VAL.findall(m.group(4))
                if titles:
                    titles[-1][1].append((date, inner))
                else:
                    ORPHANS.append((os.path.relpath(path, base), date))
                if closes:
                    date = None
            elif closes == 0:
                m2 = CMD.match(line)
                if m2 and titles:
                    titles[-1][1].append(("<TOPLEVEL!>", [(m2.group(1), "")]))

        elif depth == 2 and date is not None:
            m = CMD.match(line)
            if m:
                inner = ONE_LINE_VAL.findall(line)
                key = m.group(1)
                val = inner[0][1] if inner and inner[0][0] == key else ""
                titles[-1][1][-1][1].append((key, val))
            if line == "}" and opens == 0:
                date = None

        depth = depth_after
        if depth <= 0:
            title = None
            date = None
            depth = 0
    return titles


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DIR
    files = sorted(
        glob.glob(os.path.join(base, "*.txt"))
        + glob.glob(os.path.join(base, "*", "*.txt"))
    )

    all_titles = defaultdict(list)
    cmd_counter = Counter()
    val_counter = defaultdict(Counter)
    dup_dates = []
    out_of_order = []
    both_holder_liege = Counter()
    toplevel_cmds = []
    no_block_titles = []
    dates_min = dates_max = None
    pre867 = block_total = 0
    tier_counter = Counter()

    for path in files:
        rel = os.path.relpath(path, base)
        for title, blocks in parse_file(path, base):
            all_titles[title].append((rel, blocks))
            tier_counter[title.split("_")[0]] += 1
            if not blocks:
                no_block_titles.append((rel, title))
            prev = None
            seen = set()
            for date, cmds in blocks:
                if date == "<TOPLEVEL!>":
                    toplevel_cmds.append((rel, title, cmds))
                    continue
                block_total += 1
                y = int(date.split(".")[0])
                dates_min = y if dates_min is None else min(dates_min, y)
                dates_max = y if dates_max is None else max(dates_max, y)
                if y < 867:
                    pre867 += 1
                if date in seen:
                    dup_dates.append((rel, title, date))
                seen.add(date)
                tup = (int(date.split(".")[0]), int(date.split(".")[1]), int(date.split(".")[2]))
                if prev is not None and tup < prev:
                    out_of_order.append((rel, title, f"{prev[0]}.{prev[1]}.{prev[2]}", date))
                prev = tup
                keys = [k for k, _ in cmds]
                for k, v in cmds:
                    cmd_counter[k] += 1
                    if k in ("holder", "liege", "de_jure_liege", "government"):
                        val_counter[k][v] += 1
                if "holder" in keys and "liege" in keys:
                    sig = tuple(k for k in keys if k in ("holder", "liege", "de_jure_liege"))
                    both_holder_liege[sig] += 1

    print("=" * 72)
    print(f"文件数 {len(files)}  头衔定义 {sum(len(v) for v in all_titles.values())}"
          f"  唯一头衔 {len(all_titles)}  日期块 {block_total}")
    print(f"日期范围 {dates_min} ~ {dates_max}   867 前块数 {pre867}")
    print()
    print("--- 头衔层级分布 ---")
    for t, n in sorted(tier_counter.items(), key=lambda x: -x[1]):
        print(f"{n:7d}  {t}_")
    print()
    print("--- 日期块内命令频率 TOP45 ---")
    for c, n in cmd_counter.most_common(45):
        print(f"{n:7d}  {c}")
    print()
    print("--- holder 取值分布(前 6) ---")
    for v, n in val_counter["holder"].most_common(6):
        print(f"{n:7d}  {v}")
    print("--- liege 取值分布(前 15) ---")
    for v, n in val_counter["liege"].most_common(15):
        print(f"{n:7d}  {v}")
    print("--- de_jure_liege 取值分布(前 15) ---")
    for v, n in val_counter["de_jure_liege"].most_common(15):
        print(f"{n:7d}  {v}")
    print()
    print("--- 同块内 holder/liege/de_jure_liege 顺序签名 ---")
    for k, v in both_holder_liege.most_common(10):
        print(f"{v:7d}  {' > '.join(k)}")
    print()
    print(f"--- 同一头衔内重复日期块 {len(dup_dates)} 处(前 20) ---")
    for rel, t, d in dup_dates[:20]:
        print(f"  {rel}: {t} {d}")
    print()
    print(f"--- 日期乱序 {len(out_of_order)} 处(前 20) ---")
    for rel, t, p, d in out_of_order[:20]:
        print(f"  {rel}: {t} {p} -> {d}")
    print()
    print(f"--- 顶层直接命令 {len(toplevel_cmds)} 处(前 10) ---")
    for rel, t, cmds in toplevel_cmds[:10]:
        print(f"  {rel}: {t} {cmds}")
    print()
    print(f"--- 无日期块的头衔 {len(no_block_titles)}(前 10) ---")
    for rel, t in no_block_titles[:10]:
        print(f"  {rel}: {t}")
    print()
    multi = {t: [f for f, _ in v] for t, v in all_titles.items() if len(v) > 1}
    print(f"--- 同一头衔定义出现在多个文件 {len(multi)}(前 20) ---")
    for t, fs in list(multi.items())[:20]:
        print(f"  {t}: {fs}")
    print()
    print(f"--- 无头衔包裹的日期块 {len(ORPHANS)}(前 10) ---")
    for rel, d in ORPHANS[:10]:
        print(f"  {rel}: {d}")
    print()
    print(f"--- 含 7671.1.1 笔误的文件: {sorted(set(BAD7671))} ---")


if __name__ == "__main__":
    main()
