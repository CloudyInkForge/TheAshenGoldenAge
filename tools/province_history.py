# -*- coding: utf-8 -*-
"""
根据 mod 已有头衔生成符合 CK3 1.21 规范的省份历史文件。

1.21 新要求（依据 game/history/_provinces.info 与原版文件实测）：
  - 建筑不再直接写在省份/日期块下，必须放进 districts = { district = {...} }。
  - development 已废除，改为 province_size（默认 1）。
  - 文件按王国组织（k_*.txt）；province_mapping 已移除。
  - culture/religion/rite 仅对郡首都省份生效，原版未写的省份不输出该行。

生成策略：
  - 遍历 mod landed titles（每王国一个输出文件 taga_<k名>.txt）。
  - 文化/宗教/礼仪/持有地等字段照抄原版（先原版，后可选覆盖）。
  - 开局日期块：复制原版最早含 districts 的日期块并重日期为开局日期，
    块内文本逐字保留，不重新序列化。
  - 原版后续日期块（867/1066/1178 等）不保留。
"""
import argparse
import glob
import os
import re
import sys
from typing import Dict, Iterator, List, Optional, Tuple

current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir) if os.path.basename(current_dir) == 'tools' else current_dir
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from tools.utils.get_title import TAGA_Parser

# 默认路径（相对/绝对均可）
DEFAULT_TITLES = os.path.join(
    project_root, "TheAshenGoldenAge", "common", "landed_titles", "TAGA_china.txt"
)
DEFAULT_VANILLA_DIR = r"G:\CK3\Crusader Kings III\game\history\provinces"
DEFAULT_OUT_DIR = os.path.join(
    project_root, "TheAshenGoldenAge", "history", "provinces"
)
DEFAULT_START_DATE = "280.1.1"
DEFAULT_PREFIX = "taga_"

# 省份块内 1 个 tab 缩进的单行基础字段（原样照抄的键）
BASE_FIELD_KEYS = ("culture", "religion", "faith", "rite", "holding", "terrain")

RE_PROVINCE_HEAD = re.compile(r'^(\d+)\s*=\s*\{')
RE_BASE_FIELD = re.compile(r'^\t([a-z_]+)\s*=\s*([^{\s].*)$')
RE_DATED_HEAD = re.compile(r'^\t(\d+\.\d+\.\d+)\s*=\s*\{')
RE_UNDATED_BLOCK = re.compile(r'^\t([a-z_]+)\s*=\s*\{')
RE_HAS_DISTRICTS = re.compile(r'^\t\tdistricts\s*=')


def strip_comment(line: str) -> str:
    """去掉行内 # 注释（省份历史无带 # 的字符串，安全）。"""
    return line.split('#', 1)[0]


def _brace_delta(line: str) -> int:
    """一行去掉注释后的花括号净变化。"""
    body = strip_comment(line)
    return body.count('{') - body.count('}')


def _capture_block(lines: List[str], start: int) -> Tuple[List[str], int]:
    """
    从 lines[start]（块头行，含开头 {）开始按花括号配平截取整块。
    返回 (块行列表, 下一行索引)。
    """
    block = [lines[start]]
    depth = _brace_delta(lines[start])
    i = start + 1
    while i < len(lines) and depth > 0:
        block.append(lines[i])
        depth += _brace_delta(lines[i])
        i += 1
    return block, i


class VanillaProvince:
    """原版省份条目：基础字段 + 无日期块 + 带日期块（均为原文行）。"""

    __slots__ = ("pid", "source_file", "base_lines", "undated_blocks", "dated_blocks")

    def __init__(self, pid: int, source_file: str):
        self.pid = pid
        self.source_file = source_file
        # 基础字段原始行（保持原版顺序与重复；如多条 rite 构成回退列表）
        self.base_lines: List[str] = []
        self.undated_blocks: List[List[str]] = []     # 如省份级 trade_post = {...}
        self.dated_blocks: List[Tuple[str, List[str], bool]] = []  # (日期, 行, 含districts)

    def pick_dated_block(self) -> Optional[Tuple[str, List[str], bool]]:
        """最早含 districts 的日期块；无则最早任意日期块；都无返回 None。"""
        for date, block, has_dist in self.dated_blocks:
            if has_dist:
                return date, block, has_dist
        if self.dated_blocks:
            return self.dated_blocks[0]
        return None


