#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TAGA 建筑图鉴与图形化编辑器。

完整读取模组 common/buildings、common/districts、本地化与原版商品目录，生成拟态风格 HTML 图鉴；
页面内置可视化编辑器，可修改/新增/删除区划、建筑链、等级、修正、条件、AI、商品需求、效果与任意扩展字段，
通过 --serve 直接写回模组文件（写入前备份），也支持导出 JSON 后用 --apply 写回。

示例：
    python tools/taga_building_atlas.py
    python tools/taga_building_atlas.py --open
    python tools/taga_building_atlas.py --serve
    python tools/taga_building_atlas.py --watch
    python tools/taga_building_atlas.py --selftest
    python tools/taga_building_atlas.py --apply taga_atlas_edits.json

默认输出：
    tools/output/building_atlas/index.html
    tools/output/building_atlas/buildings_data.json
    tools/output/building_atlas/backups/<时间戳>/...
"""

from __future__ import annotations

import argparse
import functools
import hashlib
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

GATE_KEYS = {
    "terrain",
    "is_coastal",
    "is_riverside",
    "parameter",
    "not_parameter",
    "culture_parameter",
    "not_culture_parameter",
    "rite_parameter",
    "not_rite_parameter",
    "government_flag",
    "situation_parameter",
    "dynasty_perk",
    "county_holder_dynasty_perk",
    "province_size",
    "trade_good",
    "potential_trade_good",
    "market_size",
}

EFFECT_LABELS = {
    "on_start": "开工时",
    "on_complete": "完工时",
    "on_cancelled": "取消时",
}

FIELD_LABELS = {
    "asset": "资产",
    "assets": "资产组",
    "triggered_name": "条件名称",
    "great_project_type": "大工程类型",
    "fallback": "回退建筑",
    "is_mandala_capital": "曼荼罗首府",
    "cost_prestige": "威望花费",
    "cost_piety": "虔诚花费",
    "cost_gold": "金币花费",
    "levy": "征召兵",
    "max_garrison": "最大守军",
    "garrison_reinforcement_factor": "守军补充系数",
    "district_level_requirement": "区划等级要求",
    "construction_time": "建造工期",
    "type_icon": "类型图标",
    "effect_desc": "效果说明",
    "flag": "标记",
    "show_disabled": "条件不满足时显示",
    "is_graphical_background": "图形背景",
    "next_building": "升级建筑",
    "can_rebuild": "可重建",
    "rebuild_cost": "重建花费",
}

TRADE_NEED_KNOWN = {
    "trade_good",
    "trade_good_category",
    "amount",
    "skip_internal_fullfilment",
    "can_be_filled_multiple_times",
    "province_size",
}

MODIFIER_GATE_LABELS = {
    "terrain": "地形",
    "is_coastal": "沿海",
    "is_riverside": "沿河",
    "parameter": "参数",
    "not_parameter": "排除参数",
    "culture_parameter": "文化参数",
    "not_culture_parameter": "排除文化参数",
    "rite_parameter": "礼仪参数",
    "not_rite_parameter": "排除礼仪参数",
    "government_flag": "政体标记",
    "situation_parameter": "局势参数",
    "dynasty_perk": "家族天赋",
    "county_holder_dynasty_perk": "领主家族天赋",
    "province_size": "聚居地规模",
    "trade_good": "商品",
    "potential_trade_good": "潜力商品",
    "market_size": "市场规模",
}

LEVEL_KNOWN_FIELDS = {
    "type_icon",
    "cost_gold",
    "cost_prestige",
    "cost_piety",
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
    "trade_good_need",
    "on_start",
    "on_complete",
    "on_cancelled",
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
    __slots__ = ("key", "op", "value", "start", "end", "value_start", "raw_value")

    def __init__(self, key: str, op, value, start: int, end: int, value_start: int = None):
        self.key = key
        self.op = op
        self.value = value
        self.start = start
        self.end = end
        self.value_start = value_start
        self.raw_value = ""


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
        end = tokens[-1].end if tokens else 0
        return "", i, end, end
    token = tokens[i]
    if token.kind == "{":
        block, j = parse_entries(tokens, i + 1, closing=True)
        block.start = token.start
        block.end = tokens[j - 1].end if j > i else token.end
        return block, j, block.end, token.start
    return token.value, i + 1, token.end, token.start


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
                value, i, end, value_start = parse_value(tokens, i)
                entries.append(Entry(key, op, value, key_start, end, value_start))
            elif i < len(tokens) and tokens[i].kind == "{":
                value, i, end, value_start = parse_value(tokens, i)
                entries.append(Entry(key, "=", value, key_start, end, value_start))
            else:
                entries.append(Entry(key, None, None, key_start, token.end, token.end))
        else:
            i += 1
    return ScriptBlock(entries, start, tokens[i - 1].end if i else start), i


def attach_raw(block: ScriptBlock, text: str) -> None:
    for entry in block.entries:
        if entry.value_start is None:
            entry.raw_value = ""
        else:
            entry.raw_value = text[entry.value_start:entry.end]
        if isinstance(entry.value, ScriptBlock):
            attach_raw(entry.value, text)


def parse_script(text: str) -> ScriptBlock:
    tokens = tokenize(text)
    root, _ = parse_entries(tokens, 0, closing=False)
    attach_raw(root, text)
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
            "trade/trade_system_l_simp_chinese.yml",
        ):
            path = game_loc / relative
            if path.is_file():
                loc.load(path)
    for path in sorted((mod_root / "localization").rglob("*.yml")):
        loc.load(path)
    return loc


TRADE_PALETTE = [
    "#c4882a", "#2f9e7a", "#3f74d8", "#bf4a44", "#8a5cf6",
    "#d0548a", "#4f8f8a", "#a06a3f", "#5b7f3a", "#7a6bb5",
]


def parse_trade_catalog(mod_root: Path, game_loc: Path | None, loc: Localization) -> dict:
    roots = []
    if game_loc:
        roots.append(game_loc.parents[1] / "common" / "trade")
    roots.append(mod_root / "common" / "trade")

    goods = {}
    categories = {}
    for root in roots:
        if not root.is_dir():
            continue
        for path in sorted((root / "trade_good_types").glob("*.txt")) if (root / "trade_good_types").is_dir() else []:
            _, script = read_script(path)
            for entry in script.entries:
                if not isinstance(entry.value, ScriptBlock) or not entry.key.startswith("trade_good_"):
                    continue
                block = entry.value
                goods[entry.key] = {
                    "key": entry.key,
                    "name": loc.name(entry.key, entry.key.replace("trade_good_", "").replace("_", " ")),
                    "price": fmt_plain(block.value("base_price", "")),
                    "basic": block.value("is_basic") == "yes",
                    "categories": [],
                }
        for path in sorted((root / "trade_good_categories").glob("*.txt")) if (root / "trade_good_categories").is_dir() else []:
            _, script = read_script(path)
            for entry in script.entries:
                if not isinstance(entry.value, ScriptBlock):
                    continue
                block = entry.value
                goods_block = block.value("trade_goods")
                if not isinstance(goods_block, ScriptBlock):
                    continue
                members = goods_block.words()
                categories[entry.key] = {
                    "key": entry.key,
                    "name": loc.name(entry.key, entry.key.replace("trade_category_", "").replace("_", " ")),
                    "goods": members,
                }

    for index, (key, category) in enumerate(sorted(categories.items())):
        category["color"] = TRADE_PALETTE[index % len(TRADE_PALETTE)]
        for good_key in category["goods"]:
            if good_key in goods:
                goods[good_key]["categories"].append(key)
    uncategorized = []
    for good in goods.values():
        if good["categories"]:
            good["color"] = categories[good["categories"][0]]["color"]
        else:
            good["color"] = "#7a8798"
            uncategorized.append(good["key"])
    if uncategorized:
        categories["__uncategorized"] = {
            "key": "__uncategorized",
            "name": "未分类",
            "goods": sorted(uncategorized),
            "color": "#7a8798",
        }
    return {
        "goods": sorted(goods.values(), key=lambda item: (not item["basic"], item["key"])),
        "categories": sorted(categories.values(), key=lambda item: item["key"]),
    }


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


def strip_common_indent(text: str) -> str:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    indents = [len(re.match(r"^[\t ]*", line).group(0)) for line in lines if line.strip()]
    minimum = min(indents) if indents else 0
    return "\n".join(line[minimum:] if line.strip() else "" for line in lines)


def script_body(raw: str) -> str:
    text = str(raw or "").strip()
    if text.startswith("{"):
        text = text[1:]
    if text.endswith("}"):
        text = text[:-1]
    return strip_common_indent(text).strip("\n")


def script_block_line(name: str, body: str, depth: int) -> str:
    body = strip_common_indent(body or "")
    if not body.strip():
        return ""
    pad = "\t" * depth
    inner = "\n".join(("\t" * (depth + 1)) + line if line.strip() else "" for line in body.splitlines())
    return f"{pad}{name} = {{\n{inner}\n{pad}}}\n"


def condition_payload(block: ScriptBlock, loc: Localization) -> dict:
    return {
        "groups": trigger_groups(block, "全部", loc),
        "code": pretty_block(block),
    }


def conditions_from(block: ScriptBlock, loc: Localization):
    result = []
    for key, label in CONDITION_LABELS.items():
        entry = block.entry(key)
        if entry is not None and isinstance(entry.value, ScriptBlock):
            payload = condition_payload(entry.value, loc)
            payload["key"] = key
            payload["label"] = label
            payload["body"] = script_body(entry.raw_value)
            result.append(payload)
    return result


def find_modifier_value(block: ScriptBlock, key: str):
    for entry in block.entries:
        if entry.key.endswith("_modifier") and isinstance(entry.value, ScriptBlock):
            value = entry.value.value(key)
            if value is not None and not isinstance(value, ScriptBlock):
                return value
    return None


def gate_value(key: str, value, loc: Localization) -> str:
    text = str(value)
    if key == "terrain":
        return terrain_name(text, loc)
    if key in ("is_coastal", "is_riverside"):
        return "是" if text == "yes" else "否"
    if key in ("trade_good", "potential_trade_good"):
        return loc.name(text, text.replace("trade_good_", ""))
    if key in ("parameter", "not_parameter", "culture_parameter", "not_culture_parameter",
               "rite_parameter", "not_rite_parameter", "government_flag", "situation_parameter",
               "dynasty_perk", "county_holder_dynasty_perk"):
        return loc.name(text, text)
    return pretty_value(text, loc)


def collect_modifier_groups(block: ScriptBlock, loc: Localization):
    groups = []
    for entry in block.entries:
        if not (entry.key.endswith("_modifier") and isinstance(entry.value, ScriptBlock)):
            continue
        gates = []
        items = []
        for item in entry.value.entries:
            if item.key in GATE_KEYS and not isinstance(item.value, ScriptBlock):
                gates.append({
                    "key": item.key,
                    "label": MODIFIER_GATE_LABELS.get(item.key, humanize_key(item.key)),
                    "value": gate_value(item.key, item.value, loc),
                    "raw": item.raw_value or str(item.value),
                })
                continue
            if isinstance(item.value, ScriptBlock):
                items.append({
                    "key": item.key,
                    "label": modifier_label(item.key, loc),
                    "value": inline_block(item.value, loc),
                    "raw": item.raw_value,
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
                "raw": item.raw_value or str(item.value),
                "sign": numeric_sign(item.value),
                "cat": modifier_category(item.key),
                "kind": "value",
            })
        if items or gates:
            groups.append({
                "scope": entry.key,
                "label": scope_label(entry.key),
                "gates": gates,
                "items": items,
                "body": script_body(entry.raw_value),
            })
    return groups


def ai_payload(entry, loc: Localization):
    if not isinstance(entry, Entry) or not isinstance(entry.value, ScriptBlock):
        return None
    block = entry.value
    base = block.value("base")
    rules = []
    for item in block.entries:
        if item.key == "base":
            continue
        if isinstance(item.value, ScriptBlock):
            detail = inline_block(item.value, loc)
        elif item.value is None:
            detail = ""
        else:
            detail = pretty_value(item.value, loc)
        rules.append({
            "key": item.key,
            "label": AI_LABELS.get(item.key) or item.key.replace("ai_", "").replace("_", " "),
            "detail": detail,
        })
    return {
        "base": fmt_plain(base) if base is not None else "—",
        "rules": rules,
        "body": script_body(entry.raw_value),
        "code": pretty_block(block),
    }


def trade_need_payload(entry, loc: Localization):
    if not isinstance(entry, Entry) or not isinstance(entry.value, ScriptBlock):
        return None
    block = entry.value
    good = block.value("trade_good")
    category = block.value("trade_good_category")
    amount = block.value("amount")
    skip = block.value("skip_internal_fullfilment") == "yes"
    multiple = block.value("can_be_filled_multiple_times")
    gates = []
    modifiers_block = block.value("modifiers")
    for item in block.entries:
        if item.key in ("trade_good", "trade_good_category", "amount",
                        "skip_internal_fullfilment", "can_be_filled_multiple_times", "modifiers"):
            continue
        if isinstance(item.value, ScriptBlock):
            gate_display = inline_block(item.value, loc)
        else:
            gate_display = gate_value(item.key, item.value, loc)
        gates.append({
            "key": item.key,
            "label": MODIFIER_GATE_LABELS.get(item.key, humanize_key(item.key)),
            "value": gate_display,
            "raw": item.raw_value or str(item.value),
        })
    modifier_groups = []
    if isinstance(modifiers_block, ScriptBlock):
        modifier_groups = collect_modifier_groups(modifiers_block, loc)
    amount_text = str(amount) if amount is not None else "1"
    amount_label = loc.name(amount_text, amount_text)
    return {
        "tradeGood": str(good) if good else "",
        "tradeGoodName": loc.name(str(good), str(good).replace("trade_good_", "")) if good else "",
        "tradeGoodCategory": str(category) if category else "",
        "categoryName": loc.name(str(category), str(category).replace("trade_category_", "")) if category else "",
        "amount": amount_text,
        "amountLabel": amount_label,
        "skip": skip,
        "multiple": str(multiple) if multiple is not None else "",
        "gates": gates,
        "modifierGroups": modifier_groups,
        "body": script_body(entry.raw_value),
        "raw": entry.raw_value,
    }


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
                "start": entry.start,
                "end": entry.end,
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
                    reference = item.value.value("reference", "")
                    trigger_entry = item.value.entry("trigger")
                    backgrounds.append({
                        "reference": str(reference) if reference else "",
                        "trigger": script_body(trigger_entry.raw_value) if trigger_entry else "",
                        "code": pretty_block(item.value),
                    })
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
                "start": entry.start,
                "end": entry.end,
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
    cost_entry = block.entry("cost")
    cost_block = cost_entry.value if cost_entry else None
    cost_prestige = block.value("cost_prestige")
    cost_piety = block.value("cost_piety")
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
    if cost_prestige is not None:
        stats.append(make_stat("威望花费", fmt_plain(cost_prestige), "威望", "prestige"))
    if cost_piety is not None:
        stats.append(make_stat("虔诚花费", fmt_plain(cost_piety), "虔诚", "piety"))

    flags = [str(value) for value in block.values("flag") if value]
    meta = []
    type_icon = block.value("type_icon")
    if type_icon:
        meta.append({"label": "类型图标", "value": str(type_icon)})
    effect_desc = block.value("effect_desc")
    effect_desc_label = ""
    if effect_desc:
        resolved = loc.resolve(str(effect_desc))
        effect_desc_label = resolved or str(effect_desc)
        meta.append({"label": "效果说明", "value": effect_desc_label})
    show_disabled = block.value("show_disabled") == "yes"
    graphical_background = block.value("is_graphical_background") == "yes"
    if show_disabled:
        meta.append({"label": "条件不满足时", "value": "仍在建造列表中显示"})
    if graphical_background:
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
            display = inline_block(entry.value, loc)
            raw = entry.raw_value
            body = script_body(entry.raw_value)
            is_block = True
        elif entry.value is None:
            display = ""
            raw = ""
            body = ""
            is_block = False
        else:
            display = pretty_value(entry.value, loc)
            raw = entry.raw_value or str(entry.value)
            body = ""
            is_block = False
        extras.append({
            "key": entry.key,
            "label": FIELD_LABELS.get(entry.key) or humanize_key(entry.key),
            "value": display,
            "raw": raw,
            "body": body,
            "block": is_block,
        })

    trade_needs = []
    for entry in block.entries:
        if entry.key == "trade_good_need":
            payload = trade_need_payload(entry, loc)
            if payload:
                trade_needs.append(payload)

    effects = []
    for effect_key, effect_label in EFFECT_LABELS.items():
        entry = block.entry(effect_key)
        if entry is not None and isinstance(entry.value, ScriptBlock):
            effects.append({
                "key": effect_key,
                "label": effect_label,
                "body": script_body(entry.raw_value),
                "code": pretty_block(entry.value),
            })

    ai = ai_payload(block.entry("ai_value"), loc)
    conditions = conditions_from(block, loc)
    field_list = []
    for entry in block.entries:
        field_list.append({
            "key": entry.key,
            "value": entry.raw_value if not isinstance(entry.value, ScriptBlock) else "",
            "body": script_body(entry.raw_value) if isinstance(entry.value, ScriptBlock) else "",
            "block": isinstance(entry.value, ScriptBlock),
        })

    return {
        "key": key,
        "name": name,
        "shortName": re.sub(r"\s+(VIII|VII|VI|V|IV|III|II|I)$", "", name) or name,
        "desc": desc,
        "ordinal": ordinal,
        "roman": ROMANS[ordinal - 1] if ordinal <= len(ROMANS) else str(ordinal),
        "stats": stats,
        "tags": [tag for tag in (
            "图形背景" if graphical_background else "",
            "条件不满足时显示" if show_disabled else "",
            "有商品需求" if trade_needs else "",
            "有脚本效果" if effects else "",
        ) if tag],
        "typeIcon": str(type_icon) if type_icon else "",
        "effectDesc": str(effect_desc) if effect_desc else "",
        "effectDescLabel": effect_desc_label,
        "showDisabled": show_disabled,
        "isGraphicalBackground": graphical_background,
        "flags": flags,
        "costGold": fmt_plain(cost_gold) if cost_gold is not None else "",
        "costPrestige": fmt_plain(cost_prestige) if cost_prestige is not None else "",
        "costPiety": fmt_plain(cost_piety) if cost_piety is not None else "",
        "costRaw": script_body(cost_entry.raw_value) if isinstance(cost_block, ScriptBlock) else "",
        "constructionTime": fmt_plain(time_value) if time_value is not None else "",
        "districtLevelRequirement": fmt_plain(requirement) if requirement is not None else "",
        "levy": fmt_plain(levy) if levy is not None else "",
        "maxGarrison": fmt_plain(garrison) if garrison is not None else "",
        "garrisonReinforcementFactor": fmt_signed(reinforcement) if reinforcement is not None else "",
        "modifierGroups": collect_modifier_groups(block, loc),
        "conditions": conditions,
        "ai": ai,
        "tradeNeeds": trade_needs,
        "effects": effects,
        "fieldList": field_list,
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
            display = inline_block(entry.value, loc)
            raw = entry.raw_value
            body = script_body(entry.raw_value)
            is_block = True
        elif entry.value is None:
            display = ""
            raw = ""
            body = ""
            is_block = False
        else:
            display = pretty_value(entry.value, loc)
            raw = entry.raw_value or str(entry.value)
            body = ""
            is_block = False
        extras.append({
            "key": entry.key,
            "label": FIELD_LABELS.get(entry.key) or humanize_key(entry.key),
            "value": display,
            "raw": raw,
            "body": body,
            "block": is_block,
        })

    meta = [
        {"label": "类型", "value": f"{DISTRICT_TYPE_LABELS.get(district_type, district_type)}（{district_type}）"},
        {"label": "色彩", "value": f"{DISTRICT_COLOR_LABELS.get(color, color or '未指定')}（{color or '—'}）"},
        {"label": "可替换", "value": "是" if block.value("can_be_replaced") == "yes" else "否"},
        {"label": "显示禁用", "value": "是" if block.value("show_disabled") == "yes" else "否"},
    ]
    if raw_district["backgrounds"]:
        meta.append({"label": "背景图", "value": raw_district["backgrounds"][0]["reference"]})

    primary_chain = chain_by_head.get(raw_district["primary"])
    if primary_chain is None and raw_district["primary"]:
        primary_chain = chain_of.get(raw_district["primary"])
    primary_name = chains[primary_chain]["name"] if primary_chain is not None else "—"

    level_count = sum(len(chains[index]["levels"]) for index in chain_ids)
    max_levels = max((len(chains[index]["levels"]) for index in chain_ids), default=0)
    rebuild_entry = block.entry("rebuild_cost")
    district_fields = []
    for entry in block.entries:
        district_fields.append({
            "key": entry.key,
            "value": entry.raw_value if not isinstance(entry.value, ScriptBlock) else "",
            "body": script_body(entry.raw_value) if isinstance(entry.value, ScriptBlock) else "",
            "block": isinstance(entry.value, ScriptBlock),
        })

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
        "pool": raw_district["pool"],
        "maxLevels": max_levels,
        "conditions": conditions,
        "canBeReplaced": block.value("can_be_replaced") == "yes",
        "showDisabled": block.value("show_disabled") == "yes",
        "rebuildCost": script_body(rebuild_entry.raw_value) if rebuild_entry is not None and isinstance(rebuild_entry.value, ScriptBlock) else "",
        "backgrounds": raw_district["backgrounds"],
        "fieldList": district_fields,
        "meta": meta,
        "extras": extras,
        "background": raw_district["backgrounds"][0]["reference"] if raw_district["backgrounds"] else "",
        "source": f"{raw_district['file']}:{raw_district['line']}",
        "raw": raw_district["raw"],
    }


def modifier_groups_to_editor(groups):
    result = []
    for group in groups or []:
        items = []
        for item in group.get("items") or []:
            items.append({
                "key": item.get("key", ""),
                "value": item.get("raw") if item.get("raw") is not None else item.get("value", ""),
                "block": item.get("kind") == "script",
                "body": script_body(item.get("raw", "")) if item.get("kind") == "script" else "",
            })
        result.append({
            "scope": group.get("scope", ""),
            "gates": [{"key": gate.get("key", ""), "value": gate.get("raw") or gate.get("value", "")}
                      for gate in group.get("gates") or []],
            "items": items,
        })
    return result


def build_editor_model(districts, chains) -> dict:
    editor_districts = []
    for district in districts:
        if district.get("type") == "unassigned":
            continue
        editor_districts.append({
            "id": district["key"],
            "name": district["name"],
            "desc": district["desc"],
            "flavor": district["flavor"],
            "type": district["type"],
            "color": district["color"],
            "primary": district["primary"],
            "canBeReplaced": district["canBeReplaced"],
            "showDisabled": district["showDisabled"],
            "conditions": {item["key"]: item.get("body", "") for item in district["conditions"]},
            "rebuildCost": district.get("rebuildCost", ""),
            "backgrounds": [{"reference": item.get("reference", ""), "trigger": item.get("trigger", "")}
                            for item in district.get("backgrounds") or []],
            "pool": list(district.get("pool") or []),
            "extras": [{"key": item["key"], "value": item.get("raw", ""), "body": item.get("body", ""),
                        "block": item.get("block", False)} for item in district["extras"]],
        })

    editor_chains = []
    for chain in chains:
        if chain.get("district") is None:
            continue
        district = districts[chain["district"]] if chain["district"] < len(districts) else None
        if district is None or district.get("type") == "unassigned":
            continue
        levels = []
        for level in chain["levels"]:
            trade_needs = []
            for need in level.get("tradeNeeds") or []:
                trade_needs.append({
                    "tradeGood": need.get("tradeGood", ""),
                    "tradeGoodCategory": need.get("tradeGoodCategory", ""),
                    "amount": need.get("amount", "1"),
                    "skip": need.get("skip", False),
                    "multiple": need.get("multiple", ""),
                    "gates": [{"key": gate.get("key", ""), "value": gate.get("raw") or gate.get("value", "")}
                              for gate in need.get("gates") or []],
                    "modifiers": modifier_groups_to_editor(need.get("modifierGroups") or []),
                })
            levels.append({
                "id": level["key"],
                "name": level["name"],
                "desc": level["desc"],
                "typeIcon": level.get("typeIcon", ""),
                "costGold": level.get("costGold", ""),
                "costPrestige": level.get("costPrestige", ""),
                "costPiety": level.get("costPiety", ""),
                "costRaw": level.get("costRaw", ""),
                "constructionTime": level.get("constructionTime", ""),
                "districtLevelRequirement": level.get("districtLevelRequirement", ""),
                "levy": level.get("levy", ""),
                "maxGarrison": level.get("maxGarrison", ""),
                "garrisonReinforcementFactor": level.get("garrisonReinforcementFactor", ""),
                "showDisabled": level.get("showDisabled", False),
                "isGraphicalBackground": level.get("isGraphicalBackground", False),
                "effectDesc": level.get("effectDesc", ""),
                "flags": list(level.get("flags") or []),
                "conditions": {item["key"]: item.get("body", "") for item in level.get("conditions") or []},
                "modifiers": modifier_groups_to_editor(level.get("modifierGroups") or []),
                "ai": (level.get("ai") or {}).get("body", ""),
                "tradeNeeds": trade_needs,
                "effects": {item["key"]: item.get("body", "") for item in level.get("effects") or []},
                "extras": [{"key": item["key"], "value": item.get("raw", ""), "body": item.get("body", ""),
                            "block": item.get("block", False)} for item in level.get("extras") or []],
            })
        editor_chains.append({
            "id": chain["key"],
            "name": chain["name"],
            "desc": chain["desc"],
            "districtId": district["key"],
            "levels": levels,
        })
    return {"districts": editor_districts, "chains": editor_chains}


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

    trade_catalog = parse_trade_catalog(mod_root, game_loc, loc)
    editor = build_editor_model(districts, chains)
    level_total = sum(len(chain["levels"]) for chain in chains)
    return {
        "meta": {
            "mod": mod_root.name,
            "modRoot": str(mod_root),
            "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "token": str(int(time.time() * 1000)),
            "sourceHash": content_hash(watched_files(mod_root)),
            "stats": {
                "districts": len(districts),
                "chains": len(chains),
                "levels": level_total,
                "buildings": len(buildings),
                "files": len(building_files) + len(district_files),
                "tradeGoods": len(trade_catalog["goods"]),
            },
            "files": building_files + district_files,
            "warnings": warnings,
        },
        "palette": {
            "categories": CATEGORY_COLORS,
            "districtTypes": {key: list(value) for key, value in TYPE_COLORS.items()},
        },
        "tradeCatalog": trade_catalog,
        "editor": editor,
        "editorSchema": {
            "scopes": [{"key": key, "label": label} for key, label in SCOPE_LABELS.items()],
            "conditions": CONDITION_LABELS,
            "effects": EFFECT_LABELS,
            "fieldLabels": FIELD_LABELS,
            "gateLabels": MODIFIER_GATE_LABELS,
            "districtTypes": DISTRICT_TYPE_LABELS,
            "districtColors": DISTRICT_COLORS,
            "districtColorLabels": DISTRICT_COLOR_LABELS,
        },
        "districts": districts,
        "chains": chains,
    }


# ---------------------------------------------------------------------------
# 页面
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 编辑器：序列化与写回
# ---------------------------------------------------------------------------

ID_RE = re.compile(r"^[a-z][a-z0-9_]*$")


class EditConflict(Exception):
    pass


def ck3_quote(text) -> str:
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"') + '"'


def brace_balance(text: str) -> int:
    depth = 0
    in_string = False
    escaped = False
    for char in text:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "#":
            # 简化处理：行注释不影响括号计数
            continue
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
    return depth


def clean_body(text) -> str:
    body = str(text or "").strip()
    if body.startswith("{") and body.endswith("}"):
        body = body[1:-1]
    return strip_common_indent(body).strip("\n")


def emit_scalar(name: str, value, depth: int, quote: bool = False) -> str:
    text = str(value if value is not None else "").strip()
    if not text:
        return ""
    if quote and not (text.startswith('"') and text.endswith('"')):
        text = ck3_quote(text)
    elif re.search(r"\s", text) and not (text.startswith('"') and text.endswith('"')):
        text = ck3_quote(text)
    return "\t" * depth + f"{name} = {text}\n"


def emit_script_block(name: str, body, depth: int) -> str:
    body = clean_body(body)
    if not body:
        return ""
    pad = "\t" * depth
    inner = "\n".join(("\t" * (depth + 1)) + line if line.strip() else "" for line in body.splitlines())
    return f"{pad}{name} = {{\n{inner}\n{pad}}}\n"


def emit_modifier_groups(groups, depth: int) -> str:
    out = []
    pad = "\t" * depth
    for group in groups or []:
        scope = str(group.get("scope") or "").strip()
        if not scope:
            continue
        lines = []
        for gate in group.get("gates") or []:
            key = str(gate.get("key") or "").strip()
            value = str(gate.get("value") or "").strip()
            if key and value:
                lines.append("\t" * (depth + 1) + f"{key} = {value}")
        for item in group.get("items") or []:
            key = str(item.get("key") or "").strip()
            if not key:
                continue
            if item.get("block"):
                block_text = emit_script_block(key, item.get("body") or item.get("value") or "", depth + 1)
                if block_text:
                    lines.append(block_text.rstrip("\n"))
                continue
            value = str(item.get("value") or "").strip()
            if not value:
                continue
            lines.append("\t" * (depth + 1) + f"{key} = {value}")
        if not lines:
            continue
        out.append(pad + f"{scope} = {{")
        out.extend(lines)
        out.append(pad + "}")
    return "\n".join(out) + "\n" if out else ""


def emit_trade_need(need: dict, depth: int) -> str:
    body = []
    pad = "\t" * depth
    inner = "\t" * (depth + 1)
    if need.get("tradeGood"):
        body.append(inner + f"trade_good = {need['tradeGood']}")
    if need.get("tradeGoodCategory"):
        body.append(inner + f"trade_good_category = {need['tradeGoodCategory']}")
    amount = str(need.get("amount") or "1").strip()
    if amount:
        body.append(inner + f"amount = {amount}")
    if need.get("skip"):
        body.append(inner + "skip_internal_fullfilment = yes")
    if str(need.get("multiple") or "").strip():
        body.append(inner + f"can_be_filled_multiple_times = {str(need['multiple']).strip()}")
    for gate in need.get("gates") or []:
        key = str(gate.get("key") or "").strip()
        value = str(gate.get("value") or "").strip()
        if key and value:
            body.append(inner + f"{key} = {value}")
    modifiers = emit_modifier_groups(need.get("modifiers") or [], depth + 2)
    if modifiers:
        body.append(inner + "modifiers = {")
        body.append(modifiers.rstrip("\n"))
        body.append(inner + "}")
    if not body:
        return ""
    return pad + "trade_good_need = {\n" + "\n".join(body) + "\n" + pad + "}\n"


def emit_level(level: dict, next_id: str = "", depth: int = 0) -> str:
    level_id = str(level.get("id") or "").strip()
    if not level_id:
        return ""
    pad = "\t" * depth
    lines = [pad + f"{level_id} = {{"]

    def add(text):
        if text and text.strip():
            lines.append(text.rstrip("\n"))

    add(emit_scalar("type_icon", level.get("typeIcon"), 1, quote=True))
    if str(level.get("costRaw") or "").strip():
        add(emit_script_block("cost", level["costRaw"], 1))
    else:
        add(emit_scalar("cost_gold", level.get("costGold"), 1))
        add(emit_scalar("cost_prestige", level.get("costPrestige"), 1))
        add(emit_scalar("cost_piety", level.get("costPiety"), 1))
    add(emit_scalar("construction_time", level.get("constructionTime"), 1))
    add(emit_scalar("district_level_requirement", level.get("districtLevelRequirement"), 1))
    add(emit_scalar("levy", level.get("levy"), 1))
    add(emit_scalar("max_garrison", level.get("maxGarrison"), 1))
    add(emit_scalar("garrison_reinforcement_factor", level.get("garrisonReinforcementFactor"), 1))
    flags_value = level.get("flags")
    if isinstance(flags_value, list):
        flags_text = " ".join(str(item) for item in flags_value)
    else:
        flags_text = str(flags_value or "")
    for flag in re.split(r"[\s,]+", flags_text):
        if flag:
            add(emit_scalar("flag", flag, 1))
    if level.get("showDisabled"):
        add(emit_scalar("show_disabled", "yes", 1))
    if level.get("isGraphicalBackground"):
        add(emit_scalar("is_graphical_background", "yes", 1))
    if str(level.get("effectDesc") or "").strip():
        add(emit_scalar("effect_desc", level["effectDesc"], 1))
    conditions = level.get("conditions") or {}
    for key in CONDITION_LABELS:
        add(emit_script_block(key, conditions.get(key), 1))
    add(emit_modifier_groups(level.get("modifiers") or [], 1))
    add(emit_script_block("ai_value", level.get("ai"), 1))
    for need in level.get("tradeNeeds") or []:
        add(emit_trade_need(need, 1))
    effects = level.get("effects") or {}
    for key in EFFECT_LABELS:
        add(emit_script_block(key, effects.get(key), 1))
    for extra in level.get("extras") or []:
        key = str(extra.get("key") or "").strip()
        if not key or key in ("next_building", "ai_value", "trade_good_need"):
            continue
        if extra.get("block"):
            add(emit_script_block(key, extra.get("body") or extra.get("value") or "", 1))
        else:
            add(emit_scalar(key, extra.get("value") or extra.get("body"), 1))
    if next_id:
        add(emit_scalar("next_building", next_id, 1))
    lines.append(pad + "}")
    return "\n".join(lines) + "\n"


def emit_district(district: dict) -> str:
    district_id = str(district.get("id") or "").strip()
    if not district_id:
        return ""
    lines = [f"{district_id} = {{"]

    def add(text):
        if text and text.strip():
            lines.append(text.rstrip("\n"))

    add(emit_scalar("type", district.get("type"), 1))
    add(emit_scalar("color", district.get("color"), 1))
    add(emit_scalar("primary_building", district.get("primary"), 1))
    if district.get("canBeReplaced"):
        add(emit_scalar("can_be_replaced", "yes", 1))
    if district.get("showDisabled"):
        add(emit_scalar("show_disabled", "yes", 1))
    conditions = district.get("conditions") or {}
    for key in CONDITION_LABELS:
        add(emit_script_block(key, conditions.get(key), 1))
    add(emit_script_block("rebuild_cost", district.get("rebuildCost"), 1))
    for background in district.get("backgrounds") or []:
        reference = str(background.get("reference") or "").strip()
        trigger = background.get("trigger") or ""
        if not reference and not clean_body(trigger):
            continue
        inner = ["\tbackground = {"]
        if clean_body(trigger):
            block = emit_script_block("trigger", trigger, 2)
            if block:
                inner.append(block.rstrip("\n"))
        if reference:
            inner.append("\t\treference = " + ck3_quote(reference))
        inner.append("\t}")
        add("\n".join(inner))
    pool = []
    primary = str(district.get("primary") or "")
    for item in district.get("pool") or []:
        item = str(item).strip()
        if item and item != primary and item not in pool:
            pool.append(item)
    if pool:
        add("\tbuildings = {\n" + "\n".join("\t\t" + item for item in pool) + "\n\t}")
    for extra in district.get("extras") or []:
        key = str(extra.get("key") or "").strip()
        if not key:
            continue
        if extra.get("block"):
            add(emit_script_block(key, extra.get("body") or extra.get("value") or "", 1))
        else:
            add(emit_scalar(key, extra.get("value") or extra.get("body"), 1))
    lines.append("}")
    return "\n".join(lines) + "\n"


def validate_editor_model(submitted: dict) -> None:
    chains = submitted.get("chains") or []
    districts = submitted.get("districts") or []
    district_ids = {str(item.get("id") or "") for item in districts}
    level_ids = set()
    chain_ids = set()
    for chain in chains:
        chain_id = str(chain.get("id") or "")
        if not ID_RE.match(chain_id):
            raise ValueError(f"建筑链键名无效：{chain_id}")
        if chain_id in chain_ids:
            raise ValueError(f"建筑链键名重复：{chain_id}")
        chain_ids.add(chain_id)
        levels = chain.get("levels") or []
        if not levels:
            raise ValueError(f"建筑链 {chain_id} 没有等级")
        if str(levels[0].get("id") or "") != chain_id:
            raise ValueError(f"建筑链 {chain_id} 的首级键名必须与链名相同")
        if str(chain.get("districtId") or "") not in district_ids:
            raise ValueError(f"建筑链 {chain_id} 指向不存在的区划")
        for level in levels:
            level_id = str(level.get("id") or "")
            if not ID_RE.match(level_id):
                raise ValueError(f"建筑键名无效：{level_id}")
            if level_id in level_ids:
                raise ValueError(f"建筑键名重复：{level_id}")
            level_ids.add(level_id)
            for need in level.get("tradeNeeds") or []:
                good = str(need.get("tradeGood") or "")
                category = str(need.get("tradeGoodCategory") or "")
                if not good and not category:
                    raise ValueError(f"{level_id} 有未指定商品的需求")
                if good and category:
                    raise ValueError(f"{level_id} 的商品需求不能同时指定商品与商品类")
    for district in districts:
        district_id = str(district.get("id") or "")
        if not ID_RE.match(district_id):
            raise ValueError(f"区划键名无效：{district_id}")
        primary = str(district.get("primary") or "")
        if not primary:
            raise ValueError(f"区划 {district_id} 没有主建筑")
        if primary not in level_ids:
            raise ValueError(f"区划 {district_id} 的主建筑不存在：{primary}")


def _backup(path: Path, mod_root: Path, backup_dir: Path) -> None:
    try:
        rel = path.relative_to(mod_root)
    except ValueError:
        return
    target = backup_dir / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(path.read_bytes())


def _write_script(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="\n") as handle:
        handle.write(text)


def _loc_escape(text) -> str:
    return str(text or "").replace("\\", "\\\\").replace('"', '\\"').replace("\r\n", "\\n").replace("\n", "\\n")


def patch_localization(mod_root: Path, updates: dict, backup_dir: Path) -> None:
    if not updates:
        return
    files = sorted((mod_root / "localization").rglob("*.yml"))
    pending = dict(updates)
    found = set()
    for path in files:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        original = text
        for key in list(pending.keys()):
            value = pending[key]
            pattern = re.compile(r'^(\s)' + re.escape(key) + r':(?:\d+)?\s*".*"\s*$', re.MULTILINE)
            replacement = f' {key}: "{_loc_escape(value)}"'
            if pattern.search(text):
                text = pattern.sub(replacement, text)
                found.add(key)
        if text != original:
            _backup(path, mod_root, backup_dir)
            _write_script(path, text)
    for key in found:
        pending.pop(key, None)
    if pending:
        target = mod_root / "localization" / "simp_chinese" / "taga_atlas_edits_l_simp_chinese.yml"
        lines = []
        if target.is_file():
            lines.append(target.read_text(encoding="utf-8-sig", errors="replace").rstrip("\n"))
        else:
            lines.append("l_simp_chinese:")
        for key in sorted(pending):
            lines.append(f' {key}: "{_loc_escape(pending[key])}"')
        _write_script(target, "\n".join(lines) + "\n")


def apply_edits(mod_root: Path, game_loc: Path | None, submitted: dict, out_dir: Path) -> dict:
    current = build_payload(mod_root, game_loc)
    base_hash = submitted.get("baseHash")
    if base_hash and base_hash != current["meta"]["sourceHash"]:
        raise EditConflict("模组文件已被其他程序修改，请刷新页面后重试。")
    validate_editor_model(submitted)

    dirty = submitted.get("dirty") or {}
    new = submitted.get("new") or {}
    deleted = submitted.get("deleted") or {}
    dirty_chains = set(dirty.get("chains") or [])
    dirty_districts = set(dirty.get("districts") or [])
    new_chains = set(new.get("chains") or [])
    new_districts = set(new.get("districts") or [])
    deleted_chains = set(deleted.get("chains") or [])
    deleted_districts = set(deleted.get("districts") or [])
    dirty_levels = set(dirty.get("levels") or [])
    new_levels = set(new.get("levels") or [])
    deleted_levels = set(deleted.get("levels") or [])

    buildings, _, _ = parse_buildings(mod_root)
    district_records, _ = parse_districts(mod_root)
    building_by_id = {item["id"]: item for item in buildings.values()}
    district_by_id = {item["id"]: item for item in district_records}

    chain_map = {str(chain.get("id")): chain for chain in submitted.get("chains") or []}
    district_map = {str(item.get("id")): item for item in submitted.get("districts") or []}
    submitted_level_ids = {
        str(level.get("id"))
        for chain in submitted.get("chains") or []
        for level in chain.get("levels") or []
    }
    current_level_district = {}
    for chain in current["chains"]:
        for level in chain["levels"]:
            current_level_district[level["key"]] = chain["district"]
    for level_id in deleted_levels:
        district_index = current_level_district.get(level_id)
        if district_index is not None and district_index < len(current["districts"]):
            dirty_districts.add(current["districts"][district_index]["key"])
    for chain_id in deleted_chains:
        chain = next((item for item in current["chains"] if item["key"] == chain_id), None)
        if chain and chain["district"] is not None and chain["district"] < len(current["districts"]):
            dirty_districts.add(current["districts"][chain["district"]]["key"])

    replacements = {}
    scheduled = set()
    new_building_texts = []
    new_district_texts = []
    loc_updates = {}
    backup_dir = out_dir / "backups" / time.strftime("%Y%m%d_%H%M%S")

    def schedule(record, text):
        path = mod_root / record["file"]
        marker = (record["file"], record["start"], record["end"])
        if marker in scheduled:
            return
        scheduled.add(marker)
        replacements.setdefault(path, []).append((record["start"], record["end"], text))

    for district in submitted.get("districts") or []:
        district_id = str(district.get("id") or "")
        pool = []
        for item in district.get("pool") or []:
            item = str(item).strip()
            if item and item not in pool:
                pool.append(item)
        for chain in submitted.get("chains") or []:
            if str(chain.get("districtId") or "") != district_id:
                continue
            levels = chain.get("levels") or []
            if not levels:
                continue
            head = str(levels[0].get("id") or "")
            if head and head != str(district.get("primary") or "") and head not in pool:
                pool.append(head)
        district["pool"] = [item for item in pool if item in submitted_level_ids and item != str(district.get("primary") or "")]

    for chain in submitted.get("chains") or []:
        if str(chain.get("districtId") or "") in deleted_districts:
            deleted_chains.add(str(chain.get("id")))

    touched_chain_ids = set(dirty_chains) | set(new_chains)
    for level_id in dirty_levels | new_levels:
        for chain in submitted.get("chains") or []:
            if any(str(level.get("id")) == level_id for level in chain.get("levels") or []):
                touched_chain_ids.add(str(chain.get("id")))
                break
    for level_id in deleted_levels:
        for chain in current["chains"]:
            if any(level["key"] == level_id for level in chain["levels"]):
                touched_chain_ids.add(chain["key"])
                record = building_by_id.get(level_id)
                if record:
                    schedule(record, "")
                break

    current_chains = {chain["key"]: chain for chain in current["chains"]}

    for chain_id in touched_chain_ids:
        chain = chain_map.get(chain_id)
        if not chain:
            continue
        levels = [level for level in chain.get("levels") or [] if str(level.get("id")) not in deleted_levels]
        submitted_ids = {str(level.get("id")) for level in levels}
        for index, level in enumerate(levels):
            level_id = str(level.get("id") or "")
            next_id = str(levels[index + 1].get("id") or "") if index + 1 < len(levels) else ""
            text = emit_level(level, next_id)
            if brace_balance(text) != 0:
                raise ValueError(f"生成的建筑 {level_id} 花括号不配对，已中止写入")
            existing = building_by_id.get(level_id)
            if existing:
                schedule(existing, text)
            else:
                new_building_texts.append(text)
        current_chain = current_chains.get(chain_id)
        if current_chain:
            for old_level in current_chain["levels"]:
                if old_level["key"] not in submitted_ids:
                    record = building_by_id.get(old_level["key"])
                    if record:
                        schedule(record, "")

    for chain_id in deleted_chains:
        chain = current_chains.get(chain_id)
        if not chain:
            continue
        for level in chain["levels"]:
            record = building_by_id.get(level["key"])
            if record:
                schedule(record, "")

    for district_id in dirty_districts | new_districts:
        district = district_map.get(district_id)
        if not district:
            continue
        text = emit_district(district)
        if brace_balance(text) != 0:
            raise ValueError(f"生成的区划 {district_id} 花括号不配对，已中止写入")
        existing = district_by_id.get(district_id)
        if existing:
            schedule(existing, text)
        else:
            new_district_texts.append(text)

    for district_id in deleted_districts:
        record = district_by_id.get(district_id)
        if record:
            schedule(record, "")

    current_loc = {}
    for district in current["districts"]:
        current_loc[district["key"]] = district["name"]
        current_loc[district["key"] + "_desc"] = district["desc"]
        current_loc[district["key"] + "_desc_flavor"] = district["flavor"]
    for chain in current["chains"]:
        current_loc["building_type_" + chain["key"]] = chain["name"]
        current_loc["building_type_" + chain["key"] + "_desc"] = chain["desc"]
        for level in chain["levels"]:
            current_loc[level["key"]] = level["name"]
            current_loc[level["key"] + "_desc"] = level["desc"]

    def add_loc(key, value, allow_empty=False):
        text = str(value or "")
        if not text and not allow_empty:
            return
        if current_loc.get(key, "") != text:
            loc_updates[key] = text

    for chain_id in touched_chain_ids | new_chains:
        chain = chain_map.get(chain_id)
        if not chain:
            continue
        add_loc("building_type_" + chain_id, chain.get("name") or chain_id)
        add_loc("building_type_" + chain_id + "_desc", chain.get("desc"), allow_empty=True)
        for level in chain.get("levels") or []:
            level_id = str(level.get("id") or "")
            add_loc(level_id, level.get("name") or level_id)
            add_loc(level_id + "_desc", level.get("desc"), allow_empty=True)

    for district_id in dirty_districts | new_districts:
        district = district_map.get(district_id)
        if not district:
            continue
        add_loc(district_id, district.get("name") or district_id)
        add_loc(district_id + "_desc", district.get("desc"), allow_empty=True)
        add_loc(district_id + "_desc_flavor", district.get("flavor"), allow_empty=True)

    for path, edits in replacements.items():
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        edits.sort(key=lambda item: item[0], reverse=True)
        for start, end, new_text in edits:
            text = text[:start] + new_text + text[end:]
        _backup(path, mod_root, backup_dir)
        _write_script(path, text)

    if new_building_texts:
        target = mod_root / "common" / "buildings" / "zz_taga_atlas_new.txt"
        prefix = ""
        if not target.is_file():
            prefix = "# 由 TAGA 营造图鉴编辑器新建的建筑\n\n"
        else:
            prefix = "\n"
        existing = target.read_text(encoding="utf-8-sig", errors="replace") if target.is_file() else ""
        if target.is_file():
            _backup(target, mod_root, backup_dir)
        _write_script(target, existing.rstrip("\n") + "\n\n" + prefix + "\n".join(new_building_texts).rstrip("\n") + "\n")

    if new_district_texts:
        target = mod_root / "common" / "districts" / "zz_taga_atlas_new.txt"
        prefix = "# 由 TAGA 营造图鉴编辑器新建的区划\n\n" if not target.is_file() else "\n"
        existing = target.read_text(encoding="utf-8-sig", errors="replace") if target.is_file() else ""
        if target.is_file():
            _backup(target, mod_root, backup_dir)
        _write_script(target, existing.rstrip("\n") + "\n\n" + prefix + "\n".join(new_district_texts).rstrip("\n") + "\n")

    patch_localization(mod_root, loc_updates, backup_dir)

    payload = build_payload(mod_root, game_loc)
    write_outputs(payload, out_dir)
    return {
        "ok": True,
        "stats": payload["meta"]["stats"],
        "sourceHash": payload["meta"]["sourceHash"],
        "token": payload["meta"]["token"],
        "warnings": payload["meta"]["warnings"],
    }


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
.top-actions{display:flex;align-items:center;gap:7px;flex:0 0 auto}
.icon-btn{
  border:0;cursor:pointer;padding:9px 13px;border-radius:11px;font-size:11px;color:var(--muted);
  background:linear-gradient(145deg,#f8fbff,#e2e8f1);
  box-shadow:5px 5px 12px rgba(163,177,198,.4),-5px -5px 12px rgba(255,255,255,.92);
  transition:transform .18s,color .18s,box-shadow .18s;white-space:nowrap;
}
.icon-btn:hover{color:var(--accent);transform:translateY(-1px)}
.icon-btn.active{color:var(--accent);background:var(--soft);box-shadow:inset 3px 3px 7px rgba(163,177,198,.4),inset -3px -3px 7px rgba(255,255,255,.85)}
.icon-btn.danger{color:#bf4a44}
.key-hint{
  position:absolute;right:6px;bottom:5px;padding:1px 3px;border-radius:4px;
  font-family:var(--mono);font-size:8.5px;line-height:1.2;color:var(--faint);
  background:rgba(255,255,255,.55);pointer-events:none;
}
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
.stat[data-kind="prestige"] .stat-v{color:#8a5cf6}
.stat[data-kind="piety"] .stat-v{color:#d0548a}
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
.lv-hint{margin-left:auto;display:flex;align-items:center;gap:4px;font-size:9px;color:var(--faint);white-space:nowrap;padding:0 4px}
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
.needs{display:grid;gap:8px}
.need-card{
  border-radius:12px;padding:10px 12px;background:rgba(255,255,255,.42);
  box-shadow:inset 2px 2px 5px rgba(163,177,198,.2),inset -2px -2px 5px rgba(255,255,255,.72);
}
.need-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.need-name{font-size:12px;font-weight:600;color:var(--text)}
.need-amount{font-family:var(--mono);font-size:10px;color:var(--faint)}
.need-tags{display:flex;flex-wrap:wrap;gap:5px;margin-top:6px}
.need-tag{font-size:9.5px;padding:3px 7px;border-radius:6px;background:rgba(255,255,255,.55);color:var(--muted)}
.need-mods{margin-top:7px;display:flex;flex-wrap:wrap;gap:4px}
.gate-row{display:flex;flex-wrap:wrap;gap:5px;margin-bottom:7px}
.gate{font-size:9.5px;padding:3px 7px;border-radius:6px;background:rgba(63,116,216,.08);color:#3f74d8}
.gate b{font-weight:500;color:var(--faint)}
.effect-block{margin-top:8px}
.effect-title{font-size:10.5px;color:var(--muted);margin-bottom:4px}
.fields-table{width:100%;border-collapse:collapse;font-size:10px}
.fields-table td{padding:4px 6px;border-bottom:1px solid rgba(120,140,165,.1);vertical-align:top}
.fields-table td:first-child{font-family:var(--mono);color:var(--faint);white-space:nowrap;width:150px}
.fields-table td:last-child{font-family:var(--mono);color:var(--muted);word-break:break-all}
.modal-backdrop{
  position:fixed;inset:0;z-index:100;background:rgba(38,49,63,.3);backdrop-filter:blur(6px);
  display:flex;align-items:center;justify-content:center;padding:22px;animation:fadeIn .18s ease both;
}
.modal{
  width:min(980px,100%);max-height:91vh;overflow:auto;border-radius:24px;
  background:linear-gradient(145deg,#f9fcff,#e6ecf4);
  box-shadow:30px 30px 80px rgba(38,49,63,.3),-18px -18px 50px rgba(255,255,255,.8);
  padding:24px 26px;animation:rise .24s cubic-bezier(.2,.8,.2,1) both;
}
.modal.wide{width:min(1140px,100%)}
.modal-head{
  display:flex;align-items:center;gap:12px;flex-wrap:wrap;
  position:sticky;top:-24px;z-index:2;padding:12px 0;margin:-12px 0 12px;
  background:linear-gradient(180deg,#f8fbff 75%,rgba(248,251,255,0));
}
.modal-title{font-family:var(--serif);font-size:24px;margin:0;letter-spacing:.05em}
.modal-sub{font-family:var(--mono);font-size:10px;color:var(--faint)}
.modal-close{margin-left:auto}
.modal-footer{
  display:flex;gap:9px;justify-content:flex-end;flex-wrap:wrap;
  position:sticky;bottom:-24px;padding:12px 0;margin:12px 0 -12px;
  background:linear-gradient(0deg,#e8eef6 70%,rgba(232,238,246,0));
}
.btn{
  border:0;cursor:pointer;padding:10px 16px;border-radius:11px;font-size:11.5px;color:var(--muted);
  background:linear-gradient(145deg,#f8fbff,#e2e8f1);
  box-shadow:4px 4px 10px rgba(163,177,198,.38),-4px -4px 10px rgba(255,255,255,.9);
  transition:transform .18s,color .18s,box-shadow .18s;
}
.btn:hover{color:var(--accent);transform:translateY(-1px)}
.btn.primary{color:#fff;background:linear-gradient(145deg,#536fd8,#3f5ecb);box-shadow:4px 4px 12px rgba(74,108,247,.35)}
.btn.primary:hover{color:#fff}
.btn.danger{color:#bf4a44}
.btn:disabled{opacity:.45;cursor:not-allowed;transform:none}
kbd{
  display:inline-flex;align-items:center;justify-content:center;min-width:20px;height:21px;padding:0 5px;
  border-radius:5px;font-family:var(--mono);font-size:9.5px;color:var(--muted);
  background:linear-gradient(145deg,#f9fcff,#e1e7f0);box-shadow:2px 2px 5px rgba(163,177,198,.35),-1px -1px 3px rgba(255,255,255,.9);
}
.help-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:7px}
.help-item{display:flex;align-items:center;gap:9px;padding:9px 11px;border-radius:10px;background:rgba(255,255,255,.44);font-size:11.5px;color:var(--muted)}
.help-keys{display:flex;gap:4px;flex:0 0 auto}
.catalog-tools{display:flex;gap:8px;margin-bottom:14px;flex-wrap:wrap}
.catalog-search{
  flex:1;min-width:180px;border:0;outline:0;padding:9px 13px;border-radius:10px;font-size:11.5px;color:var(--text);
  background:linear-gradient(145deg,#e7ecf4,#f9fcff);
  box-shadow:inset 3px 3px 7px rgba(163,177,198,.35),inset -3px -3px 7px rgba(255,255,255,.9);
}
.trade-cat{margin-bottom:14px}
.trade-cat h4{margin:0 0 6px;font-size:11px;color:var(--faint);letter-spacing:.1em;display:flex;align-items:center;gap:7px}
.trade-cat h4 i{width:7px;height:7px;border-radius:50%;background:var(--c);display:inline-block}
.trade-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(148px,1fr));gap:5px}
.trade-good{display:flex;align-items:center;gap:6px;padding:6px 8px;border-radius:8px;background:rgba(255,255,255,.45);font-size:11px;color:var(--muted)}
.trade-good .dot{width:6px;height:6px;border-radius:50%;background:var(--c)}
.trade-good small{margin-left:auto;font-family:var(--mono);font-size:9px;color:var(--faint)}
.trade-good.used{box-shadow:inset 0 0 0 1px var(--accent);color:var(--text)}
.edit-banner{
  display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:14px;padding:10px 14px;border-radius:13px;
  background:rgba(196,136,42,.12);color:#8a5a1e;font-size:11.5px;
  box-shadow:inset 0 0 0 1px rgba(196,136,42,.16);
}
.edit-banner b{font-weight:600}
.unsaved{font-family:var(--mono);font-size:9.5px;padding:2px 7px;border-radius:999px;background:#bf4a44;color:#fff}
.form-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:10px}
.field{display:flex;flex-direction:column;gap:4px;min-width:0}
.field label{font-size:10px;letter-spacing:.07em;color:var(--faint)}
.field input,.field select,.field textarea{
  width:100%;border:0;outline:0;padding:9px 10px;border-radius:9px;font-family:var(--sans);font-size:11.5px;color:var(--text);
  background:linear-gradient(145deg,#e7ecf4,#f9fcff);
  box-shadow:inset 3px 3px 7px rgba(163,177,198,.32),inset -3px -3px 7px rgba(255,255,255,.88);
}
.field textarea{min-height:86px;font-family:var(--mono);font-size:10.5px;line-height:1.55;resize:vertical}
.field.full{grid-column:1/-1}
.field input[type="checkbox"]{width:auto;box-shadow:none;background:none;accent-color:var(--accent)}
.check-row{display:flex;gap:14px;flex-wrap:wrap;align-items:center}
.check{display:inline-flex;align-items:center;gap:6px;font-size:11px;color:var(--muted)}
.section-title{font-size:10.5px;letter-spacing:.13em;color:var(--faint);margin:16px 0 8px;display:flex;align-items:center;gap:8px}
.section-title .mini-btn{margin-left:auto}
.group-box{
  padding:10px 12px;border-radius:12px;margin-bottom:8px;background:rgba(255,255,255,.38);
  box-shadow:inset 2px 2px 5px rgba(163,177,198,.18),inset -2px -2px 5px rgba(255,255,255,.7);
}
.group-head{display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap}
.group-head > input{flex:1;min-width:160px;border:0;outline:0;padding:8px 10px;border-radius:9px;font-family:var(--mono);font-size:11px;color:var(--text);background:linear-gradient(145deg,#e7ecf4,#f9fcff);box-shadow:inset 3px 3px 7px rgba(163,177,198,.3),inset -3px -3px 7px rgba(255,255,255,.86)}
.group-head select{max-width:260px}
.group-head .mini-btn{margin-left:auto}
.repeat-row{display:grid;grid-template-columns:1.1fr 1.5fr auto;gap:6px;align-items:center;margin-bottom:5px}
.repeat-row.gate{grid-template-columns:1fr 1.4fr auto}
.mini-btn{
  border:0;cursor:pointer;padding:5px 8px;border-radius:7px;font-size:10px;color:var(--muted);
  background:rgba(255,255,255,.6);box-shadow:2px 2px 5px rgba(163,177,198,.25);
}
.mini-btn:hover{color:var(--accent)}
.mini-btn.danger{color:#bf4a44}
.tab-bar{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 14px}
.tab-btn{
  border:0;cursor:pointer;padding:8px 13px;border-radius:9px;font-size:11px;color:var(--muted);
  background:rgba(255,255,255,.45);
}
.tab-btn.active{color:var(--accent);background:var(--soft);box-shadow:inset 2px 2px 5px rgba(163,177,198,.3),inset -2px -2px 5px rgba(255,255,255,.8)}
.editor-panel{display:none}
.editor-panel.active{display:block}
.slide-left{animation:slideLeft .26s cubic-bezier(.2,.8,.2,1) both}
.slide-right{animation:slideRight .26s cubic-bezier(.2,.8,.2,1) both}
@keyframes slideLeft{from{opacity:0;transform:translateX(26px)}to{opacity:1;transform:none}}
@keyframes slideRight{from{opacity:0;transform:translateX(-26px)}to{opacity:1;transform:none}}
@keyframes fadeIn{from{opacity:0}to{opacity:1}}
.fade-in{animation:fadeIn .2s ease both}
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
  .top-actions{order:2;margin-left:auto}
  .modal{padding:18px 16px;border-radius:18px}
  .modal-head{top:-18px}
  .modal-footer{bottom:-18px}
  .repeat-row,.repeat-row.gate{grid-template-columns:1fr 1fr auto}
  .lv-hint{display:none}
  .edit-banner{font-size:10.5px}
  .edit-banner .mini-btn{padding:5px 7px}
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
  <div class="top-actions">
    <button type="button" class="icon-btn" id="catalogBtn" title="商品图鉴">商品</button>
    <button type="button" class="icon-btn" id="editBtn" title="编辑模式（M）">编辑</button>
    <button type="button" class="icon-btn" id="helpBtn" title="快捷键（?）">?</button>
  </div>
</header>
<main id="stage" class="stage" aria-live="polite"></main>
<button class="nav-arrow left" id="prevBtn" aria-label="上一页（Q / ←）">
  <svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7"/></svg>
  <span class="key-hint">Q</span>
</button>
<button class="nav-arrow right" id="nextBtn" aria-label="下一页（E / →）">
  <svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7"/></svg>
  <span class="key-hint">E</span>
</button>
<div id="modalRoot"></div>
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
const modalRoot = document.getElementById("modalRoot");
const catalogBtn = document.getElementById("catalogBtn");
const editBtn = document.getElementById("editBtn");
const helpBtn = document.getElementById("helpBtn");

const state = { view:"districts", d:0, b:0, l:0, dir:0 };
let INDEX = [];
const TRADE_GOODS = new Map((DATA.tradeCatalog && DATA.tradeCatalog.goods || []).map(item => [item.key, item]));
const TRADE_CATEGORIES = new Map((DATA.tradeCatalog && DATA.tradeCatalog.categories || []).map(item => [item.key, item]));
const MOD_KEYS = Array.from(new Set((DATA.chains || []).flatMap(chain =>
  (chain.levels || []).flatMap(level => (level.modifierGroups || []).flatMap(group => (group.items || []).map(item => item.key)))
))).filter(Boolean).sort();
const EDIT = {
  active:false, model:null, dirty:false,
  dirtyDistricts:new Set(), dirtyChains:new Set(), dirtyLevels:new Set(),
  newDistricts:new Set(), newChains:new Set(), newLevels:new Set(),
  deletedDistricts:new Set(), deletedChains:new Set(), deletedLevels:new Set(),
  draft:null, draftTab:"basic", editorKind:"", levelIndex:0
};

function openModal(html, wide){
  modalRoot.innerHTML = '<div class="modal-backdrop"><div class="modal ' + (wide ? "wide" : "") + '" role="dialog" aria-modal="true">' + html + '</div></div>';
  document.body.style.overflow = "hidden";
  const backdrop = modalRoot.querySelector(".modal-backdrop");
  if(backdrop) backdrop.addEventListener("click", event => { if(event.target === backdrop) closeModal(); });
}
function closeModal(){
  modalRoot.innerHTML = "";
  document.body.style.overflow = "";
}
function runSelfCheck(){
  const issues = [];
  const ids = new Set();
  (DATA.districts || []).forEach(district => {
    if(ids.has("d:" + district.key)) issues.push("区划键重复：" + district.key);
    ids.add("d:" + district.key);
    if(!district.primary) issues.push("区划缺少主建筑：" + district.key);
  });
  (DATA.chains || []).forEach(chain => {
    if(!chain.levels.length) issues.push("建筑链没有等级：" + chain.key);
    if(chain.levels.length && chain.levels[0].key !== chain.key) issues.push("首级与链名不一致：" + chain.key);
    chain.levels.forEach(level => {
      if(ids.has("l:" + level.key)) issues.push("建筑键重复：" + level.key);
      ids.add("l:" + level.key);
      (level.tradeNeeds || []).forEach(need => {
        if(!need.tradeGood && !need.tradeGoodCategory) issues.push(level.key + " 有未指定商品的需求");
        if(need.tradeGood && !TRADE_GOODS.has(need.tradeGood)) issues.push(level.key + " 商品不存在：" + need.tradeGood);
        if(need.tradeGoodCategory && !TRADE_CATEGORIES.has(need.tradeGoodCategory)) issues.push(level.key + " 商品类不存在：" + need.tradeGoodCategory);
      });
    });
  });
  openModal(
    '<div class="modal-head"><div><h2 class="modal-title">数据自检</h2><div class="modal-sub">' + DATA.meta.generated + '</div></div><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="help-grid">' +
      '<div class="help-item"><span>区划 ' + DATA.meta.stats.districts + ' · 建筑链 ' + DATA.meta.stats.chains + ' · 等级 ' + DATA.meta.stats.levels + ' · 商品 ' + DATA.meta.stats.tradeGoods + '</span></div>' +
      '<div class="help-item"><span>' + (issues.length ? "发现 " + issues.length + " 个问题" : "全部检查通过") + '</span></div>' +
    '</div>' +
    (issues.length ? '<div class="section-title">问题清单</div><div class="help-grid">' + issues.slice(0, 60).map(issue => '<div class="help-item">' + esc(issue) + '</div>').join("") + '</div>' : '') +
    (DATA.meta.warnings.length ? '<div class="section-title">生成器提示</div><div class="help-grid">' + DATA.meta.warnings.map(warning => '<div class="help-item">' + esc(warning) + '</div>').join("") + '</div>' : '') +
    '<div class="modal-footer"><button type="button" class="btn primary" data-close="1">关闭</button></div>',
    true
  );
}

function showHelp(){
  const rows = [
    [["Q","←"],"上一个区划 / 建筑"],
    [["E","→"],"下一个区划 / 建筑"],
    [["W","↑"],"上一个等级"],
    [["S","↓"],"下一个等级"],
    [["A"],"返回区划总览"],
    [["D"],"进入区划 / 编辑当前建筑"],
    [["F","/"],"聚焦搜索"],
    [["M"],"开关编辑模式"],
    [["N"],"新建区划 / 建筑链"],
    [["Ctrl","S"],"保存编辑"],
    [["?"],"打开本帮助"],
    [["Esc"],"关闭弹窗 / 返回"]
  ];
  openModal(
    '<div class="modal-head"><h2 class="modal-title">键盘操作</h2><span class="modal-sub">Q W E A S D · 全键盘浏览</span><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="help-grid">' + rows.map(([keys,label]) =>
      '<div class="help-item"><span class="help-keys">' + keys.map(key => '<kbd>' + key + '</kbd>').join("") + '</span><span>' + label + '</span></div>').join("") + '</div>' +
    '<div class="section-title">数据状态</div>' +
    '<div class="help-item"><span>区划 ' + DATA.meta.stats.districts + ' · 建筑链 ' + DATA.meta.stats.chains + ' · 建筑等级 ' + DATA.meta.stats.levels + ' · 商品 ' + DATA.meta.stats.tradeGoods + '</span></div>' +
    (DATA.meta.warnings.length ? '<div class="help-item"><span>自检提示：' + esc(DATA.meta.warnings.join("；")) + '</span></div>' : '<div class="help-item"><span>自检：未发现问题</span></div>') +
    '<div class="modal-footer"><button type="button" class="btn" data-selfcheck="1">运行数据自检</button><button type="button" class="btn primary" data-close="1">知道了</button></div>'
  );
}
function showCatalog(){
  const groups = DATA.tradeCatalog.categories.map(category => {
    const goods = category.goods.map(key => TRADE_GOODS.get(key)).filter(Boolean);
    if(!goods.length) return "";
    return '<div class="trade-cat" data-cat="' + esc((category.name + " " + goods.map(item => item.name).join(" ")).toLowerCase()) + '">' +
      '<h4><i style="--c:' + category.color + '"></i>' + esc(category.name) + ' · ' + goods.length + '</h4>' +
      '<div class="trade-grid">' + goods.map(good =>
        '<div class="trade-good" style="--c:' + good.color + '" data-good="' + esc((good.name + " " + good.key).toLowerCase()) + '"><i class="dot"></i>' + esc(good.name) +
        '<small>' + esc(good.price || "—") + (good.basic ? " · 基础" : "") + '</small></div>').join("") + '</div></div>';
  }).join("");
  openModal(
    '<div class="modal-head"><h2 class="modal-title">商品图鉴</h2><span class="modal-sub">' + DATA.tradeCatalog.goods.length + ' 种商品 · ' + DATA.tradeCatalog.categories.length + ' 个类别</span><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="catalog-tools"><input class="catalog-search" id="catalogSearch" placeholder="筛选商品或类别" autocomplete="off"></div>' +
    '<div id="catalogBody">' + groups + '</div>' +
    '<div class="modal-footer"><button type="button" class="btn primary" data-close="1">关闭</button></div>',
    true
  );
  const input = document.getElementById("catalogSearch");
  input.addEventListener("input", () => {
    const query = input.value.trim().toLowerCase();
    document.querySelectorAll("#catalogBody .trade-cat").forEach(category => {
      let visible = 0;
      category.querySelectorAll(".trade-good").forEach(good => {
        const show = !query || good.dataset.good.includes(query) || category.dataset.cat.includes(query);
        good.style.display = show ? "" : "none";
        if(show) visible += 1;
      });
      category.style.display = visible ? "" : "none";
    });
  });
  input.focus();
}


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

function deepClone(value){ return JSON.parse(JSON.stringify(value)); }
function getByPath(object, path){
  return path.split(".").reduce((current, part) => (current == null ? current : current[part]), object);
}
function setByPath(object, path, value){
  const parts = path.split(".");
  let current = object;
  for(let index = 0; index < parts.length - 1; index++){
    const part = parts[index];
    const next = parts[index + 1];
    if(current[part] == null) current[part] = /^\d+$/.test(next) ? [] : {};
    current = current[part];
  }
  current[parts[parts.length - 1]] = value;
}
function optionList(map){
  return Object.entries(map || {}).map(([value,label]) => ({value, label}));
}
function uniqueId(base, used){
  let candidate = base;
  let index = 2;
  while(used.has(candidate)){ candidate = base + "_" + index; index += 1; }
  used.add(candidate);
  return candidate;
}
function modelDistrict(id){ return (EDIT.model && EDIT.model.districts || []).find(item => item.id === id); }
function modelChain(id){ return (EDIT.model && EDIT.model.chains || []).find(item => item.id === id); }
function allLevelIds(){
  const ids = new Set();
  (EDIT.model && EDIT.model.chains || []).forEach(chain => (chain.levels || []).forEach(level => ids.add(level.id)));
  return ids;
}
function allChainIds(){ return new Set((EDIT.model && EDIT.model.chains || []).map(item => item.id)); }
function allDistrictIds(){ return new Set((EDIT.model && EDIT.model.districts || []).map(item => item.id)); }

function clearEditTracking(){
  ["dirtyDistricts","dirtyChains","dirtyLevels","newDistricts","newChains","newLevels","deletedDistricts","deletedChains","deletedLevels"].forEach(key => EDIT[key].clear());
  EDIT.dirty = false;
}
function updateEditUi(){
  editBtn.classList.toggle("active", EDIT.active);
  editBtn.textContent = EDIT.active ? (EDIT.dirty ? "编辑中 •" : "编辑中") : "编辑";
}
function toggleEdit(){
  if(!EDIT.active){
    EDIT.active = true;
    EDIT.model = deepClone(DATA.editor);
    clearEditTracking();
    updateEditUi();
    render();
    toast("编辑模式已开启 · 修改后 Ctrl+S 保存");
    return;
  }
  if(EDIT.dirty && !confirm("有未保存的修改，退出编辑模式将丢失，确定退出？")) return;
  EDIT.active = false;
  EDIT.model = null;
  clearEditTracking();
  updateEditUi();
  render();
}
function editBannerHtml(){
  if(!EDIT.active) return "";
  const hint = /^https?:$/.test(location.protocol)
    ? "修改后按 Ctrl+S 保存到模组文件，写入前自动备份"
    : "静态模式：Ctrl+S 导出 JSON，再用 --apply 写入模组";
  return '<div class="edit-banner"><b>编辑模式</b><span>' + hint + '</span>' +
    (EDIT.dirty ? '<span class="unsaved">未保存</span>' : '') +
    '<span style="flex:1"></span>' +
    '<button type="button" class="mini-btn" data-new-district="1">+ 新区划</button>' +
    '<button type="button" class="mini-btn" data-new-chain="1">+ 新建筑链</button>' +
    '<button type="button" class="mini-btn" data-import="1">导入</button>' +
    '<button type="button" class="mini-btn" data-export="1">导出</button>' +
    '<button type="button" class="mini-btn" data-save="1">保存</button>' +
    '<button type="button" class="mini-btn" data-exit-edit="1">退出</button></div>';
}
function newInContext(){
  if(state.view === "districts") openDistrictEditor(null);
  else openChainCreator();
}

function fieldInput(label, path, value, options){
  options = options || {};
  const wrap = options.full ? "field full" : "field";
  if(options.type === "textarea"){
    return '<div class="' + wrap + '"><label>' + esc(label) + '</label><textarea data-path="' + path + '" rows="' + (options.rows || 5) + '" spellcheck="false">' + esc(value || "") + '</textarea></div>';
  }
  if(options.type === "select"){
    const choices = (options.options || []).map(item =>
      '<option value="' + esc(item.value) + '"' + (String(item.value) === String(value) ? " selected" : "") + '>' + esc(item.label) + '</option>').join("");
    return '<div class="' + wrap + '"><label>' + esc(label) + '</label><select data-path="' + path + '">' + choices + '</select></div>';
  }
  return '<div class="' + wrap + '"><label>' + esc(label) + '</label><input data-path="' + path + '" value="' + esc(value == null ? "" : value) + '" spellcheck="false"></div>';
}
function checkInput(label, path, checked){
  return '<label class="check"><input type="checkbox" data-path="' + path + '"' + (checked ? " checked" : "") + '> ' + esc(label) + '</label>';
}

function modifierKeyDatalist(){
  return '<datalist id="modKeys">' + MOD_KEYS.map(key => '<option value="' + esc(key) + '"></option>').join("") + '</datalist>';
}
function modifierGroupsEditor(groups, prefix){
  const scopeOptions = (DATA.editorSchema.scopes || []).map(item => ({value:item.key, label:item.label + " · " + item.key}));
  const gateOptions = optionList(DATA.editorSchema.gateLabels);
  const scopeList = '<datalist id="scopeKeys">' + scopeOptions.map(item => '<option value="' + esc(item.value) + '">' + esc(item.label) + '</option>').join("") + '</datalist>' +
    '<datalist id="gateKeys">' + gateOptions.map(item => '<option value="' + esc(item.value) + '">' + esc(item.label) + '</option>').join("") + '</datalist>';
  const html = (groups || []).map((group, groupIndex) => {
    const gates = (group.gates || []).map((gate, gateIndex) =>
      '<div class="repeat-row gate"><input list="gateKeys" data-path="' + prefix + "." + groupIndex + ".gates." + gateIndex + '.key" value="' + esc(gate.key || "") + '" placeholder="限定键" spellcheck="false">' +
        '<input data-path="' + prefix + "." + groupIndex + ".gates." + gateIndex + '.value" value="' + esc(gate.value || "") + '" spellcheck="false">' +
        '<button type="button" class="mini-btn danger" data-mod-action="del-gate" data-mod-target="' + prefix + '" data-mod-group="' + groupIndex + '" data-mod-row="' + gateIndex + '">×</button></div>').join("");
    const items = (group.items || []).map((item, itemIndex) =>
      '<div class="repeat-row"><input list="modKeys" data-path="' + prefix + "." + groupIndex + ".items." + itemIndex + '.key" value="' + esc(item.key || "") + '" placeholder="修正键" spellcheck="false">' +
      '<input data-path="' + prefix + "." + groupIndex + ".items." + itemIndex + '.value" value="' + esc(item.value || "") + '" placeholder="数值" spellcheck="false">' +
      '<button type="button" class="mini-btn danger" data-mod-action="del-item" data-mod-target="' + prefix + '" data-mod-group="' + groupIndex + '" data-mod-row="' + itemIndex + '">×</button></div>').join("");
    return '<div class="group-box"><div class="group-head"><input list="scopeKeys" data-path="' + prefix + "." + groupIndex + '.scope" value="' + esc(group.scope || "") + '" placeholder="修正作用域" spellcheck="false">' +
      '<button type="button" class="mini-btn danger" data-mod-action="del-group" data-mod-target="' + prefix + '" data-mod-group="' + groupIndex + '">删除作用域</button></div>' +
      '<div class="section-title">限定条件</div>' + (gates || '<p class="empty">无</p>') +
      '<button type="button" class="mini-btn" data-mod-action="add-gate" data-mod-target="' + prefix + '" data-mod-group="' + groupIndex + '">+ 限定</button>' +
      '<div class="section-title">修正项</div>' + (items || '<p class="empty">无</p>') +
      '<button type="button" class="mini-btn" data-mod-action="add-item" data-mod-target="' + prefix + '" data-mod-group="' + groupIndex + '">+ 修正</button></div>';
  }).join("");
  return scopeList + html + '<button type="button" class="mini-btn" data-mod-action="add-group" data-mod-target="' + prefix + '">+ 新增修正作用域</button>';
}
function conditionsEditor(draft, prefix){
  return Object.entries(DATA.editorSchema.conditions || {}).map(([key, label]) =>
    fieldInput(label + " · " + key, prefix + "conditions." + key, (draft.conditions || {})[key] || "", {type:"textarea", full:true})).join("");
}
function tradeNeedsEditor(needs, prefix){
  const goods = (DATA.tradeCatalog.goods || []).map(item => ({value:item.key, label:item.name + " · " + item.key}));
  const categories = (DATA.tradeCatalog.categories || []).map(item => ({value:item.key, label:item.name + " · " + item.key}));
  const html = (needs || []).map((need, index) => {
    const base = prefix + "." + index;
    const gates = (need.gates || []).map((gate, gateIndex) =>
      '<div class="repeat-row gate"><input data-path="' + base + '.gates.' + gateIndex + '.key" value="' + esc(gate.key || "") + '" placeholder="限定键" spellcheck="false">' +
      '<input data-path="' + base + '.gates.' + gateIndex + '.value" value="' + esc(gate.value || "") + '" placeholder="值" spellcheck="false">' +
      '<button type="button" class="mini-btn danger" data-gate-action="del" data-gate-target="' + base + '.gates" data-gate-index="' + gateIndex + '">×</button></div>').join("");
    return '<div class="group-box"><div class="group-head"><span class="modal-sub">商品需求 ' + (index + 1) + '</span>' +
      '<button type="button" class="mini-btn danger" data-need-action="del" data-need-target="' + prefix + '" data-need-index="' + index + '">删除</button></div>' +
      '<div class="form-grid">' +
        fieldInput("商品", base + ".tradeGood", need.tradeGood || "", {type:"select", options:[{value:"",label:"— 不使用商品 —"}].concat(goods)}) +
        fieldInput("商品类", base + ".tradeGoodCategory", need.tradeGoodCategory || "", {type:"select", options:[{value:"",label:"— 不使用商品类 —"}].concat(categories)}) +
        fieldInput("数量", base + ".amount", need.amount || "1") +
        fieldInput("可重复次数", base + ".multiple", need.multiple || "") +
      '</div><div class="check-row">' + checkInput("跳过内部补足", base + ".skip", need.skip) + '</div>' +
      '<div class="section-title">限定条件</div>' + (gates || '<p class="empty">无</p>') +
      '<button type="button" class="mini-btn" data-gate-action="add" data-gate-target="' + base + '.gates">+ 限定</button>' +
      '<div class="section-title">商品修正</div>' + modifierGroupsEditor(need.modifiers, base + ".modifiers") + '</div>';
  }).join("");
  return html + '<button type="button" class="mini-btn" data-need-action="add" data-need-target="' + prefix + '">+ 新增商品需求</button>';
}
function extrasEditor(extras, prefix){
  const html = (extras || []).map((extra, index) => {
    const base = prefix + "." + index;
    return '<div class="group-box"><div class="repeat-row"><input data-path="' + base + '.key" value="' + esc(extra.key || "") + '" placeholder="字段名" spellcheck="false">' +
      (extra.block ? '<textarea data-path="' + base + '.body" rows="3" placeholder="脚本块内容">' + esc(extra.body || "") + '</textarea>' :
        '<input data-path="' + base + '.value" value="' + esc(extra.value || "") + '" placeholder="值" spellcheck="false">') +
      '<button type="button" class="mini-btn danger" data-extra-action="del" data-extra-target="' + prefix + '" data-extra-index="' + index + '">×</button></div>' +
      '<div class="check-row">' + checkInput("脚本块", base + ".block", extra.block) + '</div></div>';
  }).join("");
  return html + '<button type="button" class="mini-btn" data-extra-action="add" data-extra-target="' + prefix + '">+ 新增字段</button>';
}
function backgroundsEditor(backgrounds){
  const html = (backgrounds || []).map((background, index) =>
    '<div class="group-box"><div class="repeat-row"><input data-path="backgrounds.' + index + '.reference" value="' + esc(background.reference || "") + '" placeholder="图片路径" spellcheck="false">' +
    '<textarea data-path="backgrounds.' + index + '.trigger" rows="2" placeholder="trigger 条件（可留空）">' + esc(background.trigger || "") + '</textarea>' +
    '<button type="button" class="mini-btn danger" data-background-action="del" data-background-index="' + index + '">×</button></div></div>').join("");
  return html + '<button type="button" class="mini-btn" data-background-action="add">+ 新增背景</button>';
}
function poolEditor(district){
  const chains = (EDIT.model.chains || []).filter(chain => chain.districtId === district.id && (chain.levels[0] || {}).id !== district.primary);
  if(!chains.length) return '<p class="empty">主建筑不进入建筑池；其他建筑链可在此勾选。</p>';
  return '<div class="check-row">' + chains.map(chain => {
    const head = (chain.levels || [])[0] || {};
    const checked = (district.pool || []).includes(head.id);
    return '<label class="check"><input type="checkbox" data-pool-chain="' + esc(head.id || "") + '"' + (checked ? " checked" : "") + '> ' + esc(chain.name || chain.id) + '</label>';
  }).join("") + '</div>';
}

function openLevelEditor(chainId){
  if(!EDIT.active) return;
  const displayDistrict = DATA.districts[state.d];
  const displayChain = DATA.chains[displayDistrict.chainIds[state.b]];
  const targetId = chainId || (displayChain && displayChain.key);
  const chain = modelChain(targetId);
  if(!chain){ toast("找不到该建筑链"); return; }
  EDIT.editorKind = "level";
  EDIT.chainDraft = deepClone(chain);
  EDIT.chainOriginalLevelIds = (chain.levels || []).map(level => level.id);
  EDIT.levelIndex = 0;
  if(displayChain && displayChain.key === targetId){
    const targetLevel = displayChain.levels[state.l];
    const found = (chain.levels || []).findIndex(level => level.id === targetLevel.key);
    if(found >= 0) EDIT.levelIndex = found;
  }
  EDIT.draft = EDIT.chainDraft;
  EDIT.draftTab = "basic";
  renderLevelEditor();
}

function renderLevelEditor(){
  const chain = EDIT.chainDraft;
  const levels = chain.levels || [];
  if(!levels.length){ closeModal(); return; }
  EDIT.levelIndex = Math.min(Math.max(EDIT.levelIndex, 0), levels.length - 1);
  const index = EDIT.levelIndex;
  const level = levels[index];
  if(level.flagsText === undefined) level.flagsText = (level.flags || []).join(" ");
  const prefix = "levels." + index;
  const isNewLevel = !EDIT.chainOriginalLevelIds.includes(level.id) || EDIT.newChains.has(chain.id);
  const levelTabs = levels.map((item, itemIndex) =>
    '<button type="button" class="lv-tab ' + (itemIndex === index ? "active" : "") + '" data-edit-level="' + itemIndex + '">' +
    '<span class="lv-idx">' + (itemIndex + 1) + '</span><span>' + esc(item.name || item.id) + '</span></button>').join("");
  const tabNames = [["basic","基础"],["modifiers","修正"],["conditions","条件"],["trade","商品"],["effects","效果"],["extras","其他字段"]];
  const tabBar = '<div class="tab-bar">' + tabNames.map(([key,label]) =>
    '<button type="button" class="tab-btn ' + (EDIT.draftTab === key ? "active" : "") + '" data-editor-tab="' + key + '">' + label + '</button>').join("") + '</div>';
  const panels = {
    basic:
      '<div class="form-grid">' +
        fieldInput("等级键名", prefix + ".id", level.id, {full:false}) +
        fieldInput("等级显示名", prefix + ".name", level.name) +
        fieldInput("类型图标", prefix + ".typeIcon", level.typeIcon) +
        fieldInput("效果说明", prefix + ".effectDesc", level.effectDesc) +
        fieldInput("金币花费", prefix + ".costGold", level.costGold) +
        fieldInput("威望花费", prefix + ".costPrestige", level.costPrestige) +
        fieldInput("虔诚花费", prefix + ".costPiety", level.costPiety) +
        fieldInput("建造工期（天）", prefix + ".constructionTime", level.constructionTime) +
        fieldInput("区划等级要求", prefix + ".districtLevelRequirement", level.districtLevelRequirement) +
        fieldInput("征召兵", prefix + ".levy", level.levy) +
        fieldInput("最大守军", prefix + ".maxGarrison", level.maxGarrison) +
        fieldInput("守军补充系数", prefix + ".garrisonReinforcementFactor", level.garrisonReinforcementFactor) +
        fieldInput("标记（空格分隔）", prefix + ".flagsText", level.flagsText) +
        fieldInput("等级描述", prefix + ".desc", level.desc, {type:"textarea", full:true}) +
        fieldInput("cost 脚本块", prefix + ".costRaw", level.costRaw, {type:"textarea", full:true}) +
      '</div><div class="check-row" style="margin-top:10px">' +
        checkInput("条件不满足时仍显示", prefix + ".showDisabled", level.showDisabled) +
        checkInput("图形背景", prefix + ".isGraphicalBackground", level.isGraphicalBackground) +
      '</div>',
    modifiers: modifierKeyDatalist() + modifierGroupsEditor(level.modifiers, prefix + ".modifiers"),
    conditions: conditionsEditor(level, prefix + "."),
    trade: tradeNeedsEditor(level.tradeNeeds, prefix + ".tradeNeeds"),
    effects:
      '<div class="form-grid">' +
        fieldInput("开工时 · on_start", prefix + ".effects.on_start", (level.effects || {}).on_start || "", {type:"textarea", full:true}) +
        fieldInput("完工时 · on_complete", prefix + ".effects.on_complete", (level.effects || {}).on_complete || "", {type:"textarea", full:true}) +
        fieldInput("取消时 · on_cancelled", prefix + ".effects.on_cancelled", (level.effects || {}).on_cancelled || "", {type:"textarea", full:true}) +
      '</div>',
    extras: extrasEditor(level.extras, prefix + ".extras")
  };
  const html =
    '<div class="modal-head"><div><h2 class="modal-title">编辑建筑</h2><div class="modal-sub">' + esc(chain.id) + ' · ' + esc(DATA.districts[state.d].name) + '</div></div>' +
      '<button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="form-grid">' +
      fieldInput("建筑链名称", "name", chain.name) +
      fieldInput("建筑链描述", "desc", chain.desc, {type:"textarea", full:true}) +
    '</div>' +
    '<div class="section-title">等级 <button type="button" class="mini-btn" data-level-action="add">+ 新增等级</button></div>' +
    '<div class="lv-tabs" style="padding-top:0">' + levelTabs + '</div>' +
    '<div class="check-row" style="margin-bottom:6px">' +
      '<button type="button" class="mini-btn" data-level-action="up">上移本级</button>' +
      '<button type="button" class="mini-btn" data-level-action="down">下移本级</button>' +
      '<button type="button" class="mini-btn danger" data-level-action="del">删除本级</button>' +
      (isNewLevel ? '<span class="modal-sub">新等级</span>' : '<span class="modal-sub">已有等级 · 键名只读</span>') +
    '</div>' + tabBar +
    '<div class="editor-panel active">' + (panels[EDIT.draftTab] || panels.basic) + '</div>' +
    '<div class="modal-footer"><button type="button" class="btn danger" data-level-action="del-chain">删除整条建筑链</button>' +
      '<button type="button" class="btn" data-close="1">取消</button>' +
      '<button type="button" class="btn primary" data-editor-save="level">保存建筑</button></div>';
  openModal(html, true);
  const keyInput = modalRoot.querySelector('[data-path="' + prefix + '.id"]');
  if(keyInput && (!isNewLevel || index === 0)) keyInput.disabled = true;
}

function openDistrictEditor(districtId){
  if(!EDIT.active) return;
  EDIT.editorKind = "district";
  let draft;
  if(districtId){
    const source = modelDistrict(districtId);
    if(!source){ toast("找不到该区划"); return; }
    draft = deepClone(source);
    EDIT.isNewDistrict = false;
  } else {
    const id = uniqueId("taga_new_district", allDistrictIds());
    draft = {
      id: id, name: "新区划", desc: "", flavor: "", type: "regular", color: "district_rural",
      primary: "", canBeReplaced: true, showDisabled: false, conditions: {}, rebuildCost: "",
      backgrounds: [], pool: [], extras: []
    };
    EDIT.isNewDistrict = true;
    EDIT.createPrimary = true;
  }
  EDIT.districtDraft = draft;
  EDIT.draft = draft;
  renderDistrictEditor();
}

function renderDistrictEditor(){
  const draft = EDIT.districtDraft;
  const chains = (EDIT.model.chains || []).filter(chain => chain.districtId === draft.id);
  const primaryOptions = [{value:"", label:"— 未指定 —"}].concat(chains.map(chain => ({value:(chain.levels[0] || {}).id || chain.id, label:chain.name + " · " + chain.id})));
  const typeOptions = Object.entries(DATA.editorSchema.districtTypes || {}).map(([value,label]) => ({value, label:label + " · " + value}));
  const colorOptions = Object.keys(DATA.editorSchema.districtColors || {}).map(value => ({value, label:(DATA.editorSchema.districtColorLabels[value] || value) + " · " + value}));
  const html =
    '<div class="modal-head"><div><h2 class="modal-title">' + (EDIT.isNewDistrict ? "新建区划" : "编辑区划") + '</h2><div class="modal-sub">' + esc(draft.id) + '</div></div>' +
      '<button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="form-grid">' +
      fieldInput("区划键名", "id", draft.id) +
      fieldInput("显示名", "name", draft.name) +
      fieldInput("类型", "type", draft.type, {type:"select", options:typeOptions}) +
      fieldInput("色彩", "color", draft.color, {type:"select", options:colorOptions}) +
      fieldInput("主建筑", "primary", draft.primary, {type:"select", options:primaryOptions}) +
      fieldInput("描述", "desc", draft.desc, {type:"textarea", full:true}) +
      fieldInput("风味描述", "flavor", draft.flavor, {type:"textarea", full:true}) +
      fieldInput("重建花费", "rebuildCost", draft.rebuildCost, {type:"textarea", full:true}) +
    '</div><div class="check-row" style="margin-top:10px">' +
      checkInput("可被替换", "canBeReplaced", draft.canBeReplaced) +
      checkInput("显示禁用", "showDisabled", draft.showDisabled) +
      (EDIT.isNewDistrict ? checkInput("同时创建默认主建筑", "createPrimary", EDIT.createPrimary) : '') +
    '</div>' +
    '<div class="section-title">区划条件</div>' + conditionsEditor(draft, "") +
    '<div class="section-title">建筑池</div>' + poolEditor(draft) +
    '<div class="section-title">区划背景</div>' + backgroundsEditor(draft.backgrounds) +
    '<div class="section-title">其他字段</div>' + extrasEditor(draft.extras, "extras") +
    '<div class="modal-footer">' +
      (EDIT.isNewDistrict ? '' : '<button type="button" class="btn danger" data-district-action="del">删除区划</button>') +
      '<button type="button" class="btn" data-close="1">取消</button>' +
      '<button type="button" class="btn primary" data-editor-save="district">保存区划</button></div>';
  openModal(html, true);
  const idInput = modalRoot.querySelector('[data-path="id"]');
  if(idInput && !EDIT.isNewDistrict) idInput.disabled = true;
}

function openChainCreator(){
  if(!EDIT.active) return;
  const districtId = DATA.districts[state.d].key;
  const district = modelDistrict(districtId);
  if(!district){ toast("请先选择一个可编辑的区划"); return; }
  const used = allLevelIds();
  allChainIds().forEach(value => used.add(value));
  const id = uniqueId(district.id + "_new", used);
  EDIT.editorKind = "chain-new";
  EDIT.newChainDistrict = districtId;
  EDIT.newChainDraft = {id: id, name: "新建筑链", desc: "", primary: !district.primary, levelName: "第一级"};
  EDIT.draft = EDIT.newChainDraft;
  renderChainCreator();
}

function renderChainCreator(){
  const draft = EDIT.newChainDraft;
  openModal(
    '<div class="modal-head"><div><h2 class="modal-title">新建建筑链</h2><div class="modal-sub">' + esc(EDIT.newChainDistrict) + '</div></div><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="form-grid">' +
      fieldInput("建筑键名（同时作为首级键名）", "id", draft.id) +
      fieldInput("建筑链名称", "name", draft.name) +
      fieldInput("首级名称", "levelName", draft.levelName) +
      fieldInput("建筑链描述", "desc", draft.desc, {type:"textarea", full:true}) +
    '</div><div class="check-row" style="margin-top:10px">' + checkInput("设为本区划主建筑", "primary", draft.primary) + '</div>' +
    '<div class="modal-footer"><button type="button" class="btn" data-close="1">取消</button><button type="button" class="btn primary" data-editor-save="chain">创建</button></div>',
    false
  );
}

function openImportEditor(){
  if(!EDIT.active) return;
  EDIT.editorKind = "import";
  openModal(
    '<div class="modal-head"><div><h2 class="modal-title">导入</h2><div class="modal-sub">支持完整编辑模型 JSON</div></div><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
    '<div class="field full"><label>选择 JSON 文件</label><input type="file" id="importFile" accept=".json,application/json"></div>' +
    '<div class="field full" style="margin-top:10px"><label>或粘贴 JSON（districts / chains 或完整保存载荷）</label><textarea id="importText" rows="14" spellcheck="false" placeholder="{ &quot;districts&quot;: [...], &quot;chains&quot;: [...] }"></textarea></div>' +
    '<p class="empty">导入会替换当前编辑模型，不会立即写入模组文件；确认后按 Ctrl+S 保存。</p>' +
    '<div class="modal-footer"><button type="button" class="btn" data-close="1">取消</button><button type="button" class="btn primary" data-import-apply="1">导入到编辑模型</button></div>',
    true
  );
  const fileInput = document.getElementById("importFile");
  fileInput.addEventListener("change", () => {
    const file = fileInput.files && fileInput.files[0];
    if(!file) return;
    const reader = new FileReader();
    reader.onload = () => { document.getElementById("importText").value = String(reader.result || ""); };
    reader.readAsText(file, "utf-8");
  });
}

function applyLevelDraft(){
  const chain = EDIT.chainDraft;
  const levels = chain.levels || [];
  if(!levels.length){ alert("建筑链至少需要一个等级"); return; }
  if(String(levels[0].id) !== String(chain.id)){ alert("首级键名必须与建筑链键名一致"); return; }
  levels.forEach(level => {
    if(level.flagsText !== undefined){
      level.flags = String(level.flagsText).split(/[\s,]+/).filter(Boolean);
      delete level.flagsText;
    }
  });
  if(!String(chain.name || "").trim()) chain.name = chain.id;
  const existing = modelChain(chain.id);
  if(existing){
    Object.assign(existing, chain);
  } else {
    EDIT.model.chains.push(chain);
    EDIT.newChains.add(chain.id);
  }
  const submittedIds = new Set(levels.map(level => level.id));
  levels.forEach(level => {
    if(EDIT.chainOriginalLevelIds.includes(level.id)) EDIT.dirtyLevels.add(level.id);
    else EDIT.newLevels.add(level.id);
  });
  EDIT.chainOriginalLevelIds.forEach(id => { if(!submittedIds.has(id)) EDIT.deletedLevels.add(id); });
  EDIT.dirtyChains.add(chain.id);
  const district = modelDistrict((EDIT.model.chains.find(item => item.id === chain.id) || {}).districtId);
  if(district) EDIT.dirtyDistricts.add(district.id);
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  render();
  toast("建筑修改已进入待保存队列");
}

function applyDistrictDraft(){
  const draft = EDIT.districtDraft;
  if(!String(draft.id || "").match(/^[a-z][a-z0-9_]*$/)){ alert("区划键名只能使用小写字母、数字与下划线"); return; }
  if(!String(draft.name || "").trim()){ alert("区划需要显示名"); return; }
  if(EDIT.isNewDistrict){
    if(EDIT.createPrimary && !draft.primary){
      const used = allLevelIds();
      const chainId = uniqueId(draft.id + "_seat", used);
      const level = {
        id: chainId, name: draft.name + "主建筑", desc: "", typeIcon: "", costGold: "", costPrestige: "", costPiety: "",
        costRaw: "", constructionTime: "", districtLevelRequirement: "1", levy: "", maxGarrison: "",
        garrisonReinforcementFactor: "", showDisabled: false, isGraphicalBackground: false, effectDesc: "",
        flags: [], conditions: {}, modifiers: [], ai: "", tradeNeeds: [], effects: {}, extras: []
      };
      EDIT.model.chains.push({id: chainId, name: draft.name + "主建筑", desc: "", districtId: draft.id, levels: [level]});
      EDIT.newChains.add(chainId);
      EDIT.newLevels.add(chainId);
      draft.primary = chainId;
    }
    EDIT.model.districts.push(draft);
    EDIT.newDistricts.add(draft.id);
  } else {
    const existing = modelDistrict(draft.id);
    if(existing) Object.assign(existing, draft);
    EDIT.dirtyDistricts.add(draft.id);
  }
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  render();
  toast("区划修改已进入待保存队列");
}

function applyChainDraft(){
  const draft = EDIT.newChainDraft;
  if(!String(draft.id || "").match(/^[a-z][a-z0-9_]*$/)){ alert("建筑键名只能使用小写字母、数字与下划线"); return; }
  if(!String(draft.name || "").trim()){ alert("建筑链需要名称"); return; }
  const district = modelDistrict(EDIT.newChainDistrict);
  if(!district){ alert("找不到目标区划"); return; }
  if(modelChain(draft.id)){ alert("建筑键名已存在"); return; }
  if(allLevelIds().has(draft.id)){ alert("建筑键名与已有等级键冲突"); return; }
  const level = {
    id: draft.id, name: draft.levelName || draft.name, desc: "", typeIcon: "", costGold: "", costPrestige: "", costPiety: "",
    costRaw: "", constructionTime: "", districtLevelRequirement: "1", levy: "", maxGarrison: "",
    garrisonReinforcementFactor: "", showDisabled: false, isGraphicalBackground: false, effectDesc: "",
    flags: [], conditions: {}, modifiers: [], ai: "", tradeNeeds: [], effects: {}, extras: []
  };
  const chain = {id: draft.id, name: draft.name, desc: draft.desc, districtId: district.id, levels: [level]};
  EDIT.model.chains.push(chain);
  EDIT.newChains.add(chain.id);
  EDIT.newLevels.add(chain.id);
  if(draft.primary || !district.primary){
    district.primary = chain.id;
  } else {
    district.pool = district.pool || [];
    if(!district.pool.includes(chain.id)) district.pool.push(chain.id);
  }
  EDIT.dirtyDistricts.add(district.id);
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  render();
  toast("建筑链已创建，保存后可在页面中查看");
}

function deleteLevelDraft(){
  const chain = EDIT.chainDraft;
  if(EDIT.levelIndex === 0){ alert("首级是建筑链的链首，不能删除；请删除整条建筑链或调整数据文件"); return; }
  if((chain.levels || []).length <= 1){ alert("建筑链至少需要一个等级"); return; }
  const removed = chain.levels.splice(EDIT.levelIndex, 1)[0];
  if(EDIT.newLevels.has(removed.id)) EDIT.newLevels.delete(removed.id);
  else EDIT.deletedLevels.add(removed.id);
  (EDIT.model.districts || []).forEach(district => {
    if((district.pool || []).includes(removed.id)){
      district.pool = district.pool.filter(id => id !== removed.id);
      EDIT.dirtyDistricts.add(district.id);
    }
  });
  EDIT.levelIndex = Math.max(0, EDIT.levelIndex - 1);
  EDIT.dirtyChains.add(chain.id);
  EDIT.dirty = true;
  renderLevelEditor();
}

function addLevelDraft(){
  const chain = EDIT.chainDraft;
  const used = allLevelIds();
  const id = uniqueId(chain.id + "_" + String((chain.levels || []).length + 1).padStart(2, "0"), used);
  chain.levels.push({
    id: id, name: "新等级 " + (chain.levels.length + 1), desc: "", typeIcon: "", costGold: "", costPrestige: "", costPiety: "",
    costRaw: "", constructionTime: "", districtLevelRequirement: "1", levy: "", maxGarrison: "",
    garrisonReinforcementFactor: "", showDisabled: false, isGraphicalBackground: false, effectDesc: "",
    flags: [], conditions: {}, modifiers: [], ai: "", tradeNeeds: [], effects: {}, extras: []
  });
  EDIT.levelIndex = chain.levels.length - 1;
  EDIT.newLevels.add(id);
  EDIT.dirtyChains.add(chain.id);
  EDIT.dirty = true;
  renderLevelEditor();
}

function moveLevelDraft(direction){
  const chain = EDIT.chainDraft;
  const index = EDIT.levelIndex;
  const target = index + direction;
  if(index === 0 || target === 0 || target < 0 || target >= chain.levels.length){
    alert("首级不可移动，其他等级可在非首位之间调整");
    return;
  }
  const items = chain.levels;
  [items[index], items[target]] = [items[target], items[index]];
  EDIT.levelIndex = target;
  EDIT.dirtyChains.add(chain.id);
  EDIT.dirty = true;
  renderLevelEditor();
}

function deleteChainDraft(){
  const chain = EDIT.chainDraft;
  if(!confirm("确定删除整条建筑链 " + chain.id + " ？")) return;
  const index = (EDIT.model.chains || []).findIndex(item => item.id === chain.id);
  if(index >= 0) EDIT.model.chains.splice(index, 1);
  if(EDIT.newChains.has(chain.id)) EDIT.newChains.delete(chain.id);
  else EDIT.deletedChains.add(chain.id);
  (chain.levels || []).forEach(level => {
    if(EDIT.newLevels.has(level.id)) EDIT.newLevels.delete(level.id);
    else EDIT.deletedLevels.add(level.id);
  });
  const district = modelDistrict(chain.districtId);
  if(district){
    const removedLevels = new Set((chain.levels || []).map(level => level.id));
    district.pool = (district.pool || []).filter(id => !removedLevels.has(id) && id !== chain.id);
    if(district.primary === chain.id) district.primary = "";
    EDIT.dirtyDistricts.add(district.id);
  }
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  render();
}

function deleteDistrictDraft(){
  const draft = EDIT.districtDraft;
  if(!confirm("确定删除区划 " + draft.id + " 及其建筑链？")) return;
  const index = (EDIT.model.districts || []).findIndex(item => item.id === draft.id);
  if(index >= 0) EDIT.model.districts.splice(index, 1);
  if(EDIT.newDistricts.has(draft.id)) EDIT.newDistricts.delete(draft.id);
  else EDIT.deletedDistricts.add(draft.id);
  const chains = (EDIT.model.chains || []).filter(chain => chain.districtId === draft.id);
  chains.forEach(chain => {
    const ci = EDIT.model.chains.findIndex(item => item.id === chain.id);
    if(ci >= 0) EDIT.model.chains.splice(ci, 1);
    if(EDIT.newChains.has(chain.id)) EDIT.newChains.delete(chain.id);
    else EDIT.deletedChains.add(chain.id);
    (chain.levels || []).forEach(level => {
      if(EDIT.newLevels.has(level.id)) EDIT.newLevels.delete(level.id);
      else EDIT.deletedLevels.add(level.id);
    });
  });
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  state.d = Math.min(state.d, DATA.districts.length - 1);
  render();
}

function rerenderEditor(){
  if(EDIT.editorKind === "level") renderLevelEditor();
  else if(EDIT.editorKind === "district") renderDistrictEditor();
  else if(EDIT.editorKind === "chain-new") renderChainCreator();
  else if(EDIT.editorKind === "import") openImportEditor();
}

function applyImport(){
  const text = (document.getElementById("importText") || {}).value || "";
  if(!text.trim()){ alert("请粘贴 JSON 或选择文件"); return; }
  let parsed;
  try{ parsed = JSON.parse(text); }catch(error){ alert("JSON 解析失败：" + error.message); return; }
  const model = parsed.editor || parsed;
  if(!model || !Array.isArray(model.districts) || !Array.isArray(model.chains)){ alert("JSON 需要包含 districts 与 chains 数组"); return; }
  if(!confirm("导入会替换当前编辑模型，确定继续？")) return;
  EDIT.model = deepClone(model);
  clearEditTracking();
  const oldDistricts = new Set((DATA.editor.districts || []).map(item => item.id));
  const oldChains = new Set((DATA.editor.chains || []).map(item => item.id));
  const oldLevels = new Set((DATA.editor.chains || []).flatMap(chain => (chain.levels || []).map(level => level.id)));
  const newDistricts = new Set((EDIT.model.districts || []).map(item => item.id));
  const newChains = new Set((EDIT.model.chains || []).map(item => item.id));
  const newLevels = new Set((EDIT.model.chains || []).flatMap(chain => (chain.levels || []).map(level => level.id)));
  EDIT.model.districts.forEach(item => { if(oldDistricts.has(item.id)) EDIT.dirtyDistricts.add(item.id); else EDIT.newDistricts.add(item.id); });
  EDIT.model.chains.forEach(chain => {
    if(oldChains.has(chain.id)) EDIT.dirtyChains.add(chain.id); else EDIT.newChains.add(chain.id);
    (chain.levels || []).forEach(level => { if(oldLevels.has(level.id)) EDIT.dirtyLevels.add(level.id); else EDIT.newLevels.add(level.id); });
  });
  oldDistricts.forEach(id => { if(!newDistricts.has(id)) EDIT.deletedDistricts.add(id); });
  oldChains.forEach(id => { if(!newChains.has(id)) EDIT.deletedChains.add(id); });
  oldLevels.forEach(id => { if(!newLevels.has(id)) EDIT.deletedLevels.add(id); });
  EDIT.dirty = true;
  updateEditUi();
  closeModal();
  render();
  toast("已导入编辑模型，按 Ctrl+S 保存");
}

function validateEditModel(){
  const errors = [];
  const idPattern = /^[a-z][a-z0-9_]*$/;
  const districtIds = new Set();
  const chainIds = new Set();
  const levelIds = new Set();
  (EDIT.model.districts || []).forEach(district => {
    if(!idPattern.test(district.id || "")) errors.push("区划键名无效：" + district.id);
    if(districtIds.has(district.id)) errors.push("区划键名重复：" + district.id);
    districtIds.add(district.id);
  });
  (EDIT.model.chains || []).forEach(chain => {
    if(!idPattern.test(chain.id || "")) errors.push("建筑键名无效：" + chain.id);
    if(chainIds.has(chain.id)) errors.push("建筑键名重复：" + chain.id);
    chainIds.add(chain.id);
    if(!districtIds.has(chain.districtId)) errors.push("建筑链 " + chain.id + " 指向不存在的区划");
    const levels = chain.levels || [];
    if(!levels.length) errors.push("建筑链 " + chain.id + " 没有等级");
    if(levels.length && levels[0].id !== chain.id) errors.push("建筑链 " + chain.id + " 的首级键名不一致");
    levels.forEach(level => {
      if(!idPattern.test(level.id || "")) errors.push("建筑键名无效：" + level.id);
      if(levelIds.has(level.id)) errors.push("建筑键名重复：" + level.id);
      levelIds.add(level.id);
      (level.tradeNeeds || []).forEach(need => {
        if(!need.tradeGood && !need.tradeGoodCategory) errors.push(level.id + " 有未指定商品的需求");
        if(need.tradeGood && need.tradeGoodCategory) errors.push(level.id + " 的商品需求不能同时指定商品与商品类");
        if(need.tradeGood && !TRADE_GOODS.has(need.tradeGood)) errors.push(level.id + " 引用了不存在的商品：" + need.tradeGood);
        if(need.tradeGoodCategory && !TRADE_CATEGORIES.has(need.tradeGoodCategory)) errors.push(level.id + " 引用了不存在的商品类：" + need.tradeGoodCategory);
      });
    });
  });
  (EDIT.model.districts || []).forEach(district => {
    if(!district.primary) errors.push("区划 " + district.id + " 没有主建筑");
    else if(!levelIds.has(district.primary)) errors.push("区划 " + district.id + " 的主建筑不存在：" + district.primary);
    else {
      const owner = (EDIT.model.chains || []).find(chain =>
        (chain.levels || []).some(level => level.id === district.primary));
      if(owner && owner.districtId !== district.id) errors.push("区划 " + district.id + " 的主建筑不属于该区划");
    }
  });
  return errors;
}

function buildSavePayload(){
  EDIT.model.chains.forEach(chain => (chain.levels || []).forEach(level => {
    if(level.flagsText !== undefined){
      level.flags = String(level.flagsText).split(/[\s,]+/).filter(Boolean);
      delete level.flagsText;
    }
  }));
  return {
    baseHash: DATA.meta.sourceHash,
    districts: EDIT.model.districts,
    chains: EDIT.model.chains,
    dirty: {
      districts: Array.from(EDIT.dirtyDistricts),
      chains: Array.from(EDIT.dirtyChains),
      levels: Array.from(EDIT.dirtyLevels)
    },
    new: {
      districts: Array.from(EDIT.newDistricts),
      chains: Array.from(EDIT.newChains),
      levels: Array.from(EDIT.newLevels)
    },
    deleted: {
      districts: Array.from(EDIT.deletedDistricts),
      chains: Array.from(EDIT.deletedChains),
      levels: Array.from(EDIT.deletedLevels)
    }
  };
}

function exportEdits(){
  if(!EDIT.active || !EDIT.model){ toast("请先进入编辑模式"); return; }
  downloadEdits(buildSavePayload());
}

function saveEdits(){
  if(!EDIT.active || !EDIT.model){ toast("请先进入编辑模式"); return; }
  if(!EDIT.dirty){ toast("没有需要保存的修改"); return; }
  const errors = validateEditModel();
  if(errors.length){
    openModal('<div class="modal-head"><h2 class="modal-title">无法保存</h2><button type="button" class="btn modal-close" data-close="1">关闭</button></div>' +
      '<div class="help-grid">' + errors.slice(0, 30).map(error => '<div class="help-item">' + esc(error) + '</div>').join("") + '</div>' +
      '<div class="modal-footer"><button type="button" class="btn" data-close="1">返回修改</button></div>');
    return;
  }
  const payload = buildSavePayload();
  if(!/^https?:$/.test(location.protocol)){
    downloadEdits(payload);
    return;
  }
  fetch("api/save", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload)
  }).then(response => response.json().then(data => ({ok:response.ok, data:data}))).then(result => {
    if(!result.ok || !result.data.ok){
      throw new Error((result.data && result.data.error) || "保存失败");
    }
    EDIT.dirty = false;
    updateEditUi();
    toast("已写入模组文件，正在刷新…");
    setTimeout(() => location.reload(), 700);
  }).catch(error => {
    alert("保存失败：" + error.message + "\n\n如果当前不是通过 --serve 打开页面，请使用导出的 JSON 运行 --apply。");
  });
}

function downloadEdits(payload){
  const blob = new Blob([JSON.stringify(payload, null, 2)], {type:"application/json"});
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "taga_atlas_edits.json";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  toast("已下载 taga_atlas_edits.json，运行 --apply 写入模组");
}

modalRoot.addEventListener("input", event => {
  const input = event.target.closest("[data-path]");
  if(!input || !EDIT.draft) return;
  const path = input.dataset.path;
  const value = input.type === "checkbox" ? input.checked : input.value;
  setByPath(EDIT.draft, path, value);
  if(path.endsWith(".tradeGood")){
    const base = path.slice(0, -"tradeGood".length);
    setByPath(EDIT.draft, base + "tradeGoodCategory", "");
    const other = modalRoot.querySelector('[data-path="' + base + 'tradeGoodCategory"]');
    if(other) other.value = "";
  } else if(path.endsWith(".tradeGoodCategory")){
    const base = path.slice(0, -"tradeGoodCategory".length);
    setByPath(EDIT.draft, base + "tradeGood", "");
    const other = modalRoot.querySelector('[data-path="' + base + 'tradeGood"]');
    if(other) other.value = "";
  }
});

modalRoot.addEventListener("change", event => {
  const input = event.target.closest("[data-path]");
  if(input && EDIT.draft){
    const path = input.dataset.path;
    const value = input.type === "checkbox" ? input.checked : input.value;
    setByPath(EDIT.draft, path, value);
    if(path.endsWith(".tradeGood")) setByPath(EDIT.draft, path.slice(0, -"tradeGood".length) + "tradeGoodCategory", "");
    if(path.endsWith(".tradeGoodCategory")) setByPath(EDIT.draft, path.slice(0, -"tradeGoodCategory".length) + "tradeGood", "");
  }
  const pool = event.target.closest("[data-pool-chain]");
  if(pool && EDIT.draft){
    const id = pool.dataset.poolChain;
    const values = new Set(EDIT.draft.pool || []);
    if(pool.checked) values.add(id); else values.delete(id);
    EDIT.draft.pool = Array.from(values);
  }
  const createPrimary = event.target.closest('[data-path="createPrimary"]');
  if(createPrimary) EDIT.createPrimary = createPrimary.checked;
});

modalRoot.addEventListener("click", event => {
  if(event.target.closest("[data-selfcheck]")){ runSelfCheck(); return; }
  if(event.target.closest("[data-close]")){ closeModal(); return; }
  const tab = event.target.closest("[data-editor-tab]");
  if(tab){ EDIT.draftTab = tab.dataset.editorTab; rerenderEditor(); return; }
  const editLevel = event.target.closest("[data-edit-level]");
  if(editLevel){ EDIT.levelIndex = Number(editLevel.dataset.editLevel); rerenderEditor(); return; }
  const levelAction = event.target.closest("[data-level-action]");
  if(levelAction){
    const action = levelAction.dataset.levelAction;
    if(action === "add") addLevelDraft();
    else if(action === "del") deleteLevelDraft();
    else if(action === "up") moveLevelDraft(-1);
    else if(action === "down") moveLevelDraft(1);
    else if(action === "del-chain") deleteChainDraft();
    return;
  }
  const mod = event.target.closest("[data-mod-action]");
  if(mod && EDIT.draft){
    const target = mod.dataset.modTarget;
    const groups = getByPath(EDIT.draft, target) || [];
    const groupIndex = Number(mod.dataset.modGroup);
    const rowIndex = Number(mod.dataset.modRow);
    if(mod.dataset.modAction === "add-group") groups.push({scope:"province_modifier", gates:[], items:[]});
    else if(mod.dataset.modAction === "del-group") groups.splice(groupIndex, 1);
    else if(mod.dataset.modAction === "add-gate") groups[groupIndex].gates.push({key:"terrain", value:""});
    else if(mod.dataset.modAction === "del-gate") groups[groupIndex].gates.splice(rowIndex, 1);
    else if(mod.dataset.modAction === "add-item") groups[groupIndex].items.push({key:"", value:""});
    else if(mod.dataset.modAction === "del-item") groups[groupIndex].items.splice(rowIndex, 1);
    setByPath(EDIT.draft, target, groups);
    rerenderEditor();
    return;
  }
  const gate = event.target.closest("[data-gate-action]");
  if(gate && EDIT.draft){
    const target = gate.dataset.gateTarget;
    const gates = getByPath(EDIT.draft, target) || [];
    if(gate.dataset.gateAction === "add") gates.push({key:"province_size", value:"1"});
    else if(gate.dataset.gateAction === "del") gates.splice(Number(gate.dataset.gateIndex), 1);
    setByPath(EDIT.draft, target, gates);
    rerenderEditor();
    return;
  }
  const need = event.target.closest("[data-need-action]");
  if(need && EDIT.draft){
    const target = need.dataset.needTarget;
    const needs = getByPath(EDIT.draft, target) || [];
    if(need.dataset.needAction === "add") needs.push({tradeGood:"", tradeGoodCategory:"", amount:"1", skip:false, multiple:"", gates:[], modifiers:[]});
    else if(need.dataset.needAction === "del") needs.splice(Number(need.dataset.needIndex), 1);
    setByPath(EDIT.draft, target, needs);
    rerenderEditor();
    return;
  }
  const extra = event.target.closest("[data-extra-action]");
  if(extra && EDIT.draft){
    const target = extra.dataset.extraTarget;
    const extras = getByPath(EDIT.draft, target) || [];
    if(extra.dataset.extraAction === "add") extras.push({key:"", value:"", body:"", block:false});
    else if(extra.dataset.extraAction === "del") extras.splice(Number(extra.dataset.extraIndex), 1);
    setByPath(EDIT.draft, target, extras);
    rerenderEditor();
    return;
  }
  const background = event.target.closest("[data-background-action]");
  if(background && EDIT.draft){
    const backgrounds = EDIT.draft.backgrounds || [];
    if(background.dataset.backgroundAction === "add") backgrounds.push({reference:"", trigger:""});
    else if(background.dataset.backgroundAction === "del") backgrounds.splice(Number(background.dataset.backgroundIndex), 1);
    EDIT.draft.backgrounds = backgrounds;
    rerenderEditor();
    return;
  }
  const districtAction = event.target.closest("[data-district-action]");
  if(districtAction && districtAction.dataset.districtAction === "del"){ deleteDistrictDraft(); return; }
  const save = event.target.closest("[data-editor-save]");
  if(save){
    const kind = save.dataset.editorSave;
    if(kind === "level") applyLevelDraft();
    else if(kind === "district") applyDistrictDraft();
    else if(kind === "chain") applyChainDraft();
    return;
  }
  if(event.target.closest("[data-import-apply]")){ applyImport(); return; }
});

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

function animateCard(selector){
  const card = stage.querySelector(selector);
  if(!card) return;
  if(state.dir > 0) card.classList.add("slide-left");
  else if(state.dir < 0) card.classList.add("slide-right");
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
    editBannerHtml() +
    '<article class="district-card card" style="--accent:' + district.accent + ';--soft:' + district.soft + '" tabindex="0" role="button" aria-label="查看 ' + esc(district.name) + ' 的建筑">' +
      '<div class="district-stripe"></div>' +
      '<div class="district-watermark">' + esc((district.name || "区").slice(0,1)) + '</div>' +
      '<div class="district-head">' +
        '<span class="type-badge">' + esc(district.typeLabel) + '</span>' +
        '<span class="key-chip">' + esc(district.key) + '</span>' +
        (EDIT.active ? '<button type="button" class="mini-btn" data-edit-district="' + esc(district.key) + '">编辑区划</button>' : '') +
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
      backgroundsHtml(district) +
      fieldListHtml(district) +
      '<div class="deck-foot"><span class="deck-count">' + (state.d + 1) + ' / ' + DATA.districts.length + '</span><div class="deck-dots">' + dots + '</div><span class="deck-hint">Q E / ← → 换区划 · D / Enter 进入</span></div>' +
      '<div class="district-foot"><span class="source">' + esc(district.source) + '</span><button class="enter-btn" type="button">查看本区建筑 →</button></div>' +
      rawFold +
    '</article>';
  animateCard(".district-card");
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
    const items = (group.items || []).map(item =>
      '<div class="mod" title="' + esc(item.key) + '"><i class="dot" style="--c:' + (CAT[item.cat] || CAT.other) + '"></i>' +
      '<span class="mod-name">' + esc(item.label) + '</span>' +
      '<span class="mod-val ' + (item.sign > 0 ? "pos" : item.sign < 0 ? "neg" : "") + '">' + esc(item.value) + '</span></div>').join("");
    const gates = (group.gates || []).length
      ? '<div class="gate-row">' + group.gates.map(gate =>
          '<span class="gate"><b>' + esc(gate.label) + '</b> ' + esc(gate.value) + '</span>').join("") + '</div>'
      : "";
    return '<div class="mod-group"><div class="mod-scope">' + esc(group.label) + '<span class="scope-key">' + esc(group.scope) + '</span></div>' +
      gates + '<div class="mod-grid">' + items + '</div></div>';
  }).join("");
}

function tradeNeedsHtml(level){
  if(!level.tradeNeeds || !level.tradeNeeds.length) return '<p class="empty">此等级没有商品需求。</p>';
  return '<div class="needs">' + level.tradeNeeds.map(need => {
    const good = need.tradeGood ? TRADE_GOODS.get(need.tradeGood) : null;
    const category = need.tradeGoodCategory ? TRADE_CATEGORIES.get(need.tradeGoodCategory) : null;
    const color = (good && good.color) || (category && category.color) || "#7a8798";
    const name = need.tradeGoodName || need.categoryName || "未指定商品";
    const tags = [];
    tags.push('<span class="need-tag">数量 ' + esc(need.amountLabel || need.amount || "1") + '</span>');
    if(need.skip) tags.push('<span class="need-tag">跳过内部补足</span>');
    if(need.multiple) tags.push('<span class="need-tag">可重复 ' + esc(need.multiple) + ' 次</span>');
    (need.gates || []).forEach(gate => tags.push('<span class="need-tag">' + esc(gate.label) + '：' + esc(gate.value) + '</span>'));
    const mods = [];
    (need.modifierGroups || []).forEach(group => {
      (group.gates || []).forEach(gate => mods.push('<span class="gate">' + esc(gate.label) + '：' + esc(gate.value) + '</span>'));
      (group.items || []).forEach(item =>
        mods.push('<span class="mod" title="' + esc(item.key) + '"><i class="dot" style="--c:' + (CAT[item.cat] || CAT.other) + '"></i>' +
          '<span class="mod-name">' + esc(item.label) + '</span><span class="mod-val ' + (item.sign > 0 ? "pos" : item.sign < 0 ? "neg" : "") + '">' + esc(item.value) + '</span></span>'));
    });
    return '<div class="need-card"><div class="need-head"><i class="dot" style="--c:' + color + ';width:8px;height:8px;border-radius:50%;flex:0 0 auto"></i>' +
      '<span class="need-name">' + esc(name) + '</span>' +
      '<span class="need-amount">' + esc(need.tradeGood || need.tradeGoodCategory || "") + '</span></div>' +
      '<div class="need-tags">' + tags.join("") + '</div>' +
      (mods.length ? '<div class="need-mods">' + mods.join("") + '</div>' : '') + '</div>';
  }).join("") + '</div>';
}

function effectsHtml(level){
  if(!level.effects || !level.effects.length) return '';
  return '<div class="panel" style="margin-top:15px"><h3>脚本效果 <span class="count">' + level.effects.length + ' 段</span></h3>' +
    level.effects.map(effect => '<div class="effect-block"><div class="effect-title">' + esc(effect.label) + ' · ' + esc(effect.key) + '</div><pre class="raw-code">' + esc(effect.body) + '</pre></div>').join("") + '</div>';
}

function fieldListHtml(level){
  const fields = level.fieldList || [];
  if(!fields.length) return '';
  return '<details class="fold"><summary>全部字段清单 · ' + fields.length + ' 项</summary><div class="fold-body"><table class="fields-table">' +
    fields.map(field => '<tr><td>' + esc(field.key) + '</td><td>' + esc(field.block ? field.body : field.value) + '</td></tr>').join("") +
    '</table></div></details>';
}

function backgroundsHtml(district){
  const backgrounds = district.backgrounds || [];
  if(!backgrounds.length) return '';
  return '<details class="fold"><summary>区划背景 · ' + backgrounds.length + ' 个</summary><div class="fold-body">' +
    backgrounds.map(background => '<div class="effect-block"><div class="effect-title">' + esc(background.reference || "无图片") + '</div>' +
      (background.trigger ? '<pre class="raw-code">' + esc(background.trigger) + '</pre>' : '<p class="empty">无条件</p>') + '</div>').join("") +
    '</div></details>';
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
  if(chain.levels.some(level => (level.tradeNeeds || []).length)){
    rows.push({
      label: "商品需求", scope: "商品", cat: "econ", colorable: false,
      get(level){
        return (level.tradeNeeds || []).map(need => need.tradeGoodName || need.categoryName || "—").join("、") || "—";
      }
    });
  }
  if(chain.levels.some(level => (level.effects || []).length)){
    rows.push({
      label: "脚本效果", scope: "效果", cat: "prestige", colorable: false,
      get(level){ return (level.effects || []).map(effect => effect.label).join("、") || "—"; }
    });
  }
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
    ((level.tradeNeeds || []).length
      ? '<div class="panel" style="margin-top:15px"><h3>商品需求 <span class="count">' + level.tradeNeeds.length + ' 项</span></h3>' + tradeNeedsHtml(level) + '</div>'
      : '') +
    effectsHtml(level) +
    (chain.levels.length > 1
      ? '<details class="fold"><summary>全等级数值对照</summary><div class="fold-body">' + matrixHtml(chain) + '</div></details>'
      : '') +
    fieldListHtml(level) +
    '<details class="fold"><summary>原始定义 · ' + chain.levels.length + ' 个等级</summary><div class="fold-body"><pre class="raw-code">' + esc(chain.raw) + '</pre></div></details>';
}

function renderBuildingDeck(){
  const district = DATA.districts[state.d];
  const chain = DATA.chains[district.chainIds[state.b]];
  const tabs = chain.levels.length > 1
    ? '<div class="lv-tabs" role="tablist">' + chain.levels.map((item,index) =>
        '<button type="button" role="tab" aria-selected="' + (index === state.l) + '" class="lv-tab ' + (index === state.l ? "active" : "") +
        '" data-lv="' + index + '"><span class="lv-idx">' + item.roman + '</span><span>' + esc(item.shortName || item.name) + '</span></button>').join("") +
        '<span class="lv-hint"><kbd>W</kbd><kbd>S</kbd> 切换等级</span></div>'
    : '<div class="tag-row"><span class="mini-tag">单级建筑</span></div>';
  const thumbs = district.chainIds.map((chainId,index) => {
    const item = DATA.chains[chainId];
    return '<button type="button" class="thumb ' + (index === state.b ? "active" : "") + '" data-thumb="' + index + '" title="' + esc(item.key) + '">' +
      (item.primary ? '<i class="primary-mark">主</i>' : '') + '<span>' + esc(item.name) + '</span><small>' + item.levels.length + '级</small></button>';
  }).join("");

  stage.className = "stage detail";
  stage.innerHTML =
    editBannerHtml() +
    '<div class="detail-head">' +
      '<button type="button" class="back-btn" data-back="1">← 返回区划 <kbd>A</kbd></button>' +
      '<div class="crumb"><i class="accent-dot" style="--accent:' + district.accent + ';--soft:' + district.soft + '"></i>' +
        esc(district.name) + '<span class="sep">/</span><span class="here">' + esc(chain.name) + '</span></div>' +
      '<div class="detail-count" id="detailCount">建筑 ' + (state.b + 1) + ' / ' + district.chainIds.length + ' · 等级 ' + (state.l + 1) + ' / ' + chain.levels.length + '</div>' +
      (EDIT.active ? '<button type="button" class="btn" data-edit-chain="' + esc(chain.key) + '">编辑建筑</button>' : '') +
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
    '<div class="detail-hint">← → / Q E 切换建筑 · W S 切换等级 · A / Esc 返回区划 · M 编辑模式 · ? 快捷键</div>';
  animateCard(".chain-card");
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
  updateEditUi();
  renderTopStats();
  if(state.view === "districts") renderDistrictDeck();
  else renderBuildingDeck();
  state.dir = 0;
  updateHash();
}

function enterDistrict(buildingIndex){
  const district = DATA.districts[state.d];
  state.dir = 0;
  state.view = "buildings";
  state.b = Math.min(Math.max(buildingIndex || 0,0), Math.max(district.chainIds.length - 1,0));
  state.l = 0;
  render();
  window.scrollTo(0,0);
}

function backToDistricts(){
  state.dir = 0;
  state.view = "districts";
  state.b = 0;
  state.l = 0;
  render();
  window.scrollTo(0,0);
}

function move(direction){
  state.dir = direction;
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
  const editDistrict = event.target.closest("[data-edit-district]");
  if(editDistrict){ event.stopPropagation(); openDistrictEditor(editDistrict.dataset.editDistrict); return; }
  const editChain = event.target.closest("[data-edit-chain]");
  if(editChain){ openLevelEditor(editChain.dataset.editChain); return; }
  if(event.target.closest("[data-new-district]")){ openDistrictEditor(null); return; }
  if(event.target.closest("[data-new-chain]")){ openChainCreator(); return; }
  if(event.target.closest("[data-import]")){ openImportEditor(); return; }
  if(event.target.closest("[data-export]")){ exportEdits(); return; }
  if(event.target.closest("[data-save]")){ saveEdits(); return; }
  if(event.target.closest("[data-exit-edit]")){ toggleEdit(); return; }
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
window.addEventListener("beforeunload", event => {
  if(EDIT.active && EDIT.dirty){
    event.preventDefault();
    event.returnValue = "";
  }
});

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

function moveLevel(direction){
  if(state.view === "buildings"){
    if(direction < 0) switchLevel(Math.max(0, state.l - 1));
    else switchLevel(Math.min(DATA.chains[DATA.districts[state.d].chainIds[state.b]].levels.length - 1, state.l + 1));
  } else {
    move(direction);
  }
}

document.addEventListener("keydown", event => {
  if(modalRoot.innerHTML){
    if(event.key === "Escape"){ event.preventDefault(); closeModal(); }
    return;
  }
  if((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s"){
    if(EDIT.active){ event.preventDefault(); saveEdits(); }
    return;
  }
  const typing = event.target.matches("input,textarea,select");
  if(event.key === "Escape"){
    if(!searchResults.hidden){ searchResults.hidden = true; search.blur(); return; }
    if(state.view === "buildings"){ backToDistricts(); return; }
    return;
  }
  if(typing) return;
  const key = event.key.toLowerCase();
  if(key === "q" || event.key === "ArrowLeft"){ event.preventDefault(); move(-1); return; }
  if(key === "e" || event.key === "ArrowRight"){ event.preventDefault(); move(1); return; }
  if(key === "w" || event.key === "ArrowUp"){ event.preventDefault(); moveLevel(-1); return; }
  if(key === "s" || event.key === "ArrowDown"){ event.preventDefault(); moveLevel(1); return; }
  if(key === "a"){
    if(state.view === "buildings"){ event.preventDefault(); backToDistricts(); }
    return;
  }
  if(key === "d"){
    event.preventDefault();
    if(state.view === "districts") enterDistrict(0);
    else if(EDIT.active) openLevelEditor();
    return;
  }
  if(key === "m"){ event.preventDefault(); toggleEdit(); return; }
  if(key === "n" && EDIT.active){ event.preventDefault(); newInContext(); return; }
  if(key === "f" || event.key === "/"){ event.preventDefault(); search.focus(); return; }
  if(event.key === "?"){ event.preventDefault(); showHelp(); return; }
  if(event.key === "Enter" && state.view === "districts"){
    if(event.target.closest("button,summary,a")) return;
    event.preventDefault();
    enterDistrict(0);
  }
});

catalogBtn.addEventListener("click", showCatalog);
helpBtn.addEventListener("click", showHelp);
editBtn.addEventListener("click", toggleEdit);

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


def content_hash(paths) -> str:
    digest = hashlib.sha1()
    for path in sorted(paths):
        try:
            digest.update(str(path).encode("utf-8"))
            digest.update(path.read_bytes())
        except OSError:
            continue
    return digest.hexdigest()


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


def serve(mod_root: Path, out_dir: Path, game_loc: Path | None, port: int, open_browser: bool):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(out_dir), **kwargs)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store, max-age=0")
            super().end_headers()

        def log_message(self, fmt, *args):
            return

        def _json_response(self, status: int, data: dict):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if self.path != "/api/save":
                self._json_response(404, {"ok": False, "error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                submitted = json.loads(self.rfile.read(length).decode("utf-8"))
                result = apply_edits(mod_root, game_loc, submitted, out_dir)
                self._json_response(200, result)
                print(f"编辑器已写入：{result['stats']}")
            except EditConflict as exc:
                self._json_response(409, {"ok": False, "error": str(exc)})
            except ValueError as exc:
                self._json_response(400, {"ok": False, "error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                self._json_response(500, {"ok": False, "error": str(exc)})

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


def run_selftest(mod_root: Path, out_dir: Path, game_loc: Path | None) -> int:
    payload = build_payload(mod_root, game_loc)
    editor = payload["editor"]
    errors = []
    levels_total = 0
    trade_goods = {item["key"] for item in payload["tradeCatalog"]["goods"]}
    categories = {item["key"] for item in payload["tradeCatalog"]["categories"]}

    for chain in editor["chains"]:
        if not chain.get("levels"):
            errors.append(f"{chain.get('id')}：没有等级")
            continue
        for index, level in enumerate(chain["levels"]):
            levels_total += 1
            next_id = chain["levels"][index + 1]["id"] if index + 1 < len(chain["levels"]) else ""
            text = emit_level(level, next_id)
            if brace_balance(text) != 0:
                errors.append(f"{level['id']}：序列化后花括号不配对")
            parsed = parse_script(text)
            if not any(item.key == level["id"] and isinstance(item.value, ScriptBlock) for item in parsed.entries):
                errors.append(f"{level['id']}：序列化后无法重新解析")
            for need in level.get("tradeNeeds") or []:
                good = need.get("tradeGood")
                category = need.get("tradeGoodCategory")
                if good and good not in trade_goods:
                    errors.append(f"{level['id']}：商品不存在 {good}")
                if category and category not in categories:
                    errors.append(f"{level['id']}：商品类不存在 {category}")

    for district in editor["districts"]:
        text = emit_district(district)
        if brace_balance(text) != 0:
            errors.append(f"{district['id']}：区划序列化后花括号不配对")
        parsed = parse_script(text)
        if not any(item.key == district["id"] and isinstance(item.value, ScriptBlock) for item in parsed.entries):
            errors.append(f"{district['id']}：区划序列化后无法重新解析")

    print("营造图鉴自检")
    print(f"  区划：{len(editor['districts'])} / 显示 {payload['meta']['stats']['districts']}")
    print(f"  建筑链：{len(editor['chains'])} / 显示 {payload['meta']['stats']['chains']}")
    print(f"  等级：{levels_total} / 显示 {payload['meta']['stats']['levels']}")
    print(f"  商品：{len(trade_goods)} 种，商品类：{len(categories)}")
    if errors:
        print(f"  失败：{len(errors)} 项")
        for error in errors[:40]:
            print("   - " + error)
        return 1
    print("  序列化往返、花括号、商品引用：通过")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="TAGA 建筑图鉴生成器")
    parser.add_argument("--mod-root", default=str(DEFAULT_MOD_ROOT), help="模组根目录")
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--game-dir", default=None, help="CK3 游戏根目录（用于读取中文修正名）")
    parser.add_argument("--open", action="store_true", help="生成后用浏览器打开")
    parser.add_argument("--watch", action="store_true", help="监视数据文件并在变更时重新生成")
    parser.add_argument("--serve", action="store_true", help="启动本地预览服务器并自动热更新")
    parser.add_argument("--port", type=int, default=8765, help="--serve 的端口")
    parser.add_argument("--apply", default=None, help="应用页面保存的编辑 JSON")
    parser.add_argument("--selftest", action="store_true", help="执行解析、序列化与数据一致性自检")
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

    if args.apply:
        try:
            submitted = json.loads(Path(args.apply).read_text(encoding="utf-8"))
            result = apply_edits(mod_root, game_loc, submitted, out_dir)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return 0
        except (OSError, ValueError, EditConflict) as exc:
            print(f"应用失败：{exc}", file=sys.stderr)
            return 1

    if args.selftest:
        return run_selftest(mod_root, out_dir, game_loc)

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
            serve(mod_root, out_dir, game_loc, args.port, True)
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
