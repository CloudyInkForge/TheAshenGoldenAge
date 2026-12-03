/* TAGA 区划编辑器 — 数据模型、默认值、迁移与校验 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var SC = window.TAGA_SCRIPT;
  var uidCounter = 0;

  function clone(value) {
    return JSON.parse(JSON.stringify(value));
  }

  function uid(prefix) {
    uidCounter += 1;
    return prefix + '_' + Date.now().toString(36) + '_' + uidCounter;
  }

  function pad2(n) {
    return n < 10 ? '0' + n : String(n);
  }

  function isPlainObject(value) {
    return value && typeof value === 'object' && !Array.isArray(value);
  }

  function fillDefaults(target, defaults) {
    if (!isPlainObject(target)) target = {};
    Object.keys(defaults).forEach(function (key) {
      if (target[key] === undefined) {
        target[key] = clone(defaults[key]);
      } else if (isPlainObject(defaults[key]) && isPlainObject(target[key])) {
        fillDefaults(target[key], defaults[key]);
      }
    });
    return target;
  }

  function defaultAiValue() {
    return { base: '10', lines: ['ai_general_building_modifier = yes'], raw: '' };
  }

  function defaultConditions() {
    return {
      isEnabled: '',
      canConstructPotential: '',
      canConstructShowingFailuresOnly: '',
      canConstruct: '',
      canRebuild: ''
    };
  }

  function defaultEffects() {
    return { onStart: '', onComplete: '', onCancelled: '' };
  }

  function defaultMeta() {
    return {
      name: 'TAGA 区划与子建筑',
      header: 'The Ashen Golden Age',
      outputRoot: 'TheAshenGoldenAge',
      districtFile: 'common/districts/taga_districts.txt',
      buildingFile: 'common/buildings/taga_buildings.txt',
      locFile: 'localization/simp_chinese/taga_buildings_l_simp_chinese.yml',
      locLanguage: 'l_simp_chinese'
    };
  }

  function createProject() {
    return {
      format: S.PROJECT_FORMAT,
      version: S.PROJECT_VERSION,
      meta: defaultMeta(),
      districts: [],
      buildings: []
    };
  }

  function createDistrict(type) {
    return {
      id: uid('district'),
      key: 'taga_new_district',
      name: '新区划',
      desc: '',
      flavor: '',
      type: type || 'regular',
      color: 'district_rural',
      primaryBuildingId: null,
      canBeReplaced: true,
      showDisabled: true,
      isEnabled: '',
      canConstructPotential: '',
      canConstructShowingFailuresOnly: '',
      canConstruct: '',
      canRebuild: '',
      rebuildCost: '',
      backgrounds: [],
      assetsRaw: '',
      extraRaw: '',
      notes: ''
    };
  }

  function defaultCost(index) {
    var costs = [
      'normal_building_tier_1_cost',
      'normal_building_tier_2_cost',
      'normal_building_tier_3_cost',
      'normal_building_tier_4_cost'
    ];
    return costs[Math.min(index, costs.length - 1)];
  }

  function defaultTime(index) {
    var times = [
      'construction_time_6_months',
      'construction_time_9_months',
      'construction_time_12_months',
      'construction_time_3_years'
    ];
    return times[Math.min(index, times.length - 1)];
  }

  function createLevel(chain, index) {
    var i = typeof index === 'number' ? index : 0;
    return {
      id: uid('level'),
      key: chain.keyPrefix + '_' + pad2(i + 1),
      name: chain.chainName + ' ' + SC.roman(i + 1),
      desc: '',
      icon: '',
      costGold: defaultCost(i),
      constructionTime: defaultTime(i),
      districtLevelRequirement: i + 1,
      buildingSlots: chain.kind === 'primary' ? i + 1 : 0,
      levy: '',
      maxGarrison: '',
      garrisonReinforcementFactor: '',
      aiValue: defaultAiValue(),
      modifiers: [],
      conditions: defaultConditions(),
      tradeNeeds: [],
      effects: defaultEffects(),
      flags: '',
      isGraphicalBackground: false,
      effectDesc: '',
      costRaw: '',
      extraRaw: '',
      notes: ''
    };
  }

  function createChain(districtId, kind, name) {
    var chain = {
      id: uid('chain'),
      districtId: districtId || null,
      kind: kind === 'primary' ? 'primary' : 'sub',
      keyPrefix: kind === 'primary' ? 'taga_new_core' : 'taga_new_building',
      chainName: name || (kind === 'primary' ? '主建筑' : '新建筑链'),
      chainDesc: '',
      icon: '',
      inDistrictPool: kind !== 'primary',
      levels: [],
      notes: ''
    };
    var count = chain.kind === 'primary' ? 4 : 3;
    for (var i = 0; i < count; i++) {
      chain.levels.push(createLevel(chain, i));
    }
    return chain;
  }

  function createModifierBlock(scope) {
    return {
      id: uid('mod'),
      scope: scope || 'province_modifier',
      gate: {},
      entries: [{ key: '', value: '' }],
      raw: ''
    };
  }

  function createTradeNeed() {
    return {
      id: uid('need'),
      tradeGood: '',
      tradeGoodCategory: '',
      amount: '1',
      skipInternalFullfilment: false,
      gate: {},
      modifiers: [],
      raw: ''
    };
  }

  function normalizeGate(gate) {
    return isPlainObject(gate) ? gate : {};
  }

  function normalizeModifier(block) {
    var m = fillDefaults(block, {
      id: '',
      scope: 'province_modifier',
      gate: {},
      entries: [],
      raw: ''
    });
    if (!m.id) m.id = uid('mod');
    m.gate = normalizeGate(m.gate);
    if (!Array.isArray(m.entries)) m.entries = [];
    m.entries = m.entries.map(function (entry) {
      return fillDefaults(entry, { key: '', value: '' });
    });
    return m;
  }

  function normalizeTradeNeed(need) {
    var n = fillDefaults(need, {
      id: '',
      tradeGood: '',
      tradeGoodCategory: '',
      amount: '1',
      skipInternalFullfilment: false,
      gate: {},
      modifiers: [],
      raw: ''
    });
    if (!n.id) n.id = uid('need');
    n.gate = normalizeGate(n.gate);
    if (!Array.isArray(n.modifiers)) n.modifiers = [];
    n.modifiers = n.modifiers.map(normalizeModifier);
    return n;
  }

  function normalizeLevel(level, chain, index) {
    var defaults = createLevel(chain, index);
    var l = fillDefaults(level, defaults);
    if (!l.id) l.id = uid('level');
    if (!l.key) l.key = defaults.key;
    l.aiValue = fillDefaults(l.aiValue, defaultAiValue());
    if (!Array.isArray(l.aiValue.lines)) {
      l.aiValue.lines = l.aiValue.lines ? String(l.aiValue.lines).split('\n') : [];
    }
    l.conditions = fillDefaults(l.conditions, defaultConditions());
    l.effects = fillDefaults(l.effects, defaultEffects());
    if (!Array.isArray(l.modifiers)) l.modifiers = [];
    l.modifiers = l.modifiers.map(normalizeModifier);
    if (!Array.isArray(l.tradeNeeds)) l.tradeNeeds = [];
    l.tradeNeeds = l.tradeNeeds.map(normalizeTradeNeed);
    if (l.districtLevelRequirement === undefined || l.districtLevelRequirement === null) {
      l.districtLevelRequirement = index + 1;
    }
    if (l.buildingSlots === undefined || l.buildingSlots === null) {
      l.buildingSlots = chain.kind === 'primary' ? index + 1 : 0;
    }
    return l;
  }

  function normalizeChain(chain, district) {
    var kind = chain.kind === 'primary' ? 'primary' : 'sub';
    var c = fillDefaults(chain, {
      id: '',
      districtId: district ? district.id : null,
      kind: kind,
      keyPrefix: 'taga_new_building',
      chainName: '新建筑链',
      chainDesc: '',
      icon: '',
      inDistrictPool: kind !== 'primary',
      levels: [],
      notes: ''
    });
    if (!c.id) c.id = uid('chain');
    if (!c.districtId && district) c.districtId = district.id;
    c.kind = c.kind === 'primary' ? 'primary' : 'sub';
    if (!Array.isArray(c.levels)) c.levels = [];
    c.levels = c.levels.map(function (level, index) {
      return normalizeLevel(level, c, index);
    });
    if (!c.levels.length) c.levels.push(createLevel(c, 0));
    return c;
  }

  function normalizeDistrict(district) {
    var d = fillDefaults(district, createDistrict('regular'));
    if (!d.id) d.id = uid('district');
    if (typeof d.canBeReplaced !== 'boolean') d.canBeReplaced = !!d.canBeReplaced;
    if (typeof d.showDisabled !== 'boolean') d.showDisabled = !!d.showDisabled;
    if (!Array.isArray(d.backgrounds)) d.backgrounds = [];
    d.backgrounds = d.backgrounds.map(function (bg) {
      return fillDefaults(bg, { trigger: '', reference: '' });
    });
    return d;
  }

  function normalizeProject(raw) {
    var project = createProject();
    if (!raw || typeof raw !== 'object') return project;
    project.format = raw.format || project.format;
    project.version = raw.version || project.version;
    project.meta = fillDefaults(raw.meta || {}, defaultMeta());
    project.districts = [];
    project.buildings = [];

    var districts = raw.districts;
    if (districts && !Array.isArray(districts) && typeof districts === 'object') {
      districts = Object.keys(districts).map(function (key) {
        var item = districts[key];
        item.id = item.id || key;
        return item;
      });
    }
    if (Array.isArray(districts)) {
      project.districts = districts.map(normalizeDistrict);
    }

    var buildings = raw.buildings;
    if (buildings && !Array.isArray(buildings) && typeof buildings === 'object') {
      buildings = Object.keys(buildings).map(function (key) {
        var item = buildings[key];
        item.id = item.id || key;
        return item;
      });
    }
    if (Array.isArray(buildings)) {
      project.buildings = buildings.map(function (chain) {
        var district = project.districts.find(function (d) {
          return d.id === chain.districtId;
        });
        return normalizeChain(chain, district);
      });
    }

    // Resolve primary links expressed as a key/prefix rather than an id.
    project.districts.forEach(function (district) {
      var link = district.primaryBuildingId;
      if (!link) {
        var firstPrimary = project.buildings.find(function (c) {
          return c.districtId === district.id && c.kind === 'primary';
        });
        district.primaryBuildingId = firstPrimary ? firstPrimary.id : null;
        return;
      }
      var byId = project.buildings.find(function (c) {
        return c.id === link;
      });
      if (!byId) {
        var byKey = project.buildings.find(function (c) {
          return c.keyPrefix === link || c.id === link;
        });
        if (byKey) district.primaryBuildingId = byKey.id;
      }
    });

    // One primary chain per district, and it must be in that district.
    project.districts.forEach(function (district) {
      var own = project.buildings.filter(function (c) {
        return c.districtId === district.id;
      });
      var primaries = own.filter(function (c) {
        return c.kind === 'primary';
      });
      if (primaries.length > 1) {
        primaries.slice(1).forEach(function (c) {
          c.kind = 'sub';
          c.inDistrictPool = true;
        });
      }
      if (!district.primaryBuildingId && own.length) {
        district.primaryBuildingId = own[0].id;
        own[0].kind = 'primary';
        own[0].inDistrictPool = false;
      }
    });

    return project;
  }

  function getDistrict(project, id) {
    return project.districts.find(function (d) {
      return d.id === id;
    });
  }

  function getChain(project, id) {
    return project.buildings.find(function (c) {
      return c.id === id;
    });
  }

  function getLevel(chain, id) {
    return chain.levels.find(function (l) {
      return l.id === id;
    });
  }

  function chainsOf(project, districtId) {
    return project.buildings.filter(function (c) {
      return c.districtId === districtId;
    });
  }

  function primaryChainOf(project, district) {
    return getChain(project, district.primaryBuildingId) || null;
  }

  function levelLocKeys(level) {
    return [level.key, level.key + '_desc'];
  }

  function chainLocKeys(chain) {
    if (!chain.levels.length) return [];
    return [
      'building_type_' + chain.levels[0].key,
      'building_type_' + chain.levels[0].key + '_desc'
    ];
  }

  function districtLocKeys(district) {
    return [district.key, district.key + '_desc', district.key + '_desc_flavor'];
  }

  function allLocKeys(project) {
    var list = [];
    project.districts.forEach(function (d) {
      list.push({ key: d.key, owner: '区划：' + d.name, value: d.name });
      if (d.desc) list.push({ key: d.key + '_desc', owner: '区划：' + d.name, value: d.desc });
      if (d.flavor) list.push({ key: d.key + '_desc_flavor', owner: '区划：' + d.name, value: d.flavor });
    });
    project.buildings.forEach(function (c) {
      var district = getDistrict(project, c.districtId);
      var owner = (district ? district.name + ' / ' : '') + c.chainName;
      if (c.levels.length) {
        list.push({ key: 'building_type_' + c.levels[0].key, owner: owner, value: c.chainName });
        if (c.chainDesc) {
          list.push({ key: 'building_type_' + c.levels[0].key + '_desc', owner: owner, value: c.chainDesc });
        }
      }
      c.levels.forEach(function (l) {
        list.push({ key: l.key, owner: owner + ' / ' + l.name, value: l.name });
        if (l.desc) list.push({ key: l.key + '_desc', owner: owner + ' / ' + l.name, value: l.desc });
      });
    });
    return list;
  }

  var KEY_RE = /^[a-z][a-z0-9_]*$/;
  var MODIFIER_RE = /^[a-z][a-z0-9_]*$/;

  function validateProject(project) {
    var issues = [];
    var modifierSet = null;
    if (window.TAGA_VANILLA && Array.isArray(window.TAGA_VANILLA.modifiers)) {
      modifierSet = new Set(
        window.TAGA_VANILLA.modifiers.map(function (m) {
          return m.key;
        })
      );
    }
    var scopeMap = {};
    S.modifierScopes.forEach(function (s) {
      scopeMap[s.key] = s;
    });

    function add(severity, code, message, focus) {
      issues.push({ severity: severity, code: code, message: message, focus: focus || null });
    }

    function checkScript(text, label, focus) {
      if (!text || !String(text).trim()) return;
      SC.checkScript(text).forEach(function (problem) {
        add('error', 'script', label + '：' + problem, focus);
      });
    }

    var districtKeys = new Map();
    var chainIds = new Set();
    var levelKeys = new Map();

    if (project.format !== S.PROJECT_FORMAT) {
      add('warn', 'format', '项目 format 不是 ' + S.PROJECT_FORMAT + '，仍按本格式处理。', null);
    }

    project.districts.forEach(function (district) {
      var focus = { type: 'district', districtId: district.id };
      if (!district.key) add('error', 'key', '区划缺少键名。', focus);
      else if (!KEY_RE.test(district.key)) add('error', 'key', '区划键「' + district.key + '」只能使用小写字母、数字与下划线。', focus);
      if (districtKeys.has(district.key)) {
        add('error', 'dup', '区划键重复：' + district.key, focus);
      } else {
        districtKeys.set(district.key, district);
      }
      if (!district.name.trim()) add('error', 'name', '区划「' + district.key + '」缺少显示名。', focus);
      if (!district.desc.trim()) add('warn', 'desc', '区划「' + district.name + '」缺少描述。', focus);
      var typeDef = S.districtTypes.find(function (t) {
        return t.key === district.type;
      });
      if (!typeDef) add('error', 'type', '区划「' + district.name + '」类型无效：' + district.type, focus);
      if (district.color && district.color.charAt(0) !== '{' && S.colors.indexOf(district.color) < 0) {
        add('warn', 'color', '区划「' + district.name + '」颜色名不在原版 district_colors 列表中：' + district.color, focus);
      }
      if (district.canRebuild && district.type !== 'great_district') {
        add('warn', 'rebuild', '只有 great_district 支持 can_rebuild，当前类型为 ' + district.type, focus);
      }
      var own = chainsOf(project, district.id);
      if (!own.length) add('error', 'chain', '区划「' + district.name + '」没有任何建筑链。', focus);
      var primary = getChain(project, district.primaryBuildingId);
      if (!primary) {
        add('error', 'primary', '区划「' + district.name + '」没有指定主建筑链。', focus);
      } else {
        if (primary.districtId !== district.id) {
          add('error', 'primary', '区划「' + district.name + '」的主建筑链不属于本区划。', focus);
        }
        if (primary.kind !== 'primary') {
          add('error', 'primary', '区划「' + district.name + '」的主建筑链 kind 不是 primary。', focus);
        }
      }
      var primaries = own.filter(function (c) {
        return c.kind === 'primary';
      });
      if (primaries.length > 1) {
        add('error', 'primary', '区划「' + district.name + '」存在 ' + primaries.length + ' 条主建筑链，只能有一条。', focus);
      }
      checkScript(district.isEnabled, '区划 is_enabled', focus);
      checkScript(district.canConstructPotential, '区划 can_construct_potential', focus);
      checkScript(district.canConstructShowingFailuresOnly, '区划 can_construct_showing_failures_only', focus);
      checkScript(district.canConstruct, '区划 can_construct', focus);
      checkScript(district.canRebuild, '区划 can_rebuild', focus);
      checkScript(district.rebuildCost, '区划 rebuild_cost', focus);
      checkScript(district.extraRaw, '区划高级追加字段', focus);
      district.backgrounds.forEach(function (bg, index) {
        if (!bg.reference) add('warn', 'background', '区划「' + district.name + '」第 ' + (index + 1) + ' 个背景缺少图片路径。', focus);
        checkScript(bg.trigger, '区划背景 trigger', focus);
      });
    });

    project.buildings.forEach(function (chain) {
      var district = getDistrict(project, chain.districtId);
      if (!district) {
        add('error', 'orphan', '建筑链「' + chain.chainName + '」(${chain.keyPrefix}) 指向不存在的区划。'.replace('${chain.keyPrefix}', chain.keyPrefix), {
          type: 'chain',
          chainId: chain.id
        });
      }
      if (chainIds.has(chain.id)) add('error', 'dup', '建筑链内部 id 重复：' + chain.id, null);
      chainIds.add(chain.id);

      var focus = {
        type: 'chain',
        districtId: chain.districtId,
        chainId: chain.id
      };
      if (!chain.keyPrefix) add('error', 'key', '建筑链缺少键前缀。', focus);
      else if (!KEY_RE.test(chain.keyPrefix)) add('error', 'key', '建筑链键前缀「' + chain.keyPrefix + '」只能使用小写字母、数字与下划线。', focus);
      if (!chain.chainName.trim()) add('error', 'name', '建筑链缺少链名。', focus);
      if (!chain.chainDesc.trim()) add('warn', 'desc', '建筑链「' + chain.chainName + '」缺少链描述 building_type_*_desc。', focus);
      if (chain.kind === 'primary' && chain.inDistrictPool) {
        add('warn', 'pool', '主建筑链「' + chain.chainName + '」不应出现在区划建筑池中。', focus);
      }
      if (!chain.levels.length) add('error', 'level', '建筑链「' + chain.chainName + '」没有等级。', focus);
      if (chain.levels.length > 8) add('warn', 'level', '建筑链「' + chain.chainName + '」超过 8 级，请确认 UI 可容纳。', focus);

      chain.levels.forEach(function (level, index) {
        var lf = {
          type: 'level',
          districtId: chain.districtId,
          chainId: chain.id,
          levelId: level.id
        };
        var label = '「' + chain.chainName + ' / ' + (level.name || level.key) + '」';
        if (!level.key) add('error', 'key', label + '缺少建筑键。', lf);
        else if (!KEY_RE.test(level.key)) add('error', 'key', label + '键只能使用小写字母、数字与下划线：' + level.key, lf);
        if (levelKeys.has(level.key)) {
          add('error', 'dup', '建筑键重复：' + level.key + '（另一处：' + levelKeys.get(level.key) + '）', lf);
        } else {
          levelKeys.set(level.key, label);
        }
        var expected = chain.keyPrefix + '_' + pad2(index + 1);
        if (level.key && level.key !== expected) {
          add('warn', 'key', label + '的键与“前缀_序号”规则不一致，期望 ' + expected, lf);
        }
        if (!level.name.trim()) add('error', 'name', label + '缺少等级显示名。', lf);
        if (!level.desc.trim()) add('warn', 'desc', label + '缺少等级描述。', lf);
        if (!String(level.costGold || '').trim()) add('warn', 'cost', label + '缺少 cost_gold。', lf);
        if (!String(level.constructionTime || '').trim()) add('warn', 'time', label + '缺少 construction_time。', lf);
        var req = parseInt(level.districtLevelRequirement, 10);
        if (isNaN(req) || req < 1 || req > 4) {
          add('warn', 'levelreq', label + '的区划等级要求应为 1–4，当前为 ' + level.districtLevelRequirement, lf);
        }
        var slots = parseInt(level.buildingSlots, 10) || 0;
        if (slots < 0 || slots > 8) add('warn', 'slots', label + '的建筑槽数异常：' + level.buildingSlots, lf);
        if (chain.kind !== 'primary' && slots > 0) {
          add('warn', 'slots', label + '是子建筑却给建筑槽；通常只有主建筑给槽。', lf);
        }
        var slotEntries = 0;
        level.modifiers.forEach(function (block) {
          if (!scopeMap[block.scope]) {
            add('error', 'scope', label + '的修正作用域无效：' + block.scope, lf);
          } else {
            var allowedGates = scopeMap[block.scope].gates;
            Object.keys(block.gate || {}).forEach(function (gateKey) {
              if (block.gate[gateKey] !== '' && block.gate[gateKey] !== undefined && allowedGates.indexOf(gateKey) < 0) {
                add('warn', 'gate', label + '的 ' + block.scope + ' 不接受限定字段 ' + gateKey, lf);
              }
            });
          }
          var hasContent = false;
          block.entries.forEach(function (entry) {
            if (!entry.key && !entry.value) return;
            hasContent = true;
            if (!entry.key) {
              add('error', 'modkey', label + '有修正值为空键名。', lf);
              return;
            }
            if (!MODIFIER_RE.test(entry.key)) {
              add('error', 'modkey', label + '的修正键格式无效：' + entry.key, lf);
            } else if (modifierSet && !modifierSet.has(entry.key)) {
              add('warn', 'modkey', label + '使用了参考目录中未出现的修正键：' + entry.key, lf);
            }
            if (String(entry.value).trim() === '') {
              add('error', 'modvalue', label + '的修正 ' + entry.key + ' 缺少数值。', lf);
            }
            if (entry.key === 'building_slots_for_host_district' && block.scope === 'province_modifier') {
              slotEntries += 1;
            }
          });
          if (!hasContent && !String(block.raw || '').trim() && !Object.keys(block.gate || {}).some(function (k) { return block.gate[k] !== ''; })) {
            add('warn', 'emptyblock', label + '有一个空的 ' + block.scope + ' 修正块。', lf);
          }
          checkScript(block.raw, label + ' ' + block.scope + ' 原始行', lf);
        });
        if (slotEntries && slots > 0) {
          add('warn', 'slotdup', label + '同时填写了“建筑槽数”和 building_slots_for_host_district 修正，会重复给槽。', lf);
        }
        S.conditions.forEach(function (cond) {
          checkScript(level.conditions[cond.key], label + ' ' + cond.scriptKey, lf);
        });
        checkScript(level.aiValue.raw, label + ' ai_value 原始行', lf);
        checkScript(level.effects.onStart, label + ' on_start', lf);
        checkScript(level.effects.onComplete, label + ' on_complete', lf);
        checkScript(level.effects.onCancelled, label + ' on_cancelled', lf);
        checkScript(level.costRaw, label + ' cost 原始字段', lf);
        checkScript(level.extraRaw, label + ' 高级追加字段', lf);
        if (level.flags) {
          String(level.flags)
            .split(/[\s,]+/)
            .filter(Boolean)
            .forEach(function (flag) {
              if (!KEY_RE.test(flag)) add('warn', 'flag', label + '的建筑 flag 格式异常：' + flag, lf);
            });
        }
        level.tradeNeeds.forEach(function (need) {
          if (!need.tradeGood && !need.tradeGoodCategory) {
            add('error', 'need', label + '有一条 trade_good_need 既没有商品也没有商品类。', lf);
          }
          if (need.tradeGood && need.tradeGoodCategory) {
            add('error', 'need', label + '的 trade_good_need 同时填了商品与商品类，二者互斥。', lf);
          }
          var amount = String(need.amount == null ? '' : need.amount).trim();
          if (amount === '') add('warn', 'need', label + '的 trade_good_need 没有 amount，默认 1。', lf);
          need.modifiers.forEach(function (block) {
            if (!scopeMap[block.scope]) add('error', 'scope', label + ' trade_good_need 的修正作用域无效：' + block.scope, lf);
            block.entries.forEach(function (entry) {
              if (entry.key && !MODIFIER_RE.test(entry.key)) {
                add('error', 'modkey', label + ' trade_good_need 修正键格式无效：' + entry.key, lf);
              }
              if (entry.key && String(entry.value).trim() === '') {
                add('error', 'modvalue', label + ' trade_good_need 的 ' + entry.key + ' 缺少数值。', lf);
              }
            });
            checkScript(block.raw, label + ' trade_good_need 原始行', lf);
          });
          checkScript(need.raw, label + ' trade_good_need 原始字段', lf);
        });
      });
    });

    // Localization key collisions
    var locMap = new Map();
    allLocKeys(project).forEach(function (item) {
      if (locMap.has(item.key)) {
        add('warn', 'locdup', '本地化键重复：' + item.key + '（' + locMap.get(item.key) + ' 与 ' + item.owner + '）', null);
      } else {
        locMap.set(item.key, item.owner);
      }
    });

    return issues;
  }

  function summarizeIssues(issues) {
    var errors = issues.filter(function (i) {
      return i.severity === 'error';
    }).length;
    var warns = issues.length - errors;
    return { errors: errors, warns: warns };
  }

  function createStarterProject() {
    var project = createProject();
    var district = createDistrict('holding');
    district.key = 'taga_county_seat_district';
    district.name = '县署';
    district.desc = '一县之治所，主建筑决定县廷规模，子建筑补齐刑名、仓廪与兵备。';
    district.flavor = '县廷之门，胥吏出入，案牍如山。';
    district.color = 'district_capital';

    var primary = createChain(district.id, 'primary', '县署');
    primary.keyPrefix = 'taga_county_seat';
    primary.levels.forEach(function (level, index) {
      level.key = primary.keyPrefix + '_' + pad2(index + 1);
    });
    primary.chainName = '县署';
    primary.chainDesc = '县廷本体，逐级扩建为中型、大型与巨型县。';
    primary.icon = 'holding_buildings/castle.dds';
    var primaryNames = ['县廷', '中型县', '大型县', '巨型县'];
    primary.levels.forEach(function (level, index) {
      level.name = primaryNames[index];
      level.desc = [
        '几间厅堂，吏员在此录事。',
        '增置曹掾，县廷初具规模。',
        '城郭完备，仓狱俱备。',
        '雄踞一方的巨县，政务繁剧。'
      ][index];
      var block = createModifierBlock('province_modifier');
      block.entries = [
        { key: 'monthly_civic_tax', value: String(-0.5 * (index + 1)) },
        { key: 'control_baseline_add', value: String(5 * (index + 1)) },
        { key: 'levy_size', value: String(25 * (index + 1)) },
        { key: 'monthly_prestige', value: String((0.1 * (index + 1)).toFixed(1)) }
      ];
      level.modifiers.push(block);
      level.districtLevelRequirement = index + 1;
      level.buildingSlots = index + 1;
      level.aiValue.lines = [
        'ai_general_building_modifier = yes',
        'ai_capital_preference_modifier = yes',
        'ai_regular_building_upgrade_modifier = { LEVEL = ' + (index + 1) + ' }'
      ];
    });

    var sub = createChain(district.id, 'sub', '衙署');
    sub.keyPrefix = 'taga_seat_yamen';
    sub.levels.forEach(function (level, index) {
      level.key = sub.keyPrefix + '_' + pad2(index + 1);
    });
    sub.chainName = '衙署';
    sub.chainDesc = '县廷的行政中枢，掌文书、刑名与上计。';
    sub.icon = 'district_buildings/bureaucratic_district.dds';
    var subNames = ['官署', '寺曹', '衙署'];
    sub.levels.forEach(function (level, index) {
      level.name = subNames[index];
      level.desc = ['几间廊庑，吏员在此录事。', '分曹办事，文书渐繁。', '一县行政之中枢，长官每日升堂。'][index];
      var block = createModifierBlock('province_modifier');
      block.entries = [
        { key: 'control_baseline_add', value: String(5 * (index + 1)) },
        { key: 'monthly_prestige', value: (0.05 * (index + 1)).toFixed(2) }
      ];
      level.modifiers.push(block);
      level.conditions.canConstructPotential =
        'NOT = {\n\thas_building_or_higher = taga_seat_yamen_01\n}';
      level.aiValue.lines = ['ai_general_building_modifier = yes', 'ai_capital_preference_modifier = yes'];
    });

    district.primaryBuildingId = primary.id;
    project.districts.push(district);
    project.buildings.push(primary, sub);
    return project;
  }

  window.TAGA_MODEL = {
    clone: clone,
    uid: uid,
    pad2: pad2,
    createProject: createProject,
    createDistrict: createDistrict,
    createChain: createChain,
    createLevel: createLevel,
    createModifierBlock: createModifierBlock,
    createTradeNeed: createTradeNeed,
    defaultMeta: defaultMeta,
    normalizeProject: normalizeProject,
    getDistrict: getDistrict,
    getChain: getChain,
    getLevel: getLevel,
    chainsOf: chainsOf,
    primaryChainOf: primaryChainOf,
    levelLocKeys: levelLocKeys,
    chainLocKeys: chainLocKeys,
    districtLocKeys: districtLocKeys,
    allLocKeys: allLocKeys,
    validateProject: validateProject,
    summarizeIssues: summarizeIssues,
    createStarterProject: createStarterProject
  };
})();
