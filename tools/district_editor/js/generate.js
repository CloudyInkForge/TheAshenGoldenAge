/* TAGA 区划编辑器 — 由项目 JSON 生成 CK3 txt / yml 文本 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var SC = window.TAGA_SCRIPT;
  var M = window.TAGA_MODEL;

  function indent(level) {
    return '\t'.repeat(level);
  }

  function token(value) {
    if (value === true) return 'yes';
    if (value === false) return 'no';
    var text = String(value == null ? '' : value).trim();
    if (/^-?\d+\.\d{5,}$/.test(text)) {
      text = String(Number(Number(text).toFixed(4)));
    }
    return text;
  }

  function isFilled(value) {
    return token(value) !== '';
  }

  function fieldLine(name, value, depth) {
    if (!isFilled(value)) return '';
    return indent(depth) + name + ' = ' + token(value) + '\n';
  }

  function quotedLine(name, value, depth) {
    if (!isFilled(value)) return '';
    return indent(depth) + name + ' = "' + String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"\n';
  }

  function scriptBlock(name, text, depth) {
    var body = SC.formatScript(text || '');
    if (!body.trim()) return '';
    return indent(depth) + name + ' = {\n' + SC.indentText(body, indent(depth + 1)) + '\n' + indent(depth) + '}\n';
  }

  function scriptBlockRaw(name, text, depth) {
    var body = SC.formatScript(text || '');
    if (!body.trim()) return '';
    return indent(depth) + name + ' = ' + body.trim() + '\n';
  }

  function comment(text, depth) {
    return indent(depth || 0) + '# ' + text + '\n';
  }

  function gateOrder(scopeKey) {
    var def = S.modifierScopes.find(function (s) {
      return s.key === scopeKey;
    });
    return def ? def.gates : [];
  }

  function emitModifierBlock(block, depth) {
    var body = '';
    var gates = gateOrder(block.scope);
    var gateKeys = gates.slice();
    Object.keys(block.gate || {}).forEach(function (key) {
      if (gateKeys.indexOf(key) < 0) gateKeys.push(key);
    });
    gateKeys.forEach(function (key) {
      var value = block.gate ? block.gate[key] : '';
      if (isFilled(value)) body += fieldLine(key, value, depth + 1);
    });
    (block.entries || []).forEach(function (entry) {
      if (!entry.key) return;
      body += fieldLine(entry.key, entry.value, depth + 1);
    });
    if (String(block.raw || '').trim()) {
      body += indent(depth + 1) + SC.indentText(SC.formatScript(block.raw), indent(depth + 1)).trimStart() + '\n';
    }
    if (!body.trim()) return '';
    return indent(depth) + block.scope + ' = {\n' + body + indent(depth) + '}\n';
  }

  function emitModifierList(blocks, depth) {
    var out = '';
    (blocks || []).forEach(function (block) {
      out += emitModifierBlock(block, depth);
    });
    return out;
  }

  function emitAiValue(ai, depth) {
    if (!ai) return '';
    var lines = [];
    if (isFilled(ai.base)) lines.push('base = ' + token(ai.base));
    (ai.lines || []).forEach(function (line) {
      if (String(line).trim()) lines.push(String(line));
    });
    if (String(ai.raw || '').trim()) lines.push(String(ai.raw));
    if (!lines.length) return '';
    var body = SC.formatScript(lines.join('\n'));
    return indent(depth) + 'ai_value = {\n' + SC.indentText(body, indent(depth + 1)) + '\n' + indent(depth) + '}\n';
  }

  var TRADE_GATES = [
    'culture_parameter',
    'not_culture_parameter',
    'rite_parameter',
    'not_rite_parameter',
    'government_flag',
    'situation_parameter',
    'dynasty_perk',
    'province_size',
    'terrain',
    'is_coastal',
    'is_riverside',
    'potential_trade_good'
  ];

  function emitTradeNeed(need, depth) {
    var body = '';
    body += fieldLine('trade_good', need.tradeGood, depth + 1);
    body += fieldLine('trade_good_category', need.tradeGoodCategory, depth + 1);
    body += fieldLine('amount', need.amount, depth + 1);
    if (need.skipInternalFullfilment) body += fieldLine('skip_internal_fullfilment', 'yes', depth + 1);
    var gateKeys = TRADE_GATES.slice();
    Object.keys(need.gate || {}).forEach(function (key) {
      if (gateKeys.indexOf(key) < 0) gateKeys.push(key);
    });
    gateKeys.forEach(function (key) {
      var value = need.gate ? need.gate[key] : '';
      if (isFilled(value)) body += fieldLine(key, value, depth + 1);
    });
    var mods = emitModifierList(need.modifiers, depth + 2);
    if (mods) {
      body += indent(depth + 1) + 'modifiers = {\n' + mods + indent(depth + 1) + '}\n';
    }
    if (String(need.raw || '').trim()) {
      body += indent(depth + 1) + SC.indentText(SC.formatScript(need.raw), indent(depth + 1)).trimStart() + '\n';
    }
    if (!body.trim()) return '';
    return indent(depth) + 'trade_good_need = {\n' + body + indent(depth) + '}\n';
  }

  function withSlots(blocks, slots) {
    if (!slots) return blocks;
    var copy = blocks.map(function (block) {
      return {
        scope: block.scope,
        gate: Object.assign({}, block.gate || {}),
        entries: (block.entries || []).map(function (entry) {
          return { key: entry.key, value: entry.value };
        }),
        raw: block.raw
      };
    });
    var index = copy.findIndex(function (block) {
      return block.scope === 'province_modifier' &&
        !Object.keys(block.gate || {}).some(function (key) {
          return isFilled(block.gate[key]);
        });
    });
    var slotEntry = { key: 'building_slots_for_host_district', value: String(slots) };
    if (index >= 0) copy[index].entries.unshift(slotEntry);
    else copy.unshift({ scope: 'province_modifier', gate: {}, entries: [slotEntry], raw: '' });
    return copy;
  }

  function emitBuildingLevel(chain, level, index) {
    var depth = 0;
    var out = '';
    out += comment('[' + chain.chainName + '] 第 ' + (index + 1) + ' 级：' + level.name + ' — ' + level.key);
    out += level.key + ' = {\n';
    out += fieldLine('construction_time', level.constructionTime, 1);
    if (String(level.costRaw || '').trim()) {
      out += scriptBlock('cost', level.costRaw, 1);
    } else {
      out += fieldLine('cost_gold', level.costGold, 1);
    }
    out += fieldLine('district_level_requirement', level.districtLevelRequirement, 1);
    out += quotedLine('type_icon', level.icon || chain.icon, 1);
    out += fieldLine('levy', level.levy, 1);
    out += fieldLine('max_garrison', level.maxGarrison, 1);
    out += fieldLine('garrison_reinforcement_factor', level.garrisonReinforcementFactor, 1);
    if (level.flags) {
      String(level.flags)
        .split(/[\s,]+/)
        .filter(Boolean)
        .forEach(function (flag) {
          out += fieldLine('flag', flag, 1);
        });
    }
    if (level.isGraphicalBackground) out += fieldLine('is_graphical_background', 'yes', 1);
    out += fieldLine('effect_desc', level.effectDesc, 1);

    S.conditions.forEach(function (cond) {
      if (cond.targets.indexOf('level') < 0) return;
      out += scriptBlock(cond.scriptKey, level.conditions[cond.key], 1);
    });

    var slots = parseInt(level.buildingSlots, 10) || 0;
    out += emitModifierList(withSlots(level.modifiers, slots), 1);
    out += emitAiValue(level.aiValue, 1);
    (level.tradeNeeds || []).forEach(function (need) {
      out += emitTradeNeed(need, 1);
    });
    out += scriptBlock('on_start', level.effects.onStart, 1);
    out += scriptBlock('on_complete', level.effects.onComplete, 1);
    out += scriptBlock('on_cancelled', level.effects.onCancelled, 1);
    if (index + 1 < chain.levels.length) {
      out += fieldLine('next_building', chain.levels[index + 1].key, 1);
    }
    if (String(level.extraRaw || '').trim()) {
      out += indent(1) + SC.indentText(SC.formatScript(level.extraRaw), indent(1)).trimStart() + '\n';
    }
    out += '}\n\n';
    return out;
  }

  function emitChain(chain) {
    var out = '';
    out += '##### ' + chain.chainName + ' #####\n';
    if (chain.chainDesc) out += comment(chain.chainDesc);
    out += '\n';
    chain.levels.forEach(function (level, index) {
      out += emitBuildingLevel(chain, level, index);
    });
    return out;
  }

  function emitDistrict(district, project) {
    var out = '';
    var own = M.chainsOf(project, district.id);
    var primary = M.getChain(project, district.primaryBuildingId);
    out += '##### ' + district.name + ' #####\n';
    if (district.desc) out += comment(district.desc);
    out += district.key + ' = {\n';
    out += fieldLine('type', district.type, 1);
    out += fieldLine('color', district.color, 1);
    if (primary && primary.levels.length) {
      out += fieldLine('primary_building', primary.levels[0].key, 1);
    }
    if (district.canBeReplaced) out += fieldLine('can_be_replaced', 'yes', 1);
    if (district.showDisabled) out += fieldLine('show_disabled', 'yes', 1);
    out += scriptBlock('is_enabled', district.isEnabled, 1);
    out += scriptBlock('can_construct_potential', district.canConstructPotential, 1);
    out += scriptBlock('can_construct_showing_failures_only', district.canConstructShowingFailuresOnly, 1);
    out += scriptBlock('can_construct', district.canConstruct, 1);
    out += scriptBlock('can_rebuild', district.canRebuild, 1);
    if (String(district.rebuildCost || '').trim()) {
      out += scriptBlock('rebuild_cost', district.rebuildCost, 1);
    }
    (district.backgrounds || []).forEach(function (bg) {
      if (!isFilled(bg.reference) && !String(bg.trigger || '').trim()) return;
      out += indent(1) + 'background = {\n';
      if (String(bg.trigger || '').trim()) out += scriptBlock('trigger', bg.trigger, 2);
      else out += indent(2) + 'trigger = {\n' + indent(3) + 'always = yes\n' + indent(2) + '}\n';
      out += quotedLine('reference', bg.reference, 2);
      out += indent(1) + '}\n';
    });
    if (String(district.assetsRaw || '').trim()) {
      out += indent(1) + SC.indentText(SC.formatScript(district.assetsRaw), indent(1)).trimStart() + '\n';
    }
    var pool = own.filter(function (chain) {
      return chain.kind !== 'primary' && chain.inDistrictPool !== false && chain.levels.length;
    });
    if (pool.length) {
      out += '\n' + indent(1) + 'buildings = {\n';
      pool.forEach(function (chain) {
        out += indent(2) + chain.levels[0].key + '\n';
      });
      out += indent(1) + '}\n';
    }
    if (String(district.extraRaw || '').trim()) {
      out += indent(1) + SC.indentText(SC.formatScript(district.extraRaw), indent(1)).trimStart() + '\n';
    }
    out += '}\n\n';
    return out;
  }

  function header(title, project) {
    var line = '############################################################\n';
    return (
      line +
      '# ' +
      title +
      '\n' +
      '# 由 TAGA 区划编辑器生成（' +
      S.APP_VERSION +
      '）\n' +
      '# 项目：' +
      (project.meta.name || '') +
      '\n' +
      line +
      '\n'
    );
  }

  function emitDistrictFile(project) {
    var out = header('区划定义 common/districts', project);
    project.districts.forEach(function (district) {
      out += emitDistrict(district, project);
    });
    return out.trimEnd() + '\n';
  }

  function emitBuildingFile(project) {
    var out = header('建筑定义 common/buildings', project);
    project.districts.forEach(function (district) {
      var own = M.chainsOf(project, district.id);
      if (!own.length) return;
      out += '##############################\n';
      out += '# 区划：' + district.name + '（' + district.key + '）\n';
      out += '##############################\n\n';
      own.forEach(function (chain) {
        out += emitChain(chain);
      });
    });
    return out.trimEnd() + '\n';
  }

  function emitLocFile(project) {
    var lang = project.meta.locLanguage || 'l_simp_chinese';
    var out = '# 由 TAGA 区划编辑器生成的本地化\n' + lang + ':\n';
    function line(key, value) {
      if (!String(value == null ? '' : value).trim()) return;
      out += ' ' + key + ': "' + SC.ymlEscape(value) + '"\n';
    }
    project.districts.forEach(function (district) {
      line(district.key, district.name);
      line(district.key + '_desc', district.desc);
      line(district.key + '_desc_flavor', district.flavor);
      out += '\n';
    });
    project.buildings.forEach(function (chain) {
      if (!chain.levels.length) return;
      var chainKey = 'building_type_' + chain.levels[0].key;
      line(chainKey, chain.chainName);
      line(chainKey + '_desc', chain.chainDesc);
      chain.levels.forEach(function (level) {
        line(level.key, level.name);
        line(level.key + '_desc', level.desc);
      });
      out += '\n';
    });
    return out.trimEnd() + '\n';
  }

  function generate(project) {
    var issues = M.validateProject(project);
    var files = [
      { kind: 'district', path: project.meta.districtFile, text: emitDistrictFile(project) },
      { kind: 'building', path: project.meta.buildingFile, text: emitBuildingFile(project) },
      { kind: 'loc', path: project.meta.locFile, text: emitLocFile(project) }
    ];
    return { issues: issues, files: files };
  }

  window.TAGA_GENERATE = {
    generate: generate,
    emitDistrict: emitDistrict,
    emitChain: emitChain,
    emitBuildingLevel: emitBuildingLevel,
    emitDistrictFile: emitDistrictFile,
    emitBuildingFile: emitBuildingFile,
    emitLocFile: emitLocFile
  };
})();