def load_vanilla(vanilla_dir: str) -> Tuple[Dict[int, VanillaProvince], List[str]]:
    """
    解析原版 history/provinces 下全部文件。
    返回 (pid -> 条目, 文件列表)。同一 pid 多次出现时首见有效。
    """
    provinces: Dict[int, VanillaProvince] = {}
    files = sorted(glob.glob(os.path.join(vanilla_dir, "*.txt")))
    if not files:
        raise FileNotFoundError(f"原版目录中未找到任何 .txt：{vanilla_dir}")

    for path in files:
        fname = os.path.basename(path)
        with open(path, 'r', encoding='utf-8-sig') as f:
            lines = f.read().splitlines()

        i = 0
        while i < len(lines):
            m = RE_PROVINCE_HEAD.match(lines[i])
            if not m:
                i += 1
                continue
            pid = int(m.group(1))
            block, nxt = _capture_block(lines, i)
            i = nxt

            entry = provinces.get(pid)
            if entry is not None:
                print(f"警告：省份 {pid} 在原版中重复出现"
                      f"（{entry.source_file} / {fname}），以首见为准。")
                continue
            entry = VanillaProvince(pid, fname)

            j = 1  # 跳过块头行
            while j < len(block):
                line = block[j]
                dm = RE_DATED_HEAD.match(line)
                if dm:
                    sub, j2 = _capture_block(block, j)
                    has_dist = any(RE_HAS_DISTRICTS.match(x) for x in sub)
                    entry.dated_blocks.append((dm.group(1), sub, has_dist))
                    j = j2
                    continue
                um = RE_UNDATED_BLOCK.match(line)
                if um:
                    sub, j2 = _capture_block(block, j)
                    entry.undated_blocks.append(sub)
                    j = j2
                    continue
                bm = RE_BASE_FIELD.match(line)
                if bm and bm.group(1) in BASE_FIELD_KEYS:
                    entry.base_lines.append(line)
                j += 1

            provinces[pid] = entry
    return provinces, files


