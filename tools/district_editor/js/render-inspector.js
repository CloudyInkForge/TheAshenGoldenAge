/* TAGA 区划编辑器 — 右侧校验 / 预览 / 词句库 / 帮助 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var APP = window.TAGA_APP;
  var V = APP.V;
  var state = APP.state;

  function render() {
    var tabs = document.querySelectorAll('#inspectorTabs [data-rtab]');
    tabs.forEach(function (btn) {
      btn.classList.toggle('active', btn.getAttribute('data-rtab') === state.inspectorTab);
    });
    APP.renderIssueBadge();
    var body = document.getElementById('inspectorBody');
    if (state.inspectorTab === 'issues') body.innerHTML = issuesHTML();
    else if (state.inspectorTab === 'preview') body.innerHTML = previewHTML();
    else if (state.inspectorTab === 'library') body.innerHTML = libraryHTML();
    else body.innerHTML = helpHTML();
    bind(body);
  }

  function issuesHTML() {
    var issues = state.issues;
    var counts = APP.M.summarizeIssues(issues);
    var html = '<div class="issue-summary"><span class="badge red">' + counts.errors + ' 错误</span><span class="badge gold">' + counts.warns + ' 警告</span></div>';
    if (!issues.length) {
      return html + '<div class="ok-box">未发现结构性问题。生成前仍建议进游戏查看 error.log 是否有 unknown modifier / trigger。</div>';
    }
    var errors = issues.filter(function (i) { return i.severity === 'error'; });
    var warns = issues.filter(function (i) { return i.severity === 'warn'; });
    function group(list, title) {
      if (!list.length) return '';
      var out = '<div class="issue-group-title">' + title + '</div>';
      list.forEach(function (issue) {
        var focus = issue.focus || {};
        out += '<div class="issue ' + issue.severity + '" data-focus="1" data-focus-type="' + APP.esc(focus.type || '') +
          '" data-district="' + APP.esc(focus.districtId || '') + '" data-chain="' + APP.esc(focus.chainId || '') +
          '" data-level="' + APP.esc(focus.levelId || '') + '">' +
          APP.esc(issue.message) + '<div class="code">' + APP.esc(issue.code) + '</div></div>';
      });
      return out;
    }
    return html + group(errors, '错误（会生成无效脚本）') + group(warns, '警告（建议修正）');
  }

  function currentFile() {
    var kinds = ['district', 'building', 'loc'];
    var kind = kinds.indexOf(state.previewKind) >= 0 ? state.previewKind : 'district';
    return state.files.find(function (f) { return f.kind === kind; }) || state.files[0] || { path: '', text: '' };
  }

  function previewHTML() {
    var file = currentFile();
    var names = { district: '区划 txt', building: '建筑 txt', loc: '本地化 yml' };
    var html = '<div class="file-tabs">';
    ['district', 'building', 'loc'].forEach(function (kind) {
      var f = state.files.find(function (x) { return x.kind === kind; });
      html += '<button data-file-kind="' + kind + '" class="' + (state.previewKind === kind ? 'active' : '') + '">' + names[kind] + '</button>';
    });
    html += '</div>';
    html += '<div class="file-path">' + APP.esc(state.project.meta.outputRoot + '/' + file.path) + '</div>';
    html += '<div class="code-tools"><button class="btn btn-small" data-copy-file="1">复制全文</button>' +
      '<button class="btn btn-small" data-download-file="1">下载此文件</button>' +
      '<button class="btn btn-small" data-copy-all="1">复制三个文件</button></div>';
    html += '<pre class="code">' + APP.esc(file.text || '') + '</pre>';
    return html;
  }

  function libraryHTML() {
    var tabs = [
      { key: 'mods', label: '修正' },
      { key: 'triggers', label: '触发器' },
      { key: 'named', label: '命名值' },
      { key: 'geo', label: '地形/商品' },
      { key: 'snippets', label: '条件片段' },
      { key: 'syntax', label: '语法词句' }
    ];
    var html = '<div class="lib-search"><input id="libSearch" type="search" placeholder="搜索键名 / 中文名" value="' + APP.esc(state.libraryQuery) + '" spellcheck="false"></div>';
    html += '<div class="lib-tabs">' + tabs.map(function (tab) {
      return '<button data-lib-tab="' + tab.key + '" class="' + (state.libraryTab === tab.key ? 'active' : '') + '">' + tab.label + '</button>';
    }).join('') + '</div>';
    html += '<div id="libCount" class="lib-count"></div><div id="libList"></div>';
    html += '<p class="summary-note">点击条目会插入到最近聚焦的脚本框；没有聚焦时复制到剪贴板。修正目录来自本机 CK3 1.21 游戏文件扫描。</p>';
    return html;
  }

  function filteredModifiers() {
    var q = state.libraryQuery.trim().toLowerCase();
    var list = (V.modifiers || []).slice();
    list.sort(function (a, b) {
      if ((b.uses || 0) !== (a.uses || 0)) return (b.uses || 0) - (a.uses || 0);
      return a.key.localeCompare(b.key);
    });
    if (!q) return list;
    return list.filter(function (m) {
      return (m.key + ' ' + (m.label || '') + ' ' + (m.labelEn || '') + ' ' + (m.category || '')).toLowerCase().indexOf(q) >= 0;
    });
  }

  function renderLibraryList() {
    var list = document.getElementById('libList');
    var count = document.getElementById('libCount');
    if (!list) return;
    var q = state.libraryQuery.trim().toLowerCase();
    var tab = state.libraryTab;
    var items = [];
    var total = 0;

    if (tab === 'mods') {
      var mods = filteredModifiers();
      total = mods.length;
      items = mods.slice(0, 160).map(function (m) {
        return {
          name: m.label || m.key,
          key: m.key,
          meta: (m.category || '其他') + ' · 使用 ' + (m.uses || 0) + ' 次' + (m.scopes && m.scopes.length ? ' · ' + m.scopes.slice(0, 3).join(', ') : ''),
          insert: m.key,
          mode: 'modifier'
        };
      });
    } else if (tab === 'triggers') {
      var triggers = (V.triggers || []).filter(function (t) {
        return !q || t.key.toLowerCase().indexOf(q) >= 0;
      });
      total = triggers.length;
      items = triggers.slice(0, 160).map(function (t) {
        return {
          name: t.key,
          key: t.key,
          meta: '原版区划/建筑中使用 ' + t.uses + ' 次',
          insert: t.key,
          mode: 'trigger'
        };
      });
    } else if (tab === 'named') {
      var named = (V.namedValues || []).filter(function (key) {
        return !q || key.toLowerCase().indexOf(q) >= 0;
      });
      total = named.length;
      items = named.slice(0, 160).map(function (key) {
        return { name: key, key: key, meta: 'script value / 命名数值', insert: key, mode: 'raw' };
      });
    } else if (tab === 'geo') {
      var all = [];
      (V.terrains || []).forEach(function (key) { all.push({ kind: '地形', key: key }); });
      (V.tradeGoods || []).forEach(function (key) { all.push({ kind: '商品', key: key }); });
      (V.tradeCategories || []).forEach(function (key) { all.push({ kind: '商品类', key: key }); });
      var geo = all.filter(function (x) {
        return !q || (x.key + ' ' + x.kind).toLowerCase().indexOf(q) >= 0;
      });
      total = geo.length;
      items = geo.slice(0, 160).map(function (x) {
        return { name: x.key, key: x.key, meta: x.kind, insert: x.key, mode: 'raw' };
      });
    } else if (tab === 'snippets') {
      var snippets = S.snippets.filter(function (s) {
        return !q || (s.label + ' ' + s.code + ' ' + s.cat + ' ' + s.desc).toLowerCase().indexOf(q) >= 0;
      });
      total = snippets.length;
      items = snippets.map(function (s) {
        return { name: s.label, key: s.cat, meta: s.desc, insert: s.code, mode: 'raw', pre: s.code };
      });
    } else {
      var kws = S.scriptKeywords.filter(function (k) {
        return !q || (k.key + ' ' + k.desc).toLowerCase().indexOf(q) >= 0;
      });
      total = kws.length;
      items = kws.map(function (k) {
        return { name: k.key, key: '', meta: k.desc, insert: k.key, mode: 'raw' };
      });
    }

    if (count) count.textContent = '共 ' + total + ' 条' + (total > items.length ? '，显示前 ' + items.length + ' 条' : '') + '；点击插入';
    if (!items.length) {
      list.innerHTML = '<div class="empty-hint">没有匹配项。</div>';
      return;
    }
    var html = '';
    items.forEach(function (item, index) {
      html += '<div class="lib-item" data-lib-index="' + index + '">' +
        '<div class="name">' + APP.esc(item.name) + '</div>' +
        (item.key && item.key !== item.name ? '<div class="key">' + APP.esc(item.key) + '</div>' : '') +
        '<div class="meta">' + APP.esc(item.meta || '') + '</div>' +
        (item.pre ? '<pre>' + APP.esc(item.pre) + '</pre>' : '') +
        '</div>';
    });
    list.innerHTML = html;
    list._items = items;
  }

  function bind(body) {
    body.querySelectorAll('[data-rtab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.inspectorTab = btn.getAttribute('data-rtab');
        render();
      });
    });
    body.querySelectorAll('[data-focus]').forEach(function (node) {
      node.addEventListener('click', function () {
        var type = node.getAttribute('data-focus-type');
        if (!type) return;
        APP.focusIssue({
          type: type,
          districtId: node.getAttribute('data-district') || null,
          chainId: node.getAttribute('data-chain') || null,
          levelId: node.getAttribute('data-level') || null
        });
      });
    });
    body.querySelectorAll('[data-file-kind]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.previewKind = btn.getAttribute('data-file-kind');
        render();
      });
    });
    var copyFile = body.querySelector('[data-copy-file]');
    if (copyFile) {
      copyFile.addEventListener('click', function () {
        APP.copyText(currentFile().text);
        APP.toast('已复制当前文件', 'success');
      });
    }
    var downloadFile = body.querySelector('[data-download-file]');
    if (downloadFile) {
      downloadFile.addEventListener('click', function () {
        var f = currentFile();
        APP.download(f.path.split('/').pop(), f.text, 'text/plain');
      });
    }
    var copyAll = body.querySelector('[data-copy-all]');
    if (copyAll) {
      copyAll.addEventListener('click', function () {
        var all = state.files.map(function (f) {
          return '/* ===== ' + f.path + ' ===== */\n' + f.text;
        }).join('\n\n');
        APP.copyText(all);
        APP.toast('已复制三个文件内容', 'success');
      });
    }
    var search = body.querySelector('#libSearch');
    if (search) {
      search.addEventListener('input', function () {
        state.libraryQuery = this.value;
        renderLibraryList();
      });
    }
    body.querySelectorAll('[data-lib-tab]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        state.libraryTab = btn.getAttribute('data-lib-tab');
        body.querySelectorAll('[data-lib-tab]').forEach(function (b) {
          b.classList.toggle('active', b === btn);
        });
        renderLibraryList();
      });
    });
    var libList = body.querySelector('#libList');
    if (libList) {
      libList.addEventListener('click', function (event) {
        var node = event.target.closest('[data-lib-index]');
        if (!node) return;
        var items = document.getElementById('libList')._items || [];
        var item = items[parseInt(node.getAttribute('data-lib-index'), 10)];
        if (!item) return;
        APP.insertSnippet(item.insert, item.mode);
      });
    }
    if (state.inspectorTab === 'library') {
      renderLibraryList();
    }
  }

  function helpHTML() {
    return (
      '<div class="help">' +
      '<h3>工作流</h3>' +
      '<p>左侧建区划与建筑链，中间编辑当前对象，右侧实时看校验与生成的脚本。完成后点击顶部“导出 JSON”，再用转换脚本落地：</p>' +
      '<pre class="code" style="max-height:none">python tools/taga_district_build.py \\\n  --input tools/district_editor/sample/taga_sample.json</pre>' +
      '<p>加 <code>--check</code> 只校验不写文件；加 <code>--out-root</code> 指定模组根目录。</p>' +

      '<h3>层级与从属</h3>' +
      '<ul>' +
      '<li><b>区划 district</b>：占槽单位，决定可建哪些建筑链。</li>' +
      '<li><b>主建筑链 primary</b>：区划的本体，第 I 级键写入 <code>primary_building</code>，各级通常给 1/2/3/4 个建筑槽。</li>' +
      '<li><b>子建筑链 sub</b>：第 I 级键写入区划的 <code>buildings</code> 列表，占区划内的建筑槽。</li>' +
      '<li>等级之间的 <code>next_building</code> 自动生成；第 II 级起默认只写区划等级要求，不必重复 I 级门槛。</li>' +
      '</ul>' +

      '<h3>命名与本地化（CK3 1.21）</h3>' +
      '<ul>' +
      '<li>区划：<code>区划键</code>、<code>区划键_desc</code>、<code>区划键_desc_flavor</code>。</li>' +
      '<li>链名：<code>building_type_&lt;首级键&gt;</code> 与 <code>_desc</code>。</li>' +
      '<li>等级名：直接使用<strong>等级键本身</strong>（如 <code>taga_seat_yamen_01</code>），描述为 <code>_desc</code>。这是 1.21 原版写法，不再加 <code>building_</code> 前缀。</li>' +
      '</ul>' +

      '<h3>修正与条件</h3>' +
      '<p>修正块支持 35+ 个原版作用域（province / county / character / market / duchy_capital 及各类参数限定）。每个块可加地形、临海、临河、文化参数、潜力商品等限定字段。</p>' +
      '<p>条件字段是自由 CK3 脚本：可以写任意原版支持的触发器、<code>OR</code>/<code>NOT</code>、<code>scope:holder</code>、脚本值等，不局限于右侧目录。目录中的修正/触发器来自本机游戏文件扫描，用作搜索与补全。</p>' +

      '<h3>高级字段</h3>' +
      '<p>每个对象都有“高级追加字段”，可写编辑器未建模的原版字段（如 <code>assets</code>、<code>fallback</code>、<code>override_modifiers</code>），会原样追加。生成器不会删掉这些内容。</p>' +

      '<h3>校验规则</h3>' +
      '<ul>' +
      '<li>键名必须小写字母开头、仅含小写字母/数字/下划线。</li>' +
      '<li>区划必须有主建筑链；每条链至少一级；等级键全局唯一。</li>' +
      '<li>主建筑链才给槽；子建筑给槽会警告。</li>' +
      '<li>修正键会与扫描目录比对，未知键给警告（可能是新 DLC 或拼写错误）。</li>' +
      '<li>花括号/引号不平衡会阻止安心导出，但仍允许保存 JSON。</li>' +
      '</ul>' +
      '<div class="note">快捷键：Ctrl+S 导出 JSON，Ctrl+Enter 立即校验，脚本框内 Tab 插入缩进。</div>' +
      '</div>'
    );
  }

  window.TAGA_INSPECTOR = {
    render: render,
    renderLibraryList: renderLibraryList
  };
})();
