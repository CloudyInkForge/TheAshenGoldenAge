#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TAGA 建筑图鉴：完整读取模组 common/buildings 与 common/districts，生成拟态风格 HTML 图鉴。

示例：
    python tools/taga_building_atlas.py
    python tools/taga_building_atlas.py --open
    python tools/taga_building_atlas.py --watch
    python tools/taga_building_atlas.py --serve

默认输出：
    tools/output/building_atlas/index.html
    tools/output/building_atlas/buildings_data.json
"""

from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import re
import sys
import threading
import time
import webbrowser
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEFAULT_MOD_ROOT = PROJECT_ROOT / "TheAshenGoldenAge"
DEFAULT_OUT_DIR = SCRIPT_DIR / "output" / "building_atlas"

ROMANS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]

DISTRICT_TYPE_LABELS = {
    "holding": "直属领地",
    "regular": "常规区划",
    "resource": "资源区划",
    "special": "特殊区划",
    "duchy_capital": "郡治区划",
    "great_district": "大区划",
    "trade_post": "贸易站",
    "entrepot": "转运港",
    "unassigned": "未归属",
}

DISTRICT_COLOR_LABELS = {
    "district_urban": "城镇",
    "district_rural": "乡野",
    "district_economy": "经济",
    "district_military": "军事",
    "district_capital": "都城",
}

DISTRICT_COLORS = {
    "district_urban": ("#4a6cf7", "rgba(74, 108, 247, .14)"),
    "district_rural": ("#2f9e7a", "rgba(47, 158, 122, .14)"),
    "district_economy": ("#c4882a", "rgba(196, 136, 42, .16)"),
    "district_military": ("#bf4a44", "rgba(191, 74, 68, .14)"),
    "district_capital": ("#7c5cd6", "rgba(124, 92, 214, .14)"),
}

TYPE_COLORS = {
    "holding": ("#4a6cf7", "rgba(74, 108, 247, .14)"),
    "regular": ("#2f9e7a", "rgba(47, 158, 122, .14)"),
    "resource": ("#c4882a", "rgba(196, 136, 42, .16)"),
    "special": ("#8a5cf6", "rgba(138, 92, 246, .14)"),
    "duchy_capital": ("#bf4a44", "rgba(191, 74, 68, .14)"),
    "unassigned": ("#64748b", "rgba(100, 116, 139, .15)"),
}

SCOPE_LABELS = {
    "province_modifier": "领地修正",
    "province_terrain_modifier": "地形限定领地修正",
    "province_culture_modifier": "文化限定领地修正",
    "province_government_modifier": "政体限定领地修正",
    "province_situation_modifier": "局势限定领地修正",
    "province_potential_trade_good_modifier": "商品潜力领地修正",
    "county_modifier": "伯爵领修正",
    "county_culture_modifier": "文化限定伯爵领修正",
    "county_holding_modifier": "领地类型限定伯爵领修正",
    "county_potential_trade_good_modifier": "商品潜力伯爵领修正",
    "duchy_capital_county_modifier": "公国首府伯爵领修正",
    "duchy_capital_county_culture_modifier": "文化限定公国首府修正",
    "county_holder_character_modifier": "伯爵领领主角色修正",
    "character_modifier": "角色修正",
    "character_culture_modifier": "文化限定角色修正",
    "character_government_modifier": "政体限定角色修正",
    "character_dynasty_modifier": "家族限定角色修正",
    "character_situation_modifier": "局势限定角色修正",
    "market_modifier": "市场修正",
    "market_terrain_modifier": "地形限定市场修正",
    "market_size_modifier": "市场规模修正",
    "market_situation_modifier": "局势限定市场修正",
}

CONDITION_LABELS = {
    "is_enabled": "启用条件",
    "can_construct_potential": "可建造条件",
    "can_construct_showing_failures_only": "可建造（仅提示失败）",
    "can_construct": "可建造限制",
    "can_rebuild": "可重建条件",
}

LEVEL_KNOWN_FIELDS = {
    "type_icon",
    "cost_gold",
    "cost",
    "construction_time",
    "district_level_requirement",
    "levy",
    "max_garrison",
    "garrison_reinforcement_factor",
    "show_disabled",
    "is_graphical_background",
    "effect_desc",
    "flag",
    "next_building",
    "ai_value",
    *CONDITION_LABELS.keys(),
}

DISTRICT_KNOWN_FIELDS = {
    "type",
    "color",
    "primary_building",
    "can_be_replaced",
    "show_disabled",
    "is_enabled",
    "can_construct_potential",
    "can_construct_showing_failures_only",
    "can_construct",
    "can_rebuild",
    "rebuild_cost",
    "background",
    "buildings",
}

FALLBACK_MOD_LABELS = {
    "building_slots_for_host_district": "所属区划建筑槽",
    "fort_level": "城防等级",
    "additional_fort_level": "额外城防等级",
    "garrison_reinforcement_factor": "守军补充系数",
    "levy": "征召兵",
    "max_garrison": "最大守军",
    "garrison_size": "守军规模",
    "supply_limit_mult": "补给上限倍率",
    "levy_size": "征召兵规模",
    "monthly_control_change_when_below_baseline_add": "低于基准时每月控制力变化",
    "monthly_province_size_change_when_below_baseline_add": "低于基准时每月聚居地规模变化",
    "prosperity_per_province_size_level": "每级聚居地规模的繁荣度",
    "inverted_prosperity_per_province_size_level": "每级聚居地规模的反向繁荣度",
    "defender_holding_advantage": "守方领地优势",
    "siege_phase_time": "围城阶段时间",
    "travel_danger": "旅行危险",
    "epidemic_resistance": "疫病抗性",
    "court_grandeur_baseline_add": "宫廷威严基准值",
    "health": "健康",
    "legitimacy_gain_mult": "合法性获取",
    "popular_opinion_add": "民众好感",
    "prosperity_growth": "繁荣度增长",
    "monthly_piety": "每月虔诚",
    "monthly_prestige": "每月威望",
    "monthly_agricultural_tax": "每月农业税",
    "monthly_artisan_tax": "每月手工业税",
    "monthly_civic_tax": "每月民事税",
    "monthly_mining_tax": "每月采矿税",
    "monthly_commerce_tax": "每月商业税",
    "monthly_maritime_tax": "每月海运税",
    "monthly_urban_tax": "每月城镇税",
    "agricultural_tax_mult": "农业税倍率",
    "artisan_tax_mult": "手工业税倍率",
    "commerce_tax_mult": "商业税倍率",
    "supply_limit": "补给上限",
    "province_size_baseline_add": "聚居地规模基准值",
    "control_baseline_add": "控制力基准值",
    "popular_opinion": "民众好感",
    "stationed_archers_damage_mult": "驻军弓兵伤害",
    "stationed_archers_toughness_mult": "驻军弓兵韧性",
    "stationed_heavy_cavalry_damage_mult": "驻军重骑兵伤害",
    "stationed_heavy_cavalry_toughness_mult": "驻军重骑兵韧性",
    "stationed_heavy_infantry_damage_mult": "驻军重步兵伤害",
    "stationed_heavy_infantry_toughness_mult": "驻军重步兵韧性",
    "stationed_light_cavalry_damage_mult": "驻军轻骑兵伤害",
    "stationed_light_cavalry_toughness_mult": "驻军轻骑兵韧性",
    "stationed_maa_siege_value_mult": "驻军兵士攻城值",
    "stationed_pikemen_damage_mult": "驻军长枪兵伤害",
    "stationed_pikemen_toughness_mult": "驻军长枪兵韧性",
    "stationed_skirmishers_damage_mult": "驻军散兵伤害",
    "stationed_skirmishers_toughness_mult": "驻军散兵韧性",
}

HUMAN_WORDS = {
    "monthly": "每月",
    "yearly": "每年",
    "daily": "每日",
    "agricultural": "农业",
    "artisan": "手工业",
    "civic": "民事",
    "mining": "采矿",
    "commerce": "商业",
    "maritime": "海运",
    "urban": "城镇",
    "tax": "税",
    "mult": "倍率",
    "add": "增量",
    "baseline": "基准",
    "control": "控制力",
    "supply": "补给",
    "limit": "上限",
    "prosperity": "繁荣度",
    "growth": "增长",
    "province": "领地",
    "size": "规模",
    "levy": "征召兵",
    "garrison": "守军",
    "reinforcement": "补充",
    "factor": "系数",
    "fort": "城防",
    "level": "等级",
    "siege": "围城",
    "phase": "阶段",
    "time": "时间",
    "defender": "守方",
    "holding": "领地",
    "advantage": "优势",
    "popular": "民众",
    "opinion": "好感",
    "piety": "虔诚",
    "prestige": "威望",
    "legitimacy": "合法性",
    "court": "宫廷",
    "grandeur": "威严",
    "health": "健康",
    "epidemic": "疫病",
    "resistance": "抗性",
    "travel": "旅行",
    "danger": "危险",
    "inverted": "反向",
    "per": "每",
    "stationed": "驻军",
    "damage": "伤害",
    "toughness": "韧性",
    "archers": "弓兵",
    "pikemen": "长枪兵",
    "skirmishers": "散兵",
    "heavy": "重",
    "light": "轻",
    "infantry": "步兵",
    "cavalry": "骑兵",
    "maa": "兵士",
    "siege_value": "攻城值",
    "building": "建筑",
    "slots": "槽位",
    "host": "所属",
    "district": "区划",
    "county": "伯爵领",
    "character": "角色",
    "dynasty": "家族",
    "house": "家族",
}

AI_LABELS = {
    "ai_economical_building_preference_modifier": "经济建筑偏好",
    "ai_rural_building_modifier": "乡村建筑",
    "directive_to_build_economy_modifier": "发展经济指令",
    "ai_general_building_modifier": "通用建筑",
    "ai_economic_terrain_modifier": "经济地形",
    "ai_income_building_modifier": "收入建筑",
    "ai_capital_preference_modifier": "首府偏好",
    "ai_regular_new_building_modifier": "常规新建建筑",
    "ai_regular_building_upgrade_modifier": "常规建筑升级",
    "ai_regular_new_district_modifier": "常规新区划",
    "ai_regular_district_upgrade_modifier": "常规区划升级",
    "ai_control_need_modifier": "控制需求",
    "ai_pious_building_preference_modifier": "虔诚建筑偏好",
    "ai_walls_building_modifier": "城防建筑",
    "ai_defensive_need_modifier": "防御需求",
    "ai_special_district_modifier": "特殊区划",
    "ai_resource_new_building_modifier": "资源新建建筑",
    "ai_resource_building_upgrade_modifier": "资源建筑升级",
    "ai_duchy_new_district_modifier": "郡治新区划",
    "ai_duchy_district_upgrade_modifier": "郡治区划升级",
    "ai_duchy_district_building_modifier": "郡治区划建筑",
    "ai_holding_district_building_modifier": "领地区划建筑",
    "ai_holding_district_upgrade_modifier": "领地区划升级",
    "ai_upgrade_holding_modifier": "领地升级",
    "ai_control_baseline_building_modifier": "控制力基准",
    "ai_opinion_baseline_building_modifier": "民意基准",
    "ai_military_district_modifier": "军事区划",
    "ai_urban_building_modifier": "城市建筑",
    "ai_urban_identity_building_modifier": "城市特色建筑",
    "ai_military_context_modifier": "军事形势",
    "ai_archer_modifier": "弓兵",
    "ai_heavy_infantry_modifier": "重步兵",
    "ai_light_cavalry_modifier": "轻骑兵",
    "directive_to_build_military_modifier": "军事指令",
    "directive_to_fortify_modifier": "筑防指令",
    "modifier": "条件修正",
}

TIER_LABELS = {
    "tier_baron": "男爵",
    "tier_county": "伯爵",
    "tier_duke": "公爵",
    "tier_king": "国王",
    "tier_emperor": "皇帝",
}

TERRAIN_FALLBACK = {
    "mountains": "山地",
    "hills": "丘陵",
    "plains": "平原",
    "farmlands": "农田",
    "forest": "森林",
    "taiga": "针叶林",
    "jungle": "丛林",
    "wetlands": "湿地",
    "steppe": "草原",
    "desert": "沙漠",
    "desert_mountains": "沙漠山地",
    "oasis": "绿洲",
    "floodplains": "洪泛平原",
    "drylands": "旱地",
    "terraced_hills": "梯田丘陵",
    "coastal_desert": "滨海沙漠",
}

OP_SYMBOLS = {">=": "≥", "<=": "≤", ">": ">", "<": "<", "==": "=", "=": "="}

CATEGORY_COLORS = {
    "econ": "#c4882a",
    "military": "#bf4a44",
    "control": "#3f74d8",
    "growth": "#2f9e7a",
    "prestige": "#8a5cf6",
    "health": "#d0548a",
    "other": "#7a8798",
}


# ---------------------------------------------------------------------------
# CK3 脚本解析
# ---------------------------------------------------------------------------


class Token:
    __slots__ = ("kind", "value", "start", "end")

    def __init__(self, kind: str, value: str, start: int, end: int):
        self.kind = kind
        self.value = value
        self.start = start
        self.end = end


class Entry:
    __slots__ = ("key", "op", "value", "start", "end")

    def __init__(self, key: str, op, value, start: int, end: int):
        self.key = key
        self.op = op
        self.value = value
        self.start = start
        self.end = end


class ScriptBlock:
    __slots__ = ("entries", "start", "end")

    def __init__(self, entries=None, start=0, end=0):
        self.entries = entries or []
        self.start = start
        self.end = end

    def entry(self, key: str):
        for item in reversed(self.entries):
            if item.key == key:
                return item
        return None

    def value(self, key: str, default=None):
        item = self.entry(key)
        return default if item is None else item.value

    def values(self, key: str):
        return [item.value for item in self.entries if item.key == key]

    def words(self):
        return [item.key for item in self.entries if item.value is None]


def unescape_quoted(text: str) -> str:
    return text.replace('\\"', '"').replace("\\\\", "\\")


def tokenize(text: str):
    tokens = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch in " \t\r\n\ufeff":
            i += 1
            continue
        if ch == "#":
            while i < n and text[i] not in "\r\n":
                i += 1
            continue
        if ch == '"':
            j = i + 1
            buf = []
            while j < n:
                c = text[j]
                if c == "\\" and j + 1 < n:
                    buf.append(text[j])
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if c == '"':
                    break
                buf.append(c)
                j += 1
            tokens.append(Token("str", unescape_quoted("".join(buf)), i, min(j + 1, n)))
            i = j + 1
            continue
        if ch in "{}":
            tokens.append(Token(ch, ch, i, i + 1))
            i += 1
            continue
        if ch in "=<>!":
            two = text[i:i + 2]
            if two in ("<=", ">=", "==", "!="):
                tokens.append(Token("op", two, i, i + 2))
                i += 2
            else:
                tokens.append(Token("op", ch, i, i + 1))
                i += 1
            continue
        j = i
        while j < n and text[j] not in ' \t\r\n{}=<>!"#':
            j += 1
        if j == i:
            j = i + 1
        tokens.append(Token("word", text[i:j], i, j))
        i = j
    return tokens


def parse_value(tokens, i):
    if i >= len(tokens):
        return "", i, tokens[-1].end if tokens else 0
    token = tokens[i]
    if token.kind == "{":
        block, j = parse_entries(tokens, i + 1, closing=True)
        block.start = token.start
        block.end = tokens[j - 1].end if j > i else token.end
        return block, j, block.end
    return token.value, i + 1, token.end


def parse_entries(tokens, i: int, closing: bool):
    entries = []
    start = tokens[i].start if i < len(tokens) else 0
    while i < len(tokens):
        token = tokens[i]
        if token.kind == "}":
            i += 1
            if closing:
                break
            continue
        if token.kind in ("word", "str"):
            key = token.value
            key_start = token.start
            i += 1
            if i < len(tokens) and tokens[i].kind == "op":
                op = tokens[i].value
                i += 1
                value, i, end = parse_value(tokens, i)
                entries.append(Entry(key, op, value, key_start, end))
            elif i < len(tokens) and tokens[i].kind == "{":
                value, i, end = parse_value(tokens, i)
                entries.append(Entry(key, "=", value, key_start, end))
            else:
                entries.append(Entry(key, None, None, key_start, token.end))
        else:
            i += 1
    return ScriptBlock(entries, start, tokens[i - 1].end if i else start), i


def parse_script(text: str) -> ScriptBlock:
    tokens = tokenize(text)
    root, _ = parse_entries(tokens, 0, closing=False)
    return root


# ---------------------------------------------------------------------------
# 本地化
# ---------------------------------------------------------------------------


class Localization:
    def __init__(self):
        self.raw = {}

    def load(self, path: Path) -> None:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            return
        for line in text.splitlines():
            line = line.rstrip()
            if not line or line.lstrip().startswith("#"):
                continue
            match = re.match(r'^\s*([A-Za-z0-9_.\-]+):(?:\d+)?\s*"(.*)"\s*$', line)
            if not match:
                continue
            key, value = match.group(1), match.group(2)
            value = value.replace("\\n", "\n").replace('\\"', '"').replace("\\\\", "\\")
            self.raw[key] = value

    def resolve(self, key: str, depth: int = 0):
        if not key:
            return None
        raw = self.raw.get(key)
        if raw is None:
            return None
        if depth > 10:
            return raw

        def repl(match):
            nested = self.resolve(match.group(1), depth + 1)
            return nested if nested is not None else ""

        text = re.sub(r"\$([A-Za-z0-9_]+)\$", repl, raw)
        text = re.sub(r"@[A-Za-z0-9_]+!", "", text)
        text = re.sub(r"#[A-Za-z_]+", "", text)
        text = text.replace("#!", "")

        def icon_repl(match):
            name = match.group(1)
            pipe = match.group(2)
            if name.endswith("_i") and not pipe:
                return ""
            concept = self.resolve("game_concept_" + name, depth + 1)
            if concept is not None:
                return concept
            plain = self.resolve(name, depth + 1)
            if plain is not None:
                return plain
            return name.replace("_", " ")

        text = re.sub(r"\[([A-Za-z0-9_]+)(?:\|([A-Za-z]))?\]", icon_repl, text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def name(self, key: str, default=""):
        value = self.resolve(key)
        return value if value else default


def find_game_loc_dir(explicit: str | None) -> Path | None:
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("CK3_GAME_DIR")
    if env:
        candidates.append(Path(env))
    candidates += [
        Path("g:/CK3/Crusader Kings III"),
        Path("C:/Program Files (x86)/Steam/steamapps/common/Crusader Kings III"),
        Path("C:/Program Files/Steam/steamapps/common/Crusader Kings III"),
        Path("D:/SteamLibrary/steamapps/common/Crusader Kings III"),
        Path("E:/SteamLibrary/steamapps/common/Crusader Kings III"),
    ]
    for candidate in candidates:
        loc = candidate / "game" / "localization" / "simp_chinese"
        if loc.is_dir():
            return loc
    return None


def load_localization(mod_root: Path, game_loc: Path | None) -> Localization:
    loc = Localization()
    if game_loc:
        for relative in (
            "modifiers/modifiers_l_simp_chinese.yml",
            "buildings_l_simp_chinese.yml",
            "game_concepts_l_simp_chinese.yml",
            "terrains_l_simp_chinese.yml",
            "core_l_simp_chinese.yml",
            "districts_l_simp_chinese.yml",
            "general_tooltips_l_simp_chinese.yml",
            "modifier_value_format_l_simp_chinese.yml",
        ):
            path = game_loc / relative
            if path.is_file():
                loc.load(path)
    for path in sorted((mod_root / "localization").rglob("*.yml")):
        loc.load(path)
    return loc


# ---------------------------------------------------------------------------
# 展示格式化
# ---------------------------------------------------------------------------


def fmt_plain(value) -> str:
    text = str(value).strip()
    if text in ("yes", "no"):
        return "是" if text == "yes" else "否"
    try:
        number = float(text)
    except ValueError:
        return text
    if abs(number - round(number)) < 1e-9:
        return str(int(round(number)))
    return ("%.4f" % number).rstrip("0").rstrip(".")


def fmt_signed(value) -> str:
    text = str(value).strip()
    if text in ("yes", "no"):
        return "是" if text == "yes" else "否"
    try:
        number = float(text)
    except ValueError:
        return text
    base = fmt_plain(text)
    if number > 0:
        return "+" + base
    return base


def numeric_sign(value) -> int:
    try:
        number = float(str(value).strip())
    except ValueError:
        return 0
    if number > 0:
        return 1
    if number < 0:
        return -1
    return 0


def humanize_key(key: str) -> str:
    tokens = key.split("_")
    translated = [HUMAN_WORDS.get(token) for token in tokens]
    if translated and all(translated):
        return "".join(translated)
    return key.replace("_", " ")


def modifier_label(key: str, loc: Localization) -> str:
    for candidate in (key, "MOD_" + key.upper()):
        value = loc.resolve(candidate)
        if value and value != candidate:
            label = value
            if key.startswith("monthly_") and "每月" not in label:
                label = "每月" + label
            elif key.startswith("yearly_") and "每年" not in label:
                label = "每年" + label
            if key.endswith("_mult") and "倍率" not in label:
                label += "倍率"
            return label
    return FALLBACK_MOD_LABELS.get(key) or humanize_key(key)


def modifier_category(key: str) -> str:
    k = key
    if any(part in k for part in ("levy", "garrison", "fort", "siege", "maa", "archer", "pikemen",
                                  "skirmisher", "cavalry", "infantry", "knight", "defender",
                                  "hostile_raid", "advantage")):
        return "military"
    if any(part in k for part in ("control", "supply", "travel_danger", "epidemic", "attrition")):
        return "control"
    if any(part in k for part in ("prestige", "piety", "legitimacy", "court_grandeur", "grandeur")):
        return "prestige"
    if any(part in k for part in ("prosperity", "province_size", "popular_opinion", "development", "building_slots")):
        return "growth"
    if "health" in k:
        return "health"
    if any(part in k for part in ("tax", "gold", "income", "civic", "artisan", "mining",
                                  "commerce", "maritime", "urban")):
        return "econ"
    return "other"


def scope_label(scope: str) -> str:
    return SCOPE_LABELS.get(scope) or humanize_key(scope.replace("_modifier", ""))


def inline_block(block: ScriptBlock, loc: Localization) -> str:
    parts = []
    for entry in block.entries:
        if isinstance(entry.value, ScriptBlock):
            parts.append(f"{entry.key} {{ {inline_block(entry.value, loc)} }}")
        elif entry.value is None:
            parts.append(entry.key)
        else:
            parts.append(f"{entry.key} {entry.op or '='} {pretty_value(entry.value, loc)}")
    return " · ".join(parts)


def pretty_value(value: str, loc: Localization) -> str:
    text = str(value)
    if text in TIER_LABELS:
        return TIER_LABELS[text]
    if text.startswith("TAGA_"):
        return terrain_name(text, loc)
    if text in ("yes", "no"):
        return "是" if text == "yes" else "否"
    return text


def pretty_key(key: str) -> str:
    mapping = {
        "scope:holder": "持有者",
        "scope:ruler": "统治者",
        "terrain": "地形",
        "is_coastal": "沿海",
        "is_riverside": "沿河",
        "highest_held_title_tier": "最高头衔等级",
        "government_has_flag": "政体标记",
        "has_dlc": "DLC",
        "culture": "文化",
        "faith": "信仰",
        "county": "伯爵领",
    }
    return mapping.get(key) or humanize_key(key)


def terrain_name(key: str, loc: Localization) -> str:
    value = loc.resolve(key)
    if value:
        return value
    return TERRAIN_FALLBACK.get(key, key)


def describe_predicate(entry: Entry, loc: Localization) -> str:
    key = entry.key
    if isinstance(entry.value, ScriptBlock):
        inner = trigger_groups(entry.value, "全部", loc)
        if len(inner) == 1 and inner[0]["mode"] == "全部":
            text = " / ".join(inner[0]["items"])
        else:
            text = "；".join(f"{group['mode']}：{' / '.join(group['items'])}" for group in inner)
        return f"{pretty_key(key)}：{text}"
    value = pretty_value(entry.value, loc)
    if key == "terrain":
        return f"地形 = {terrain_name(str(entry.value), loc)}"
    if key == "is_coastal":
        return "沿海" if str(entry.value) == "yes" else "非沿海"
    if key == "is_riverside":
        return "沿河" if str(entry.value) == "yes" else "非沿河"
    if key == "highest_held_title_tier":
        return f"最高头衔等级 {OP_SYMBOLS.get(entry.op, '=')} {value}"
    if entry.op and entry.op != "=":
        return f"{pretty_key(key)} {OP_SYMBOLS.get(entry.op, entry.op)} {value}"
    return f"{pretty_key(key)} = {value}"


def trigger_groups(block: ScriptBlock, mode: str, loc: Localization):
    entries = block.entries
    if len(entries) == 1 and entries[0].key == "NOT" and isinstance(entries[0].value, ScriptBlock):
        inner = entries[0].value.entries
        if len(inner) == 1 and inner[0].key in ("OR", "AND") and isinstance(inner[0].value, ScriptBlock):
            sub_mode = "不满足任一" if inner[0].key == "OR" else "不满足全部"
            items = [describe_predicate(item, loc) for item in inner[0].value.entries]
            return [{"mode": sub_mode, "items": items}]
    groups = []
    simple = []
    for entry in entries:
        if entry.key in ("OR", "AND", "NOT") and isinstance(entry.value, ScriptBlock):
            if simple:
                groups.append({"mode": mode, "items": simple})
                simple = []
            sub_mode = {"OR": "任一", "AND": "全部", "NOT": "不满足"}[entry.key]
            groups.extend(trigger_groups(entry.value, sub_mode, loc))
        else:
            simple.append(describe_predicate(entry, loc))
    if simple:
        groups.append({"mode": mode, "items": simple})
    return groups


def pretty_block(block: ScriptBlock, depth: int = 0) -> str:
    lines = []
    for entry in block.entries:
        pad = "\t" * depth
        if isinstance(entry.value, ScriptBlock):
            lines.append(f"{pad}{entry.key} {{")
            lines.append(pretty_block(entry.value, depth + 1))
            lines.append(f"{pad}}}")
        elif entry.value is None:
            lines.append(f"{pad}{entry.key}")
        else:
            value = str(entry.value)
            if re.search(r"\s", value):
                value = '"' + value + '"'
            lines.append(f"{pad}{entry.key} {entry.op or '='} {value}")
    return "\n".join(lines)


def condition_payload(block: ScriptBlock, loc: Localization) -> dict:
    return {
        "groups": trigger_groups(block, "全部", loc),
        "code": pretty_block(block),
    }


def conditions_from(block: ScriptBlock, loc: Localization):
    result = []
    for key, label in CONDITION_LABELS.items():
        value = block.value(key)
        if isinstance(value, ScriptBlock):
            payload = condition_payload(value, loc)
            payload["key"] = key
            payload["label"] = label
            result.append(payload)
    return result


def find_modifier_value(block: ScriptBlock, key: str):
    for entry in block.entries:
        if entry.key.endswith("_modifier") and isinstance(entry.value, ScriptBlock):
            value = entry.value.value(key)
            if value is not None and not isinstance(value, ScriptBlock):
                return value
    return None


def collect_modifier_groups(block: ScriptBlock, loc: Localization):
    groups = []
    for entry in block.entries:
        if not (entry.key.endswith("_modifier") and isinstance(entry.value, ScriptBlock)):
            continue
        items = []
        for item in entry.value.entries:
            if isinstance(item.value, ScriptBlock):
                items.append({
                    "key": item.key,
                    "label": modifier_label(item.key, loc),
                    "value": inline_block(item.value, loc),
                    "sign": 0,
                    "cat": modifier_category(item.key),
                    "kind": "script",
                })
                continue
            if item.value is None:
                continue
            items.append({
                "key": item.key,
                "label": modifier_label(item.key, loc),
                "value": fmt_signed(item.value),
                "sign": numeric_sign(item.value),
                "cat": modifier_category(item.key),
                "kind": "value",
            })
        if items:
            groups.append({
                "scope": entry.key,
                "label": scope_label(entry.key),
                "items": items,
            })
    return groups


def ai_payload(block: ScriptBlock, loc: Localization):
    if not isinstance(block, ScriptBlock):
        return None
    base = block.value("base")
    rules = []
    for entry in block.entries:
        if entry.key == "base":
            continue
        if isinstance(entry.value, ScriptBlock):
            detail = inline_block(entry.value, loc)
        elif entry.value is None:
            detail = ""
        else:
            detail = pretty_value(entry.value, loc)
        rules.append({
            "key": entry.key,
            "label": AI_LABELS.get(entry.key) or entry.key.replace("ai_", "").replace("_", " "),
            "detail": detail,
        })
    return {"base": fmt_plain(base) if base is not None else "—", "rules": rules}


def extract_focus(text: str):
    items = []
    for line in text.splitlines():
        if "•" in line:
            item = line.split("•", 1)[1].strip()
            if item:
                items.append(item)
    return items


def make_stat(label: str, value, unit: str = "", kind: str = "") -> dict:
    return {"label": label, "value": str(value), "unit": unit, "kind": kind}


# ---------------------------------------------------------------------------
# 数据构建
# ---------------------------------------------------------------------------


def read_script(path: Path):
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return text, parse_script(text)


def line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def parse_buildings(mod_root: Path):
    buildings = {}
    order = []
    files = []
    for path in sorted((mod_root / "common" / "buildings").rglob("*.txt")):
        rel = path.relative_to(mod_root).as_posix()
        files.append(rel)
        text, root = read_script(path)
        for entry in root.entries:
            if not isinstance(entry.value, ScriptBlock):
                continue
            if entry.key in buildings:
                buildings[entry.key]["raw"] += "\n\n" + text[entry.start:entry.end]
                continue
            buildings[entry.key] = {
                "id": entry.key,
                "block": entry.value,
                "raw": text[entry.start:entry.end],
                "file": rel,
                "line": line_of(text, entry.start),
            }
            order.append(entry.key)
    return buildings, order, files


def parse_districts(mod_root: Path):
    districts = []
    files = []
    for path in sorted((mod_root / "common" / "districts").rglob("*.txt")):
        rel = path.relative_to(mod_root).as_posix()
        files.append(rel)
        text, root = read_script(path)
        for entry in root.entries:
            if not isinstance(entry.value, ScriptBlock):
                continue
            block = entry.value
            pool_block = block.value("buildings")
            pool = pool_block.words() if isinstance(pool_block, ScriptBlock) else []
            backgrounds = []
            for item in block.entries:
                if item.key == "background" and isinstance(item.value, ScriptBlock):
                    reference = item.value.value("reference")
                    if reference:
                        backgrounds.append(reference)
            districts.append({
                "id": entry.key,
                "key": entry.key,
                "block": block,
                "pool": pool,
                "primary": block.value("primary_building") or "",
                "backgrounds": backgrounds,
                "raw": text[entry.start:entry.end],
                "file": rel,
                "line": line_of(text, entry.start),
            })
    return districts, files


def build_chains(buildings, order, warnings):
    next_of = {}
    for bid in order:
        value = buildings[bid]["block"].value("next_building")
        next_of[bid] = value if isinstance(value, str) else None

    incoming = {}
    for bid in order:
        nxt = next_of.get(bid)
        if nxt in buildings:
            incoming.setdefault(nxt, []).append(bid)

    heads = [bid for bid in order if bid not in incoming]
    visited = set()
    chains = []
    for head in heads + list(order):
        if head in visited or head not in buildings:
            continue
        levels = []
        cursor = head
        while cursor and cursor in buildings and cursor not in visited:
            visited.add(cursor)
            levels.append(cursor)
            cursor = next_of.get(cursor)
        if not levels:
            continue
        chains.append({
            "head": head,
            "buildingIds": levels,
            "isCycle": bool(cursor and cursor == head),
        })
    missing = [bid for bid in order if bid not in visited]
    if missing:
        warnings.append(f"有 {len(missing)} 座建筑未进入任何建筑链：{', '.join(missing[:5])}")
    for chain in chains:
        if chain["isCycle"]:
            warnings.append(f"建筑链 {chain['head']} 存在循环 next_building")
    return chains


def build_level(building, ordinal: int, loc: Localization, warnings) -> dict:
    block: ScriptBlock = building["block"]
    key = building["id"]
    name = loc.name(key, key)
    if name == key:
        warnings.append(f"建筑缺少本地化名称：{key}")
    desc = loc.name(key + "_desc", "")

    cost_gold = block.value("cost_gold")
    cost_block = block.value("cost")
    if isinstance(cost_block, ScriptBlock):
        cost_value = "脚本定义"
        cost_kind = "gold"
    elif cost_gold is not None:
        cost_value = fmt_plain(cost_gold)
        cost_kind = "gold"
    else:
        cost_value = "—"
        cost_kind = "gold"

    time_value = block.value("construction_time")
    requirement = block.value("district_level_requirement")
    levy = block.value("levy")
    garrison = block.value("max_garrison")
    reinforcement = block.value("garrison_reinforcement_factor")
    slots = find_modifier_value(block, "building_slots_for_host_district")
    fort = find_modifier_value(block, "fort_level")
    extra_fort = find_modifier_value(block, "additional_fort_level")

    stats = [
        make_stat("建造花费", cost_value, "金" if cost_value not in ("—", "脚本定义") else "", cost_kind),
        make_stat("建造工期", fmt_plain(time_value) if time_value is not None else "—", "天", "time"),
        make_stat("区划等级要求", fmt_plain(requirement) if requirement is not None else "不限",
                  "级" if requirement is not None else "", "level"),
    ]
    if levy is not None:
        stats.append(make_stat("征召兵", fmt_plain(levy), "", "levy"))
    if garrison is not None:
        stats.append(make_stat("最大守军", fmt_plain(garrison), "", "garrison"))
    if reinforcement is not None:
        stats.append(make_stat("守军补充", fmt_signed(reinforcement), "", "garrison"))
    if slots is not None:
        stats.append(make_stat("建筑槽", fmt_plain(slots), "个", "slots"))
    if fort is not None:
        stats.append(make_stat("城防等级", fmt_plain(fort), "级", "fort"))
    if extra_fort is not None:
        stats.append(make_stat("额外城防", fmt_signed(extra_fort), "级", "fort"))

    flags = [str(value) for value in block.values("flag") if value]
    meta = []
    type_icon = block.value("type_icon")
    if type_icon:
        meta.append({"label": "类型图标", "value": str(type_icon)})
    effect_desc = block.value("effect_desc")
    if effect_desc:
        resolved = loc.resolve(str(effect_desc))
        meta.append({"label": "效果说明", "value": resolved or str(effect_desc)})
    if block.value("show_disabled") == "yes":
        meta.append({"label": "条件不满足时", "value": "仍在建造列表中显示"})
    if block.value("is_graphical_background") == "yes":
        meta.append({"label": "图形背景", "value": "是"})
    if flags:
        meta.append({"label": "标记", "value": "、".join(flags)})
    if isinstance(cost_block, ScriptBlock):
        meta.append({"label": "cost 原始定义", "value": inline_block(cost_block, loc)})
    meta.append({"label": "来源", "value": f"{building['file']}:{building['line']}"})

    next_id = block.value("next_building")
    next_id = next_id if isinstance(next_id, str) else None
    next_name = loc.name(next_id, next_id) if next_id else ""

    extras = []
    for entry in block.entries:
        if entry.key in LEVEL_KNOWN_FIELDS:
            continue
        if entry.key.endswith("_modifier") and isinstance(entry.value, ScriptBlock):
            continue
        if isinstance(entry.value, ScriptBlock):
            value = inline_block(entry.value, loc)
        elif entry.value is None:
            value = ""
        else:
            value = pretty_value(entry.value, loc)
        extras.append({"key": entry.key, "label": humanize_key(entry.key), "value": value})

    return {
        "key": key,
        "name": name,
        "shortName": re.sub(r"\s+(VIII|VII|VI|V|IV|III|II|I)$", "", name) or name,
        "desc": desc,
        "ordinal": ordinal,
        "roman": ROMANS[ordinal - 1] if ordinal <= len(ROMANS) else str(ordinal),
        "stats": stats,
        "tags": [tag for tag in (
            "图形背景" if block.value("is_graphical_background") == "yes" else "",
            "条件不满足时显示" if block.value("show_disabled") == "yes" else "",
        ) if tag],
        "modifierGroups": collect_modifier_groups(block, loc),
        "conditions": conditions_from(block, loc),
        "ai": ai_payload(block.value("ai_value"), loc),
        "meta": meta,
        "extras": extras,
        "next": {"id": next_id, "name": next_name},
        "source": f"{building['file']}:{building['line']}",
        "raw": building["raw"],
    }


def build_chain(chain, buildings, loc: Localization, warnings) -> dict:
    levels = [build_level(buildings[bid], index + 1, loc, warnings)
              for index, bid in enumerate(chain["buildingIds"])]
    head = chain["head"]
    name = loc.name("building_type_" + head, "")
    if not name:
        name = levels[0]["name"] if levels else head
        if name == head:
            warnings.append(f"建筑链缺少本地化链名：building_type_{head}")
    desc = loc.name("building_type_" + head + "_desc", "")
    if not desc:
        base = re.sub(r"_(b|c|d)$", "_a", head)
        if base == head:
            base = re.sub(r"_0[2-9]$", "_01", head)
        if base != head:
            desc = loc.name("building_type_" + base + "_desc", "")
    return {
        "key": head,
        "name": name,
        "desc": desc,
        "levels": levels,
        "raw": "\n\n".join(level["raw"] for level in levels),
        "primary": False,
        "district": None,
    }


def build_district(raw_district, chains, chain_by_head, chain_of, loc: Localization, warnings) -> dict:
    block: ScriptBlock = raw_district["block"]
    key = raw_district["key"]
    name = loc.name(key, "")
    if not name:
        name = key
        warnings.append(f"区划缺少本地化名称：{key}")
    desc = loc.name(key + "_desc", "")
    flavor = loc.name(key + "_desc_flavor", "")
    focus = extract_focus(desc)
    district_type = block.value("type") or "regular"
    color = block.value("color") or ""
    accent, soft = DISTRICT_COLORS.get(color) or TYPE_COLORS.get(district_type) or TYPE_COLORS["unassigned"]

    chain_ids = []
    seen_chains = set()
    non_head = []
    candidates = ([raw_district["primary"]] if raw_district["primary"] else []) + raw_district["pool"]
    for bid in candidates:
        if not bid:
            continue
        index = chain_by_head.get(bid)
        if index is None:
            index = chain_of.get(bid)
            if index is None:
                warnings.append(f"区划 {key} 引用了不存在的建筑：{bid}")
                continue
            non_head.append(bid)
        if index in seen_chains:
            continue
        seen_chains.add(index)
        chain_ids.append(index)

    if non_head:
        warnings.append(f"区划 {key} 的建筑池列出了 {len(non_head)} 个非链首等级，已按建筑链去重")

    if not chain_ids:
        warnings.append(f"区划 {key} 没有关联任何建筑链")

    conditions = conditions_from(block, loc)
    extras = []
    for entry in block.entries:
        if entry.key in DISTRICT_KNOWN_FIELDS:
            continue
        if isinstance(entry.value, ScriptBlock):
            value = inline_block(entry.value, loc)
        elif entry.value is None:
            value = ""
        else:
            value = pretty_value(entry.value, loc)
        extras.append({"key": entry.key, "label": humanize_key(entry.key), "value": value})

    meta = [
        {"label": "类型", "value": f"{DISTRICT_TYPE_LABELS.get(district_type, district_type)}（{district_type}）"},
        {"label": "色彩", "value": f"{DISTRICT_COLOR_LABELS.get(color, color or '未指定')}（{color or '—'}）"},
        {"label": "可替换", "value": "是" if block.value("can_be_replaced") == "yes" else "否"},
        {"label": "显示禁用", "value": "是" if block.value("show_disabled") == "yes" else "否"},
    ]
    if raw_district["backgrounds"]:
        meta.append({"label": "背景图", "value": raw_district["backgrounds"][0]})

    primary_chain = chain_by_head.get(raw_district["primary"])
    if primary_chain is None and raw_district["primary"]:
        primary_chain = chain_of.get(raw_district["primary"])
    primary_name = chains[primary_chain]["name"] if primary_chain is not None else "—"

    level_count = sum(len(chains[index]["levels"]) for index in chain_ids)
    max_levels = max((len(chains[index]["levels"]) for index in chain_ids), default=0)

    return {
        "key": key,
        "name": name,
        "desc": desc,
        "flavor": flavor,
        "focus": focus,
        "type": district_type,
        "typeLabel": DISTRICT_TYPE_LABELS.get(district_type, district_type),
        "color": color,
        "colorLabel": DISTRICT_COLOR_LABELS.get(color, color or "未指定"),
        "accent": accent,
        "soft": soft,
        "primary": raw_district["primary"],
        "primaryChain": primary_chain,
        "primaryName": primary_name,
        "chainIds": chain_ids,
        "chainCount": len(chain_ids),
        "levelCount": level_count,
        "poolCount": len(raw_district["pool"]),
        "maxLevels": max_levels,
        "conditions": conditions,
        "meta": meta,
        "extras": extras,
        "background": raw_district["backgrounds"][0] if raw_district["backgrounds"] else "",
        "source": f"{raw_district['file']}:{raw_district['line']}",
        "raw": raw_district["raw"],
    }


def build_payload(mod_root: Path, game_loc: Path | None) -> dict:
    warnings = []
    loc = load_localization(mod_root, game_loc)

    buildings, building_order, building_files = parse_buildings(mod_root)
    district_raw_list, district_files = parse_districts(mod_root)
    if not buildings:
        raise SystemExit(f"未在 {mod_root / 'common' / 'buildings'} 找到任何建筑定义")
    if not district_raw_list:
        warnings.append("未找到 common/districts 区划定义，所有建筑将归入“未归属”页")

    raw_chains = build_chains(buildings, building_order, warnings)
    chains = [build_chain(chain, buildings, loc, warnings) for chain in raw_chains]
    chain_by_head = {chain["key"]: index for index, chain in enumerate(chains)}
    chain_of = {}
    for index, chain in enumerate(chains):
        for level in chain["levels"]:
            chain_of[level["key"]] = index

    districts = [build_district(raw, chains, chain_by_head, chain_of, loc, warnings)
                 for raw in district_raw_list]

    claimed = {}
    for district_index, district in enumerate(districts):
        for index in district["chainIds"]:
            if index in claimed and claimed[index] != district_index:
                warnings.append(f"建筑链 {chains[index]['key']} 被多个区划引用")
            claimed[index] = district_index
            chains[index]["district"] = district_index
            if index == district["primaryChain"]:
                chains[index]["primary"] = True
    assigned = set(claimed)

    unassigned = [index for index in range(len(chains)) if index not in assigned]
    if unassigned:
        for index in unassigned:
            chains[index]["district"] = len(districts)
        districts.append({
            "key": "__unassigned",
            "name": "未归入区划",
            "desc": "这些建筑链已在 common/buildings 中定义，但没有被任何区划的建筑池引用。",
            "flavor": "可能是预留内容，也可能是区划文件遗漏。保留在此以便核对，避免任何建筑信息被隐藏。",
            "focus": [],
            "type": "unassigned",
            "typeLabel": "未归属",
            "color": "",
            "colorLabel": "未指定",
            "accent": TYPE_COLORS["unassigned"][0],
            "soft": TYPE_COLORS["unassigned"][1],
            "primary": "",
            "primaryChain": None,
            "primaryName": "—",
            "chainIds": unassigned,
            "chainCount": len(unassigned),
            "levelCount": sum(len(chains[i]["levels"]) for i in unassigned),
            "poolCount": 0,
            "maxLevels": max((len(chains[i]["levels"]) for i in unassigned), default=0),
            "conditions": [],
            "meta": [],
            "extras": [],
            "background": "",
            "source": "自动汇总",
            "raw": "",
        })

    for chain in chains:
        chain["source"] = chain["levels"][0]["source"] if chain["levels"] else ""

    level_total = sum(len(chain["levels"]) for chain in chains)
    return {
        "meta": {
            "mod": mod_root.name,
            "modRoot": str(mod_root),
            "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "token": str(int(time.time() * 1000)),
            "stats": {
                "districts": len(districts),
                "chains": len(chains),
                "levels": level_total,
                "buildings": len(buildings),
                "files": len(building_files) + len(district_files),
            },
            "files": building_files + district_files,
            "warnings": warnings,
        },
        "palette": {
            "categories": CATEGORY_COLORS,
            "districtTypes": {key: list(value) for key, value in TYPE_COLORS.items()},
        },
        "districts": districts,
        "chains": chains,
    }


# ---------------------------------------------------------------------------
# 页面
# ---------------------------------------------------------------------------

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>营造图鉴 · TAGA 建筑总览</title>
<style>
:root{
  --bg:#e8edf4;
  --surface:#eef2f8;
  --text:#26313f;
  --muted:#6b7a8d;
  --faint:#8b98a9;
  --line:rgba(120,140,165,.16);
  --shadow-dark:rgba(163,177,198,.55);
  --shadow-light:rgba(255,255,255,.95);
  --accent:#4a6cf7;
  --soft:rgba(74,108,247,.14);
  --radius:30px;
  --serif:"Noto Serif SC","Source Han Serif SC","Songti SC","STSong","SimSun",serif;
  --sans:"Inter","Segoe UI","Noto Sans SC","PingFang SC","Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif;
  --mono:"JetBrains Mono","Cascadia Code","Consolas","SFMono-Regular",monospace;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0;min-height:100vh;color:var(--text);font-family:var(--sans);
  background:
    radial-gradient(900px 620px at 10% -8%, #fbfdff 0%, rgba(251,253,255,0) 62%),
    radial-gradient(760px 520px at 94% 106%, #dce5f2 0%, rgba(220,229,242,0) 58%),
    var(--bg);
  -webkit-font-smoothing:antialiased;
  text-rendering:optimizeLegibility;
}
button{font-family:inherit}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.topbar{
  position:sticky;top:0;z-index:40;display:flex;align-items:center;gap:20px;
  padding:12px clamp(16px,3vw,38px);
  background:linear-gradient(180deg,rgba(238,242,248,.94),rgba(238,242,248,.74));
  backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px);
  border-bottom:1px solid rgba(255,255,255,.6);
}
.brand{display:flex;align-items:center;gap:12px;cursor:pointer;user-select:none;flex:0 0 auto}
.brand-mark{
  width:46px;height:46px;border-radius:15px;display:grid;place-items:center;
  font-family:var(--serif);font-size:24px;font-weight:700;color:var(--accent);
  background:linear-gradient(145deg,#f9fcff,#e0e7f0);
  box-shadow:6px 6px 15px var(--shadow-dark),-6px -6px 15px var(--shadow-light);
}
.brand-text h1{margin:0;font-size:16px;letter-spacing:.18em;font-weight:700}
.brand-text p{margin:3px 0 0;font-size:9.5px;letter-spacing:.2em;color:var(--faint);text-transform:uppercase}
.top-stats{display:flex;align-items:center;gap:7px;margin-left:auto;flex-wrap:wrap;justify-content:flex-end}
.stat-pill{
  display:inline-flex;align-items:baseline;gap:5px;padding:7px 11px;border-radius:999px;
  font-size:10px;color:var(--faint);white-space:nowrap;
  background:linear-gradient(145deg,#e7ecf4,#f9fcff);
  box-shadow:inset 3px 3px 7px rgba(163,177,198,.32),inset -3px -3px 7px rgba(255,255,255,.9);
}
.stat-pill b{font-family:var(--mono);font-size:12px;color:var(--text);font-weight:600}
.search-wrap{position:relative;width:min(304px,30vw);flex:0 0 auto}
#search{
  width:100%;border:0;outline:0;padding:11px 16px;border-radius:999px;
  background:linear-gradient(145deg,#e5eaf2,#fafcff);
  box-shadow:inset 4px 4px 9px rgba(163,177,198,.4),inset -4px -4px 9px rgba(255,255,255,.92);
  font-family:var(--sans);font-size:12px;color:var(--text);
}
#search::placeholder{color:var(--faint)}
.search-results{
  position:absolute;top:calc(100% + 8px);right:0;width:378px;max-width:min(84vw,378px);
  padding:6px;border-radius:16px;background:#f1f5fa;
  box-shadow:10px 12px 30px rgba(120,140,165,.28),inset 0 0 0 1px rgba(255,255,255,.8);
  z-index:60;max-height:380px;overflow:auto;
}
.result{display:block;width:100%;text-align:left;border:0;background:none;padding:9px 11px;border-radius:10px;cursor:pointer}
.result:hover,.result:focus-visible{background:rgba(255,255,255,.7)}
.result b{display:block;font-size:12.5px;color:var(--text);font-weight:600;line-height:1.4}
.result span{display:block;margin-top:2px;font-size:10px;color:var(--faint);font-family:var(--mono)}
.search-empty{padding:12px;font-size:11px;color:var(--faint)}
.stage{max-width:1160px;margin:0 auto;padding:28px clamp(20px,8vw,108px) 64px}
.stage.detail{padding-top:22px}
.card{
  position:relative;background:linear-gradient(145deg,#f8fbff 0%,#e7ecf4 100%);
  border-radius:var(--radius);
  box-shadow:24px 24px 60px var(--shadow-dark),-24px -24px 60px var(--shadow-light);
  animation:rise .34s cubic-bezier(.2,.8,.2,1) both;
}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
.district-card{padding:40px clamp(26px,4vw,52px) 34px;overflow:hidden;cursor:pointer;transition:transform .26s cubic-bezier(.2,.8,.2,1),box-shadow .26s}
.district-card:hover{transform:translateY(-4px);box-shadow:28px 30px 70px var(--shadow-dark),-24px -24px 60px var(--shadow-light)}
.district-card:active{transform:translateY(-1px)}
.district-stripe{position:absolute;left:0;top:0;bottom:0;width:8px;background:linear-gradient(180deg,var(--accent),rgba(255,255,255,0) 88%)}
.district-watermark{
  position:absolute;right:6px;top:-52px;font-family:var(--serif);font-weight:700;
  font-size:clamp(170px,23vw,270px);line-height:1;color:var(--accent);opacity:.055;
  pointer-events:none;user-select:none;
}
.district-head{display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:relative}
.type-badge{padding:6px 12px;border-radius:999px;font-size:11.5px;font-weight:600;letter-spacing:.08em;color:var(--accent);background:var(--soft)}
.key-chip{font-family:var(--mono);font-size:10.5px;color:var(--faint)}
.district-index{margin-left:auto;font-family:var(--mono);font-size:11px;letter-spacing:.12em;color:var(--faint)}
.district-name{font-family:var(--serif);font-size:clamp(36px,5vw,54px);line-height:1.08;letter-spacing:.08em;margin:16px 0 12px;position:relative}
.district-flavor{position:relative;max-width:68ch;margin:0;color:var(--muted);font-size:14px;line-height:1.98;text-align:justify}
.focus-row{display:flex;flex-wrap:wrap;gap:7px;margin-top:18px;position:relative}
.focus-chip{
  display:inline-flex;align-items:center;gap:7px;padding:6px 11px;border-radius:999px;
  font-size:11px;color:var(--muted);background:rgba(255,255,255,.52);
  box-shadow:inset 2px 2px 5px rgba(163,177,198,.2),inset -2px -2px 5px rgba(255,255,255,.78);
}
.focus-chip i{width:5px;height:5px;border-radius:50%;background:var(--accent);opacity:.78}
.district-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:11px;margin-top:24px;position:relative}
.stat{
  background:linear-gradient(145deg,#e6ebf3,#f9fcff);border-radius:18px;padding:14px 16px;
  box-shadow:inset 4px 4px 9px rgba(163,177,198,.38),inset -4px -4px 9px rgba(255,255,255,.92);
  min-width:0;
}
.stat-k{font-size:10.5px;letter-spacing:.09em;color:var(--faint);white-space:nowrap}
.stat-v{font-family:var(--serif);font-size:24px;font-weight:700;line-height:1.15;margin-top:4px;word-break:break-word}
.stat-v span{font-family:var(--sans);font-size:10.5px;font-weight:500;color:var(--faint);margin-left:3px}
.stat[data-kind="gold"] .stat-v{color:#a86b12}
.stat[data-kind="time"] .stat-v{color:#3f74d8}
.stat[data-kind="level"] .stat-v{color:#7c5cd6}
.stat[data-kind="levy"] .stat-v{color:#b8453f}
.stat[data-kind="garrison"] .stat-v{color:#8a5a3b}
.stat[data-kind="slots"] .stat-v{color:#2f8f6b}
.stat[data-kind="fort"] .stat-v{color:#6b5b95}
.primary-line{display:flex;align-items:center;gap:9px;margin-top:15px;font-size:12.5px;color:var(--faint);position:relative;flex-wrap:wrap}
.primary-line b{color:var(--text);font-weight:600}
.cloud-title{font-size:10.5px;letter-spacing:.14em;color:var(--faint);margin-top:19px;position:relative}
.cloud{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px;position:relative}
.cloud-chip{
  border:0;cursor:pointer;display:inline-flex;align-items:center;gap:6px;padding:6px 10px;border-radius:10px;
  background:rgba(255,255,255,.44);box-shadow:inset 1px 1px 4px rgba(163,177,198,.2),inset -1px -1px 4px rgba(255,255,255,.72);
  font-size:11px;color:var(--muted);transition:background .16s,color .16s,transform .16s;
}
.cloud-chip:hover{color:var(--accent);background:var(--soft);transform:translateY(-1px)}
.cloud-chip em{font-style:normal;font-family:var(--mono);font-size:9.5px;color:var(--faint)}
.cloud-chip .crown{font-style:normal;font-size:8.5px;line-height:1;color:var(--accent);border:1px solid var(--soft);border-radius:4px;padding:1px 3px}
.req-box{
  margin-top:18px;padding:14px 16px;border-radius:16px;position:relative;
  background:rgba(255,255,255,.38);
  box-shadow:inset 2px 2px 6px rgba(163,177,198,.25),inset -2px -2px 6px rgba(255,255,255,.78);
}
.req-title{font-size:10.5px;letter-spacing:.13em;color:var(--faint);margin-bottom:9px}
.meta-line{display:flex;flex-wrap:wrap;gap:7px 18px;margin-top:17px;font-size:11px;color:var(--faint);position:relative}
.meta-line span{display:inline-flex;gap:6px;align-items:baseline;max-width:100%;word-break:break-all}
.meta-line b{color:var(--muted);font-weight:600;white-space:nowrap}
.district-foot{display:flex;align-items:center;justify-content:space-between;gap:14px;margin-top:22px;flex-wrap:wrap;position:relative}
.source{font-family:var(--mono);font-size:10px;color:var(--faint);word-break:break-all}
.enter-btn{
  border:0;cursor:pointer;padding:13px 22px;border-radius:15px;font-size:13px;font-weight:600;color:var(--accent);
  background:var(--soft);
  box-shadow:5px 5px 13px rgba(163,177,198,.42),-5px -5px 13px rgba(255,255,255,.92),inset 0 0 0 1px rgba(255,255,255,.35);
  transition:transform .2s,box-shadow .2s;
}
.enter-btn:hover{transform:translateY(-2px)}
.enter-btn:active{box-shadow:inset 4px 4px 9px rgba(163,177,198,.5),inset -4px -4px 9px rgba(255,255,255,.82)}
.nav-arrow{
  position:fixed;top:50%;z-index:50;width:62px;height:62px;border:0;border-radius:50%;display:grid;place-items:center;
  color:var(--muted);cursor:pointer;background:linear-gradient(145deg,#f8fbff,#e0e6ef);
  box-shadow:10px 10px 26px rgba(163,177,198,.55),-10px -10px 26px rgba(255,255,255,.96);
  transition:transform .2s,color .2s,box-shadow .2s;
}
.nav-arrow.left{left:26px;transform:translateY(-50%)}
.nav-arrow.right{right:26px;transform:translateY(-50%)}
.nav-arrow:hover{color:var(--accent);transform:translateY(-50%) scale(1.06)}
.nav-arrow:active{box-shadow:inset 6px 6px 14px rgba(163,177,198,.55),inset -6px -6px 14px rgba(255,255,255,.88)}
.nav-arrow svg{width:23px;height:23px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.deck-foot{display:flex;align-items:center;gap:10px;margin-top:18px;flex-wrap:wrap}
.deck-count{font-family:var(--mono);font-size:10.5px;color:var(--faint);white-space:nowrap;letter-spacing:.04em}
.deck-dots{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.deck-dot{
  width:8px;height:8px;padding:0;border:0;border-radius:50%;cursor:pointer;background:#c3cedd;
  box-shadow:inset 1px 1px 2px rgba(120,140,165,.35);transition:background .2s,box-shadow .2s,transform .2s;
}
.deck-dot:hover{transform:scale(1.22)}
.deck-dot.active{background:var(--accent);box-shadow:0 0 0 4px var(--soft)}
.deck-hint{font-size:10px;color:var(--faint);margin-left:auto;white-space:nowrap}
.detail-head{display:flex;align-items:center;gap:12px;margin-bottom:14px;flex-wrap:wrap}
.back-btn{
  border:0;cursor:pointer;display:inline-flex;align-items:center;gap:7px;padding:10px 16px;border-radius:13px;
  background:linear-gradient(145deg,#f8fbff,#e1e7f0);
  box-shadow:6px 6px 15px rgba(163,177,198,.45),-6px -6px 15px rgba(255,255,255,.92);
  font-size:12px;color:var(--muted);transition:transform .2s,color .2s;
}
.back-btn:hover{color:var(--accent);transform:translateX(-2px)}
.crumb{display:flex;align-items:center;gap:8px;font-size:11.5px;color:var(--muted);min-width:0}
.crumb .sep{color:var(--faint)}
.crumb .here{color:var(--text);font-weight:600}
.accent-dot{width:8px;height:8px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 4px var(--soft);flex:0 0 auto}
.detail-count{margin-left:auto;font-family:var(--mono);font-size:10.5px;color:var(--faint);white-space:nowrap}
.chain-card{padding:34px clamp(22px,4vw,46px) 28px;overflow:hidden}
.chain-card::before{content:"";position:absolute;left:0;right:0;top:0;height:6px;background:linear-gradient(90deg,var(--accent),rgba(255,255,255,0) 72%);opacity:.58}
.chain-head{display:flex;align-items:flex-start;gap:18px}
.chain-kicker{font-family:var(--mono);font-size:10.5px;letter-spacing:.1em;color:var(--faint)}
.chain-title{font-family:var(--serif);font-size:clamp(28px,4vw,40px);letter-spacing:.05em;margin:7px 0 0;line-height:1.15}
.chain-desc{margin:10px 0 0;color:var(--muted);font-size:13.5px;line-height:1.92;max-width:76ch;text-align:justify}
.chain-badge{
  margin-left:auto;flex:0 0 auto;min-width:72px;height:72px;padding:0 8px;border-radius:21px;
  display:flex;flex-direction:column;align-items:center;justify-content:center;
  color:var(--accent);background:var(--soft);
  box-shadow:inset 3px 3px 8px rgba(163,177,198,.32),inset -3px -3px 8px rgba(255,255,255,.72);
}
.chain-badge b{font-family:var(--serif);font-size:27px;line-height:1}
.chain-badge span{font-size:9px;letter-spacing:.14em;color:var(--muted);margin-top:3px}
.lv-tabs{display:flex;gap:9px;overflow-x:auto;padding:18px 2px 6px;scrollbar-width:thin}
.lv-tab{
  flex:0 0 auto;border:0;cursor:pointer;display:flex;align-items:center;gap:9px;padding:10px 15px;border-radius:14px;
  background:linear-gradient(145deg,#e8edf5,#f9fcff);
  box-shadow:5px 5px 12px rgba(163,177,198,.38),-5px -5px 12px rgba(255,255,255,.92);
  color:var(--muted);font-size:12px;transition:.2s;
}
.lv-tab .lv-idx{font-family:var(--mono);font-size:9.5px;letter-spacing:.08em;color:var(--faint)}
.lv-tab:hover{color:var(--accent);transform:translateY(-1px)}
.lv-tab.active{color:var(--accent);background:var(--soft);box-shadow:inset 4px 4px 9px rgba(163,177,198,.45),inset -4px -4px 9px rgba(255,255,255,.85)}
.lv-tab.active .lv-idx{color:var(--accent)}
.tag-row{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.mini-tag{font-size:10px;padding:4px 9px;border-radius:999px;background:rgba(255,255,255,.5);color:var(--muted);box-shadow:inset 1px 1px 3px rgba(163,177,198,.28),inset -1px -1px 3px rgba(255,255,255,.8)}
.lv-head{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;margin-top:16px}
.lv-title{font-family:var(--serif);font-size:22px;font-weight:700;letter-spacing:.05em;margin:0}
.lv-key{font-family:var(--mono);font-size:10.5px;color:var(--faint)}
.lv-desc{margin:8px 0 0;color:var(--muted);font-size:13px;line-height:1.88;max-width:82ch;text-align:justify}
.stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:9px;margin-top:18px}
.columns{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:15px;margin-top:18px;align-items:start}
.panel{
  background:linear-gradient(145deg,#e8edf5,#f8fbff);border-radius:20px;padding:17px 18px 15px;
  box-shadow:inset 4px 4px 10px rgba(163,177,198,.3),inset -4px -4px 10px rgba(255,255,255,.88);
}
.panel h3{margin:0 0 12px;font-size:11px;letter-spacing:.14em;color:var(--faint);font-weight:600;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.panel h3 .count{font-family:var(--mono);font-size:9.5px;letter-spacing:0;padding:2px 7px;border-radius:999px;background:rgba(255,255,255,.65);color:var(--muted)}
.mod-group + .mod-group{margin-top:14px}
.mod-scope{font-size:11.5px;font-weight:600;color:var(--muted);margin-bottom:7px;display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.mod-scope::before{content:"";width:4px;height:11px;border-radius:2px;background:var(--accent);opacity:.5}
.scope-key{font-family:var(--mono);font-size:9px;font-weight:400;color:var(--faint);letter-spacing:0}
.mod-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(206px,1fr));gap:6px}
.mod{
  display:flex;align-items:center;gap:8px;padding:8px 10px;border-radius:10px;
  background:rgba(255,255,255,.42);box-shadow:inset 2px 2px 5px rgba(163,177,198,.22),inset -2px -2px 5px rgba(255,255,255,.72);
  font-size:11.5px;line-height:1.35;min-width:0;
}
.mod .dot{flex:0 0 auto;width:7px;height:7px;border-radius:50%;background:var(--c,#7a8798);box-shadow:0 0 0 3px rgba(255,255,255,.35)}
.mod-name{flex:1;min-width:0;color:var(--muted)}
.mod-val{font-family:var(--mono);font-size:11px;font-weight:600;color:var(--faint);white-space:nowrap}
.mod-val.pos{color:#1f8a5f}
.mod-val.neg{color:#bf4a44}
.cond-block + .cond-block{margin-top:12px;padding-top:12px;border-top:1px dashed var(--line)}
.cond-title{font-size:11px;font-weight:600;color:var(--muted);margin-bottom:7px}
.cond-group{display:flex;gap:8px;align-items:flex-start;margin-top:6px}
.cond-mode{flex:0 0 auto;font-size:9.5px;padding:3px 8px;border-radius:999px;background:var(--soft);color:var(--accent);font-weight:600;white-space:nowrap}
.cond-items{display:flex;flex-wrap:wrap;gap:5px;min-width:0}
.cond-item{font-size:10.5px;padding:4px 8px;border-radius:8px;background:rgba(255,255,255,.52);color:var(--muted);box-shadow:inset 1px 1px 3px rgba(163,177,198,.24),inset -1px -1px 3px rgba(255,255,255,.78)}
.ai-base{display:flex;align-items:baseline;gap:8px;padding:10px 12px;border-radius:12px;background:rgba(255,255,255,.42);margin-bottom:9px}
.ai-base span{font-size:10.5px;color:var(--faint)}
.ai-base b{font-family:var(--mono);font-size:18px;color:var(--accent);font-weight:600}
.ai-rules{display:flex;flex-wrap:wrap;gap:5px}
.ai-chip{font-size:10px;padding:5px 8px;border-radius:8px;background:rgba(255,255,255,.46);color:var(--muted);box-shadow:inset 1px 1px 3px rgba(163,177,198,.2),inset -1px -1px 3px rgba(255,255,255,.72)}
.ai-chip em{font-style:normal;font-family:var(--mono);font-size:9.5px;color:var(--faint);margin-left:5px}
.meta-list{margin:0;display:grid;gap:7px}
.meta-list div{display:grid;grid-template-columns:76px minmax(0,1fr);gap:8px;font-size:11px}
.meta-list dt{color:var(--faint)}
.meta-list dd{margin:0;color:var(--muted);font-family:var(--mono);font-size:10px;line-height:1.55;word-break:break-all}
.extra-title{font-size:10.5px;letter-spacing:.12em;color:var(--faint);margin:14px 0 7px}
.extra-list{display:grid;gap:5px}
.extra{display:flex;gap:8px;font-size:10.5px;min-width:0}
.extra b{flex:0 0 auto;color:var(--faint);font-weight:500;font-family:var(--mono)}
.extra span{color:var(--muted);word-break:break-all}
.fold{
  margin-top:14px;border-radius:16px;overflow:hidden;background:rgba(255,255,255,.28);
  box-shadow:inset 2px 2px 6px rgba(163,177,198,.2),inset -2px -2px 6px rgba(255,255,255,.72);
}
.fold summary{
  cursor:pointer;padding:13px 16px;font-size:11.5px;font-weight:600;color:var(--muted);
  list-style:none;display:flex;align-items:center;gap:8px;user-select:none;
}
.fold summary::-webkit-details-marker{display:none}
.fold summary::before{content:"+";font-family:var(--mono);color:var(--accent);width:12px}
.fold[open] summary::before{content:"−"}
.fold-body{padding:0 14px 14px;overflow-x:auto}
.matrix{width:100%;border-collapse:collapse;font-size:11px;min-width:540px}
.matrix th{
  position:sticky;top:0;background:#e8edf5;font-weight:600;color:var(--faint);text-align:left;
  padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap;font-size:10.5px;
}
.matrix th:not(:first-child){text-align:right}
.matrix th button{border:0;background:none;font:inherit;color:inherit;cursor:pointer;padding:0}
.matrix th button:hover{color:var(--accent)}
.matrix td{padding:7px 10px;border-bottom:1px solid rgba(120,140,165,.08);color:var(--muted);vertical-align:middle}
.matrix td:not(:first-child){text-align:right;font-family:var(--mono);font-size:10.5px;font-variant-numeric:tabular-nums;white-space:nowrap}
.matrix td.pos{color:#1f8a5f}
.matrix td.neg{color:#bf4a44}
.row-name{display:flex;align-items:center;gap:6px;min-width:0}
.row-name .dot{width:6px;height:6px;border-radius:50%;background:var(--c,#7a8798);flex:0 0 auto}
.row-name small{color:var(--faint);font-weight:400;font-size:9.5px;font-family:var(--mono)}
pre.raw-code{
  margin:0;padding:14px 15px;border-radius:12px;background:#e2e8f1;color:#34404f;
  font-family:var(--mono);font-size:10.5px;line-height:1.68;max-height:330px;overflow:auto;
  box-shadow:inset 3px 3px 8px rgba(163,177,198,.4),inset -3px -3px 8px rgba(255,255,255,.78);
}
.thumbs-head{font-size:10.5px;letter-spacing:.13em;color:var(--faint);margin:18px 2px 0}
.detail-hint{font-size:10px;color:var(--faint);margin:6px 4px 0;line-height:1.6}
.thumbs{display:flex;gap:8px;overflow-x:auto;padding:9px 4px 6px;scrollbar-width:thin}
.thumb{
  flex:0 0 auto;border:0;cursor:pointer;display:inline-flex;align-items:center;gap:7px;padding:9px 12px;border-radius:12px;
  background:linear-gradient(145deg,#e9eef6,#f9fcff);
  box-shadow:4px 4px 10px rgba(163,177,198,.32),-4px -4px 10px rgba(255,255,255,.9);
  color:var(--muted);font-size:11px;transition:.18s;
}
.thumb small{font-family:var(--mono);font-size:9px;color:var(--faint)}
.thumb:hover{color:var(--accent);transform:translateY(-1px)}
.thumb.active{color:var(--accent);background:var(--soft);box-shadow:inset 3px 3px 7px rgba(163,177,198,.4),inset -3px -3px 7px rgba(255,255,255,.85)}
.thumb .primary-mark{font-style:normal;font-size:8px;border:1px solid var(--soft);border-radius:4px;padding:1px 3px;color:var(--accent)}
.empty{margin:0;font-size:11px;color:var(--faint);line-height:1.7}
.toast{
  position:fixed;right:20px;bottom:24px;z-index:80;padding:10px 14px;border-radius:12px;
  background:#26313f;color:#fff;font-size:11px;box-shadow:0 12px 30px rgba(38,49,63,.3);
  opacity:0;transform:translateY(8px);transition:.24s;pointer-events:none;
}
.toast.show{opacity:1;transform:none}
@media (max-width:1000px){
  .columns{grid-template-columns:1fr}
  .top-stats{display:none}
  .search-wrap{width:min(330px,42vw);margin-left:auto}
}
@media (max-width:760px){
  .topbar{flex-wrap:wrap;gap:9px;padding:10px 14px}
  .brand-text p{display:none}
  .search-wrap{order:3;width:100%}
  .stage{padding:16px 16px 72px}
  .district-card{padding:26px 19px 24px}
  .district-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
  .district-name{margin-top:12px}
  .chain-card{padding:24px 17px 22px}
  .chain-badge{display:none}
  .nav-arrow{top:auto;bottom:18px;width:46px;height:46px;transform:none}
  .nav-arrow.left{left:10px}
  .nav-arrow.right{right:10px}
  .nav-arrow:hover{transform:none}
  .deck-hint{display:none}
  .deck-foot{gap:8px}
  .toast{bottom:76px}
  .detail-head{gap:8px}
  .detail-count{width:100%;margin-left:0}
  .mod-grid{grid-template-columns:1fr}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important;scroll-behavior:auto!important}
}
</style>
</head>
<body>
<header class="topbar">
  <div class="brand" id="brand" title="返回区划总览">
    <div class="brand-mark">营</div>
    <div class="brand-text">
      <h1>营造图鉴</h1>
      <p>TAGA · Buildings &amp; Districts</p>
    </div>
  </div>
  <div class="top-stats" id="topStats"></div>
  <div class="search-wrap">
    <input id="search" type="search" placeholder="搜索建筑 / 区划 / 键名（ / ）" autocomplete="off" aria-label="搜索建筑">
    <div class="search-results" id="searchResults" hidden></div>
  </div>
</header>
<main id="stage" class="stage" aria-live="polite"></main>
<button class="nav-arrow left" id="prevBtn" aria-label="上一页">
  <svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>
</button>
<button class="nav-arrow right" id="nextBtn" aria-label="下一页">
  <svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7"/></svg>
</button>
<script>
let DATA = __ATLAS_DATA__;
const CAT = (DATA.palette && DATA.palette.categories) || {
  econ:"#c4882a",military:"#bf4a44",control:"#3f74d8",growth:"#2f9e7a",prestige:"#8a5cf6",health:"#d0548a",other:"#7a8798"
};
const stage = document.getElementById("stage");
const prevBtn = document.getElementById("prevBtn");
const nextBtn = document.getElementById("nextBtn");
const search = document.getElementById("search");
const searchResults = document.getElementById("searchResults");
const topStats = document.getElementById("topStats");

const state = { view:"districts", d:0, b:0, l:0 };
let INDEX = [];

const esc = value => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));

function clampState(){
  if(!DATA.districts.length) return;
  state.d = Math.min(Math.max(state.d,0), DATA.districts.length - 1);
  const district = DATA.districts[state.d];
  if(state.view === "buildings"){
    if(!district.chainIds.length){ state.view = "districts"; state.b = 0; state.l = 0; return; }
    state.b = Math.min(Math.max(state.b,0), district.chainIds.length - 1);
    const chain = DATA.chains[district.chainIds[state.b]];
    state.l = Math.min(Math.max(state.l,0), Math.max(chain.levels.length - 1, 0));
  }
}

function renderTopStats(){
  const s = DATA.meta.stats;
  topStats.innerHTML = [
    ["区划", s.districts], ["建筑链", s.chains], ["建筑等级", s.levels], ["建筑", s.buildings]
  ].map(([label, value]) => '<span class="stat-pill"><b>' + value + '</b>' + label + '</span>').join("");
}

function districtStatTiles(district){
  return [
    {label:"建筑链", value:district.chainCount, unit:"条"},
    {label:"建筑等级", value:district.levelCount, unit:"级"},
    {label:"建筑池", value:district.poolCount, unit:"座"},
    {label:"最长链", value:district.maxLevels, unit:"级"}
  ].map(item => '<div class="stat"><div class="stat-k">' + item.label + '</div><div class="stat-v">' + item.value + (item.unit ? '<span>' + item.unit + '</span>' : '') + '</div></div>').join("");
}

function conditionHtml(conditions){
  return conditions.map(condition => {
    let body;
    if(condition.groups && condition.groups.length){
      body = condition.groups.map(group => '<div class="cond-group"><span class="cond-mode">' + esc(group.mode) + '</span><div class="cond-items">' +
        group.items.map(item => '<span class="cond-item">' + esc(item) + '</span>').join("") + '</div></div>').join("");
    } else {
      body = '<pre class="raw-code">' + esc(condition.code) + '</pre>';
    }
    return '<div class="cond-block"><div class="cond-title">' + esc(condition.label) + '</div>' + body + '</div>';
  }).join("");
}

function renderDistrictDeck(){
  const district = DATA.districts[state.d];
  const clouds = district.chainIds.map((chainId, index) => {
    const chain = DATA.chains[chainId];
    return '<button class="cloud-chip" data-enter-b="' + index + '" title="' + esc(chain.key) + '">' +
      (chain.primary ? '<i class="crown">主</i>' : '') + esc(chain.name) + '<em>' + chain.levels.length + '</em></button>';
  }).join("");
  const focus = (district.focus || []).map(item => '<span class="focus-chip"><i></i>' + esc(item) + '</span>').join("");
  const requirements = district.conditions.length
    ? '<div class="req-box"><div class="req-title">区划条件</div>' + conditionHtml(district.conditions) + '</div>'
    : "";
  const meta = district.meta.map(item => '<span><b>' + esc(item.label) + '</b>' + esc(item.value) + '</span>').join("");
  const dots = DATA.districts.map((item,index) =>
    '<button type="button" class="deck-dot ' + (index === state.d ? "active" : "") + '" data-dot="' + index + '" title="' + esc(item.name) + '" aria-label="' + esc(item.name) + '"></button>').join("");
  const extras = district.extras.length
    ? '<div class="extra-title">其他字段</div><div class="extra-list">' + district.extras.map(item =>
        '<div class="extra"><b>' + esc(item.key) + '</b><span>' + esc(item.value) + '</span></div>').join("") + '</div>'
    : "";
  const rawFold = district.raw
    ? '<details class="fold"><summary>原始区划定义</summary><div class="fold-body"><pre class="raw-code">' + esc(district.raw) + '</pre></div></details>'
    : "";

  stage.className = "stage";
  stage.innerHTML =
    '<article class="district-card card" style="--accent:' + district.accent + ';--soft:' + district.soft + '" tabindex="0" role="button" aria-label="查看 ' + esc(district.name) + ' 的建筑">' +
      '<div class="district-stripe"></div>' +
      '<div class="district-watermark">' + esc((district.name || "区").slice(0,1)) + '</div>' +
      '<div class="district-head">' +
        '<span class="type-badge">' + esc(district.typeLabel) + '</span>' +
        '<span class="key-chip">' + esc(district.key) + '</span>' +
        '<span class="district-index">' + String(state.d + 1).padStart(2,"0") + ' / ' + String(DATA.districts.length).padStart(2,"0") + '</span>' +
      '</div>' +
      '<h1 class="district-name">' + esc(district.name) + '</h1>' +
      (district.flavor ? '<p class="district-flavor">' + esc(district.flavor) + '</p>' : '') +
      (focus ? '<div class="focus-row">' + focus + '</div>' : '') +
      '<div class="district-stats">' + districtStatTiles(district) + '</div>' +
      '<div class="primary-line"><span>主建筑</span><b>' + esc(district.primaryName) + '</b><span class="key-chip">' + esc(district.primary || "—") + '</span></div>' +
      (district.chainIds.length ? '<div class="cloud-title">建筑一览 · 点击直达</div><div class="cloud">' + clouds + '</div>' : '') +
      requirements +
      '<div class="meta-line">' + meta + '</div>' + extras +
      '<div class="deck-foot"><span class="deck-count">' + (state.d + 1) + ' / ' + DATA.districts.length + '</span><div class="deck-dots">' + dots + '</div><span class="deck-hint">← → 换区划 · Enter 进入</span></div>' +
      '<div class="district-foot"><span class="source">' + esc(district.source) + '</span><button class="enter-btn" type="button">查看本区建筑 →</button></div>' +
      rawFold +
    '</article>';
}

function statGrid(stats){
  return '<div class="stat-grid">' + stats.map(stat =>
    '<div class="stat" data-kind="' + esc(stat.kind) + '"><div class="stat-k">' + esc(stat.label) + '</div><div class="stat-v">' +
    esc(stat.value) + (stat.unit ? '<span>' + esc(stat.unit) + '</span>' : '') + '</div></div>').join("") + '</div>';
}

function modifierPanel(chain, level){
  const groups = level.modifierGroups;
  if(!groups.length) return '<p class="empty">此等级没有定义直接修正。</p>';
  return groups.map(group => {
    const items = group.items.map(item =>
      '<div class="mod" title="' + esc(item.key) + '"><i class="dot" style="--c:' + (CAT[item.cat] || CAT.other) + '"></i>' +
      '<span class="mod-name">' + esc(item.label) + '</span>' +
      '<span class="mod-val ' + (item.sign > 0 ? "pos" : item.sign < 0 ? "neg" : "") + '">' + esc(item.value) + '</span></div>').join("");
    return '<div class="mod-group"><div class="mod-scope">' + esc(group.label) + '<span class="scope-key">' + esc(group.scope) + '</span></div><div class="mod-grid">' + items + '</div></div>';
  }).join("");
}

function matrixHtml(chain){
  const rows = [];
  const basic = [
    ["gold","建造花费"],["time","工期"],["level","等级要求"],["levy","征召兵"],
    ["garrison","守军"],["slots","建筑槽"],["fort","城防"]
  ];
  basic.forEach(([kind,label]) => {
    if(!chain.levels.some(level => level.stats.some(stat => stat.kind === kind))) return;
    rows.push({
      label: label, scope: "基础数值", cat: "other", colorable: false,
      get(level){
        const stat = level.stats.find(item => item.kind === kind);
        return stat ? stat.value + (stat.unit || "") : "—";
      }
    });
  });
  const seen = new Set();
  chain.levels.forEach(level => level.modifierGroups.forEach(group => group.items.forEach(item => {
    if(item.kind !== "value") return;
    const id = group.scope + "|" + item.key;
    if(seen.has(id)) return;
    seen.add(id);
    rows.push({
      label: item.label, scope: group.label, cat: item.cat, colorable: true,
      get(target){
        for(const g of target.modifierGroups){
          for(const it of g.items){
            if(g.scope + "|" + it.key === id) return it.value;
          }
        }
        return "—";
      }
    });
  })));
  if(!rows.length) return '<p class="empty">没有可对照的数值。</p>';
  const head = chain.levels.map((level,index) =>
    '<th><button type="button" data-lv="' + index + '">' + level.roman + ' · ' + esc(level.shortName || level.name) + '</button></th>').join("");
  const body = rows.map(row => {
    const cells = chain.levels.map(level => {
      const value = row.get(level);
      let cls = "";
      if(row.colorable){
        const number = parseFloat(String(value).replace(/[^\d.\-]/g,""));
        if(Number.isFinite(number)) cls = number > 0 ? "pos" : number < 0 ? "neg" : "";
      }
      return '<td class="' + cls + '">' + esc(value) + '</td>';
    }).join("");
    return '<tr><td><span class="row-name"><i class="dot" style="--c:' + (CAT[row.cat] || CAT.other) + '"></i>' +
      esc(row.label) + ' <small>' + esc(row.scope) + '</small></span></td>' + cells + '</tr>';
  }).join("");
  return '<table class="matrix"><thead><tr><th>项目</th>' + head + '</tr></thead><tbody>' + body + '</tbody></table>';
}

function levelAreaHtml(chain){
  const level = chain.levels[state.l];
  const tags = level.tags.map(tag => '<span class="mini-tag">' + esc(tag) + '</span>').join("");
  const meta = level.meta.map(item =>
    '<div><dt>' + esc(item.label) + '</dt><dd>' + esc(item.value) + '</dd></div>').join("");
  const extras = level.extras.length
    ? '<div class="extra-title">其他字段</div><div class="extra-list">' + level.extras.map(item =>
        '<div class="extra"><b>' + esc(item.key) + '</b><span>' + esc(item.value) + '</span></div>').join("") + '</div>'
    : "";
  const ai = level.ai
    ? '<div class="ai-base"><span>基础权重</span><b>' + esc(level.ai.base) + '</b></div><div class="ai-rules">' +
      level.ai.rules.map(rule => '<span class="ai-chip" title="' + esc(rule.key) + '">' + esc(rule.label) +
        (rule.detail && rule.detail !== "是" ? '<em>' + esc(rule.detail) + '</em>' : '') + '</span>').join("") + '</div>'
    : '<p class="empty">未定义 AI 权重。</p>';
  const conditions = level.conditions.length
    ? conditionHtml(level.conditions)
    : '<p class="empty">没有额外建造条件。</p>';

  return '<div class="lv-head"><h3 class="lv-title">' + esc(level.name) + '</h3><span class="lv-key">' + esc(level.key) + '</span>' +
      (tags ? '<div class="tag-row">' + tags + '</div>' : '') + '</div>' +
    (level.desc ? '<p class="lv-desc">' + esc(level.desc) + '</p>' : '') +
    statGrid(level.stats) +
    '<div class="columns">' +
      '<div class="panel"><h3>修正效果 <span class="count">' +
        level.modifierGroups.reduce((sum, group) => sum + group.items.length, 0) + ' 项</span></h3>' + modifierPanel(chain, level) + '</div>' +
      '<div class="side-panels">' +
        '<div class="panel"><h3>建造条件</h3>' + conditions + '</div>' +
        '<div class="panel" style="margin-top:15px"><h3>AI 评估</h3>' + ai + '</div>' +
        '<div class="panel" style="margin-top:15px"><h3>定义信息</h3><dl class="meta-list">' + meta + '</dl>' + extras + '</div>' +
      '</div>' +
    '</div>' +
    (chain.levels.length > 1
      ? '<details class="fold"><summary>全等级数值对照</summary><div class="fold-body">' + matrixHtml(chain) + '</div></details>'
      : '') +
    '<details class="fold"><summary>原始定义 · ' + chain.levels.length + ' 个等级</summary><div class="fold-body"><pre class="raw-code">' + esc(chain.raw) + '</pre></div></details>';
}

function renderBuildingDeck(){
  const district = DATA.districts[state.d];
  const chain = DATA.chains[district.chainIds[state.b]];
  const tabs = chain.levels.length > 1
    ? '<div class="lv-tabs" role="tablist">' + chain.levels.map((item,index) =>
        '<button type="button" role="tab" aria-selected="' + (index === state.l) + '" class="lv-tab ' + (index === state.l ? "active" : "") +
        '" data-lv="' + index + '"><span class="lv-idx">' + item.roman + '</span><span>' + esc(item.shortName || item.name) + '</span></button>').join("") + '</div>'
    : '<div class="tag-row"><span class="mini-tag">单级建筑</span></div>';
  const thumbs = district.chainIds.map((chainId,index) => {
    const item = DATA.chains[chainId];
    return '<button type="button" class="thumb ' + (index === state.b ? "active" : "") + '" data-thumb="' + index + '" title="' + esc(item.key) + '">' +
      (item.primary ? '<i class="primary-mark">主</i>' : '') + '<span>' + esc(item.name) + '</span><small>' + item.levels.length + '级</small></button>';
  }).join("");

  stage.className = "stage detail";
  stage.innerHTML =
    '<div class="detail-head">' +
      '<button type="button" class="back-btn" data-back="1">← 返回区划</button>' +
      '<div class="crumb"><i class="accent-dot" style="--accent:' + district.accent + ';--soft:' + district.soft + '"></i>' +
        esc(district.name) + '<span class="sep">/</span><span class="here">' + esc(chain.name) + '</span></div>' +
      '<div class="detail-count" id="detailCount">建筑 ' + (state.b + 1) + ' / ' + district.chainIds.length + ' · 等级 ' + (state.l + 1) + ' / ' + chain.levels.length + '</div>' +
    '</div>' +
    '<article class="chain-card card" style="--accent:' + district.accent + ';--soft:' + district.soft + '">' +
      '<div class="chain-head"><div><div class="chain-kicker">' + (chain.primary ? "主建筑" : "建筑池") + ' · ' + chain.levels.length + ' 级 · ' + esc(chain.key) + '</div>' +
        '<h2 class="chain-title">' + esc(chain.name) + '</h2>' +
        (chain.desc ? '<p class="chain-desc">' + esc(chain.desc) + '</p>' : '') + '</div>' +
        '<div class="chain-badge"><b>' + chain.levels.length + '</b><span>等级</span></div>' +
      '</div>' + tabs +
      '<div id="levelArea">' + levelAreaHtml(chain) + '</div>' +
    '</article>' +
    '<div class="thumbs-head">本区划建筑 · ' + district.chainCount + ' 条建筑链</div>' +
    '<div class="thumbs">' + thumbs + '</div>' +
    '<div class="detail-hint">← → 切换建筑 · Esc 返回区划 · 点击建筑卡片内的等级标签查看各等级</div>';
}

function updateHash(){
  const hash = state.view === "districts"
    ? "#/d/" + state.d
    : "#/d/" + state.d + "/b/" + state.b + "/l/" + state.l;
  if(location.hash === hash) return;
  try{
    history.replaceState(null,"",hash);
  }catch(error){
    location.hash = hash;
  }
}

function render(){
  clampState();
  renderTopStats();
  if(state.view === "districts") renderDistrictDeck();
  else renderBuildingDeck();
  updateHash();
}

function enterDistrict(buildingIndex){
  const district = DATA.districts[state.d];
  state.view = "buildings";
  state.b = Math.min(Math.max(buildingIndex || 0,0), Math.max(district.chainIds.length - 1,0));
  state.l = 0;
  render();
  window.scrollTo(0,0);
}

function backToDistricts(){
  state.view = "districts";
  state.b = 0;
  state.l = 0;
  render();
  window.scrollTo(0,0);
}

function move(direction){
  if(state.view === "districts"){
    state.d = (state.d + direction + DATA.districts.length) % DATA.districts.length;
    state.b = 0;
    state.l = 0;
  } else {
    const count = DATA.districts[state.d].chainIds.length;
    state.b = (state.b + direction + count) % count;
    state.l = 0;
  }
  render();
  window.scrollTo(0,0);
}

function switchLevel(index){
  const district = DATA.districts[state.d];
  const chain = DATA.chains[district.chainIds[state.b]];
  if(index < 0 || index >= chain.levels.length) return;
  state.l = index;
  document.querySelectorAll(".lv-tab").forEach((element, itemIndex) => element.classList.toggle("active", itemIndex === index));
  const area = document.getElementById("levelArea");
  if(area) area.innerHTML = levelAreaHtml(chain);
  const counter = document.getElementById("detailCount");
  if(counter) counter.textContent = "建筑 " + (state.b + 1) + " / " + district.chainIds.length + " · 等级 " + (index + 1) + " / " + chain.levels.length;
  updateHash();
}

function rebuildIndex(){
  INDEX = [];
  DATA.districts.forEach((district, districtIndex) => district.chainIds.forEach((chainId, buildingIndex) => {
    const chain = DATA.chains[chainId];
    const base = { di: districtIndex, bi: buildingIndex, l: 0, sub: district.name + " · " + chain.key };
    INDEX.push(Object.assign({}, base, { label: chain.name, hay: (chain.name + " " + chain.key + " " + district.name).toLowerCase() }));
    chain.levels.forEach((level, levelIndex) => INDEX.push({
      di: districtIndex, bi: buildingIndex, l: levelIndex, label: level.name,
      sub: district.name + " · " + chain.name,
      hay: (level.name + " " + level.key + " " + chain.name + " " + district.name).toLowerCase()
    }));
  }));
}

function renderResults(query){
  const text = query.trim().toLowerCase();
  if(!text){ searchResults.hidden = true; return; }
  const seen = new Set();
  const hits = [];
  for(const item of INDEX){
    if(!item.hay.includes(text)) continue;
    const key = item.label + "|" + item.sub;
    if(seen.has(key)) continue;
    seen.add(key);
    hits.push(item);
    if(hits.length >= 10) break;
  }
  searchResults._hits = hits;
  searchResults.hidden = false;
  searchResults.innerHTML = hits.length
    ? hits.map((hit,index) => '<button type="button" class="result" data-hit="' + index + '"><b>' + esc(hit.label) + '</b><span>' + esc(hit.sub) + '</span></button>').join("")
    : '<div class="search-empty">没有匹配的建筑或区划</div>';
}

function goTo(districtIndex, buildingIndex, levelIndex){
  state.d = districtIndex;
  state.b = buildingIndex;
  state.l = levelIndex || 0;
  state.view = "buildings";
  render();
  window.scrollTo(0,0);
}

function readHash(){
  const match = location.hash.match(/^#\/d\/(\d+)(?:\/b\/(\d+))?(?:\/l\/(\d+))?/);
  if(!match) return false;
  state.d = Number(match[1]);
  if(match[2] !== undefined){
    state.view = "buildings";
    state.b = Number(match[2]);
    state.l = Number(match[3] || 0);
  } else {
    state.view = "districts";
    state.b = 0;
    state.l = 0;
  }
  return true;
}

function toast(message){
  let element = document.querySelector(".toast");
  if(!element){
    element = document.createElement("div");
    element.className = "toast";
    document.body.appendChild(element);
  }
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => element.classList.remove("show"), 2200);
}

stage.addEventListener("click", event => {
  const dot = event.target.closest("[data-dot]");
  if(dot){
    state.d = Number(dot.dataset.dot);
    state.view = "districts";
    state.b = 0;
    state.l = 0;
    render();
    window.scrollTo(0,0);
    return;
  }
  const back = event.target.closest("[data-back]");
  if(back){ backToDistricts(); return; }
  const levelTab = event.target.closest("[data-lv]");
  if(levelTab){ switchLevel(Number(levelTab.dataset.lv)); return; }
  const thumb = event.target.closest("[data-thumb]");
  if(thumb){
    state.b = Number(thumb.dataset.thumb);
    state.l = 0;
    render();
    window.scrollTo(0,0);
    return;
  }
  const cloud = event.target.closest("[data-enter-b]");
  if(cloud){ enterDistrict(Number(cloud.dataset.enterB)); return; }
  if(event.target.closest(".fold")) return;
  const card = event.target.closest(".district-card");
  if(card){ enterDistrict(0); }
});

prevBtn.addEventListener("click", () => move(-1));
nextBtn.addEventListener("click", () => move(1));
document.getElementById("brand").addEventListener("click", backToDistricts);

search.addEventListener("input", () => renderResults(search.value));
search.addEventListener("focus", () => { if(search.value.trim()) renderResults(search.value); });
search.addEventListener("keydown", event => {
  if(event.key === "Escape"){ searchResults.hidden = true; search.blur(); }
  if(event.key === "Enter"){
    const first = searchResults.querySelector("[data-hit]");
    if(first) first.click();
  }
});
searchResults.addEventListener("click", event => {
  const button = event.target.closest("[data-hit]");
  if(!button) return;
  const hit = (searchResults._hits || [])[Number(button.dataset.hit)];
  if(!hit) return;
  search.value = "";
  searchResults.hidden = true;
  search.blur();
  goTo(hit.di,hit.bi,hit.l);
});
document.addEventListener("click", event => {
  if(!event.target.closest(".search-wrap")) searchResults.hidden = true;
});

document.addEventListener("keydown", event => {
  const typing = event.target.matches("input,textarea,select");
  if(event.key === "Escape"){
    if(!searchResults.hidden){ searchResults.hidden = true; search.blur(); return; }
    if(state.view === "buildings"){ backToDistricts(); return; }
  }
  if(typing) return;
  if(event.key === "ArrowLeft"){ event.preventDefault(); move(-1); }
  else if(event.key === "ArrowRight"){ event.preventDefault(); move(1); }
  else if(event.key === "Enter" && state.view === "districts"){
    if(event.target.closest("button,summary,a")) return;
    event.preventDefault();
    enterDistrict(0);
  }
  else if(event.key === "/" ){ event.preventDefault(); search.focus(); }
});

let touchX = null;
stage.addEventListener("touchstart", event => {
  if(event.touches.length !== 1) return;
  if(event.target.closest(".thumbs,.fold-body,.lv-tabs")) return;
  touchX = event.touches[0].clientX;
}, {passive:true});
stage.addEventListener("touchend", event => {
  if(touchX === null) return;
  const delta = event.changedTouches[0].clientX - touchX;
  touchX = null;
  if(Math.abs(delta) > 64) move(delta > 0 ? -1 : 1);
}, {passive:true});

window.addEventListener("hashchange", () => {
  if(readHash()){ render(); }
});

async function pollData(){
  if(!/^https?:$/.test(location.protocol)) return;
  try{
    const response = await fetch("buildings_data.json?_=" + Date.now(), {cache:"no-store"});
    if(!response.ok) return;
    const next = await response.json();
    if(next && next.meta && next.meta.token && next.meta.token !== DATA.meta.token){
      DATA = next;
      rebuildIndex();
      render();
      toast("建筑数据已更新 · " + next.meta.generated);
    }
  }catch(error){}
}

rebuildIndex();
readHash();
render();
setInterval(pollData, 2500);
</script>
</body>
</html>
"""


