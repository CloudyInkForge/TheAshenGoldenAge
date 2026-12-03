/* TAGA 区划编辑器 — 应用核心：状态、选择、树、持久化、动作 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var SC = window.TAGA_SCRIPT;
  var M = window.TAGA_MODEL;
  var G = window.TAGA_GENERATE;
  var V = window.TAGA_VANILLA || {};

  var STORAGE_KEY = 'taga_district_editor_v1';

  var state = {
    project: null,
    selection: { type: null, districtId: null, chainId: null, levelId: null },
    expanded: {},
    inspectorTab: 'issues',
    libraryTab: 'mods',
    libraryQuery: '',
    libraryFilter: '',
    previewKind: 'district',
    files: [],
    issues: [],
    dirty: false,
    lastScriptField: null,
    treeQuery: ''
  };

  var el = {};
  var saveTimer = null;
  var recomputeTimer = null;
  var modifierIndex = null;

  function $(sel, root) {
    return (root || document).querySelector(sel);
  }

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, function (ch) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch];
    });
  }

  function toast(message, type) {
    var box = document.createElement('div');
    box.className = 'toast' + (type ? ' ' + type : '');
    box.textContent = message;
    $('#toasts').appendChild(box);
    setTimeout(function () {
      box.style.opacity = '0';
      box.style.transition = 'opacity .2s';
      setTimeout(function () {
        box.remove();
      }, 220);
    }, type === 'error' ? 5200 : 3200);
  }

  function current() {
    var p = state.project;
    if (!p) return { district: null, chain: null, level: null };
    var d = p.districts.find(function (x) {
      return x.id === state.selection.districtId;
    });
    var c = state.selection.chainId
      ? p.buildings.find(function (x) {
          return x.id === state.selection.chainId;
        })
      : null;
    var l = c && state.selection.levelId
      ? c.levels.find(function (x) {
          return x.id === state.selection.levelId;
        })
      : null;
    return { district: d || null, chain: c || null, level: l || null };
  }

  function ensureSelection() {
    var p = state.project;
    if (!p) return;
    var sel = state.selection;
    if (!p.districts.length) {
      sel.type = null;
      sel.districtId = null;
      sel.chainId = null;
      sel.levelId = null;
      return;
    }
    var d = p.districts.find(function (x) {
      return x.id === sel.districtId;
    });
    if (!d) d = p.districts[0];
    sel.districtId = d.id;
    if (sel.chainId) {
      var c = p.buildings.find(function (x) {
        return x.id === sel.chainId && x.districtId === d.id;
      });
      if (!c) {
        sel.chainId = null;
        sel.levelId = null;
      } else if (sel.levelId) {
        var l = c.levels.find(function (x) {
          return x.id === sel.levelId;
        });
        if (!l) {
          sel.levelId = null;
          sel.type = 'chain';
        }
      }
    }
    if (!sel.type) sel.type = 'district';
    if (sel.type === 'level' && !sel.levelId) sel.type = sel.chainId ? 'chain' : 'district';
    if (sel.type === 'chain' && !sel.chainId) sel.type = 'district';
  }

  function select(type, ids) {
    state.selection.type = type;
    if (ids && ids.districtId !== undefined) state.selection.districtId = ids.districtId;
    if (ids && ids.chainId !== undefined) state.selection.chainId = ids.chainId;
    if (ids && ids.levelId !== undefined) state.selection.levelId = ids.levelId;
    if (state.selection.districtId) state.expanded[state.selection.districtId] = true;
    if (state.selection.chainId) state.expanded[state.selection.chainId] = true;
    ensureSelection();
    render();
    var editor = $('#editor');
    if (editor) editor.scrollTop = 0;
  }

  function selectDistrict(districtId) {
    select('district', { districtId: districtId, chainId: null, levelId: null });
  }

  function selectChain(districtId, chainId) {
    select('chain', { districtId: districtId, chainId: chainId, levelId: null });
  }

  function selectLevel(districtId, chainId, levelId) {
    select('level', { districtId: districtId, chainId: chainId, levelId: levelId });
  }

  function render() {
    if (!state.project) return;
    ensureSelection();
    renderTree();
    if (window.TAGA_EDITOR) window.TAGA_EDITOR.renderEditor();
    renderInspector();
    renderStats();
    updateDirty();
    renderIssueBadge();
    var nameInput = $('#projectName');
    if (nameInput && document.activeElement !== nameInput) {
      nameInput.value = state.project.meta.name || '';
    }
  }

  function renderTree() {
    var tree = $('#tree');
    if (!tree) return;
    var p = state.project;
    if (!p || !p.districts.length) {
      tree.innerHTML = '<div class="tree-empty">还没有区划。点击上方「+ 区划」开始。</div>';
      return;
    }
    var query = state.treeQuery.trim().toLowerCase();
    var html = '';
    p.districts.forEach(function (d) {
      var chains = M.chainsOf(p, d.id);
      var districtHit = !query || (d.name + ' ' + d.key).toLowerCase().indexOf(query) >= 0;
      var chainRows = '';
      chains.forEach(function (c) {
        var chainHit = !query || (c.chainName + ' ' + c.keyPrefix).toLowerCase().indexOf(query) >= 0;
        var levels = c.levels.filter(function (l) {
          return !query || districtHit || chainHit || (l.name + ' ' + l.key).toLowerCase().indexOf(query) >= 0;
        });
        if (!districtHit && !chainHit && !levels.length) return;
        var chainExpanded = state.expanded[c.id] === true || state.selection.chainId === c.id;
        var isChainActive = state.selection.type !== 'district' && state.selection.chainId === c.id && !state.selection.levelId;
        chainRows +=
          '<div class="tree-chain' + (isChainActive ? ' active' : '') + '" data-sel="chain" data-district="' + esc(d.id) + '" data-chain="' + esc(c.id) + '">' +
          '<button class="twisty" data-toggle-chain="' + esc(c.id) + '" title="展开/收起等级">' + (chainExpanded ? '▾' : '▸') + '</button>' +
          '<span class="chain-kind">' + (c.kind === 'primary' ? '主' : '子') + '</span>' +
          '<span class="tree-label">' + esc(c.chainName) +
          '<span class="tree-key">' + esc(c.keyPrefix) + '</span></span>' +
          '<span class="tier-count">' + c.levels.length + ' 级</span>' +
          '</div>';
        if (chainExpanded) {
          chainRows += '<div class="tree-levels">';
          levels.forEach(function (l, index) {
            var isActive = state.selection.type === 'level' && state.selection.levelId === l.id;
            chainRows +=
              '<div class="tree-level' + (isActive ? ' active' : '') + '" data-sel="level" data-district="' + esc(d.id) + '" data-chain="' + esc(c.id) + '" data-level="' + esc(l.id) + '">' +
              '<span class="lvl-roman">' + SC.roman(c.levels.indexOf(l) + 1) + '</span>' +
              '<span class="tree-label">' + esc(l.name || '未命名') +
              '<span class="tree-key">' + esc(l.key) + '</span></span>' +
              '</div>';
          });
          chainRows += '</div>';
        }
      });
      var isDistrictActive = state.selection.type === 'district' && state.selection.districtId === d.id;
      var districtExpanded = state.expanded[d.id] !== false;
      if (query && !districtHit && !chainRows) return;
      html +=
        '<div class="tree-group">' +
        '<div class="tree-district' + (isDistrictActive ? ' active' : '') + '" data-sel="district" data-district="' + esc(d.id) + '">' +
        '<button class="twisty" data-toggle-district="' + esc(d.id) + '">' + (districtExpanded ? '▾' : '▸') + '</button>' +
        '<span class="type-dot ' + esc(d.type) + '"></span>' +
        '<span class="tree-label">' + esc(d.name) +
        '<span class="tree-key">' + esc(d.key) + '</span></span>' +
        '<span class="tree-count">' + chains.length + ' 链</span>' +
        '</div>' +
        (districtExpanded ? '<div class="tree-children">' + chainRows + '</div>' : '') +
        '</div>';
    });
    tree.innerHTML = html || '<div class="tree-empty">没有匹配项。</div>';
  }

  function renderStats() {
    var box = $('#stats');
    if (!box || !state.project) return;
    var chains = state.project.buildings.length;
    var levels = state.project.buildings.reduce(function (sum, c) {
      return sum + c.levels.length;
    }, 0);
    var counts = M.summarizeIssues(state.issues);
    box.innerHTML =
      '<span><b>' + state.project.districts.length + '</b> 区划</span>' +
      '<span><b>' + chains + '</b> 建筑链</span>' +
      '<span><b>' + levels + '</b> 等级</span>' +
      '<span class="' + (counts.errors ? 'err' : '') + '"><b>' + counts.errors + '</b> 错误</span>' +
      '<span class="' + (counts.warns ? 'warn' : '') + '"><b>' + counts.warns + '</b> 警告</span>';
  }

  function renderIssueBadge() {
    var badge = $('#issueBadge');
    if (!badge) return;
    var counts = M.summarizeIssues(state.issues);
    badge.textContent = counts.errors + counts.warns;
    badge.classList.toggle('has-error', counts.errors > 0);
  }

  function renderInspector() {
    if (window.TAGA_INSPECTOR) window.TAGA_INSPECTOR.render();
  }

  function updateDirty() {
    var dot = $('#dirtyDot');
    if (dot) dot.classList.toggle('on', !!state.dirty);
  }

  function touch() {
    state.dirty = true;
    updateDirty();
    renderTree();
    renderStats();
    if (window.TAGA_EDITOR) window.TAGA_EDITOR.updateLocPreview();
    scheduleRecompute();
    scheduleSave();
  }

  function scheduleRecompute() {
    clearTimeout(recomputeTimer);
    recomputeTimer = setTimeout(function () {
      recomputeNow();
      renderInspector();
      renderStats();
      renderIssueBadge();
      scheduleSave();
    }, 260);
  }

  function recomputeNow() {
    var result = G.generate(state.project);
    state.files = result.files;
    state.issues = result.issues;
    return result;
  }

  function scheduleSave() {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(saveLocalNow, 900);
  }

  function saveLocalNow() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({ project: state.project, selection: state.selection })
      );
    } catch (err) {
      /* file:// or quota issues are non-fatal */
    }
  }

  function loadLocal() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      if (!parsed || !parsed.project) return null;
      return parsed;
    } catch (err) {
      return null;
    }
  }

  function download(name, text, mime) {
    var blob = new Blob([text], { type: (mime || 'text/plain') + ';charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () {
      URL.revokeObjectURL(url);
    }, 600);
  }

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).catch(function () {
        fallbackCopy(text);
      });
    }
    fallbackCopy(text);
  }

  function fallbackCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.left = '-9999px';
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand('copy');
    } catch (err) {
      /* ignore */
    }
    ta.remove();
  }

  function uniqueDistrictKey(base) {
    var p = state.project;
    var key = base;
    var n = 2;
    while (p.districts.some(function (d) { return d.key === key; })) {
      key = base + '_' + n;
      n += 1;
    }
    return key;
  }

  function uniquePrefix(base) {
    var p = state.project;
    var key = base;
    var n = 2;
    while (p.buildings.some(function (c) { return c.keyPrefix === key; })) {
      key = base + '_' + n;
      n += 1;
    }
    return key;
  }

  function addDistrict() {
    var p = state.project;
    var n = p.districts.length + 1;
    var d = M.createDistrict('regular');
    d.key = uniqueDistrictKey('taga_district_' + n);
    d.name = '新区划 ' + n;
    d.desc = '请填写这个区划的用途与定位。';
    var chain = M.createChain(d.id, 'primary', d.name + '主建筑');
    chain.keyPrefix = uniquePrefix(d.key + '_core');
    chain.chainName = d.name + '主建筑';
    chain.levels.forEach(function (level, index) {
      level.key = chain.keyPrefix + '_' + M.pad2(index + 1);
      level.name = chain.chainName + ' ' + SC.roman(index + 1);
    });
    d.primaryBuildingId = chain.id;
    p.districts.push(d);
    p.buildings.push(chain);
    state.expanded[d.id] = true;
    ensureSelection();
    selectDistrict(d.id);
    toast('已新增区划与主建筑链', 'success');
  }

  function addChain(districtId, kind) {
    var p = state.project;
    var d = M.getDistrict(p, districtId);
    if (!d) return;
    if (kind === 'primary' && M.primaryChainOf(p, d)) {
      toast('该区划已经有主建筑链', 'error');
      return;
    }
    var chain = M.createChain(d.id, kind || 'sub', kind === 'primary' ? '主建筑' : '新建筑链');
    chain.keyPrefix = uniquePrefix(d.key + (kind === 'primary' ? '_core' : '_sub'));
    chain.levels.forEach(function (level, index) {
      level.key = chain.keyPrefix + '_' + M.pad2(index + 1);
      level.name = chain.chainName + ' ' + SC.roman(index + 1);
    });
    if (kind === 'primary') {
      d.primaryBuildingId = chain.id;
      chain.inDistrictPool = false;
    }
    p.buildings.push(chain);
    state.expanded[d.id] = true;
    selectChain(d.id, chain.id);
    toast(kind === 'primary' ? '已新增主建筑链' : '已新增子建筑链', 'success');
  }

  function addLevel(chain) {
    if (chain.levels.length >= 8) {
      toast('一条链最多 8 级', 'error');
      return;
    }
    var level = M.createLevel(chain, chain.levels.length);
    level.name = chain.chainName + ' ' + SC.roman(chain.levels.length + 1);
    chain.levels.push(level);
    selectLevel(chain.districtId, chain.id, level.id);
    toast('已新增第 ' + SC.roman(chain.levels.length) + ' 级', 'success');
  }

  function rekeyChain(chain, silent) {
    var changed = false;
    chain.levels.forEach(function (level, index) {
      var key = chain.keyPrefix + '_' + M.pad2(index + 1);
      if (level.key !== key) changed = true;
      level.key = key;
    });
    if (changed) {
      touch();
      if (window.TAGA_EDITOR) window.TAGA_EDITOR.renderEditor();
      if (!silent) toast('已按“前缀_序号”重算全部等级键', 'success');
    } else if (!silent) {
      toast('等级键已符合规则，无需修改');
    }
  }

  function duplicateLevel(chain, index) {
    if (chain.levels.length >= 8) {
      toast('一条链最多 8 级', 'error');
      return;
    }
    var src = chain.levels[index];
    var copy = M.clone(src);
    copy.id = M.uid('level');
    copy.name = src.name + ' 副本';
    copy.key = chain.keyPrefix + '_' + M.pad2(chain.levels.length + 1);
    chain.levels.push(copy);
    selectLevel(chain.districtId, chain.id, copy.id);
    toast('已复制到链末', 'success');
  }

  function moveLevel(chain, index, direction) {
    var target = index + direction;
    if (target < 0 || target >= chain.levels.length) return;
    var levels = chain.levels;
    var tmp = levels[index];
    levels[index] = levels[target];
    levels[target] = tmp;
    rekeyChain(chain, true);
    selectLevel(chain.districtId, chain.id, tmp.id);
  }

  function deleteLevel(chain, levelId) {
    if (chain.levels.length <= 1) {
      toast('至少保留一个等级', 'error');
      return;
    }
    var level = M.getLevel(chain, levelId);
    if (!level) return;
    if (!confirm('删除等级「' + level.name + '」？其后的等级会自动重排键名。')) return;
    var index = chain.levels.indexOf(level);
    chain.levels.splice(index, 1);
    rekeyChain(chain, true);
    selectChain(chain.districtId, chain.id);
    toast('已删除等级', 'success');
  }

  function deleteChain(chainId) {
    var p = state.project;
    var chain = M.getChain(p, chainId);
    if (!chain) return;
    var d = M.getDistrict(p, chain.districtId);
    if (!confirm('删除建筑链「' + chain.chainName + '」及其 ' + chain.levels.length + ' 个等级？')) return;
    p.buildings = p.buildings.filter(function (c) {
      return c.id !== chainId;
    });
    if (d && d.primaryBuildingId === chainId) {
      d.primaryBuildingId = null;
      var next = M.chainsOf(p, d.id)[0];
      if (next) {
        next.kind = 'primary';
        next.inDistrictPool = false;
        d.primaryBuildingId = next.id;
      }
    }
    selectDistrict(d ? d.id : null);
    toast('已删除建筑链', 'success');
  }

  function deleteDistrict(districtId) {
    var p = state.project;
    var d = M.getDistrict(p, districtId);
    if (!d) return;
    var chains = M.chainsOf(p, d.id);
    if (!confirm('删除区划「' + d.name + '」及其 ' + chains.length + ' 条建筑链？')) return;
    p.districts = p.districts.filter(function (x) {
      return x.id !== districtId;
    });
    p.buildings = p.buildings.filter(function (c) {
      return c.districtId !== districtId;
    });
    state.selection = { type: 'district', districtId: p.districts.length ? p.districts[0].id : null, chainId: null, levelId: null };
    ensureSelection();
    render();
    toast('已删除区划', 'success');
  }

  function setPrimaryChain(district, chainId) {
    var p = state.project;
    if (!chainId) return;
    var chosen = M.getChain(p, chainId);
    if (!chosen || chosen.districtId !== district.id) return;
    var old = M.getChain(p, district.primaryBuildingId);
    if (old && old.id !== chosen.id) {
      old.kind = 'sub';
      old.inDistrictPool = true;
    }
    chosen.kind = 'primary';
    chosen.inDistrictPool = false;
    district.primaryBuildingId = chosen.id;
    touch();
    if (window.TAGA_EDITOR) window.TAGA_EDITOR.renderEditor();
    toast('主建筑链已切换为「' + chosen.chainName + '」', 'success');
  }

  function getModifierInfo(key) {
    if (!modifierIndex) {
      modifierIndex = {};
      (V.modifiers || []).forEach(function (m) {
        modifierIndex[m.key] = m;
      });
    }
    return modifierIndex[key] || null;
  }

  function getModifierLabel(key) {
    var info = getModifierInfo(key);
    var label = info && info.label ? info.label : '';
    if (!label || /GetTradeGoodCategory|GetNameWithIcon|!/.test(label) || /^trade_(good|category)_/.test(label)) {
      return key.replace(/_/g, ' ');
    }
    return label;
  }

  function setInspectorTab(tab) {
    state.inspectorTab = tab;
    renderInspector();
  }

  function insertSnippet(code, mode) {
    var field = state.lastScriptField;
    var snippet = code;
    if (mode === 'modifier' || mode === 'trigger') snippet = code + ' = ';
    if (field && document.body.contains(field)) {
      SC.insertAtCursor(field, snippet);
      toast('已插入到上一个脚本字段');
    } else {
      copyText(snippet);
      toast('未定位到脚本字段，已复制到剪贴板');
    }
  }

  function focusIssue(focus) {
    if (!focus) return;
    if (focus.type === 'district') selectDistrict(focus.districtId);
    else if (focus.type === 'chain') selectChain(focus.districtId, focus.chainId);
    else if (focus.type === 'level') selectLevel(focus.districtId, focus.chainId, focus.levelId);
  }

  function initDatalists() {
    function fill(id, items) {
      var node = document.getElementById(id);
      if (!node) return;
      var seen = {};
      var html = '';
      (items || []).forEach(function (item) {
        var value = typeof item === 'string' ? item : item.value;
        if (!value || seen[value]) return;
        seen[value] = true;
        html += '<option value="' + esc(value) + '">' + esc(typeof item === 'string' ? '' : item.label || '') + '</option>';
      });
      node.innerHTML = html;
    }
    fill('dl-terrains', V.terrains || []);
    fill('dl-tradeGoods', V.tradeGoods || []);
    fill('dl-tradeCategories', V.tradeCategories || []);
    fill('dl-holdings', S.holdingTypes);
    fill('dl-icons', (V.icons || []).slice(0, 600));
    fill('dl-modifiers', (V.modifiers || []).map(function (m) {
      return { value: m.key, label: m.label + ' · ' + m.key };
    }));
    fill('dl-namedValues', V.namedValues || []);
    fill('dl-costs', S.costPresets);
    fill('dl-times', S.timePresets);
    fill('dl-colors', S.colors);
  }

  window.TAGA_APP = {
    S: S,
    SC: SC,
    M: M,
    G: G,
    V: V,
    state: state,
    esc: esc,
    toast: toast,
    current: current,
    selectDistrict: selectDistrict,
    selectChain: selectChain,
    selectLevel: selectLevel,
    render: render,
    renderTree: renderTree,
    renderStats: renderStats,
    renderInspector: renderInspector,
    renderIssueBadge: renderIssueBadge,
    touch: touch,
    recomputeNow: recomputeNow,
    scheduleRecompute: scheduleRecompute,
    updateDirty: updateDirty,
    addDistrict: addDistrict,
    addChain: addChain,
    addLevel: addLevel,
    rekeyChain: rekeyChain,
    duplicateLevel: duplicateLevel,
    moveLevel: moveLevel,
    deleteLevel: deleteLevel,
    deleteChain: deleteChain,
    deleteDistrict: deleteDistrict,
    setPrimaryChain: setPrimaryChain,
    getModifierInfo: getModifierInfo,
    getModifierLabel: getModifierLabel,
    setInspectorTab: setInspectorTab,
    insertSnippet: insertSnippet,
    focusIssue: focusIssue,
    download: download,
    copyText: copyText,
    saveLocalNow: saveLocalNow,
    loadLocal: loadLocal,
    initDatalists: initDatalists,
    uniqueDistrictKey: uniqueDistrictKey,
    uniquePrefix: uniquePrefix
  };
})();
