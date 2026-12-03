/* TAGA 区划编辑器 — 启动与全局事件 */
(function () {
  'use strict';

  var APP = window.TAGA_APP;
  var M = APP.M;
  var state = APP.state;

  function safeFilename(name) {
    return String(name || 'taga_project').replace(/[\\/:*?"<>|]+/g, '_').trim() || 'taga_project';
  }

  function exportJSON() {
    var result = APP.recomputeNow();
    var counts = M.summarizeIssues(result.issues);
    APP.renderInspector();
    APP.renderStats();
    if (counts.errors > 0) {
      if (!confirm('当前还有 ' + counts.errors + ' 个错误，生成的文件可能无效。仍然导出 JSON？')) return;
    }
    var text = JSON.stringify(state.project, null, 2);
    APP.download(safeFilename(state.project.meta.name) + '.json', text, 'application/json');
    state.dirty = false;
    APP.updateDirty();
    APP.saveLocalNow();
    APP.toast('已导出 JSON（' + counts.errors + ' 错误 / ' + counts.warns + ' 警告）', counts.errors ? 'error' : 'success');
  }

  function newProject() {
    if (state.dirty && !confirm('当前项目有未导出的修改，确定新建？')) return;
    state.project = M.createStarterProject();
    state.selection = {
      type: 'district',
      districtId: state.project.districts[0].id,
      chainId: null,
      levelId: null
    };
    state.expanded = {};
    state.expanded[state.selection.districtId] = true;
    state.dirty = true;
    APP.recomputeNow();
    APP.render();
    APP.saveLocalNow();
    APP.toast('已新建示例项目', 'success');
  }

  function checkNow() {
    var result = APP.recomputeNow();
    var counts = M.summarizeIssues(result.issues);
    state.inspectorTab = 'issues';
    APP.renderInspector();
    APP.renderStats();
    APP.renderIssueBadge();
    APP.toast(counts.errors ? '校验完成：' + counts.errors + ' 个错误，' + counts.warns + ' 个警告' : '校验通过：' + counts.warns + ' 个警告', counts.errors ? 'error' : 'success');
  }

  function bind() {
    document.querySelectorAll('.topbar [data-action]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var action = btn.getAttribute('data-action');
        if (action === 'new') newProject();
        else if (action === 'import') document.getElementById('importFile').click();
        else if (action === 'export') exportJSON();
        else if (action === 'check') checkNow();
        else if (action === 'help') {
          state.inspectorTab = 'help';
          APP.renderInspector();
        } else if (action === 'add-district') APP.addDistrict();
      });
    });

    document.querySelectorAll('[data-action="add-district"]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        APP.addDistrict();
      });
    });

    var importInput = document.getElementById('importFile');
    importInput.addEventListener('change', function () {
      var file = this.files && this.files[0];
      this.value = '';
      if (!file) return;
      var reader = new FileReader();
      reader.onload = function () {
        try {
          var parsed = JSON.parse(reader.result);
          if (!parsed || typeof parsed !== 'object' || (!Array.isArray(parsed.districts) && !parsed.districts)) {
            throw new Error('JSON 中没有 districts 数组');
          }
          state.project = M.normalizeProject(parsed);
          state.selection = {
            type: 'district',
            districtId: state.project.districts.length ? state.project.districts[0].id : null,
            chainId: null,
            levelId: null
          };
          state.expanded = {};
          if (state.selection.districtId) state.expanded[state.selection.districtId] = true;
          state.dirty = false;
          APP.recomputeNow();
          APP.render();
          APP.saveLocalNow();
          APP.toast('已导入：' + file.name, 'success');
        } catch (err) {
          APP.toast('导入失败：' + err.message, 'error');
        }
      };
      reader.readAsText(file, 'utf-8');
    });

    var nameInput = document.getElementById('projectName');
    nameInput.addEventListener('input', function () {
      state.project.meta.name = this.value;
      state.dirty = true;
      APP.updateDirty();
      APP.scheduleRecompute();
    });

    var search = document.getElementById('treeSearch');
    search.addEventListener('input', function () {
      state.treeQuery = this.value;
      APP.renderTree();
    });

    var tree = document.getElementById('tree');
    tree.addEventListener('click', function (event) {
      var toggleDistrict = event.target.closest('[data-toggle-district]');
      if (toggleDistrict) {
        event.stopPropagation();
        var did = toggleDistrict.getAttribute('data-toggle-district');
        state.expanded[did] = state.expanded[did] === false;
        APP.renderTree();
        return;
      }
      var toggleChain = event.target.closest('[data-toggle-chain]');
      if (toggleChain) {
        event.stopPropagation();
        var cid = toggleChain.getAttribute('data-toggle-chain');
        state.expanded[cid] = state.expanded[cid] !== true;
        APP.renderTree();
        return;
      }
      var node = event.target.closest('[data-sel]');
      if (!node) return;
      var type = node.getAttribute('data-sel');
      if (type === 'district') APP.selectDistrict(node.getAttribute('data-district'));
      else if (type === 'chain') APP.selectChain(node.getAttribute('data-district'), node.getAttribute('data-chain'));
      else if (type === 'level') APP.selectLevel(node.getAttribute('data-district'), node.getAttribute('data-chain'), node.getAttribute('data-level'));
    });

    document.getElementById('inspectorTabs').addEventListener('click', function (event) {
      var btn = event.target.closest('[data-rtab]');
      if (!btn) return;
      state.inspectorTab = btn.getAttribute('data-rtab');
      APP.renderInspector();
    });

    document.addEventListener('keydown', function (event) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's') {
        event.preventDefault();
        exportJSON();
      } else if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
        event.preventDefault();
        checkNow();
      }
    });

    window.addEventListener('beforeunload', function (event) {
      if (state.dirty) {
        event.preventDefault();
        event.returnValue = '';
      }
    });
  }

  function init() {
    APP.initDatalists();
    var stored = APP.loadLocal();
    if (stored && stored.project) {
      state.project = M.normalizeProject(stored.project);
      state.selection = stored.selection || { type: 'district', districtId: null, chainId: null, levelId: null };
      state.expanded = {};
      if (state.selection.districtId) state.expanded[state.selection.districtId] = true;
    } else {
      state.project = M.createStarterProject();
      state.selection = {
        type: 'district',
        districtId: state.project.districts[0].id,
        chainId: null,
        levelId: null
      };
      state.expanded[state.selection.districtId] = true;
    }
    state.dirty = false;
    bind();
    APP.recomputeNow();
    APP.render();
  }

  window.addEventListener('error', function (event) {
    if (window.console && console.error) console.error(event.error || event.message);
  });

  document.addEventListener('DOMContentLoaded', init);
})();