def write_outputs(payload: dict, out_dir: Path, embed: bool = True):
    out_dir.mkdir(parents=True, exist_ok=True)
    data_text = json.dumps(payload, ensure_ascii=False, indent=2)
    (out_dir / "buildings_data.json").write_text(data_text + "\n", encoding="utf-8")
    compact = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    compact = compact.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = HTML_TEMPLATE.replace("__ATLAS_DATA__", compact)
    (out_dir / "index.html").write_text(html, encoding="utf-8")
    return out_dir / "index.html"


def watched_files(mod_root: Path):
    files = []
    for folder in ("common/buildings", "common/districts", "localization"):
        base = mod_root / folder
        if base.is_dir():
            files.extend(path for path in base.rglob("*") if path.suffix in (".txt", ".yml"))
    return files


def signature(files):
    result = []
    for path in files:
        try:
            stat = path.stat()
            result.append((str(path), stat.st_mtime_ns, stat.st_size))
        except OSError:
            continue
    return tuple(result)


def generate(mod_root: Path, out_dir: Path, game_loc: Path | None, quiet: bool = False):
    payload = build_payload(mod_root, game_loc)
    index = write_outputs(payload, out_dir)
    if not quiet:
        stats = payload["meta"]["stats"]
        print(f"区划 {stats['districts']} · 建筑链 {stats['chains']} · 建筑等级 {stats['levels']} · 文件 {stats['files']}")
        if payload["meta"]["warnings"]:
            print(f"提示 {len(payload['meta']['warnings'])} 条：")
            for warning in payload["meta"]["warnings"][:20]:
                print("  - " + warning)
            if len(payload["meta"]["warnings"]) > 20:
                print(f"  ... 其余 {len(payload['meta']['warnings']) - 20} 条")
        print(f"已生成：{index}")
    return payload


