# -*- coding: utf-8 -*-
"""
build_taga_title_history.py — 生成 TheAshenGoldenAge 的 history/titles 与 history/characters
==================================================================================

方案（与 OLD 设计完全兼容）：
  * 305.1.25 / 327.12.8 / 361.1.1 三个日期：原样移植 OLD 头衔历史（滤除 government 行），
    再按 holders_data.HOLDERS 应用研究成果覆盖（替换 holder / liege，保留 effect）。
  * 313.4.1 / 339.1.1 / 347.1.1 / 373.1.1 / 377.12.1：逐头衔结算——
      - HOLDERS[date][title] 显式指定 -> 设计人物（+可选 effect）
      - 上一日期持有者仍存活 -> 不写块（沿用）
      - 已死 -> d/k/e 用其治所伯爵领当日的持有者（OLD"负责人直辖治所"堆叠惯例），
        c 级生成占位人物 {title}_{年}（生卒 = 日期 ±30 年，姓名沿用 305 设计人物）
  * h_taga_hanjin：holders_data.EMPERORS 帝位链 + OLD 治所迁移效果。
  * liege：OLD 条目原样保留；生成条目 = 最近一个有人的法理上级，否则 h_taga_hanjin。

输出：
  TheAshenGoldenAge/history/titles/e_taga_hanjin.txt
  TheAshenGoldenAge/history/characters/jin.txt
  TheAshenGoldenAge/common/dynasties/00_taga_dynasties.txt（自 OLD 导入，culture 落原版值）

用法：
  python tools/build_taga_title_history.py            # 生成
  python tools/build_taga_title_history.py --dry-run  # 只打印统计
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                       # D:\...\TheAshenGoldenAge
MOD = os.path.join(ROOT, 'TheAshenGoldenAge')      # 仓库内模组本体
OLD = os.path.join(ROOT, 'OLD', '01', 'TheAshenGoldenAge')

LANDED_TITLES = os.path.join(MOD, 'common', 'landed_titles', 'TAGA_china.txt')
OLD_TITLES = os.path.join(OLD, 'history', 'titles', 'e_taga_hanjin.txt')
OLD_CHARS = os.path.join(OLD, 'history', 'characters', 'jin.txt')
OLD_PARSED = os.path.join(ROOT, '历史', 'old_title_history_parsed.json')
OLD_DYNASTIES = os.path.join(OLD, 'common', 'dynasties', '00_taga_dynasties.txt')

OUT_TITLES = os.path.join(MOD, 'history', 'titles', 'e_taga_hanjin.txt')
OUT_CHARS = os.path.join(MOD, 'history', 'characters', 'jin.txt')
OUT_DYNASTIES = os.path.join(MOD, 'common', 'dynasties', '00_taga_dynasties.txt')

H_TAGA = 'h_taga_hanjin'
OLD_VERBATIM_DATES = ('305.1.25', '327.12.8', '361.1.1')
NEW_RELIGION = 'confucian_faith'
NEW_CULTURE = 'han'

SUBSTITUTIONS = [
    (re.compile(r'religion\s*=\s*"?jingxue"?'), 'religion = confucian_faith'),
    (re.compile(r'culture\s*=\s*"?TAGA_jin"?'), 'culture = han'),
]

sys.path.insert(0, HERE)
from holders_data import (BOOKMARK_DATES, EMPERORS, HOLDERS, DESIGNED_CHARACTERS,
                          CAPITAL_EFFECTS)


# ---------------------------------------------------------------------------
# 基础解析
# ---------------------------------------------------------------------------

def parse_landed_titles():
    """返回 (order, parent, tier, capital)。order 为嵌套出现序（父先于子）。"""
    order, parent, tier, capital = [], {}, {}, {}
    stack = []
    with open(LANDED_TITLES, encoding='utf-8-sig') as f:
        for ln in f:
            m = re.match(r'^(\s*)([hedkbc]_taga_\w+)\s*=\s*\{', ln)
            if m:
                depth, t = len(m.group(1)), m.group(2)
                while stack and stack[-1][0] >= depth:
                    stack.pop()
                if t.startswith(('h_', 'e_', 'k_', 'd_', 'c_')):
                    parent[t] = stack[-1][1] if stack else None
                    tier[t] = t.split('_', 1)[0]
                    order.append(t)
                stack.append((depth, t))
                continue
            cm = re.match(r'^\s*capital\s*=\s*(c_taga_\w+)', ln)
            if cm and stack:
                owner = stack[-1][1]
                capital.setdefault(owner, cm.group(1))
    return order, parent, tier, capital


def _match_block(text, start):
    """start 指向 '{' 之后，返回匹配的 '}' 位置。"""
    depth = 1
    i = start
    while depth and i < len(text):
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
        i += 1
    return i - 1


def parse_old_titles():
    """OLD 头衔历史全量解析：{title: [(date, [原样行])]}; government 行滤除。"""
    text = open(OLD_TITLES, encoding='utf-8-sig').read()
    out = {}
    for m in re.finditer(r'^([hedkc]_taga_\w+)\s*=\s*\{$', text, re.M):
        end = _match_block(text, m.end())
        body = text[m.end():end]
        entries = []
        for em in re.finditer(r'^\t(\d+\.\d+\.\d+)\s*=\s*\{$', body, re.M):
            eend = _match_block(body, em.end())
            ebody = body[em.end():eend]
            lines = []
            for ln in ebody.splitlines():
                s = ln.strip()
                if not s or s.startswith('government'):
                    continue
                lines.append(s)
            entries.append((em.group(1), lines))
        out[m.group(1)] = entries
    return out


def load_old_json():
    if os.path.exists(OLD_PARSED):
        with open(OLD_PARSED, encoding='utf-8') as f:
            return json.load(f)
    return {}


# ---------------------------------------------------------------------------
# 人物
# ---------------------------------------------------------------------------

def _date_tuple(s):
    y, m, d = s.split('.')
    return (int(y), int(m), int(d))


class Characters(object):
    def __init__(self):
        self.blocks = {}
        self.order = []

    def add(self, cid, name=None, dynasty=None, birth=None, death=None, raw=None):
        if cid in self.blocks:
            return
        self.blocks[cid] = {'name': name, 'dynasty': dynasty,
                            'birth': birth, 'death': death, 'raw': raw}
        self.order.append(cid)

    def alive(self, cid, date):
        b = self.blocks.get(cid)
        if not b:
            return True
        if b['birth'] and b['birth'] >= date:
            return False
        if b['death'] and b['death'] <= date:
            return False
        return True


def import_old_characters(chars):
    text = open(OLD_CHARS, encoding='utf-8-sig').read()
    for m in re.finditer(r'^([A-Za-z0-9_]+)\s*=\s*\{$(.*?)^\}', text, re.M | re.S):
        cid, body = m.group(1), m.group(2)
        nm = re.search(r'name\s*=\s*"([^"]+)"', body)
        dm = re.search(r'dynasty\s*=\s*(\S+)', body)
        bm = re.search(r'(\d+\.\d+\.\d+)\s*=\s*\{\s*birth', body)
        tm = re.search(r'(\d+\.\d+\.\d+)\s*=\s*\{\s*death', body)
        raw = body
        for pat, rep in SUBSTITUTIONS:
            raw = pat.sub(rep, raw)
        chars.add(cid, name=nm.group(1) if nm else None,
                  dynasty=dm.group(1) if dm else None,
                  birth=_date_tuple(bm.group(1)) if bm else None,
                  death=_date_tuple(tm.group(1)) if tm else None,
                  raw='	' + raw.strip())
    return chars


def add_designed_characters(chars):
    for cid, spec in DESIGNED_CHARACTERS.items():
        lines = []
        if spec.get('note'):
            lines.append('\t# ' + spec['note'])
        if spec.get('name'):
            lines.append('\tname = "%s"' % spec['name'])
        if spec.get('dynasty'):
            lines.append('\tdynasty = %s' % spec['dynasty'])
        lines.append('\treligion = %s' % spec.get('religion', NEW_RELIGION))
        lines.append('\tculture = %s' % spec.get('culture', NEW_CULTURE))
        for t in spec.get('trait', []):
            lines.append('\ttrait = %s' % t)
        if spec.get('birth'):
            lines.append('\t%s = { birth = yes }' % spec['birth'])
        if spec.get('death'):
            lines.append('\t%s = { death = yes }' % spec['death'])
        chars.add(cid, name=spec.get('name'), dynasty=spec.get('dynasty'),
                  birth=_date_tuple(spec['birth']) if spec.get('birth') else None,
                  death=_date_tuple(spec['death']) if spec.get('death') else None,
                  raw='\n'.join(lines))
    return chars


def shift_date(dt, years):
    return (dt[0] + years, dt[1], dt[2])


def make_placeholder(chars, cid, model_cid, date):
    model = chars.blocks.get(model_cid) if model_cid else None
    name = (model['name'] if model and model.get('name') else 'taga_wuwei')
    dynasty = (model['dynasty'] if model and model.get('dynasty') else None)
    birth, death = shift_date(date, -30), shift_date(date, 30)
    lines = ['\t# 占位（%d.%d.%d 剧本自动生成%s）' % (
        date[0], date[1], date[2],
        '，姓名沿用 %s' % model_cid if model_cid else '')]
    lines.append('\tname = "%s"' % name)
    if dynasty:
        lines.append('\tdynasty = %s' % dynasty)
    lines.append('\treligion = %s' % NEW_RELIGION)
    lines.append('\tculture = %s' % NEW_CULTURE)
    lines.append('\t%d.%d.%d = { birth = yes }' % birth)
    lines.append('\t%d.%d.%d = { death = yes }' % death)
    chars.add(cid, name=name, dynasty=dynasty, birth=birth, death=death,
              raw='\n'.join(lines))


# ---------------------------------------------------------------------------
# 主结算
# ---------------------------------------------------------------------------

def holder_line_of(lines):
    for l in lines:
        if l.startswith('holder '):
            return l.split('=', 1)[1].strip()
    return None


def resolve():
    order, parent, tier, capital = parse_landed_titles()
    old = parse_old_titles()
    old_json = load_old_json()

    chars = import_old_characters(Characters())
    add_designed_characters(chars)

    dates = sorted(BOOKMARK_DATES, key=_date_tuple)
    entries = {t: [] for t in order}
    state = {}          # title -> 当前 holder（'0' = 无人）
    holder_305 = {}     # title -> 305 设计人物（占位姓名沿用）

    for date_s in dates:
        date = _date_tuple(date_s)
        cfg = HOLDERS.get(date_s, {})
        cur = {}       # title -> 本日期条目行（None = 沿用，不写块）
        resolved = {}  # title -> holder id（含沿用）

        verbatim = date_s in OLD_VERBATIM_DATES

        # 1) c 级先结算（d/k/e 治所堆叠依赖 c）
        # 2) d 级 -> k 级 -> e 级
        for pass_tier in ('c', 'd', 'k', 'e'):
            for t in order:
                if tier[t] != pass_tier:
                    continue
                spec = cfg.get(t, {})
                h = spec.get('holder')
                prev = state.get(t, '0')

                if verbatim:
                    ventries = dict(old.get(t, []))
                    v = ventries.get(date_s)
                    if v is not None:
                        lines = [l for l in v if not l.startswith('liege = %s ' % t)]
                        if h and h != 'NONE' and h != holder_line_of(lines):
                            lines = [l for l in lines if not l.startswith('holder ')]
                            # holder 行插到 liege 行之后
                            pos = 0
                            for i, l in enumerate(lines):
                                if l.startswith('liege '):
                                    pos = i + 1
                            lines.insert(pos, 'holder = %s' % h)
                        elif h == 'NONE':
                            lines = [l for l in lines if not l.startswith('holder ')]
                            lines.append('holder = 0')
                        if spec.get('liege'):
                            lines = [l for l in lines if not l.startswith('liege ')]
                            lines.insert(0, 'liege = %s' % spec['liege'])
                        cur[t] = lines
                        resolved[t] = holder_line_of(lines)
                        continue
                    # OLD 该日期无条目：按显式配置或沿用
                    if h == 'NONE':
                        cur[t] = ['holder = 0']
                        resolved[t] = '0'
                    elif h:
                        cur[t] = ['holder = %s' % h]
                        resolved[t] = h
                    else:
                        resolved[t] = prev
                    continue

                # —— 生成日期（313/339/347/373/377）——
                if h == 'NONE':
                    if prev != '0':
                        cur[t] = ['holder = 0']
                    resolved[t] = '0'
                    continue
                if h:
                    lines = ['holder = %s' % h]
                    for el in spec.get('effects', []):
                        lines.append(el)
                    cur[t] = lines
                    resolved[t] = h
                    continue
                # 自动：存活沿用
                if prev != '0' and chars.alive(prev, date):
                    resolved[t] = prev
                    continue
                # 已死/无人：c 生成占位；d/k/e 治所堆叠
                if pass_tier == 'c':
                    ph = '%s_%d' % (t, date[0])
                    if ph not in chars.blocks:
                        make_placeholder(chars, ph, holder_305.get(t), date)
                    cur[t] = ['holder = %s' % ph]
                    resolved[t] = ph
                else:
                    cap = capital.get(t)
                    cap_holder = resolved.get(cap, '0') if cap else '0'
                    if cap_holder and cap_holder != '0':
                        resolved[t] = cap_holder
                        cur[t] = ['holder = %s' % cap_holder]
                    else:
                        resolved[t] = '0'
                        # 治所也无人：不写块（保持无人）

        # 2.5) 生成条目补 liege（需全部层级结算完毕）
        for t, lines in cur.items():
            if lines and not any(l.startswith('liege ') for l in lines):
                liege = _nearest_held_liege(t, parent, resolved, H_TAGA)
                if liege:
                    lines.insert(0, 'liege = %s' % liege)

        # 3) 写条目
        for t in order:
            if t == H_TAGA or t not in cur:
                continue
            entries[t].append((date_s, cur[t]))

        # 4) 推进状态 & 305 设计人物记录
        for t in order:
            if t == H_TAGA:
                continue
            hv = resolved.get(t, state.get(t, '0'))
            state[t] = hv
            if date_s == dates[0]:
                if hv not in (None, '0'):
                    holder_305[t] = hv

    return order, tier, entries, chars


def _nearest_held_liege(t, parent, resolved, h_taga):
    p = parent[t]
    while p:
        if resolved.get(p, '0') not in (None, '0'):
            return p
        p = parent[p]
    return h_taga if tier_of(t) != 'h' else None


def tier_of(t):
    return t.split('_', 1)[0]


# ---------------------------------------------------------------------------
# 输出
# ---------------------------------------------------------------------------

def emit_titles(order, entries):
    out = []
    out.append('# 由 tools/build_taga_title_history.py 生成。')
    out.append('# 305.1.25 / 327.12.8 / 361.1.1 原样移植 OLD 设计（滤除 government 行），')
    out.append('# 313.4.1 / 339.1.1 / 347.1.1 / 373.1.1 / 377.12.1 按 历史/holders 研究 + 占位规则结算。')
    out.append('# 新模组未定义政体，故不写 government 行；人物见 history/characters/jin.txt。')
    out.append('')
    out.append('%s = {' % H_TAGA)
    ev = []
    for cid, acc, _ in EMPERORS:
        ev.append((acc, ['holder = %s' % cid]))
    for ds, county in CAPITAL_EFFECTS:
        ev.append((ds, ['effect = {', 'set_capital_county = title:%s' % county, '}']))
    ev.sort(key=lambda x: _date_tuple(x[0]))
    merged = {}
    for ds, lines in ev:
        merged.setdefault(ds, []).extend(lines)
    for ds, lines in merged.items():
        out.append('\t%s = {' % ds)
        for l in lines:
            out.append('\t\t%s' % l)
        out.append('\t}')
    out.append('}')
    out.append('')
    for t in order:
        if t == H_TAGA or not entries[t]:
            continue
        out.append('%s = {' % t)
        seen_dates = set()
        for ds, lines in entries[t]:
            if ds in seen_dates:
                continue
            seen_dates.add(ds)
            out.append('\t%s = {' % ds)
            for l in lines:
                out.append('\t\t%s' % l)
            out.append('\t}')
        out.append('}')
        out.append('')
    return '\n'.join(out) + '\n'


def emit_characters(chars):
    out = []
    out.append('# 由 tools/build_taga_title_history.py 生成。')
    out.append('# 基础人物自 OLD/01 .../history/characters/jin.txt 导入：')
    out.append('#   religion jingxue -> confucian_faith，culture TAGA_jin -> han（暂用原版值，待补自定义）。')
    out.append('')
    for cid in chars.order:
        out.append('%s = {' % cid)
        out.append(chars.blocks[cid]['raw'])
        out.append('}')
        out.append('')
    return '\n'.join(out) + '\n'


def emit_dynasties():
    text = open(OLD_DYNASTIES, encoding='utf-8-sig').read()
    for pat, rep in SUBSTITUTIONS:
        text = pat.sub(rep, text)
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    order, tier, entries, chars = resolve()

    n_titles = sum(1 for t in order if t != H_TAGA and entries[t])
    n_entries = sum(len(entries[t]) for t in order)
    print('头衔块：%d，日期条目：%d，人物：%d' % (n_titles, n_entries, len(chars.order)))
    for t in order:
        if tier.get(t) in ('e', 'k') and entries[t]:
            parts = []
            for ds, ln in entries[t]:
                h = holder_line_of(ln)
                parts.append('%s=%s' % (ds, h))
            print('  %-18s %s' % (t, ' | '.join(parts)))

    if args.dry_run:
        return

    os.makedirs(os.path.dirname(OUT_TITLES), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_CHARS), exist_ok=True)
    with open(OUT_TITLES, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(emit_titles(order, entries))
    with open(OUT_CHARS, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(emit_characters(chars))
    with open(OUT_DYNASTIES, 'w', encoding='utf-8-sig', newline='\r\n') as f:
        f.write(emit_dynasties())
    print('已写入：', OUT_TITLES)
    print('已写入：', OUT_CHARS)
    print('已写入：', OUT_DYNASTIES)


if __name__ == '__main__':
    main()
