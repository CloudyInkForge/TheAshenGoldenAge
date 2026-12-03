/* TAGA 区划编辑器 — 区划 / 建筑链 / 等级 编辑界面 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var SC = window.TAGA_SCRIPT;
  var M = window.TAGA_MODEL;
  var APP = window.TAGA_APP;
  var F = window.TAGA_FIELDS;

  function card(title, sub, body, actions) {
    return (
      '<section class="card">' +
      '<div class="card-head"><h2>' + APP.esc(title) + '</h2><span class="sub">' + (sub || '') + '</span>' +
      (actions ? '<div class="head-actions">' + actions + '</div>' : '') +
      '</div><div class="card-body">' + body + '</div></section>'
    );
  }

  function pageHead(title, key, badges, actions) {
    return (
      '<div class="page-head"><div class="page-title">' +
      '<h1>' + APP.esc(title || '未命名') + '</h1>' +
      '<div class="key">' + APP.esc(key || '') + '</div>' +
      '<div style="margin-top:6px;display:flex;gap:5px;flex-wrap:wrap">' + (badges || '') + '</div>' +
      '</div><div class="page-actions">' + (actions || '') + '</div></div>'
    );
  }

  function locTextForDistrict(d) {
    var lines = [d.key + ': "' + (d.name || '') + '"'];
    if (d.desc) lines.push(d.key + '_desc: "' + d.desc + '"');
    if (d.flavor) lines.push(d.key + '_desc_flavor: "' + d.flavor + '"');
    return lines.join('\n');
  }

  function locTextForChain(chain) {
    if (!chain.levels.length) return '（这条链还没有等级，无法生成 building_type 键）';
    var key = 'building_type_' + chain.levels[0].key;
    var lines = [key + ': "' + (chain.chainName || '') + '"'];
    if (chain.chainDesc) lines.push(key + '_desc: "' + chain.chainDesc + '"');
    return lines.join('\n');
  }

  function locTextForLevel(chain, level) {
    var lines = [];
    if (chain.levels.length) {
      var key = 'building_type_' + chain.levels[0].key;
      lines.push(key + ': "' + (chain.chainName || '') + '"');
      if (chain.chainDesc) lines.push(key + '_desc: "' + chain.chainDesc + '"');
      lines.push('');
    }
    lines.push(level.key + ': "' + (level.name || '') + '"');
    lines.push(level.key + '_desc: "' + (level.desc || '') + '"');
    return lines.join('\n');
  }

  function updateLocPreview() {
    var node = document.getElementById('locPreview');
    if (!node) return;
    var cur = APP.current();
    var sel = APP.state.selection;
    if (sel.type === 'district' && cur.district) node.textContent = locTextForDistrict(cur.district);
    else if (sel.type === 'chain' && cur.chain) node.textContent = locTextForChain(cur.chain);
    else if (sel.type === 'level' && cur.chain && cur.level) node.textContent = locTextForLevel(cur.chain, cur.level);
  }

  function districtTypeBadge(d) {
    var def = S.districtTypes.find(function (t) {
      return t.key === d.type;
    });
    return '<span class="badge gold">' + APP.esc(def ? def.label : d.type) + '</span>' +
      '<span class="badge">' + APP.esc(def ? def.slot : '') + '</span>';
  }

  function renderEmpty() {
    var editor = document.getElementById('editor');
    editor.innerHTML =
      '<div class="empty-state">' +
      '<h1>还没有区划</h1>' +
      '<p>从左侧新增一个区划，或导入已有项目 JSON。每个区划会自动带一条主建筑链。</p>' +
      '<div class="empty-actions">' +
      '<button class="btn btn-primary" data-empty-act="add">新增区划</button>' +
      '<button class="btn" data-empty-act="starter">载入示例</button>' +
      '<button class="btn" data-empty-act="import">导入 JSON</button>' +
      '</div></div>';
    editor.querySelectorAll('[data-empty-act]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var act = btn.getAttribute('data-empty-act');
        if (act === 'add') APP.addDistrict();
        else if (act === 'starter') {
          APP.state.project = M.createStarterProject();
          APP.state.selection = { type: 'district', districtId: APP.state.project.districts[0].id, chainId: null, levelId: null };
          APP.touch();
          APP.render();
        } else {
          document.getElementById('importFile').click();
        }
      });
    });
  }

  function renderDistrictEditor(d) {
    var editor = document.getElementById('editor');
    var p = APP.state.project;
    var own = M.chainsOf(p, d.id);
    var primary = M.getChain(p, d.primaryBuildingId);
    var typeDef = S.districtTypes.find(function (t) {
      return t.key === d.type;
    }) || S.districtTypes[0];
    var ctx = { rerender: renderEditor };
    F.reset();

    var html = '';
    html += '<div class="breadcrumb"><a data-crumb="district" data-district="' + APP.esc(d.id) + '">区划</a><span class="sep">/</span><span>' + APP.esc(d.name) + '</span></div>';
    html += pageHead(
      d.name,
      d.key,
      districtTypeBadge(d),
      (primary ? '' : '<button class="btn btn-small" data-add-primary="' + APP.esc(d.id) + '">+ 主建筑链</button>') +
        '<button class="btn btn-small" data-add-subchain="' + APP.esc(d.id) + '">+ 子建筑链</button>' +
        '<button class="btn btn-small btn-danger" data-del-district="' + APP.esc(d.id) + '">删除区划</button>'
    );

    var basic = '<div class="field-grid">';
    basic += F.text({
      label: '区划键 key',
      value: d.key,
      required: true,
      mono: true,
      placeholder: 'taga_county_seat_district',
      hint: '小写字母、数字、下划线；本地化键为 <code>' + APP.esc(d.key) + '</code>。',
      setter: function (v) { d.key = v; }
    });
    basic += F.text({
      label: '显示名',
      value: d.name,
      required: true,
      placeholder: '县署',
      setter: function (v) { d.name = v; }
    });
    basic += F.textarea({
      label: '区划描述',
      value: d.desc,
      rows: 2,
      hint: '对应本地化 <code>' + APP.esc(d.key) + '_desc</code>，写清这个区划的定位。',
      setter: function (v) { d.desc = v; }
    });
    basic += F.textarea({
      label: '风味描述',
      value: d.flavor,
      rows: 2,
      hint: '对应 <code>' + APP.esc(d.key) + '_desc_flavor</code>，可留空。',
      setter: function (v) { d.flavor = v; }
    });
    basic += F.select({
      label: '区划类型 type',
      value: d.type,
      options: S.districtTypes.map(function (t) { return { value: t.key, label: t.label }; }),
      allowEmpty: false,
      hint: APP.esc(typeDef.slot),
      onChange: function () {
        APP.touch();
        renderEditor();
      },
      setter: function (v) { d.type = v; }
    });
    basic += F.text({
      label: '图标颜色 color',
      value: d.color,
      list: 'dl-colors',
      mono: true,
      hint: '原版颜色名（common/named_colors/district_colors.txt）或颜色块。',
      setter: function (v) { d.color = v; }
    });
    basic += F.checkbox({
      label: '允许被替换 can_be_replaced',
      checked: !!d.canBeReplaced,
      hint: '同类型区划可被拆除重建时勾选。',
      setter: function (v) { d.canBeReplaced = v; }
    });
    basic += F.checkbox({
      label: '条件不满足时仍显示 show_disabled',
      checked: !!d.showDisabled,
      hint: '通常保持勾选，便于玩家看到解锁方向。',
      setter: function (v) { d.showDisabled = v; }
    });
    basic += F.select({
      label: '主建筑链 primary_building',
      value: d.primaryBuildingId || '',
      options: own.map(function (c) {
        return { value: c.id, label: c.chainName + '（' + c.keyPrefix + '）' };
      }),
      allowEmpty: true,
      hint: '主建筑链的第 I 级键会写入 <code>primary_building</code>。',
      onChange: function (value) { if (value) APP.setPrimaryChain(d, value); },
      setter: function () {}
    });
    basic += '</div>';
    basic += '<div class="field" style="margin-top:9px"><label>本地化预览</label>' + F.locPreview(locTextForDistrict(d)) + '</div>';
    basic += '<p class="summary-note">' + APP.esc(typeDef.hint) + '</p>';
    html += card('基本信息', '键名、命名、类型与主建筑', basic);

    var pool = '<div class="chain-pool-row">' +
      '<span class="badge gold">主建筑</span>' +
      '<span class="name">' + APP.esc(primary ? primary.chainName : '未指定') + '</span>' +
      '<span class="key">' + APP.esc(primary ? primary.keyPrefix : '') + '</span>' +
      (primary ? '<button class="btn btn-small" data-open-chain="' + APP.esc(primary.id) + '">编辑</button>' : '') +
      '</div>';
    own.forEach(function (c) {
      if (c.kind === 'primary') return;
      var inPool = c.inDistrictPool !== false;
      pool += '<div class="chain-pool-row">' +
        '<span class="badge ' + (inPool ? 'green' : '') + '">' + (inPool ? '建筑池' : '池外') + '</span>' +
        '<span class="name">' + APP.esc(c.chainName) + '</span>' +
        '<span class="key">' + APP.esc(c.keyPrefix) + ' · ' + c.levels.length + ' 级</span>' +
        '<span class="actions">' +
        '<button class="btn btn-small" data-toggle-pool="' + APP.esc(c.id) + '">' + (inPool ? '移出池' : '纳入池') + '</button>' +
        '<button class="btn btn-small" data-open-chain="' + APP.esc(c.id) + '">编辑</button>' +
        '</span></div>';
    });
    if (!own.length) pool += '<div class="empty-hint">还没有建筑链。</div>';
    pool += '<p class="summary-note">只有主建筑链之外、且勾选“建筑池”的链，其第 I 级键会写入区划的 <code>buildings</code> 列表。</p>';
    html += card('建筑池与从属', own.length + ' 条链', pool,
      (primary ? '' : '<button class="btn btn-small" data-add-primary="' + APP.esc(d.id) + '">+ 主建筑链</button>') +
        '<button class="btn btn-small" data-add-subchain="' + APP.esc(d.id) + '">+ 子建筑链</button>');

    var conds = '';
    S.conditions.forEach(function (cond) {
      if (cond.targets.indexOf('district') < 0) return;
      conds += F.script({
        label: cond.label,
        hint: cond.hint,
        value: d[cond.key],
        rows: cond.key === 'isEnabled' ? 4 : 5,
        setter: function (v) { d[cond.key] = v; }
      });
    });
    conds += '<p class="summary-note">作用域：<code>root</code> 为省，<code>scope:holder</code> 为男爵领持有者，<code>scope:county</code> 为所属县头衔。</p>';
    html += card('条件与门槛', '留空表示不限制', conds);

    var bgBody = '';
    (d.backgrounds || []).forEach(function (bg, index) {
      bgBody += '<div class="mod-block"><div class="mod-head"><span class="badge blue">背景 ' + (index + 1) + '</span>' +
        '<span class="actions"><button class="icon-btn" data-del-background="' + index + '" title="删除">×</button></span></div><div class="mod-body">' +
        F.script({
          label: '显示条件 trigger',
          value: bg.trigger,
          rows: 4,
          hint: '留空表示始终使用这张背景；多个背景按顺序取第一个满足项。',
          setter: function (v) { bg.trigger = v; }
        }) +
        F.text({
          label: '图片路径 reference',
          value: bg.reference,
          wide: true,
          mono: true,
          placeholder: 'gfx/interface/illustrations/event_scenes/xxx.dds',
          setter: function (v) { bg.reference = v; }
        }) +
        '</div></div>';
    });
    if (!d.backgrounds.length) bgBody += '<div class="empty-hint">没有自定义背景时，游戏会使用默认区划背景。</div>';
    bgBody += '<div style="margin-top:6px"><button class="btn btn-small" data-add-background="' + APP.esc(d.id) + '">+ 背景图</button></div>';
    bgBody += '<div style="height:10px"></div>';
    bgBody += F.script({
      label: 'assets 原始块（可选）',
      value: d.assetsRaw,
      rows: 4,
      hint: '需要自定义 3D 资产时，把完整的 assets = { ... } 写在这里，原样输出。',
      setter: function (v) { d.assetsRaw = v; }
    });
    bgBody += F.script({
      label: '高级追加字段（可选）',
      value: d.extraRaw,
      rows: 3,
      hint: '写出任何本编辑器未覆盖的区划字段，会追加到区划块末尾。',
      setter: function (v) { d.extraRaw = v; }
    });
    html += card('背景与高级字段', '区划外观与未建模字段', bgBody);

    html += card('备注', '仅保存在 JSON 中，不写入游戏文件',
      F.textarea({
        label: '内部备注',
        value: d.notes,
        rows: 3,
        wide: true,
        placeholder: '设计意图、待办、数值来源……',
        setter: function (v) { d.notes = v; }
      }));

    editor.innerHTML = html;
    F.flush(editor);
    F.bindScriptToolbars(editor);
    bindDynamic(editor);
  }

  function renderChainEditor(chain) {
    var editor = document.getElementById('editor');
    var p = APP.state.project;
    var district = M.getDistrict(p, chain.districtId);
    var ctx = { rerender: renderEditor };
    F.reset();

    var html = '';
    html += '<div class="breadcrumb">' +
      '<a data-crumb="district" data-district="' + APP.esc(district.id) + '">' + APP.esc(district.name) + '</a>' +
      '<span class="sep">/</span><span>' + APP.esc(chain.chainName) + '</span></div>';
    html += pageHead(
      chain.chainName,
      chain.keyPrefix,
      '<span class="badge ' + (chain.kind === 'primary' ? 'gold' : 'blue') + '">' + (chain.kind === 'primary' ? '主建筑链' : '子建筑链') + '</span>' +
        '<span class="badge">' + chain.levels.length + ' 级</span>' +
        (chain.kind === 'sub' && chain.inDistrictPool !== false ? '<span class="badge green">在建筑池</span>' : ''),
      '<button class="btn btn-small" data-add-level="' + APP.esc(chain.id) + '">+ 等级</button>' +
        '<button class="btn btn-small" data-rekey="' + APP.esc(chain.id) + '">重算键</button>' +
        '<button class="btn btn-small btn-danger" data-del-chain="' + APP.esc(chain.id) + '">删除链</button>'
    );

    var basic = '<div class="field-grid">';
    basic += F.text({
      label: '键前缀 key_prefix',
      required: true,
      value: chain.keyPrefix,
      mono: true,
      placeholder: 'taga_seat_yamen',
      hint: '等级键默认生成为 <code>前缀_01</code>、<code>前缀_02</code>……',
      setter: function (v) { chain.keyPrefix = v; }
    });
    basic += F.text({
      label: '链名',
      required: true,
      value: chain.chainName,
      placeholder: '衙署',
      hint: '同时用于 <code>building_type_&lt;首级键&gt;</code> 本地化。',
      setter: function (v) { chain.chainName = v; }
    });
    basic += F.textarea({
      label: '链描述',
      value: chain.chainDesc,
      rows: 2,
      hint: '用于 <code>building_type_&lt;首级键&gt;_desc</code>，写整条链的定位。',
      setter: function (v) { chain.chainDesc = v; }
    });
    basic += F.text({
      label: '默认图标 type_icon',
      value: chain.icon,
      list: 'dl-icons',
      mono: true,
      placeholder: 'district_buildings/bureaucratic_district.dds',
      hint: '等级未单独设置图标时使用。',
      setter: function (v) { chain.icon = v; }
    });
    basic += F.select({
      label: '所属区划',
      value: chain.districtId,
      allowEmpty: false,
      options: p.districts.map(function (d) { return { value: d.id, label: d.name + '（' + d.type + '）' }; }),
      hint: '移动主建筑链时，目标区划必须没有主建筑链。',
      onChange: function (value) { moveChain(chain, value); },
      setter: function () {}
    });
    basic += '</div>';
    if (chain.kind === 'sub') {
      basic += F.checkbox({
        label: '纳入区划建筑池（buildings）',
        checked: chain.inDistrictPool !== false,
        hint: '勾选后，本链第 I 级会出现在区划可建列表。',
        setter: function (v) { chain.inDistrictPool = v; }
      });
    }
    basic += '<div class="field" style="margin-top:9px"><label>链本地化预览</label>' + F.locPreview(locTextForChain(chain)) + '</div>';
    html += card('基本信息', '键前缀、命名与所属区划', basic);

    var strip = '<div class="tier-strip">';
    chain.levels.forEach(function (level, index) {
      var active = APP.state.selection.levelId === level.id;
      strip += '<div class="tier-card' + (active ? ' active' : '') + '" data-open-level="' + APP.esc(level.id) + '" role="button" tabindex="0">' +
        '<div class="tier-roman">' + SC.roman(index + 1) + ' 级</div>' +
        '<div class="tier-name">' + APP.esc(level.name || '未命名') + '</div>' +
        '<div class="tier-key">' + APP.esc(level.key) + '</div>' +
        '<div class="tier-meta">区划等级 ' + (level.districtLevelRequirement || '—') + ' · 槽 ' + (parseInt(level.buildingSlots, 10) || 0) +
        '<br>' + level.modifiers.length + ' 个修正块 · ' + countConditions(level) + ' 个条件</div></div>';
      if (index + 1 < chain.levels.length) strip += '<div class="tier-arrow">→</div>';
    });
    strip += '</div>';
    strip += '<p class="tier-note">从属关系：第 II 级起需要前一级已建（<code>next_building</code> 自动生成），并按各级的“区划等级要求”解锁；主建筑链的等级同时决定该区划的等级。</p>';

    var table = '<table class="entry-table" style="margin-top:6px"><thead><tr><th>级</th><th>名称</th><th>键</th><th>区划等级</th><th>槽</th><th style="width:190px">操作</th></tr></thead><tbody>';
    chain.levels.forEach(function (level, index) {
      table += '<tr>' +
        '<td>' + SC.roman(index + 1) + '</td>' +
        '<td>' + APP.esc(level.name) + '</td>' +
        '<td style="font-family:var(--mono);font-size:11px">' + APP.esc(level.key) + '</td>' +
        '<td>' + APP.esc(level.districtLevelRequirement) + '</td>' +
        '<td>' + (parseInt(level.buildingSlots, 10) || 0) + '</td>' +
        '<td class="actions" style="white-space:nowrap">' +
        '<button class="btn btn-small" data-lvl-open="' + APP.esc(level.id) + '">编辑</button>' +
        '<button class="icon-btn" data-lvl-up="' + index + '" title="上移">↑</button>' +
        '<button class="icon-btn" data-lvl-down="' + index + '" title="下移">↓</button>' +
        '<button class="icon-btn" data-lvl-dupe="' + index + '" title="复制到链末">⧉</button>' +
        '<button class="icon-btn" data-lvl-del="' + APP.esc(level.id) + '" title="删除">×</button>' +
        '</td></tr>';
    });
    table += '</tbody></table>';
    html += card('等级与从属', chain.levels.length + ' 级', strip + table);

    html += card('备注', '仅保存在 JSON 中',
      F.textarea({
        label: '内部备注',
        value: chain.notes,
        rows: 3,
        wide: true,
        setter: function (v) { chain.notes = v; }
      }));

    editor.innerHTML = html;
    F.flush(editor);
    F.bindScriptToolbars(editor);
    bindDynamic(editor);
  }

  function countConditions(level) {
    var count = 0;
    Object.keys(level.conditions || {}).forEach(function (key) {
      if (String(level.conditions[key] || '').trim()) count += 1;
    });
    return count;
  }

  function renderLevelEditor(chain, level, index) {
    var editor = document.getElementById('editor');
    var district = M.getDistrict(APP.state.project, chain.districtId);
    var ctx = { rerender: renderEditor };
    F.reset();

    var html = '';
    html += '<div class="breadcrumb">' +
      '<a data-crumb="district" data-district="' + APP.esc(district.id) + '">' + APP.esc(district.name) + '</a><span class="sep">/</span>' +
      '<a data-crumb="chain" data-district="' + APP.esc(district.id) + '" data-chain="' + APP.esc(chain.id) + '">' + APP.esc(chain.chainName) + '</a><span class="sep">/</span>' +
      '<span>' + SC.roman(index + 1) + ' 级</span></div>';
    html += pageHead(
      level.name,
      level.key,
      '<span class="badge gold">' + SC.roman(index + 1) + ' 级</span>' +
        '<span class="badge">区划等级要求 ' + APP.esc(level.districtLevelRequirement || '—') + '</span>' +
        '<span class="badge">建筑槽 ' + (parseInt(level.buildingSlots, 10) || 0) + '</span>' +
        '<span class="badge blue">' + level.modifiers.length + ' 个修正块</span>',
      '<button class="btn btn-small" data-lvl-up="' + index + '"' + (index === 0 ? ' disabled' : '') + '>↑ 上移</button>' +
        '<button class="btn btn-small" data-lvl-down="' + index + '"' + (index === chain.levels.length - 1 ? ' disabled' : '') + '>↓ 下移</button>' +
        '<button class="btn btn-small" data-dupe-level="' + index + '">复制</button>' +
        '<button class="btn btn-small btn-danger" data-del-level="' + APP.esc(level.id) + '">删除等级</button>'
    );

    var loc = '<div class="field-grid">';
    loc += F.text({
      label: '等级键 key',
      required: true,
      value: level.key,
      mono: true,
      hint: '本地化等级名直接使用此键：<code>' + APP.esc(level.key) + '</code>。',
      setter: function (v) { level.key = v; }
    });
    loc += F.text({
      label: '等级显示名',
      required: true,
      value: level.name,
      placeholder: '官署',
      setter: function (v) { level.name = v; }
    });
    loc += F.textarea({
      label: '等级描述',
      value: level.desc,
      rows: 2,
      hint: '本地化键 <code>' + APP.esc(level.key) + '_desc</code>，写“这一级多了什么”，不重复上级。',
      setter: function (v) { level.desc = v; }
    });
    loc += F.text({
      label: '本等级图标（可选）',
      value: level.icon || '',
      list: 'dl-icons',
      mono: true,
      hint: '留空则使用链的默认图标。',
      setter: function (v) { level.icon = v; }
    });
    loc += '</div>';
    loc += '<div class="field" style="margin-top:9px"><label>本地化预览</label>' + F.locPreview(locTextForLevel(chain, level)) + '</div>';
    html += card('标识与本地化', '等级键、名称与描述', loc);

    var build = '<div class="field-grid">';
    build += F.text({
      label: '造价 cost_gold',
      value: level.costGold,
      list: 'dl-costs',
      mono: true,
      hint: '可写命名值（如 normal_building_tier_1_cost）或数字。',
      setter: function (v) { level.costGold = v; }
    });
    build += F.text({
      label: '建造时间 construction_time',
      value: level.constructionTime,
      list: 'dl-times',
      mono: true,
      hint: '命名值如 construction_time_6_months，或天数。',
      setter: function (v) { level.constructionTime = v; }
    });
    build += F.text({
      label: '区划等级要求',
      value: level.districtLevelRequirement,
      type: 'number',
      hint: '子建筑通常 1–4；默认等于链内序号。',
      setter: function (v) { level.districtLevelRequirement = v === '' ? '' : parseInt(v, 10); }
    });
    build += F.text({
      label: '本等级给建筑槽',
      value: level.buildingSlots,
      type: 'number',
      hint: '主建筑链每级通常 1/2/3/4；子建筑应为 0。输出为 <code>building_slots_for_host_district</code>。',
      setter: function (v) { level.buildingSlots = v === '' ? 0 : parseInt(v, 10); }
    });
    build += F.text({
      label: '征召兵 levy（可选）',
      value: level.levy,
      mono: true,
      hint: '直接给兵，通常优先用 levy_size 修正。',
      setter: function (v) { level.levy = v; }
    });
    build += F.text({
      label: '最大驻军 max_garrison（可选）',
      value: level.maxGarrison,
      mono: true,
      setter: function (v) { level.maxGarrison = v; }
    });
    build += F.text({
      label: '驻军补充率（可选）',
      value: level.garrisonReinforcementFactor,
      mono: true,
      placeholder: '0.01',
      setter: function (v) { level.garrisonReinforcementFactor = v; }
    });
    build += F.text({
      label: '建筑 flag（可选）',
      value: level.flags,
      mono: true,
      placeholder: 'castle city',
      hint: '多个用空格分隔，输出为多行 <code>flag = ...</code>。',
      setter: function (v) { level.flags = v; }
    });
    build += '</div>';
    build += F.checkbox({
      label: '作为背景图形建筑 is_graphical_background',
      checked: !!level.isGraphicalBackground,
      hint: '仅用于控制地图背景资产，AI 会跳过此类建筑。',
      setter: function (v) { level.isGraphicalBackground = v; }
    });
    html += card('建造参数', '成本、时间、等级要求与槽位', build);

    var mods = F.modifierBlocksHTML(level.modifiers, ctx, '还没有修正块。点击下方“+ 添加”选择作用域。');
    html += card('修正与效果', '按作用域写入 province/county/character/market 等修正', mods);

    var conds = '';
    S.conditions.forEach(function (cond) {
      if (cond.targets.indexOf('level') < 0) return;
      conds += F.script({
        label: cond.label,
        hint: cond.hint,
        value: level.conditions[cond.key],
        rows: cond.key === 'isEnabled' ? 4 : 5,
        setter: function (v) { level.conditions[cond.key] = v; }
      });
    });
    conds += '<p class="summary-note">升级链的 <code>next_building</code> 自动生成；II 级起通常只需写区划等级要求，不必重复 I 级的地形/资源门槛。</p>';
    html += card('条件与门槛', '留空表示不限制', conds);

    var needs = '';
    (level.tradeNeeds || []).forEach(function (need, i) {
      needs += F.tradeNeedHTML(need, i, ctx);
    });
    if (!level.tradeNeeds.length) needs += '<div class="empty-hint">没有商品需求。经济/资源建筑可在这里配置 trade_good_need。</div>';
    needs += '<div style="margin-top:6px"><button class="btn btn-small" data-add-need="' + APP.esc(level.id) + '">+ 商品需求</button></div>';
    html += card('商品需求', 'trade_good_need', needs);

    var ai = '<div class="field-grid">';
    ai += F.text({
      label: '基础权重 base',
      value: level.aiValue.base,
      mono: true,
      setter: function (v) { level.aiValue.base = v; }
    });
    ai += F.textarea({
      label: '权重行（每行一条）',
      value: (level.aiValue.lines || []).join('\n'),
      rows: 5,
      mono: true,
      hint: '可写 ai_general_building_modifier = yes 或 modifier = { factor = ... ... }。',
      setter: function (v) { level.aiValue.lines = v.split('\n'); }
    });
    ai += '</div>';
    ai += F.script({
      label: 'ai_value 原始脚本（可选）',
      value: level.aiValue.raw,
      rows: 3,
      setter: function (v) { level.aiValue.raw = v; }
    });
    var presetId = 'ai_preset_' + M.uid('x');
    ai += '<div class="chain-pool-row" style="margin-top:7px"><span class="name">AI 预设</span>' +
      '<select id="' + presetId + '" style="flex:1;border:1px solid var(--line-strong);border-radius:4px;padding:4px 6px;background:#fffefb">' +
      S.aiPresets.map(function (preset, i) { return '<option value="' + i + '">' + APP.esc(preset.label) + '</option>'; }).join('') +
      '</select><button class="btn btn-small" data-apply-ai="' + APP.esc(level.id) + '" data-preset-select="' + presetId + '">应用</button></div>';
    html += card('AI 权重', '控制 AI 建造倾向', ai);

    var adv = '';
    adv += F.script({ label: '建造开始 on_start', value: level.effects.onStart, rows: 3, setter: function (v) { level.effects.onStart = v; } });
    adv += F.script({ label: '建造完成 on_complete', value: level.effects.onComplete, rows: 3, setter: function (v) { level.effects.onComplete = v; } });
    adv += F.script({ label: '建造取消 on_cancelled', value: level.effects.onCancelled, rows: 3, setter: function (v) { level.effects.onCancelled = v; } });
    adv += F.text({
      label: '动态描述 effect_desc（可选）',
      value: level.effectDesc,
      mono: true,
      hint: '写 script value / dynamic description 键。',
      setter: function (v) { level.effectDesc = v; }
    });
    adv += F.script({
      label: 'cost 原始字段（可选）',
      value: level.costRaw,
      rows: 2,
      hint: '需要非金币成本时，填写 <code>cost = { gold = 500 prestige = 100 }</code> 的块内内容。',
      setter: function (v) { level.costRaw = v; }
    });
    adv += F.script({
      label: '高级追加字段（可选）',
      value: level.extraRaw,
      rows: 3,
      hint: '任何未建模的建筑字段，原样追加到等级块末尾。',
      setter: function (v) { level.extraRaw = v; }
    });
    adv += F.textarea({
      label: '内部备注',
      value: level.notes,
      rows: 2,
      setter: function (v) { level.notes = v; }
    });
    html += card('效果与高级字段', '事件效果、原始字段与备注', adv);

    html += card('数值一览', '当前等级的修正与条件摘要', summaryHTML(chain, level, index));

    editor.innerHTML = html;
    F.flush(editor);
    F.bindScriptToolbars(editor);
    F.bindModifierBlocks(editor, level.modifiers, ctx);
    F.bindTradeNeeds(editor, level.tradeNeeds, ctx);
    bindDynamic(editor);
  }

  function summaryHTML(chain, level, index) {
    var chips = '';
    level.modifiers.forEach(function (block) {
      var scopeDef = S.modifierScopes.find(function (s) {
        return s.key === block.scope;
      });
      var gateParts = [];
      Object.keys(block.gate || {}).forEach(function (key) {
        if (block.gate[key] !== '' && block.gate[key] !== undefined) gateParts.push(key + '=' + block.gate[key]);
      });
      chips += '<div style="margin-bottom:6px"><span class="scope-label">' + APP.esc(scopeDef ? scopeDef.label : block.scope) + '</span>' +
        (gateParts.length ? ' <span class="summary-note">' + APP.esc(gateParts.join(' · ')) + '</span>' : '') + '<div class="stat-chips" style="margin-top:3px">';
      block.entries.forEach(function (entry) {
        if (!entry.key) return;
        chips += '<span class="stat-chip"><b>' + APP.esc(APP.getModifierLabel(entry.key)) + '</b> ' + APP.esc(entry.value) +
          '<span class="k">' + APP.esc(entry.key) + '</span></span>';
      });
      if (!block.entries.some(function (e) { return e.key; })) chips += '<span class="summary-note">（空）</span>';
      chips += '</div></div>';
    });
    if (!level.modifiers.length) chips = '<div class="empty-hint">还没有修正。</div>';

    var condChips = '';
    S.conditions.forEach(function (cond) {
      if (cond.targets.indexOf('level') < 0) return;
      if (String(level.conditions[cond.key] || '').trim()) {
        condChips += '<span class="stat-chip"><b>' + APP.esc(cond.scriptKey) + '</b> ' + APP.esc(SC.firstLine(level.conditions[cond.key])) + '</span>';
      }
    });
    if (!condChips) condChips = '<span class="summary-note">没有额外条件。</span>';

    return '<div class="summary-note" style="margin-bottom:8px">第 ' + SC.roman(index + 1) + ' 级 · 区划等级要求 ' +
      APP.esc(level.districtLevelRequirement) + ' · ' + (chain.kind === 'primary' ? '主建筑' : '子建筑') +
      (index + 1 < chain.levels.length ? ' · 下一级 <code>' + APP.esc(chain.levels[index + 1].key) + '</code>' : ' · 链末级') +
      '</div>' + chips +
      '<div class="issue-group-title">条件</div><div class="stat-chips">' + condChips + '</div>';
  }

  function moveChain(chain, targetDistrictId) {
    var p = APP.state.project;
    var target = M.getDistrict(p, targetDistrictId);
    var source = M.getDistrict(p, chain.districtId);
    if (!target || target.id === chain.districtId) {
      renderEditor();
      return;
    }
    if (chain.kind === 'primary') {
      if (M.primaryChainOf(p, target)) {
        APP.toast('目标区划已经有主建筑链，无法移动', 'error');
        renderEditor();
        return;
      }
      if (source && source.primaryBuildingId === chain.id) {
        var remaining = M.chainsOf(p, source.id).filter(function (item) {
          return item.id !== chain.id;
        });
        source.primaryBuildingId = remaining.length ? remaining[0].id : null;
        if (remaining.length) {
          remaining[0].kind = 'primary';
          remaining[0].inDistrictPool = false;
        }
      }
      target.primaryBuildingId = chain.id;
    }
    chain.districtId = target.id;
    if (chain.kind !== 'primary') chain.inDistrictPool = true;
    APP.state.expanded[target.id] = true;
    APP.selectChain(target.id, chain.id);
    APP.toast('已移动到「' + target.name + '」', 'success');
  }

  function bindDynamic(editor) {
    var cur = APP.current();
    editor.querySelectorAll('[data-crumb]').forEach(function (node) {
      node.onclick = function () {
        var type = node.getAttribute('data-crumb');
        if (type === 'district') APP.selectDistrict(node.getAttribute('data-district'));
        else APP.selectChain(node.getAttribute('data-district'), node.getAttribute('data-chain'));
      };
    });
    editor.querySelectorAll('[data-open-chain]').forEach(function (node) {
      node.onclick = function () {
        var c = M.getChain(APP.state.project, node.getAttribute('data-open-chain'));
        if (c) APP.selectChain(c.districtId, c.id);
      };
    });
    editor.querySelectorAll('[data-open-level], [data-lvl-open]').forEach(function (node) {
      node.onclick = function () {
        var levelId = node.getAttribute('data-open-level') || node.getAttribute('data-lvl-open');
        if (cur.chain) APP.selectLevel(cur.chain.districtId, cur.chain.id, levelId);
      };
    });
    editor.querySelectorAll('[data-add-subchain]').forEach(function (node) {
      node.onclick = function () {
        APP.addChain(node.getAttribute('data-add-subchain'), 'sub');
      };
    });
    editor.querySelectorAll('[data-add-primary]').forEach(function (node) {
      node.onclick = function () {
        APP.addChain(node.getAttribute('data-add-primary'), 'primary');
      };
    });
    editor.querySelectorAll('[data-del-district]').forEach(function (node) {
      node.onclick = function () { APP.deleteDistrict(node.getAttribute('data-del-district')); };
    });
    editor.querySelectorAll('[data-del-chain]').forEach(function (node) {
      node.onclick = function () { APP.deleteChain(node.getAttribute('data-del-chain')); };
    });
    editor.querySelectorAll('[data-add-level]').forEach(function (node) {
      node.onclick = function () {
        var c = M.getChain(APP.state.project, node.getAttribute('data-add-level'));
        if (c) APP.addLevel(c);
      };
    });
    editor.querySelectorAll('[data-rekey]').forEach(function (node) {
      node.onclick = function () {
        var c = M.getChain(APP.state.project, node.getAttribute('data-rekey'));
        if (c && confirm('按“前缀_序号”重算这条链的全部等级键？')) APP.rekeyChain(c);
      };
    });
    editor.querySelectorAll('[data-lvl-up]').forEach(function (node) {
      node.onclick = function () {
        if (cur.chain) APP.moveLevel(cur.chain, parseInt(node.getAttribute('data-lvl-up'), 10), -1);
      };
    });
    editor.querySelectorAll('[data-lvl-down]').forEach(function (node) {
      node.onclick = function () {
        if (cur.chain) APP.moveLevel(cur.chain, parseInt(node.getAttribute('data-lvl-down'), 10), 1);
      };
    });
    editor.querySelectorAll('[data-lvl-dupe]').forEach(function (node) {
      node.onclick = function () {
        if (cur.chain) APP.duplicateLevel(cur.chain, parseInt(node.getAttribute('data-lvl-dupe'), 10));
      };
    });
    editor.querySelectorAll('[data-dupe-level]').forEach(function (node) {
      node.onclick = function () {
        if (cur.chain) APP.duplicateLevel(cur.chain, parseInt(node.getAttribute('data-dupe-level'), 10));
      };
    });
    editor.querySelectorAll('[data-lvl-del], [data-del-level]').forEach(function (node) {
      node.onclick = function () {
        var id = node.getAttribute('data-lvl-del') || node.getAttribute('data-del-level');
        if (cur.chain) APP.deleteLevel(cur.chain, id);
      };
    });
    editor.querySelectorAll('[data-add-background]').forEach(function (node) {
      node.onclick = function () {
        var d = APP.current().district;
        if (!d) return;
        d.backgrounds.push({ trigger: '', reference: '' });
        APP.touch();
        renderEditor();
      };
    });
    editor.querySelectorAll('[data-del-background]').forEach(function (node) {
      node.onclick = function () {
        var d = APP.current().district;
        if (!d) return;
        d.backgrounds.splice(parseInt(node.getAttribute('data-del-background'), 10), 1);
        APP.touch();
        renderEditor();
      };
    });
    editor.querySelectorAll('[data-add-need]').forEach(function (node) {
      node.onclick = function () {
        var l = APP.current().level;
        if (!l) return;
        l.tradeNeeds.push(M.createTradeNeed());
        APP.touch();
        renderEditor();
      };
    });
    editor.querySelectorAll('[data-apply-ai]').forEach(function (node) {
      node.onclick = function () {
        var l = APP.current().level;
        var selectNode = document.getElementById(node.getAttribute('data-preset-select'));
        if (!l || !selectNode) return;
        var preset = S.aiPresets[parseInt(selectNode.value, 10)];
        if (!preset) return;
        l.aiValue.base = preset.base;
        l.aiValue.lines = preset.lines.slice();
        APP.touch();
        renderEditor();
        APP.toast('已应用 AI 预设：' + preset.label, 'success');
      };
    });
    editor.querySelectorAll('[data-toggle-pool]').forEach(function (node) {
      node.onclick = function () {
        var c = M.getChain(APP.state.project, node.getAttribute('data-toggle-pool'));
        if (!c) return;
        c.inDistrictPool = c.inDistrictPool === false;
        APP.touch();
        renderEditor();
      };
    });
  }

  function renderEditor() {
    var editor = document.getElementById('editor');
    var p = APP.state.project;
    if (!p) return;
    if (!p.districts.length) {
      renderEmpty();
      return;
    }
    var sel = APP.state.selection;
    var cur = APP.current();
    if (!cur.district) {
      renderEmpty();
      return;
    }
    if (sel.type === 'level' && cur.chain && cur.level) {
      renderLevelEditor(cur.chain, cur.level, cur.chain.levels.indexOf(cur.level));
    } else if (sel.type === 'chain' && cur.chain) {
      renderChainEditor(cur.chain);
    } else {
      renderDistrictEditor(cur.district);
    }
    updateLocPreview();
  }

  window.TAGA_EDITOR = {
    renderEditor: renderEditor,
    updateLocPreview: updateLocPreview
  };
})();