def watch_loop(mod_root, out_dir, game_loc, stop: threading.Event, quiet=False, live=False):
    files = watched_files(mod_root)
    last = signature(files)
    while not stop.is_set():
        time.sleep(1.0)
        files = watched_files(mod_root)
        current = signature(files)
        if current != last:
            last = current
            time.sleep(0.25)
            try:
                generate(mod_root, out_dir, game_loc, quiet=quiet)
                print("检测到数据变更，已重新生成。" + ("页面会自动热更新。" if live else "刷新页面即可查看。"))
            except Exception as exc:  # noqa: BLE001
                print(f"重新生成失败：{exc}", file=sys.stderr)


def serve(out_dir: Path, port: int, open_browser: bool):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(out_dir), **kwargs)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store, max-age=0")
            super().end_headers()

        def log_message(self, fmt, *args):
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/index.html"
    print(f"本地预览：{url}")
    print("按 Ctrl+C 停止。数据变更会自动重新生成，页面自动热更新。")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="TAGA 建筑图鉴生成器")
    parser.add_argument("--mod-root", default=str(DEFAULT_MOD_ROOT), help="模组根目录")
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--game-dir", default=None, help="CK3 游戏根目录（用于读取中文修正名）")
    parser.add_argument("--open", action="store_true", help="生成后用浏览器打开")
    parser.add_argument("--watch", action="store_true", help="监视数据文件并在变更时重新生成")
    parser.add_argument("--serve", action="store_true", help="启动本地预览服务器并自动热更新")
    parser.add_argument("--port", type=int, default=8765, help="--serve 的端口")
    parser.add_argument("--quiet", action="store_true", help="只输出错误")
    args = parser.parse_args()

    mod_root = Path(args.mod_root).resolve()
    out_dir = Path(args.out).resolve()
    if not (mod_root / "common" / "buildings").is_dir():
        print(f"error: 找不到建筑目录 {mod_root / 'common' / 'buildings'}", file=sys.stderr)
        return 2

    game_loc = find_game_loc_dir(args.game_dir)
    if game_loc is None and not args.quiet:
        print("提示：未找到 CK3 中文本地化目录，修正名将使用内置对照表。")

    try:
        generate(mod_root, out_dir, game_loc, quiet=args.quiet)
    except Exception as exc:  # noqa: BLE001
        print(f"生成失败：{exc}", file=sys.stderr)
        return 1

    if args.watch or args.serve:
        stop = threading.Event()
        watcher = threading.Thread(
            target=watch_loop,
            args=(mod_root, out_dir, game_loc, stop, args.quiet, args.serve),
            daemon=True,
        )
        watcher.start()
        if args.serve:
            serve(out_dir, args.port, True)
            stop.set()
            return 0
        print("监视中：修改 building / district / localization 文件后会自动重新生成。Ctrl+C 退出。")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            stop.set()
            print("\n已停止监视。")
            return 0

    if args.open:
        webbrowser.open((out_dir / "index.html").as_uri())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
