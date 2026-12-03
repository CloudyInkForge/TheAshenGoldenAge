# -*- coding: utf-8 -*-
"""Scan the installed CK3 1.21 game files and emit the editor's reference catalog.

The editor is a plain file:// HTML app, so the catalog is written as a classic
JavaScript file (window.TAGA_VANILLA = ...) instead of JSON that would be blocked
by the browser's file:// CORS rules.

Usage:
    python tools/district_editor/build_catalog.py
    python tools/district_editor/build_catalog.py --game "G:/CK3/Crusader Kings III/game"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]

DEFAULT_GAME = Path(r"G:\CK3\Crusader Kings III\game")
DEFAULT_MOD = PROJECT_ROOT / "TheAshenGoldenAge"

MODIFIER_SCOPES = [
    "province_modifier",
    "province_terrain_modifier",
    "province_culture_modifier",
    "province_government_modifier",
    "province_rite_modifier",
    "province_dynasty_modifier",
    "province_situation_modifier",
    "province_potential_trade_good_modifier",
    "county_modifier",
    "county_culture_modifier",
    "county_rite_modifier",
    "county_dynasty_modifier",
    "county_situation_modifier",
    "county_holding_modifier",
    "county_potential_trade_good_modifier",
    "county_holder_character_modifier",
    "character_modifier",
    "character_culture_modifier",
    "character_government_modifier",
    "character_rite_modifier",
    "character_dynasty_modifier",
    "character_situation_modifier",
    "character_potential_trade_good_modifier",
    "market_modifier",
    "market_rite_modifier",
    "market_culture_modifier",
    "market_government_modifier",
    "market_faith_modifier",
    "market_dynasty_modifier",
    "market_terrain_modifier",
    "market_size_modifier",
    "market_situation_modifier",
    "duchy_capital_county_modifier",
    "duchy_capital_county_culture_modifier",
    "duchy_capital_county_rite_modifier",
    "duchy_capital_county_dynasty_modifier",
    "duchy_capital_county_situation_modifier",
]

# Keys that configure a conditional modifier block rather than being a modifier.
GATE_KEYS = {
    "parameter",
    "not_parameter",
    "culture_parameter",
    "not_culture_parameter",
    "rite_parameter",
    "not_rite_parameter",
    "terrain",
    "is_coastal",
    "is_riverside",
    "trade_good",
    "trade_good_category",
    "province_size",
    "county_holder_dynasty_perk",
    "dynasty_perk",
    "holding",
    "government_flag",
    "situation_parameter",
    "potential_trade_good",
    "requires_dlc_flag",
    "amount",
    "skip_internal_fullfilment",
    "name",
}

CONDITION_KEYS = {
    "is_enabled",
    "can_construct",
    "can_construct_potential",
    "can_construct_showing_failures_only",
    "can_rebuild",
    "trigger",
}

LOGIC_KEYS = {"OR", "AND", "NOT", "NOR", "NAND", "custom_tooltip", "hidden_tooltip"}

LABEL_OVERRIDES = {
    "monthly_civic_tax": "每月民政税",
    "monthly_agricultural_tax": "每月农业税",
    "monthly_artisan_tax": "每月工匠税",
    "monthly_urban_tax": "每月城市税",
    "monthly_commerce_tax": "每月商业税",
    "monthly_mining_tax": "每月矿业税",
    "monthly_tribal_tax": "每月部落税",
    "monthly_maritime_tax": "每月海运税",
    "monthly_income": "每月收入",
    "monthly_prestige": "每月威望",
    "monthly_piety": "每月虔诚",
    "monthly_control_change": "每月控制变化",
    "monthly_popular_opinion_change": "民众好感每月变化",
    "prosperity_growth_factor": "繁荣度增长倍率",
    "trade_category_all_sell_price_mult": "全部商品售价倍率",
    "trade_category_all_production_mult": "全部商品产量倍率",
    "control_baseline_add": "控制基线",
    "levy_size": "征召兵规模",
    "levy": "征召兵",
    "max_garrison": "最大驻军",
    "garrison_reinforcement_factor": "驻军补充率",
    "fort_level": "堡垒等级",
    "additional_fort_level": "额外堡垒等级",
    "stationed_maa_maintenance_low_modifier": "驻军维护费降低（低）",
    "stationed_maa_maintenance_high_modifier": "驻军维护费降低（高）",
    "stationed_maa_damage_mult": "驻军伤害倍率",
    "stationed_maa_toughness_mult": "驻军坚韧倍率",
    "stationed_maa_siege_value_add": "驻军攻城值",
    "province_size_baseline_add": "省规模基线",
    "province_size_baseline_mult": "省规模基线倍率",
    "building_slots_for_host_district": "所在区划建筑槽",
    "agricultural_tax_mult": "农业税倍率",
    "artisan_tax_mult": "工匠税倍率",
    "urban_tax_mult": "城市税倍率",
    "commerce_tax_mult": "商业税倍率",
    "mining_tax_mult": "矿业税倍率",
    "prosperity_growth": "繁荣度增长",
    "supply_limit_mult": "补给上限倍率",
    "hostile_raid_time": "敌方劫掠时长",
    "vassal_tax_contribution_mult": "封臣税收贡献倍率",
    "vassal_levy_contribution_mult": "封臣征召贡献倍率",
    "governor_xp_gain_mult": "总督经验获取倍率",
    "health": "健康",
    "county_fertility_growth_add": "县肥力增长",
    "epidemic_resistance": "疫病抗性",
    "knight_limit": "骑士上限",
    "knight_effectiveness_mult": "骑士效能倍率",
    "monthly_province_size_change_when_below_baseline_add": "低于规模基线时每月规模增长",
    "monthly_province_size_change_when_below_baseline_mult": "低于规模基线时每月规模增长倍率",
    "trade_category_clothes_sell_price_mult": "衣物类售价倍率",
    "trade_category_fabrics_sell_price_mult": "织物类售价倍率",
    "trade_category_comforts_sell_price_mult": "舒适用品类售价倍率",
    "trade_category_luxury_consumption_sell_price_mult": "奢侈消费品售价倍率",
    "trade_category_luxury_items_sell_price_mult": "奢侈品类售价倍率",
    "trade_category_food_sell_price_mult": "食品类售价倍率",
    "trade_category_medicaments_sell_price_mult": "药材类售价倍率",
    "trade_category_precious_metals_sell_price_mult": "贵金属类售价倍率",
    "trade_category_base_metals_sell_price_mult": "贱金属类售价倍率",
    "trade_category_carpentry_supplies_sell_price_mult": "木工用品售价倍率",
}

NON_TRIGGER_KEYS = {
    "?",
    "LEVEL",
    "GOOD",
    "CATEGORY",
    "value",
    "gold",
    "factor",
    "base",
    "count",
    "target",
    "text",
    "name",
    "trigger",
    "modifier",
    "amount",
    "min",
    "max",
    "weight",
    "chance",
    "desc",
    "flag",
    "type",
}


class Block(list):
    """A parsed CK3 block; items are (key, value) tuples or bare strings."""


class TaggedBlock(Block):
    """A block written as `key = tag { ... }` (e.g. `color = hsv { ... }`)."""

    def __init__(self, tag: str, items=()) -> None:
        super().__init__(items)
        self.tag = tag


class Tokenizer:
    def __init__(self, text: str) -> None:
        self.text = text
        self.i = 0
        self.n = len(text)

    def tokens(self):
        text, n = self.text, self.n
        i = 0
        while i < n:
            ch = text[i]
            if ch in " \t\r\n\ufeff":
                i += 1
                continue
            if ch == "#":
                j = text.find("\n", i)
                i = n if j < 0 else j + 1
                continue
            if ch in "{}":
                yield ch
                i += 1
                continue
            if ch == "=":
                yield "="
                i += 1
                continue
            if ch in "?<>!" and i + 1 < n and text[i + 1] == "=":
                yield "="
                i += 2
                continue
            if ch == '"':
                j = i + 1
                buf = []
                while j < n:
                    if text[j] == "\\" and j + 1 < n:
                        buf.append(text[j : j + 2])
                        j += 2
                        continue
                    if text[j] == '"':
                        j += 1
                        break
                    buf.append(text[j])
                    j += 1
                yield '"' + "".join(buf) + '"'
                i = j
                continue
            j = i
            while j < n and text[j] not in " \t\r\n{}#=":
                j += 1
            if j == i:  # stray '=' handled above; avoid infinite loop
                j = i + 1
            yield text[i:j]
            i = j


def parse(text: str) -> Block:
    toks = list(Tokenizer(text).tokens())

    def block(pos: int) -> tuple[Block, int]:
        items = Block()
        while pos < len(toks):
            tok = toks[pos]
            if tok == "}":
                return items, pos + 1
            if pos + 1 < len(toks) and toks[pos + 1] == "=":
                key = tok
                pos += 2
                if pos >= len(toks):
                    break
                if toks[pos] == "{":
                    value, pos = block(pos + 1)
                else:
                    value = toks[pos]
                    pos += 1
                    if pos < len(toks) and toks[pos] == "{":
                        inner, pos = block(pos + 1)
                        value = TaggedBlock(value, inner)
                items.append((key, value))
            else:
                items.append(tok)
                pos += 1
        return items, pos

    root, _ = block(0)
    return root


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return value


def iter_pairs(node):
    for item in node:
        if isinstance(item, tuple):
            yield item


def collect_modifier_usage(node, usage: dict[str, dict], named_values: set[str]) -> None:
    for key, value in iter_pairs(node):
        if isinstance(value, Block):
            if key.endswith("_modifier"):
                for sub_key, sub_value in iter_pairs(value):
                    if sub_key in GATE_KEYS or isinstance(sub_value, Block):
                        continue
                    raw = unquote(str(sub_value))
                    if re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]*", raw) and raw not in {"yes", "no"}:
                        named_values.add(raw)
                    if sub_key in GATE_KEYS:
                        continue
                    entry = usage.setdefault(sub_key, {"scopes": set(), "uses": 0})
                    entry["scopes"].add(key)
                    entry["uses"] += 1
                collect_modifier_usage(value, usage, named_values)
            else:
                if key in {"cost_gold", "construction_time", "district_level_requirement"}:
                    raw = unquote(str(value)) if not isinstance(value, Block) else ""
                    if re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]*", raw) and raw not in {"yes", "no"}:
                        named_values.add(raw)
                collect_modifier_usage(value, usage, named_values)
        elif key in {"cost_gold", "construction_time", "district_level_requirement"}:
            raw = unquote(str(value))
            if re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]*", raw) and raw not in {"yes", "no"}:
                named_values.add(raw)


def collect_triggers(node, triggers: dict[str, int], in_condition: bool = False) -> None:
    for key, value in iter_pairs(node):
        if key in CONDITION_KEYS:
            collect_triggers(value, triggers, True)
            continue
        if in_condition:
            triggers[key] = triggers.get(key, 0) + 1
        if isinstance(value, Block):
            collect_triggers(value, triggers, in_condition)


def collect_icons_and_values(node, icons: set[str], named_values: set[str]) -> None:
    for key, value in iter_pairs(node):
        if isinstance(value, Block):
            collect_icons_and_values(value, icons, named_values)
        else:
            raw = unquote(str(value))
            if key == "type_icon":
                icons.add(raw)
            elif key in {"cost_gold", "construction_time", "district_level_requirement"}:
                if re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_.]*", raw):
                    named_values.add(raw)


YML_LINE = re.compile(r'^\s*([A-Za-z0-9_.]+):(\d+)?\s+"(.*)"\s*$')


def read_loc(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    if not path.exists():
        return result
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return result
    for line in text.splitlines():
        m = YML_LINE.match(line)
        if m:
            result[m.group(1)] = m.group(3)
    return result


TRADE_CATEGORY_CN = {
    "agricultural_goods": "农产品",
    "alcohol": "酒类",
    "base_metals": "贱金属",
    "beasts_of_burden": "役畜",
    "books": "书籍",
    "carpentry_supplies": "木工用品",
    "cereals": "谷物",
    "clothes": "衣物",
    "comforts": "舒适用品",
    "fabrics": "织物",
    "incense": "香料",
    "jewelry_materials": "珠宝材料",
    "luxury_consumption": "奢侈消费",
    "luxury_items": "奢侈品",
    "meat": "肉类",
    "minerals": "矿产",
    "precious_metals": "贵金属",
    "rural_goods": "乡村商品",
    "stone": "石料",
    "all": "全部商品",
}


def derived_label(key: str) -> str:
    match = re.fullmatch(r"trade_category_([a-z_]+)_(sell_price_mult|buy_price_mult|production_mult)", key)
    if match and match.group(1) in TRADE_CATEGORY_CN:
        action = {"sell_price_mult": "售价倍率", "buy_price_mult": "买价倍率", "production_mult": "产量倍率"}[match.group(2)]
        return TRADE_CATEGORY_CN[match.group(1)] + action
    match = re.fullmatch(r"trade_good_([a-z_]+)_(sell_price_mult|buy_price_mult)", key)
    if match:
        action = {"sell_price_mult": "售价倍率", "buy_price_mult": "买价倍率"}[match.group(2)]
        return "商品「" + match.group(1) + "」" + action
    return ""


def clean_label(value: str) -> str:
    value = value.replace("\\n", " ")
    value = re.sub(r"#[A-Za-z0-9_]+#?!?", "", value)
    value = re.sub(r"\[([^\[\]|]+)\|E\]", lambda m: m.group(1).replace("_", " "), value)
    value = re.sub(r"\[([^\[\]]+)\]", lambda m: m.group(1), value)
    value = re.sub(r"\$([A-Za-z0-9_]+)\$", lambda m: m.group(1), value)
    value = value.replace('"', "")
    return re.sub(r"\s+", " ", value).strip()


def first_line(value: str) -> str:
    return value.split("\n")[0].strip()


def load_top_level_keys(path: Path) -> list[str]:
    if not path.exists():
        return []
    try:
        node = parse(path.read_text(encoding="utf-8-sig", errors="replace"))
    except OSError:
        return []
    return [
        key
        for key, value in iter_pairs(node)
        if isinstance(value, Block) and not key.startswith("@")
    ]


def categorize(key: str) -> str:
    k = key.lower()
    military = (
        "levy",
        "garrison",
        "maa",
        "knight",
        "men_at_arms",
        "regiment",
        "siege",
        "fort",
        "supply",
        "raid",
        "attrition",
        "army",
        "commander",
        "advantage",
        "toughness",
        "damage",
        "pursuit",
        "screen",
        "movement",
        "embark",
        "hostile",
    )
    tax = (
        "tax",
        "income",
        "maintenance",
        "cost",
        "price",
        "production",
        "output",
        "gold",
        "renown",
        "piety",
        "prestige",
    )
    economy = (
        "prosperity",
        "province_size",
        "building_slot",
        "development",
        "fertility",
        "epidemic",
        "holding",
        "domain_limit",
        "vassal",
        "trade",
        "market",
        "resource",
    )
    control = (
        "control",
        "opinion",
        "legitimacy",
        "dread",
        "stress",
        "faction",
        "governor",
        "council",
        "court",
        "scheme",
    )
    if any(word in k for word in military):
        return "军事"
    if any(word in k for word in tax):
        return "税收与经济"
    if any(word in k for word in economy):
        return "发展/贸易"
    if any(word in k for word in control):
        return "治理/关系"
    if any(word in k for word in ("health", "lifestyle", "diplomacy", "martial", "stewardship", "intrigue", "learning", "prowess")):
        return "角色属性"
    return "其他"


def parse_all(root: Path, patterns: list[str]) -> list[Block]:
    nodes: list[Block] = []
    for pattern in patterns:
        for path in sorted(root.glob(pattern)):
            try:
                text = path.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                continue
            if text.strip():
                nodes.append(parse(text))
    return nodes


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate the district editor reference catalog")
    ap.add_argument("--game", default=str(DEFAULT_GAME), help="CK3 game/ directory")
    ap.add_argument("--mod", default=str(DEFAULT_MOD), help="Mod root directory")
    ap.add_argument("--out", default=str(SCRIPT_DIR / "js" / "vanilla_catalog.js"))
    args = ap.parse_args()

    game = Path(args.game)
    mod = Path(args.mod)
    if not (game / "common" / "buildings").exists():
        print(f"error: not a CK3 game directory: {game}", file=sys.stderr)
        return 1

    usage: dict[str, dict] = {}
    triggers: dict[str, int] = {}
    named_values: set[str] = set()
    icons: set[str] = set()

    files = parse_all(
        game / "common",
        [
            "buildings/**/*.txt",
            "districts/*.txt",
            "holdings/*.txt",
            "great_projects/*.txt",
        ],
    )
    for node in files:
        collect_modifier_usage(node, usage, named_values)
        collect_triggers(node, triggers)
        collect_icons_and_values(node, icons, named_values)

    mod_files = parse_all(
        mod / "common",
        ["buildings/**/*.txt", "districts/*.txt", "holdings/*.txt"],
    )
    for node in mod_files:
        collect_modifier_usage(node, usage, named_values)
        collect_triggers(node, triggers)
        collect_icons_and_values(node, icons, named_values)

    loc_cn: dict[str, str] = {}
    loc_en: dict[str, str] = {}
    for base in (game / "localization" / "simp_chinese", mod / "localization" / "simp_chinese"):
        if base.exists():
            for path in base.rglob("*.yml"):
                for key, value in read_loc(path).items():
                    loc_cn.setdefault(key, value)
    for base in (game / "localization" / "english",):
        if base.exists():
            for path in base.rglob("*.yml"):
                for key, value in read_loc(path).items():
                    loc_en.setdefault(key, value)

    def label_for(key: str) -> tuple[str, str]:
        upper = "MOD_" + key.upper()
        cn = clean_label(loc_cn.get(upper, ""))
        en = clean_label(loc_en.get(upper, ""))
        if not cn:
            cn = clean_label(loc_cn.get(key, ""))
        if not en:
            en = clean_label(loc_en.get(key, ""))
        if not cn or "GetTradeGoodCategory" in cn or "GetNameWithIcon" in cn or "!" in cn:
            cn = derived_label(key) or cn
        return cn, en

    modifiers = []
    all_keys = set(usage) | {
        key[4:].lower()
        for key in loc_cn
        if key.startswith("MOD_") and re.fullmatch(r"MOD_[A-Z0-9_]+", key)
    }
    for key in sorted(all_keys):
        if key in GATE_KEYS or key in LOGIC_KEYS:
            continue
        if key.endswith(("_prefix", "_icon")):
            continue
        cn, en = label_for(key)
        cn = LABEL_OVERRIDES.get(key, cn)
        info = usage.get(key, {"scopes": set(), "uses": 0})
        modifiers.append(
            {
                "key": key,
                "label": cn or en or key,
                "labelEn": en,
                "scopes": [s for s in MODIFIER_SCOPES if s in info["scopes"]],
                "uses": info["uses"],
                "category": categorize(key),
            }
        )

    terrain_keys: set[str] = set()
    for base in (game / "common" / "terrain_types", mod / "common" / "terrain_types"):
        if base.exists():
            for path in base.glob("*.txt"):
                terrain_keys.update(load_top_level_keys(path))

    trade_goods = load_top_level_keys(game / "common" / "trade" / "trade_good_types" / "basic_trade_goods.txt")
    trade_categories: list[str] = []
    for path in sorted((game / "common" / "trade" / "trade_good_categories").glob("*.txt")):
        trade_categories.extend(load_top_level_keys(path))

    trigger_list = [
        {"key": key, "uses": uses}
        for key, uses in sorted(triggers.items(), key=lambda kv: (-kv[1], kv[0]))
        if key not in LOGIC_KEYS
        and key not in NON_TRIGGER_KEYS
        and ":" not in key
        and "=" not in key
        and " " not in key
        and len(key) < 80
    ]

    payload = {
        "source": "CK3 1.21 game files",
        "gamePath": str(game),
        "generated": {
            "buildings": len(files),
            "modFiles": len(mod_files),
            "modifiers": len(modifiers),
            "triggers": len(trigger_list),
        },
        "modifierScopes": MODIFIER_SCOPES,
        "gateKeys": sorted(GATE_KEYS),
        "conditionKeys": sorted(CONDITION_KEYS),
        "modifiers": modifiers,
        "triggers": trigger_list,
        "namedValues": sorted(named_values),
        "icons": sorted(icons),
        "terrains": sorted(terrain_keys),
        "tradeGoods": sorted(set(trade_goods)),
        "tradeCategories": sorted(set(trade_categories)),
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    out.write_text(
        "/* Auto-generated by build_catalog.py from CK3 game files. Do not edit by hand. */\n"
        f"window.TAGA_VANILLA = {body};\n",
        encoding="utf-8",
    )
    print(
        "wrote {out}\n  {mods} modifiers, {trig} triggers, {nv} named values, "
        "{ter} terrains, {tg} trade goods".format(
            out=out,
            mods=len(modifiers),
            trig=len(trigger_list),
            nv=len(named_values),
            ter=len(terrain_keys),
            tg=len(set(trade_goods)),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