class ProvinceHistoryGenerator:
    """按 mod 头衔层级生成 1.21 格式省份历史文件。"""

    def __init__(
        self,
        titles_path: str = DEFAULT_TITLES,
        vanilla_dir: str = DEFAULT_VANILLA_DIR,
        out_dir: str = DEFAULT_OUT_DIR,
        start_date: str = DEFAULT_START_DATE,
        prefix: str = DEFAULT_PREFIX,
        only_kingdoms: Optional[List[str]] = None,
        overrides: Optional[Dict[str, str]] = None,
        dry_run: bool = False,
        clean: bool = False,
    ):
        self.titles_path = titles_path
        self.vanilla_dir = vanilla_dir
        self.out_dir = out_dir
        self.start_date = start_date
        self.prefix = prefix
        self.only_kingdoms = set(only_kingdoms) if only_kingdoms else None
        self.overrides = {k: v for k, v in (overrides or {}).items() if v}
        self.dry_run = dry_run
        self.clean = clean

        self._parser: Optional[TAGA_Parser] = None
        self._vanilla: Optional[Dict[int, VanillaProvince]] = None

    # ---------- 数据加载 ----------

    def parser(self) -> TAGA_Parser:
        if self._parser is None:
            self._parser = TAGA_Parser(self.titles_path)
        return self._parser

    def vanilla(self) -> Dict[int, VanillaProvince]:
        if self._vanilla is None:
            self._vanilla, files = load_vanilla(self.vanilla_dir)
            print(f"原版解析完成：{len(files)} 个文件，{len(self._vanilla)} 个省份条目。")
        return self._vanilla

    # ---------- 条目生成 ----------

    def render_province(self, pid: int, barony: str) -> Optional[str]:
        """生成单个省份条目；原版无该省时返回 None。"""
        van = self.vanilla().get(pid)
        if van is None:
            return None

        lines: List[str] = []
        # 基础字段：原版行原样照抄（保持顺序与重复，如多条 rite 回退列表）；
        # 指定覆盖时，原版同义键行替换为覆盖值（--faith 同时抑制 religion/faith）
        faith_ov = self.overrides.get("faith")

        def suppressed(key: Optional[str]) -> Optional[str]:
            if key is None:
                return None
            if faith_ov and key in ("religion", "faith"):
                return "faith"
            return key if key in self.overrides else None

        placed = set()
        for line in van.base_lines:
            m = RE_BASE_FIELD.match(line)
            key = m.group(1) if m else None
            ov_key = suppressed(key)
            if ov_key:
                if ov_key not in placed:
                    lines.append(f"\t{ov_key} = {self.overrides[ov_key]}")
                    placed.add(ov_key)
                continue
            lines.append(line)
        for key, value in self.overrides.items():
            if key not in placed:
                lines.append(f"\t{key} = {value}")
        lines.extend(bl for sub in van.undated_blocks for bl in sub)

        picked = van.pick_dated_block()
        if picked is not None:
            date, block, _ = picked
            block = list(block)
            block[0] = RE_DATED_HEAD.sub(f'\t{self.start_date} = {{', block[0], count=1)
            if lines:
                lines.append("")
            lines.extend(block)

        head = f"####{barony}"
        body = [head, f"{pid} = {{"] + lines + ["}", ""]
        return "\n".join(body) + "\n"

    # ---------- 主流程 ----------

    def run(self) -> int:
        vanilla = self.vanilla()
        os.makedirs(self.out_dir, exist_ok=True)
        if self.clean and not self.dry_run:
            removed = 0
            for f in glob.glob(os.path.join(self.out_dir, f"{self.prefix}*.txt")):
                os.remove(f)
                removed += 1
            if removed:
                print(f"已清理旧文件 {removed} 个。")

        seen: set = set()
        missing: List[Tuple[str, int]] = []       # (男爵名, pid)
        no_block: List[Tuple[str, int]] = []      # 原版无任何日期块
        kingdoms: Dict[str, List[str]] = {}       # 按王国文件缓存条目
        written = 0

        for kingdom, duchy, county, baronies in self.parser().walk_counties():
            if self.only_kingdoms and kingdom not in self.only_kingdoms:
                continue
            file_lines: List[str] = kingdoms.setdefault(kingdom, [])
            if not file_lines:
                file_lines.append(f"#k_{kingdom}\n")
            last_duchy = last_county = None

            for barony, pid in baronies:
                if pid in seen:
                    print(f"警告：省份 {pid} 在领地文件中重复（{barony}），跳过。")
                    continue
                seen.add(pid)

                text = self.render_province(pid, barony)
                if text is None:
                    missing.append((barony, pid))
                    continue
                van = vanilla[pid]
                if van.pick_dated_block() is None:
                    no_block.append((barony, pid))

                if last_duchy != duchy:
                    if duchy:
                        file_lines.append(f"##{duchy}\n")
                    last_duchy = duchy
                if last_county != county:
                    file_lines.append(f"###{county}\n")
                    last_county = county

                file_lines.append(text)
                written += 1

        # 输出
        for kingdom in sorted(kingdoms):
            content = "".join(kingdoms[kingdom])
            if not content:
                continue
            out_path = os.path.join(self.out_dir, f"{self.prefix}{kingdom}.txt")
            if self.dry_run:
                print(f"[dry-run] {out_path}  （{content.count('####')} 省）")
            else:
                with open(out_path, 'w', encoding='utf-8-sig', newline='\n') as f:
                    f.write(content)

        # 汇总
        print(f"\n===== 汇总 =====")
        print(f"领地文件省份数（去重）：{len(seen)}")
        print(f"生成条目：{written}")
        print(f"原版缺失（跳过）：{len(missing)}"
              + ("，例如：" + "、".join(f"{b}({p})" for b, p in missing[:10]) if missing else ""))
        if no_block:
            print(f"原版无日期块（仅基础字段）：{len(no_block)}，例如："
                  + "、".join(f"{b}({p})" for b, p in no_block[:10]))

        if not self.dry_run:
            self._validate()
        return 0

    def _validate(self) -> None:
        """输出文件花括号配平自检。"""
        bad = []
        for f in glob.glob(os.path.join(self.out_dir, f"{self.prefix}*.txt")):
            depth = 0
            with open(f, 'r', encoding='utf-8-sig') as fh:
                for line in fh:
                    depth += _brace_delta(line)
            if depth != 0:
                bad.append((f, depth))
        if bad:
            for f, d in bad:
                print(f"校验失败：{f} 花括号差值 {d}")
        else:
            print("花括号配平校验：全部通过。")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="根据 mod 头衔生成符合 CK3 1.21 规范的省份历史（文化/宗教等照抄原版）。")
    ap.add_argument("--titles", default=DEFAULT_TITLES, help="mod landed titles 文件")
    ap.add_argument("--vanilla-dir", default=DEFAULT_VANILLA_DIR, help="原版 history/provinces 目录")
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="输出目录")
    ap.add_argument("--start-date", default=DEFAULT_START_DATE, help="开局日期（默认 280.1.1）")
    ap.add_argument("--prefix", default=DEFAULT_PREFIX, help="输出文件名前缀（默认 taga_）")
    ap.add_argument("--only", nargs="*", help="仅处理指定王国（k_ 开头）")
    ap.add_argument("--culture", help="覆盖文化（缺省用原版）")
    ap.add_argument("--faith", help="覆盖信仰/宗教（缺省用原版）")
    ap.add_argument("--rite", help="覆盖礼仪（缺省用原版）")
    ap.add_argument("--holding", help="覆盖持有地类型（缺省用原版）")
    ap.add_argument("--dry-run", action="store_true", help="只统计不写文件")
    ap.add_argument("--clean", action="store_true", help="生成前清理输出目录中同前缀旧文件")
    args = ap.parse_args(argv)

    gen = ProvinceHistoryGenerator(
        titles_path=args.titles,
        vanilla_dir=args.vanilla_dir,
        out_dir=args.out_dir,
        start_date=args.start_date,
        prefix=args.prefix,
        only_kingdoms=args.only,
        overrides={"culture": args.culture, "faith": args.faith,
                   "rite": args.rite, "holding": args.holding},
        dry_run=args.dry_run,
        clean=args.clean,
    )
    return gen.run()


if __name__ == "__main__":
    sys.exit(main())
