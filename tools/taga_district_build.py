# -*- coding: utf-8 -*-
"""Convert the TAGA district editor JSON into CK3 1.21 district/building txt and localization yml.

Examples:
    python tools/taga_district_build.py --input tools/district_editor/sample/taga_sample.json
    python tools/taga_district_build.py --input project.json --check
    python tools/taga_district_build.py --input project.json --out-root TheAshenGoldenAge --force

The generator mirrors the editor's live preview (js/generate.js). Errors abort writing unless
--force is given; warnings are printed but do not block.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
EDITOR_DIR = SCRIPT_DIR / "district_editor"

DEFAULT_META = {
    "name": "TAGA 区划与子建筑",
    "header": "The Ashen Golden Age",
    "outputRoot": "TheAshenGoldenAge",
    "districtFile": "common/districts/taga_districts.txt",
    "buildingFile": "common/buildings/taga_buildings.txt",
    "locFile": "localization/simp_chinese/taga_buildings_l_simp_chinese.yml",
    "locLanguage": "l_simp_chinese",
}

CONDITION_KEYS = ["isEnabled", "canConstructPotential", "canConstructShowingFailuresOnly", "canConstruct"]
DISTRICT_CONDITIONS = CONDITION_KEYS + ["canRebuild"]

LEVEL_DEFAULTS = {
    "id": "",
    "key": "",
    "name": "",
    "desc": "",
    "icon": "",
    "costGold": "",
    "constructionTime": "",
    "districtLevelRequirement": 1,
    "buildingSlots": 0,
    "levy": "",
    "maxGarrison": "",
    "garrisonReinforcementFactor": "",
    "aiValue": {"base": "10", "lines": [], "raw": ""},
    "modifiers": [],
    "conditions": {k: "" for k in DISTRICT_CONDITIONS},
    "tradeNeeds": [],
    "effects": {"onStart": "", "onComplete": "", "onCancelled": ""},
    "flags": "",
    "isGraphicalBackground": False,
    "effectDesc": "",
    "costRaw": "",
    "extraRaw": "",
    "notes": "",
}

DISTRICT_DEFAULTS = {
    "id": "",
    "key": "",
    "name": "",
    "desc": "",
    "flavor": "",
    "type": "regular",
    "color": "",
    "primaryBuildingId": "",
    "canBeReplaced": True,
    "showDisabled": True,
    "isEnabled": "",
    "canConstructPotential": "",
    "canConstructShowingFailuresOnly": "",
    "canConstruct": "",
    "canRebuild": "",
    "rebuildCost": "",
    "backgrounds": [],
    "assetsRaw": "",
    "extraRaw": "",
    "notes": "",
}

CHAIN_DEFAULTS = {
    "id": "",
    "districtId": "",
    "kind": "sub",
    "keyPrefix": "",
    "chainName": "",
    "chainDesc": "",
    "icon": "",
    "inDistrictPool": True,
    "levels": [],
    "notes": "",
}

MODIFIER_SCOPES = {
    "province_modifier": [],
    "province_terrain_modifier": ["terrain", "is_coastal", "is_riverside", "parameter", "not_parameter"],
    "province_culture_modifier": ["parameter", "not_parameter"],
    "province_government_modifier": ["parameter", "not_parameter"],
    "province_rite_modifier": ["parameter", "not_parameter"],
    "province_dynasty_modifier": ["county_holder_dynasty_perk"],
    "province_situation_modifier": ["parameter", "not_parameter"],
    "province_potential_trade_good_modifier": ["trade_good"],
    "county_modifier": [],
    "county_culture_modifier": ["parameter", "not_parameter"],
    "county_rite_modifier": ["parameter", "not_parameter"],
    "county_dynasty_modifier": ["county_holder_dynasty_perk"],
    "county_situation_modifier": ["parameter", "not_parameter"],
    "county_holding_modifier": ["holding"],
    "county_potential_trade_good_modifier": ["trade_good"],
    "county_holder_character_modifier": [],
    "character_modifier": [],
    "character_culture_modifier": ["parameter", "not_parameter"],
    "character_government_modifier": ["parameter", "not_parameter"],
    "character_rite_modifier": ["parameter", "not_parameter"],
    "character_dynasty_modifier": ["county_holder_dynasty_perk"],
    "character_situation_modifier": ["parameter", "not_parameter"],
    "character_potential_trade_good_modifier": ["trade_good"],
    "market_modifier": [],
    "market_rite_modifier": ["parameter", "not_parameter"],
    "market_culture_modifier": ["parameter", "not_parameter"],
    "market_government_modifier": ["parameter", "not_parameter"],
    "market_faith_modifier": ["parameter", "not_parameter"],
    "market_dynasty_modifier": ["county_holder_dynasty_perk"],
    "market_terrain_modifier": ["terrain", "is_coastal", "is_riverside", "parameter", "not_parameter"],
    "market_size_modifier": ["province_size"],
    "market_situation_modifier": ["parameter", "not_parameter"],
    "duchy_capital_county_modifier": [],
    "duchy_capital_county_culture_modifier": ["parameter", "not_parameter"],
    "duchy_capital_county_rite_modifier": ["parameter", "not_parameter"],
    "duchy_capital_county_dynasty_modifier": ["county_holder_dynasty_perk"],
    "duchy_capital_county_situation_modifier": ["parameter", "not_parameter"],
}

TRADE_GATES = [
    "culture_parameter",
    "not_culture_parameter",
    "rite_parameter",
    "not_rite_parameter",
    "government_flag",
    "situation_parameter",
    "dynasty_perk",
    "province_size",
    "terrain",
    "is_coastal",
    "is_riverside",
    "potential_trade_good",
]

DISTRICT_TYPES = {
    "regular",
    "holding",
    "resource",
    "special",
    "duchy_capital",
    "great_district",
    "trade_post",
    "entrepot",
}

KEY_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def token(value) -> str:
    if value is True:
        return "yes"
    if value is False:
        return "no"
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return ("%g" % value)
    text = str(value).strip()
    if re.fullmatch(r"-?\d+\.\d{5,}", text):
        text = str(round(float(text), 4))
        if text.endswith(".0"):
            text = text[:-2]
    return text


def filled(value) -> bool:
    return token(value) != ""


def indent(level: int) -> str:
    return "\t" * level


def esc_quoted(value) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def split_lines(text: str):
    return str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")


def strip_common_indent(text: str) -> str:
    lines = split_lines(text)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    indents = [len(re.match(r"^[\t ]*", line).group(0)) for line in lines if line.strip()]
    minimum = min(indents) if indents else 0
    return "\n".join(line[minimum:] if line.strip() else "" for line in lines)


def format_script(text: str) -> str:
    lines = split_lines(strip_common_indent(text))
    depth = 0
    out = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            out.append("")
            continue
        leading_match = re.match(r"^\}+", stripped)
        leading_closes = len(leading_match.group(0)) if leading_match else 0
        opens = stripped.count("{")
        closes = stripped.count("}")
        line_depth = max(0, depth - leading_closes)
        out.append("\t" * line_depth + stripped)
        depth = max(0, depth + opens - closes)
    return "\n".join(out)


def indent_text(text: str, prefix: str) -> str:
    return "\n".join(prefix + line if line.strip() else "" for line in split_lines(text))


def field_line(name: str, value, depth: int) -> str:
    if not filled(value):
        return ""
    return indent(depth) + name + " = " + token(value) + "\n"


def quoted_line(name: str, value, depth: int) -> str:
    if not filled(value):
        return ""
    return indent(depth) + name + ' = "' + esc_quoted(value) + '"\n'


def script_block(name: str, text, depth: int) -> str:
    body = format_script(text or "")
    if not body.strip():
        return ""
    return indent(depth) + name + " = {\n" + indent_text(body, indent(depth + 1)) + "\n" + indent(depth) + "}\n"


def raw_body(text: str, depth: int) -> str:
    body = format_script(text or "")
    if not body.strip():
        return ""
    return indent(depth) + indent_text(body, indent(depth)).lstrip() + "\n"


def comment(text: str, depth: int = 0) -> str:
    return indent(depth) + "# " + str(text) + "\n"


def fill(target: dict, defaults: dict) -> dict:
    if not isinstance(target, dict):
        return json.loads(json.dumps(defaults))
    result = dict(target)
    for key, value in defaults.items():
        if key not in result or result[key] is None:
            result[key] = json.loads(json.dumps(value))
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = fill(result[key], value)
    return result


def normalize(project: dict) -> dict:
    project = dict(project or {})
    meta = fill(project.get("meta") or {}, DEFAULT_META)
    raw_districts = project.get("districts") or []
    if isinstance(raw_districts, dict):
        raw_districts = [
            dict(value, id=value.get("id") or key)
            for key, value in raw_districts.items()
            if isinstance(value, dict)
        ]
    if not isinstance(raw_districts, list):
        raw_districts = []
    districts = []
    for raw in raw_districts:
        d = fill(raw, DISTRICT_DEFAULTS)
        if not isinstance(d.get("backgrounds"), list):
            d["backgrounds"] = []
        d["backgrounds"] = [fill(bg, {"trigger": "", "reference": ""}) for bg in d["backgrounds"] if isinstance(bg, dict)]
        districts.append(d)
    raw_buildings = project.get("buildings") or []
    if isinstance(raw_buildings, dict):
        raw_buildings = [
            dict(value, id=value.get("id") or key)
            for key, value in raw_buildings.items()
            if isinstance(value, dict)
        ]
    if not isinstance(raw_buildings, list):
        raw_buildings = []
    buildings = []
    for raw in raw_buildings:
        c = fill(raw, CHAIN_DEFAULTS)
        if "inDistrictPool" not in raw and c.get("kind") == "primary":
            c["inDistrictPool"] = False
        raw_levels = c.get("levels")
        if not isinstance(raw_levels, list):
            raw_levels = []
        levels = []
        for raw_level in raw_levels:
            if not isinstance(raw_level, dict):
                continue
            level = fill(raw_level, LEVEL_DEFAULTS)
            level["aiValue"] = fill(level.get("aiValue") or {}, LEVEL_DEFAULTS["aiValue"])
            if not isinstance(level["aiValue"].get("lines"), list):
                value = level["aiValue"].get("lines")
                level["aiValue"]["lines"] = str(value).split("\n") if value else []
            level["conditions"] = fill(level.get("conditions") or {}, LEVEL_DEFAULTS["conditions"])
            level["effects"] = fill(level.get("effects") or {}, LEVEL_DEFAULTS["effects"])
            raw_modifiers = level.get("modifiers")
            level["modifiers"] = [normalize_modifier(m) for m in raw_modifiers if isinstance(m, dict)] if isinstance(raw_modifiers, list) else []
            raw_needs = level.get("tradeNeeds")
            level["tradeNeeds"] = [normalize_need(n) for n in raw_needs if isinstance(n, dict)] if isinstance(raw_needs, list) else []
            levels.append(level)
        c["levels"] = levels
        buildings.append(c)
    project["meta"] = meta

    for index, district in enumerate(districts):
        if not district.get("id"):
            district["id"] = f"__district_{index}"
    for index, chain in enumerate(buildings):
        if not chain.get("id"):
            chain["id"] = f"__chain_{index}"
    project["districts"] = districts
    project["buildings"] = buildings

    # Resolve primary links that were written as a key prefix.
    by_id = {c.get("id"): c for c in buildings if c.get("id")}
    for d in districts:
        link = d.get("primaryBuildingId")
        if link and link not in by_id:
            for c in buildings:
                if c.get("keyPrefix") == link:
                    d["primaryBuildingId"] = c.get("id")
                    break
        own = [c for c in buildings if c.get("districtId") == d.get("id")]
        if not d.get("primaryBuildingId") and own:
            d["primaryBuildingId"] = own[0].get("id")
            own[0]["kind"] = "primary"
            own[0]["inDistrictPool"] = False
        primaries = [c for c in own if c.get("kind") == "primary"]
        if len(primaries) > 1:
            for chain in primaries[1:]:
                chain["kind"] = "sub"
                chain["inDistrictPool"] = True
    return project


def normalize_modifier(raw: dict) -> dict:
    block = fill(raw, {"id": "", "scope": "province_modifier", "gate": {}, "entries": [], "raw": ""})
    if not isinstance(block.get("gate"), dict):
        block["gate"] = {}
    entries = []
    for entry in block.get("entries") or []:
        if isinstance(entry, dict):
            entries.append(fill(entry, {"key": "", "value": ""}))
    block["entries"] = entries
    return block


def normalize_need(raw: dict) -> dict:
    need = fill(
        raw,
        {
            "id": "",
            "tradeGood": "",
            "tradeGoodCategory": "",
            "amount": "1",
            "skipInternalFullfilment": False,
            "gate": {},
            "modifiers": [],
            "raw": "",
        },
    )
    if not isinstance(need.get("gate"), dict):
        need["gate"] = {}
    if not isinstance(need.get("modifiers"), list):
        need["modifiers"] = []
    need["modifiers"] = [normalize_modifier(m) for m in need["modifiers"] if isinstance(m, dict)]
    return need


def count_char(text: str, ch: str) -> tuple[int, bool]:
    count = 0
    in_string = False
    escaped = False
    i = 0
    while i < len(text):
        c = text[i]
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                in_string = False
            i += 1
            continue
        if c == '"':
            in_string = True
            i += 1
            continue
        if c == "#":
            newline = text.find("\n", i)
            if newline < 0:
                break
            i = newline + 1
            continue
        if c == ch:
            count += 1
        i += 1
    return count, in_string


def check_script(text, label: str, issues: list, focus: str) -> None:
    if not str(text or "").strip():
        return
    text = str(text)
    opens, in_string = count_char(text, "{")
    closes, _ = count_char(text, "}")
    if opens != closes:
        issues.append(("error", "script", f"{label}：花括号不配对（{{ {opens} 个，}} {closes} 个）", focus))
    if in_string:
        issues.append(("error", "script", f"{label}：存在未闭合的双引号", focus))


def load_modifier_keys() -> set[str]:
    path = EDITOR_DIR / "js" / "vanilla_catalog.js"
    if not path.exists():
        return set()
    try:
        text = path.read_text(encoding="utf-8")
        start = text.index("window.TAGA_VANILLA = ") + len("window.TAGA_VANILLA = ")
        end = text.rindex(";")
        data = json.loads(text[start:end])
        return {m["key"] for m in data.get("modifiers", []) if "key" in m}
    except (OSError, ValueError):
        return set()


def validate(project: dict, modifier_keys: set[str]) -> list[tuple[str, str, str, str]]:
    issues: list[tuple[str, str, str, str]] = []

    def add(severity: str, code: str, message: str, focus: str = "") -> None:
        issues.append((severity, code, message, focus))

    district_keys: dict[str, str] = {}
    level_keys: dict[str, str] = {}
    district_ids = {d.get("id") for d in project["districts"]}
    chain_by_id = {c.get("id"): c for c in project["buildings"] if c.get("id")}

    for d in project["districts"]:
        label = f"区划「{d.get('name') or d.get('key') or '?'}」"
        key = str(d.get("key") or "")
        if not key:
            add("error", "key", f"{label} 缺少键名。", label)
        elif not KEY_RE.match(key):
            add("error", "key", f"{label} 的键「{key}」只能使用小写字母、数字与下划线。", label)
        if key in district_keys:
            add("error", "dup", f"区划键重复：{key}", label)
        district_keys[key] = label
        if not str(d.get("name") or "").strip():
            add("error", "name", f"{label} 缺少显示名。", label)
        if not str(d.get("desc") or "").strip():
            add("warn", "desc", f"{label} 缺少描述。", label)
        if d.get("type") not in DISTRICT_TYPES:
            add("error", "type", f"{label} 的类型无效：{d.get('type')}", label)
        if d.get("canRebuild") and d.get("type") != "great_district":
            add("warn", "rebuild", f"{label} 只有 great_district 支持 can_rebuild。", label)
        own = [c for c in project["buildings"] if c.get("districtId") == d.get("id")]
        if not own:
            add("error", "chain", f"{label} 没有任何建筑链。", label)
        primary = chain_by_id.get(d.get("primaryBuildingId"))
        if not primary:
            add("error", "primary", f"{label} 没有指定主建筑链。", label)
        else:
            if primary.get("districtId") != d.get("id"):
                add("error", "primary", f"{label} 的主建筑链不属于本区划。", label)
            if primary.get("kind") != "primary":
                add("error", "primary", f"{label} 的主建筑链 kind 不是 primary。", label)
        primaries = [c for c in own if c.get("kind") == "primary"]
        if len(primaries) > 1:
            add("error", "primary", f"{label} 存在 {len(primaries)} 条主建筑链，只能有一条。", label)
        for attr, cond in (
            ("isEnabled", "is_enabled"),
            ("canConstructPotential", "can_construct_potential"),
            ("canConstructShowingFailuresOnly", "can_construct_showing_failures_only"),
            ("canConstruct", "can_construct"),
            ("canRebuild", "can_rebuild"),
            ("rebuildCost", "rebuild_cost"),
            ("extraRaw", "高级追加字段"),
        ):
            check_script(d.get(attr), f"{label} {cond}", issues, label)
        for index, bg in enumerate(d.get("backgrounds") or []):
            if not str(bg.get("reference") or "").strip():
                add("warn", "background", f"{label} 第 {index + 1} 个背景缺少图片路径。", label)
            check_script(bg.get("trigger"), f"{label} 背景 trigger", issues, label)

    for c in project["buildings"]:
        chain_label = f"建筑链「{c.get('chainName') or c.get('keyPrefix') or '?'}」"
        if c.get("districtId") not in district_ids:
            add("error", "orphan", f"{chain_label} 指向不存在的区划。", chain_label)
        prefix = str(c.get("keyPrefix") or "")
        if not prefix:
            add("error", "key", f"{chain_label} 缺少键前缀。", chain_label)
        elif not KEY_RE.match(prefix):
            add("error", "key", f"{chain_label} 的键前缀「{prefix}」格式无效。", chain_label)
        if not str(c.get("chainName") or "").strip():
            add("error", "name", f"{chain_label} 缺少链名。", chain_label)
        if not str(c.get("chainDesc") or "").strip():
            add("warn", "desc", f"{chain_label} 缺少链描述。", chain_label)
        if c.get("kind") == "primary" and c.get("inDistrictPool"):
            add("warn", "pool", f"{chain_label} 是主建筑链，不应出现在建筑池。", chain_label)
        levels = c.get("levels") or []
        if not levels:
            add("error", "level", f"{chain_label} 没有等级。", chain_label)
        if len(levels) > 8:
            add("warn", "level", f"{chain_label} 超过 8 级。", chain_label)

        for index, level in enumerate(levels):
            level_label = f"{chain_label} 第 {index + 1} 级"
            key = str(level.get("key") or "")
            if not key:
                add("error", "key", f"{level_label} 缺少建筑键。", level_label)
            elif not KEY_RE.match(key):
                add("error", "key", f"{level_label} 的键「{key}」格式无效。", level_label)
            if key in level_keys:
                add("error", "dup", f"建筑键重复：{key}（另一处：{level_keys[key]}）", level_label)
            level_keys[key] = level_label
            expected = f"{prefix}_{index + 1:02d}"
            if key and key != expected:
                add("warn", "key", f"{level_label} 的键与规则不一致，期望 {expected}", level_label)
            if not str(level.get("name") or "").strip():
                add("error", "name", f"{level_label} 缺少显示名。", level_label)
            if not str(level.get("desc") or "").strip():
                add("warn", "desc", f"{level_label} 缺少描述。", level_label)
            if not str(level.get("costGold") or "").strip() and not str(level.get("costRaw") or "").strip():
                add("warn", "cost", f"{level_label} 缺少 cost_gold。", level_label)
            if not str(level.get("constructionTime") or "").strip():
                add("warn", "time", f"{level_label} 缺少 construction_time。", level_label)
            try:
                req = int(level.get("districtLevelRequirement"))
                if req < 1 or req > 4:
                    add("warn", "levelreq", f"{level_label} 的区划等级要求应为 1–4。", level_label)
            except (TypeError, ValueError):
                add("warn", "levelreq", f"{level_label} 的区划等级要求不是整数。", level_label)
            try:
                slots = int(level.get("buildingSlots") or 0)
            except (TypeError, ValueError):
                slots = 0
                add("warn", "slots", f"{level_label} 的建筑槽数不是整数。", level_label)
            if slots < 0 or slots > 8:
                add("warn", "slots", f"{level_label} 的建筑槽数异常：{slots}", level_label)
            if c.get("kind") != "primary" and slots > 0:
                add("warn", "slots", f"{level_label} 是子建筑却给槽；通常只有主建筑给槽。", level_label)

            slot_entries = 0
            for block in level.get("modifiers") or []:
                scope = block.get("scope")
                if scope not in MODIFIER_SCOPES:
                    add("error", "scope", f"{level_label} 的修正作用域无效：{scope}", level_label)
                    allowed_gates = []
                else:
                    allowed_gates = MODIFIER_SCOPES[scope]
                for gate_key, gate_value in (block.get("gate") or {}).items():
                    if filled(gate_value) and gate_key not in allowed_gates:
                        add("warn", "gate", f"{level_label} 的 {scope} 不接受限定字段 {gate_key}", level_label)
                has_content = False
                for entry in block.get("entries") or []:
                    entry_key = str(entry.get("key") or "")
                    entry_value = entry.get("value")
                    if not entry_key and not filled(entry_value):
                        continue
                    has_content = True
                    if not entry_key:
                        add("error", "modkey", f"{level_label} 有修正值为空键名。", level_label)
                        continue
                    if not KEY_RE.match(entry_key):
                        add("error", "modkey", f"{level_label} 的修正键格式无效：{entry_key}", level_label)
                    elif modifier_keys and entry_key not in modifier_keys:
                        add("warn", "modkey", f"{level_label} 使用了参考目录中未出现的修正键：{entry_key}", level_label)
                    if not filled(entry_value):
                        add("error", "modvalue", f"{level_label} 的修正 {entry_key} 缺少数值。", level_label)
                    if entry_key == "building_slots_for_host_district" and scope == "province_modifier":
                        slot_entries += 1
                if not has_content and not str(block.get("raw") or "").strip() and not any(
                    filled(v) for v in (block.get("gate") or {}).values()
                ):
                    add("warn", "emptyblock", f"{level_label} 有一个空的 {scope} 修正块。", level_label)
                check_script(block.get("raw"), f"{level_label} {scope} 原始行", issues, level_label)
            if slot_entries and slots > 0:
                add("warn", "slotdup", f"{level_label} 同时填写了槽数与 building_slots_for_host_district，会重复给槽。", level_label)

            for cond_key, cond_name in (
                ("isEnabled", "is_enabled"),
                ("canConstructPotential", "can_construct_potential"),
                ("canConstructShowingFailuresOnly", "can_construct_showing_failures_only"),
                ("canConstruct", "can_construct"),
            ):
                check_script((level.get("conditions") or {}).get(cond_key), f"{level_label} {cond_name}", issues, level_label)
            check_script((level.get("aiValue") or {}).get("raw"), f"{level_label} ai_value 原始行", issues, level_label)
            for effect_key, effect_name in (("onStart", "on_start"), ("onComplete", "on_complete"), ("onCancelled", "on_cancelled")):
                check_script((level.get("effects") or {}).get(effect_key), f"{level_label} {effect_name}", issues, level_label)
            check_script(level.get("costRaw"), f"{level_label} cost 原始字段", issues, level_label)
            check_script(level.get("extraRaw"), f"{level_label} 高级追加字段", issues, level_label)
            for need in level.get("tradeNeeds") or []:
                good = str(need.get("tradeGood") or "").strip()
                category = str(need.get("tradeGoodCategory") or "").strip()
                if not good and not category:
                    add("error", "need", f"{level_label} 有一条 trade_good_need 既没有商品也没有商品类。", level_label)
                if good and category:
                    add("error", "need", f"{level_label} 的 trade_good_need 同时填了商品与商品类，二者互斥。", level_label)
                for block in need.get("modifiers") or []:
                    if block.get("scope") not in MODIFIER_SCOPES:
                        add("error", "scope", f"{level_label} trade_good_need 的修正作用域无效：{block.get('scope')}", level_label)
                    for entry in block.get("entries") or []:
                        if entry.get("key") and not KEY_RE.match(str(entry.get("key"))):
                            add("error", "modkey", f"{level_label} trade_good_need 修正键格式无效：{entry.get('key')}", level_label)
                        if entry.get("key") and not filled(entry.get("value")):
                            add("error", "modvalue", f"{level_label} trade_good_need 的 {entry.get('key')} 缺少数值。", level_label)
                    check_script(block.get("raw"), f"{level_label} trade_good_need 原始行", issues, level_label)
                check_script(need.get("raw"), f"{level_label} trade_good_need 原始字段", issues, level_label)

    loc_seen: dict[str, str] = {}

    def loc(key: str, owner: str) -> None:
        if not key:
            return
        if key in loc_seen:
            add("warn", "locdup", f"本地化键重复：{key}（{loc_seen[key]} 与 {owner}）")
        else:
            loc_seen[key] = owner

    for d in project["districts"]:
        owner = f"区划：{d.get('name')}"
        loc(str(d.get("key") or ""), owner)
        if d.get("desc"):
            loc(f"{d.get('key')}_desc", owner)
        if d.get("flavor"):
            loc(f"{d.get('key')}_desc_flavor", owner)
    for c in project["buildings"]:
        owner = f"建筑链：{c.get('chainName')}"
        levels = c.get("levels") or []
        if levels:
            loc(f"building_type_{levels[0].get('key')}", owner)
            if c.get("chainDesc"):
                loc(f"building_type_{levels[0].get('key')}_desc", owner)
        for level in levels:
            loc(str(level.get("key") or ""), owner)
            if level.get("desc"):
                loc(f"{level.get('key')}_desc", owner)

    return issues


def emit_modifier_block(block: dict, depth: int) -> str:
    scope = block.get("scope") or "province_modifier"
    gates = MODIFIER_SCOPES.get(scope, [])
    gate_keys = list(gates)
    for key in (block.get("gate") or {}).keys():
        if key not in gate_keys:
            gate_keys.append(key)
    body = ""
    for key in gate_keys:
        body += field_line(key, (block.get("gate") or {}).get(key), depth + 1)
    for entry in block.get("entries") or []:
        if entry.get("key"):
            body += field_line(entry.get("key"), entry.get("value"), depth + 1)
    body += raw_body(block.get("raw"), depth + 1)
    if not body.strip():
        return ""
    return indent(depth) + scope + " = {\n" + body + indent(depth) + "}\n"


def emit_modifier_list(blocks, depth: int) -> str:
    return "".join(emit_modifier_block(block, depth) for block in blocks or [])


def with_slots(blocks, slots: int):
    if not slots:
        return list(blocks or [])
    copy = [
        {
            "scope": block.get("scope"),
            "gate": dict(block.get("gate") or {}),
            "entries": [{"key": e.get("key"), "value": e.get("value")} for e in block.get("entries") or []],
            "raw": block.get("raw"),
        }
        for block in blocks or []
    ]
    target = None
    for block in copy:
        if block["scope"] == "province_modifier" and not any(filled(v) for v in block["gate"].values()):
            target = block
            break
    slot_entry = {"key": "building_slots_for_host_district", "value": str(slots)}
    if target is not None:
        target["entries"].insert(0, slot_entry)
    else:
        copy.insert(0, {"scope": "province_modifier", "gate": {}, "entries": [slot_entry], "raw": ""})
    return copy


def emit_ai_value(ai: dict, depth: int) -> str:
    if not ai:
        return ""
    lines = []
    if filled(ai.get("base")):
        lines.append("base = " + token(ai.get("base")))
    for line in ai.get("lines") or []:
        if str(line).strip():
            lines.append(str(line))
    if str(ai.get("raw") or "").strip():
        lines.append(str(ai.get("raw")))
    if not lines:
        return ""
    body = format_script("\n".join(lines))
    return indent(depth) + "ai_value = {\n" + indent_text(body, indent(depth + 1)) + "\n" + indent(depth) + "}\n"


def emit_trade_need(need: dict, depth: int) -> str:
    body = ""
    body += field_line("trade_good", need.get("tradeGood"), depth + 1)
    body += field_line("trade_good_category", need.get("tradeGoodCategory"), depth + 1)
    body += field_line("amount", need.get("amount"), depth + 1)
    if need.get("skipInternalFullfilment"):
        body += field_line("skip_internal_fullfilment", "yes", depth + 1)
    gate_keys = list(TRADE_GATES)
    for key in (need.get("gate") or {}).keys():
        if key not in gate_keys:
            gate_keys.append(key)
    for key in gate_keys:
        body += field_line(key, (need.get("gate") or {}).get(key), depth + 1)
    mods = emit_modifier_list(need.get("modifiers"), depth + 2)
    if mods:
        body += indent(depth + 1) + "modifiers = {\n" + mods + indent(depth + 1) + "}\n"
    body += raw_body(need.get("raw"), depth + 1)
    if not body.strip():
        return ""
    return indent(depth) + "trade_good_need = {\n" + body + indent(depth) + "}\n"


def emit_building_level(chain: dict, level: dict, index: int) -> str:
    out = comment(f"[{chain.get('chainName')}] 第 {index + 1} 级：{level.get('name')} — {level.get('key')}")
    out += f"{level.get('key')} = {{\n"
    out += field_line("construction_time", level.get("constructionTime"), 1)
    if str(level.get("costRaw") or "").strip():
        out += script_block("cost", level.get("costRaw"), 1)
    else:
        out += field_line("cost_gold", level.get("costGold"), 1)
    out += field_line("district_level_requirement", level.get("districtLevelRequirement"), 1)
    out += quoted_line("type_icon", level.get("icon") or chain.get("icon"), 1)
    out += field_line("levy", level.get("levy"), 1)
    out += field_line("max_garrison", level.get("maxGarrison"), 1)
    out += field_line("garrison_reinforcement_factor", level.get("garrisonReinforcementFactor"), 1)
    for flag in re.split(r"[\s,]+", str(level.get("flags") or "")):
        if flag:
            out += field_line("flag", flag, 1)
    if level.get("isGraphicalBackground"):
        out += field_line("is_graphical_background", "yes", 1)
    out += field_line("effect_desc", level.get("effectDesc"), 1)

    conditions = level.get("conditions") or {}
    for key, name in (
        ("isEnabled", "is_enabled"),
        ("canConstructPotential", "can_construct_potential"),
        ("canConstructShowingFailuresOnly", "can_construct_showing_failures_only"),
        ("canConstruct", "can_construct"),
    ):
        out += script_block(name, conditions.get(key), 1)

    try:
        slots = int(level.get("buildingSlots") or 0)
    except (TypeError, ValueError):
        slots = 0
    out += emit_modifier_list(with_slots(level.get("modifiers"), slots), 1)
    out += emit_ai_value(level.get("aiValue"), 1)
    for need in level.get("tradeNeeds") or []:
        out += emit_trade_need(need, 1)
    effects = level.get("effects") or {}
    out += script_block("on_start", effects.get("onStart"), 1)
    out += script_block("on_complete", effects.get("onComplete"), 1)
    out += script_block("on_cancelled", effects.get("onCancelled"), 1)
    levels = chain.get("levels") or []
    if index + 1 < len(levels):
        out += field_line("next_building", levels[index + 1].get("key"), 1)
    out += raw_body(level.get("extraRaw"), 1)
    out += "}\n\n"
    return out


def emit_chain(chain: dict) -> str:
    out = f"##### {chain.get('chainName')} #####\n"
    if chain.get("chainDesc"):
        out += comment(chain.get("chainDesc"))
    out += "\n"
    for index, level in enumerate(chain.get("levels") or []):
        out += emit_building_level(chain, level, index)
    return out


def emit_district(district: dict, project: dict) -> str:
    own = [c for c in project["buildings"] if c.get("districtId") == district.get("id")]
    chain_by_id = {c.get("id"): c for c in project["buildings"] if c.get("id")}
    primary = chain_by_id.get(district.get("primaryBuildingId"))
    out = f"##### {district.get('name')} #####\n"
    if district.get("desc"):
        out += comment(district.get("desc"))
    out += f"{district.get('key')} = {{\n"
    out += field_line("type", district.get("type"), 1)
    out += field_line("color", district.get("color"), 1)
    if primary and primary.get("levels"):
        out += field_line("primary_building", primary["levels"][0].get("key"), 1)
    if district.get("canBeReplaced"):
        out += field_line("can_be_replaced", "yes", 1)
    if district.get("showDisabled"):
        out += field_line("show_disabled", "yes", 1)
    out += script_block("is_enabled", district.get("isEnabled"), 1)
    out += script_block("can_construct_potential", district.get("canConstructPotential"), 1)
    out += script_block("can_construct_showing_failures_only", district.get("canConstructShowingFailuresOnly"), 1)
    out += script_block("can_construct", district.get("canConstruct"), 1)
    out += script_block("can_rebuild", district.get("canRebuild"), 1)
    if str(district.get("rebuildCost") or "").strip():
        out += script_block("rebuild_cost", district.get("rebuildCost"), 1)
    for bg in district.get("backgrounds") or []:
        if not filled(bg.get("reference")) and not str(bg.get("trigger") or "").strip():
            continue
        out += indent(1) + "background = {\n"
        if str(bg.get("trigger") or "").strip():
            out += script_block("trigger", bg.get("trigger"), 2)
        else:
            out += indent(2) + "trigger = {\n" + indent(3) + "always = yes\n" + indent(2) + "}\n"
        out += quoted_line("reference", bg.get("reference"), 2)
        out += indent(1) + "}\n"
    out += raw_body(district.get("assetsRaw"), 1)
    pool = [
        c
        for c in own
        if c.get("kind") != "primary" and c.get("inDistrictPool") is not False and c.get("levels")
    ]
    if pool:
        out += "\n" + indent(1) + "buildings = {\n"
        for chain in pool:
            out += indent(2) + str(chain["levels"][0].get("key")) + "\n"
        out += indent(1) + "}\n"
    out += raw_body(district.get("extraRaw"), 1)
    out += "}\n\n"
    return out


def header(title: str, project: dict) -> str:
    line = "############################################################\n"
    return (
        line
        + f"# {title}\n"
        + "# 由 TAGA 区划编辑器生成（1.0.0）\n"
        + f"# 项目：{project.get('meta', {}).get('name', '')}\n"
        + line
        + "\n"
    )


def emit_district_file(project: dict) -> str:
    out = header("区划定义 common/districts", project)
    for district in project["districts"]:
        out += emit_district(district, project)
    return out.rstrip() + "\n"


def emit_building_file(project: dict) -> str:
    out = header("建筑定义 common/buildings", project)
    for district in project["districts"]:
        own = [c for c in project["buildings"] if c.get("districtId") == district.get("id")]
        if not own:
            continue
        out += "##############################\n"
        out += f"# 区划：{district.get('name')}（{district.get('key')}）\n"
        out += "##############################\n\n"
        for chain in own:
            out += emit_chain(chain)
    return out.rstrip() + "\n"


def yml_escape(text) -> str:
    return str(text or "").replace("\\", "\\\\").replace('"', '\\"').replace("\r\n", "\\n").replace("\n", "\\n")


def emit_loc_file(project: dict) -> str:
    lang = project["meta"].get("locLanguage") or "l_simp_chinese"
    out = "# 由 TAGA 区划编辑器生成的本地化\n" + lang + ":\n"

    def line(key, value) -> None:
        nonlocal out
        if not str(value or "").strip():
            return
        out += f' {key}: "{yml_escape(value)}"\n'

    for district in project["districts"]:
        key = district.get("key") or ""
        line(key, district.get("name"))
        line(f"{key}_desc", district.get("desc"))
        line(f"{key}_desc_flavor", district.get("flavor"))
        out += "\n"
    for chain in project["buildings"]:
        levels = chain.get("levels") or []
        if not levels:
            continue
        chain_key = f"building_type_{levels[0].get('key')}"
        line(chain_key, chain.get("chainName"))
        line(f"{chain_key}_desc", chain.get("chainDesc"))
        for level in levels:
            line(level.get("key"), level.get("name"))
            line(f"{level.get('key')}_desc", level.get("desc"))
        out += "\n"
    return out.rstrip() + "\n"


def resolve_path(root: Path, relative: str) -> Path:
    relative = str(relative or "").strip()
    if not relative:
        raise ValueError("输出路径为空")
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"输出路径必须是模组根目录内的相对路径：{relative}")
    return root / path


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="\n") as handle:
        handle.write(text)


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert TAGA district editor JSON to CK3 txt/yml")
    parser.add_argument("--input", required=True, help="项目 JSON 路径")
    parser.add_argument("--out-root", default=None, help="模组根目录（默认读取 meta.outputRoot）")
    parser.add_argument("--check", action="store_true", help="只校验，不写文件")
    parser.add_argument("--force", action="store_true", help="即使有错误也写出文件")
    parser.add_argument("--quiet", action="store_true", help="只输出错误与最终摘要")
    args = parser.parse_args()

    input_path = Path(args.input).resolve()
    if not input_path.exists():
        print(f"error: input not found: {input_path}", file=sys.stderr)
        return 2
    try:
        raw = json.loads(input_path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"error: cannot read JSON: {exc}", file=sys.stderr)
        return 2

    project = normalize(raw)
    meta = project["meta"]

    out_root = Path(args.out_root).resolve() if args.out_root else (PROJECT_ROOT / meta.get("outputRoot", "TheAshenGoldenAge")).resolve()

    modifier_keys = load_modifier_keys()
    issues = validate(project, modifier_keys)
    errors = [i for i in issues if i[0] == "error"]
    warns = [i for i in issues if i[0] == "warn"]

    for severity, code, message, focus in issues:
        if args.quiet and severity == "warn":
            continue
        tag = "ERROR" if severity == "error" else "WARN "
        print(f"{tag} [{code}] {message}" + (f"  ({focus})" if focus else ""))

    if errors and not args.force:
        print(f"\n{len(errors)} error(s), {len(warns)} warning(s). Nothing written. Use --force to write anyway.", file=sys.stderr)
        return 1

    files = [
        (meta.get("districtFile"), emit_district_file(project), "区划"),
        (meta.get("buildingFile"), emit_building_file(project), "建筑"),
        (meta.get("locFile"), emit_loc_file(project), "本地化"),
    ]

    print(f"\nproject: {meta.get('name')}")
    print(f"out root: {out_root}")
    print(f"districts: {len(project['districts'])}  chains: {len(project['buildings'])}  levels: {sum(len(c.get('levels') or []) for c in project['buildings'])}")
    print(f"issues: {len(errors)} error(s), {len(warns)} warning(s)")

    if args.check:
        print("check only: no files written.")
        return 0 if not errors else 1

    for relative, text, kind in files:
        try:
            path = resolve_path(out_root, relative)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        write_text(path, text)
        print(f"wrote {kind}: {path}  ({len(text.splitlines())} lines)")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
