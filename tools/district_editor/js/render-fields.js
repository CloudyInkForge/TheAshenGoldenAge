/* TAGA 区划编辑器 — 表单控件工厂与修正/商品需求编辑器 */
(function () {
  'use strict';

  var S = window.TAGA_SCHEMA;
  var SC = window.TAGA_SCRIPT;
  var M = window.TAGA_MODEL;
  var APP = window.TAGA_APP;

  var pending = [];
  var seq = 0;

  function nid(prefix) {
    seq += 1;
    return (prefix || 'f') + '_' + seq;
  }

  function reset() {
    pending = [];
  }

  function on(id, event, handler) {
    pending.push({ id: id, event: event, handler: handler });
  }

  function flush(root) {
    pending.forEach(function (item) {
      var node = document.getElementById(item.id);
      if (!node || !root.contains(node)) return;
      node.addEventListener(item.event, item.handler);
    });
    pending = [];
  }

  function valueAttr(value) {
    if (value === undefined || value === null) return '';
    return APP.esc(value);
  }

  function text(opts) {
    var id = nid('txt');
    var cls = 'field' + (opts.wide ? ' wide' : '');
    var inputCls = opts.mono ? ' class="mono"' : '';
    var list = opts.list ? ' list="' + APP.esc(opts.list) + '"' : '';
    var type = opts.type || 'text';
    var html =
      '<div class="' + cls + '">' +
      '<label for="' + id + '">' + APP.esc(opts.label) + (opts.required ? ' <span class="req">*</span>' : '') + '</label>' +
      '<input id="' + id + '" type="' + type + '"' + inputCls + list + ' value="' + valueAttr(opts.value) +
      '" placeholder="' + APP.esc(opts.placeholder || '') + '"' + (opts.disabled ? ' disabled' : '') + ' spellcheck="false">' +
      (opts.hint ? '<div class="hint">' + opts.hint + '</div>' : '') +
      '</div>';
    on(id, 'input', function () {
      opts.setter(this.value);
      (opts.onChange || APP.touch)();
    });
    return html;
  }

  function textarea(opts) {
    var id = nid('ta');
    var cls = 'field' + (opts.wide === false ? '' : ' wide');
    var html =
      '<div class="' + cls + '">' +
      '<label for="' + id + '">' + APP.esc(opts.label) + (opts.required ? ' <span class="req">*</span>' : '') + '</label>' +
      '<textarea id="' + id + '" rows="' + (opts.rows || 3) + '"' + (opts.mono ? ' class="mono"' : '') +
      ' placeholder="' + APP.esc(opts.placeholder || '') + '">' + APP.esc(opts.value) + '</textarea>' +
      (opts.hint ? '<div class="hint">' + opts.hint + '</div>' : '') +
      '</div>';
    on(id, 'input', function () {
      opts.setter(this.value);
      (opts.onChange || APP.touch)();
    });
    return html;
  }

  function select(opts) {
    var id = nid('sel');
    var options = (opts.options || []).map(function (item) {
      var value = typeof item === 'string' ? item : item.value;
      var label = typeof item === 'string' ? item : item.label;
      return '<option value="' + APP.esc(value) + '"' + (String(value) === String(opts.value) ? ' selected' : '') + '>' + APP.esc(label) + '</option>';
    }).join('');
    var html =
      '<div class="field' + (opts.wide ? ' wide' : '') + '">' +
      '<label for="' + id + '">' + APP.esc(opts.label) + '</label>' +
      '<select id="' + id + '">' + (opts.allowEmpty === false ? '' : '<option value="">（未设置）</option>') + options + '</select>' +
      (opts.hint ? '<div class="hint">' + opts.hint + '</div>' : '') +
      '</div>';
    on(id, 'change', function () {
      opts.setter(this.value);
      (opts.onChange || APP.touch)(this.value);
    });
    return html;
  }

  function checkbox(opts) {
    var id = nid('chk');
    var html =
      '<div class="check-row">' +
      '<input id="' + id + '" type="checkbox"' + (opts.checked ? ' checked' : '') + '>' +
      '<div><label for="' + id + '">' + APP.esc(opts.label) + '</label>' +
      (opts.hint ? '<div class="hint">' + opts.hint + '</div>' : '') + '</div>' +
      '</div>';
    on(id, 'change', function () {
      opts.setter(this.checked);
      (opts.onChange || APP.touch)();
    });
    return html;
  }

  function script(opts) {
    var id = nid('scr');
    var rows = opts.rows || 5;
    var html =
      '<div class="field wide">' +
      '<label for="' + id + '">' + APP.esc(opts.label) + '</label>' +
      '<div class="script-wrap">' +
      '<div class="script-toolbar">' +
      '<span class="label">' + APP.esc(opts.hint || 'CK3 脚本，可写任意原版支持的触发器') + '</span>' +
      '<button type="button" data-tool="format" data-target="' + id + '">格式化</button>' +
      '<button type="button" data-tool="check" data-target="' + id + '">查括号</button>' +
      '<button type="button" data-tool="insert" data-target="' + id + '">插入词句</button>' +
      '<button type="button" data-tool="clear" data-target="' + id + '">清空</button>' +
      '</div>' +
      '<textarea id="' + id + '" rows="' + rows + '" placeholder="' + APP.esc(opts.placeholder || '') + '" spellcheck="false">' + APP.esc(opts.value || '') + '</textarea>' +
      '</div>' +
      (opts.note ? '<div class="hint">' + opts.note + '</div>' : '') +
      '</div>';
    on(id, 'input', function () {
      opts.setter(this.value);
      (opts.onChange || APP.touch)();
    });
    on(id, 'focus', function () {
      APP.state.lastScriptField = this;
    });
    on(id, 'keydown', function (event) {
      if (event.key === 'Tab') {
        event.preventDefault();
        var start = this.selectionStart;
        var end = this.selectionEnd;
        this.value = this.value.slice(0, start) + '\t' + this.value.slice(end);
        this.selectionStart = this.selectionEnd = start + 1;
        opts.setter(this.value);
        APP.touch();
      }
    });
    on(id, 'input', function () {
      var textareaNode = this;
      setTimeout(function () {
        if (document.activeElement === textareaNode) APP.state.lastScriptField = textareaNode;
      }, 0);
    });
    return html;
  }

  function bindScriptToolbars(root) {
    root.querySelectorAll('[data-tool]').forEach(function (btn) {
      btn.addEventListener('click', function () {
        var target = document.getElementById(btn.getAttribute('data-target'));
        if (!target) return;
        var tool = btn.getAttribute('data-tool');
        if (tool === 'format') {
          target.value = SC.formatScript(target.value);
          target.dispatchEvent(new Event('input', { bubbles: true }));
        } else if (tool === 'check') {
          var problems = SC.checkScript(target.value);
          APP.toast(problems.length ? problems.join('；') : '括号与引号平衡，未发现明显语法问题。', problems.length ? 'error' : 'success');
        } else if (tool === 'insert') {
          APP.state.lastScriptField = target;
          APP.setInspectorTab('library');
        } else if (tool === 'clear') {
          if (!target.value.trim() || confirm('清空这个脚本字段？')) {
            target.value = '';
            target.dispatchEvent(new Event('input', { bubbles: true }));
          }
        }
      });
    });
  }

  function locPreview(text) {
    return '<div class="loc-preview" id="locPreview">' + APP.esc(text) + '</div>';
  }

  var TRADE_GATE_KEYS = [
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

  function gateFields(block, scopeDef, ctx) {
    var gates = scopeDef ? scopeDef.gates.slice() : [];
    Object.keys(block.gate || {}).forEach(function (key) {
      if (gates.indexOf(key) < 0) gates.push(key);
    });
    if (!gates.length) return '';
    var html = '<div class="gate-grid">';
    gates.forEach(function (key) {
      var def = S.gateFields[key] || { label: key, type: 'text' };
      html += '<div class="field"><label>' + APP.esc(def.label) + '</label>';
      if (def.type === 'bool') {
        html +=
          '<select data-gate="' + APP.esc(key) + '" data-block="' + block.id + '">' +
          '<option value="">（不限）</option>' +
          '<option value="yes"' + (block.gate[key] === 'yes' || block.gate[key] === true ? ' selected' : '') + '>yes</option>' +
          '<option value="no"' + (block.gate[key] === 'no' || block.gate[key] === false ? ' selected' : '') + '>no</option>' +
          '</select>';
      } else {
        var list = def.list ? ' list="' + def.list + '"' : '';
        html +=
          '<input data-gate="' + APP.esc(key) + '" data-block="' + block.id + '" type="' +
          (def.type === 'number' ? 'number' : 'text') + '" value="' + valueAttr(block.gate[key] || '') + '"' +
          list + ' placeholder="' + APP.esc(def.placeholder || '') + '" spellcheck="false">';
      }
      html += '</div>';
    });
    html += '</div>';
    return html;
  }

  function bindGates(root, block, ctx) {
    root.querySelectorAll('[data-gate][data-block="' + block.id + '"]').forEach(function (node) {
      node.addEventListener('input', function () {
        block.gate[this.getAttribute('data-gate')] = this.value;
        APP.touch();
      });
      node.addEventListener('change', function () {
        block.gate[this.getAttribute('data-gate')] = this.value;
        APP.touch();
      });
    });
  }

  function modifierBlockHTML(block, ctx, number) {
    var scopeDef = S.modifierScopes.find(function (s) {
      return s.key === block.scope;
    });
    var html = '<div class="mod-block">';
    html += '<div class="mod-head">';
    html += '<span class="badge blue">修正 ' + (number || '') + '</span>';
    html += '<select data-scope-for="' + block.id + '">';
    S.modifierScopes.forEach(function (s) {
      html += '<option value="' + APP.esc(s.key) + '"' + (s.key === block.scope ? ' selected' : '') + '>' + APP.esc(s.label) + '</option>';
    });
    html += '</select>';
    html += '<span class="actions">';
    html += '<button type="button" class="icon-btn" data-dupe-block="' + block.id + '" title="复制此修正块">⧉</button>';
    html += '<button type="button" class="icon-btn" data-del-block="' + block.id + '" title="删除此修正块">×</button>';
    html += '</span></div>';
    html += '<div class="mod-body">';
    html += gateFields(block, scopeDef, ctx);
    html +=
      '<table class="entry-table"><thead><tr><th>修正键</th><th class="val">数值 / 脚本值</th><th></th></tr></thead><tbody>';
    (block.entries || []).forEach(function (entry, index) {
      html +=
        '<tr>' +
        '<td><input data-entry-key="' + block.id + '" data-entry-index="' + index + '" list="dl-modifiers" value="' + valueAttr(entry.key) + '" placeholder="monthly_civic_tax" spellcheck="false"></td>' +
        '<td class="val"><input data-entry-value="' + block.id + '" data-entry-index="' + index + '" list="dl-namedValues" value="' + valueAttr(entry.value) + '" placeholder="0.1" spellcheck="false"></td>' +
        '<td class="del"><button type="button" class="icon-btn" data-del-entry="' + block.id + '" data-entry-index="' + index + '" title="删除此行">×</button></td>' +
        '</tr>';
    });
    html += '</tbody></table>';
    html += '<button type="button" class="btn btn-small" data-add-entry="' + block.id + '">+ 修正行</button>';
    html +=
      '<details class="raw-toggle"><summary>原始行（脚本值、复杂条件等）</summary>' +
      '<textarea class="mono" rows="3" data-block-raw="' + block.id + '" style="width:100%;border:1px solid var(--line-strong);border-radius:4px;padding:6px 8px;background:#fffefb;font-family:var(--mono);font-size:12px;">' +
      APP.esc(block.raw || '') + '</textarea></details>';
    html += '</div></div>';
    return html;
  }

  function bindModifierBlock(root, block, blocks, ctx, number) {
    var scopeSelect = root.querySelector('[data-scope-for="' + block.id + '"]');
    if (scopeSelect) {
      scopeSelect.addEventListener('change', function () {
        block.scope = this.value;
        var def = S.modifierScopes.find(function (s) {
          return s.key === block.scope;
        });
        var allowed = def ? def.gates : [];
        Object.keys(block.gate || {}).forEach(function (key) {
          if (allowed.indexOf(key) < 0) delete block.gate[key];
        });
        APP.touch();
        ctx.rerender();
      });
    }
    bindGates(root, block, ctx);
    root.querySelectorAll('[data-entry-key="' + block.id + '"]').forEach(function (node) {
      node.addEventListener('input', function () {
        block.entries[parseInt(this.getAttribute('data-entry-index'), 10)].key = this.value;
        APP.touch();
      });
    });
    root.querySelectorAll('[data-entry-value="' + block.id + '"]').forEach(function (node) {
      node.addEventListener('input', function () {
        block.entries[parseInt(this.getAttribute('data-entry-index'), 10)].value = this.value;
        APP.touch();
      });
    });
    root.querySelectorAll('[data-del-entry="' + block.id + '"]').forEach(function (node) {
      node.addEventListener('click', function () {
        block.entries.splice(parseInt(this.getAttribute('data-entry-index'), 10), 1);
        APP.touch();
        ctx.rerender();
      });
    });
    var addEntry = root.querySelector('[data-add-entry="' + block.id + '"]');
    if (addEntry) {
      addEntry.addEventListener('click', function () {
        block.entries.push({ key: '', value: '' });
        APP.touch();
        ctx.rerender();
      });
    }
    var dupe = root.querySelector('[data-dupe-block="' + block.id + '"]');
    if (dupe) {
      dupe.addEventListener('click', function () {
        var copy = M.clone(block);
        copy.id = M.uid('mod');
        blocks.splice(blocks.indexOf(block) + 1, 0, copy);
        APP.touch();
        ctx.rerender();
      });
    }
    var del = root.querySelector('[data-del-block="' + block.id + '"]');
    if (del) {
      del.addEventListener('click', function () {
        blocks.splice(blocks.indexOf(block), 1);
        APP.touch();
        ctx.rerender();
      });
    }
    var raw = root.querySelector('[data-block-raw="' + block.id + '"]');
    if (raw) {
      raw.addEventListener('input', function () {
        block.raw = this.value;
        APP.touch();
      });
    }
  }

  function modifierBlocksHTML(blocks, ctx, title) {
    var html = '';
    if (!blocks.length) {
      html += '<div class="empty-hint">' + APP.esc(title || '还没有修正块。') + '</div>';
    }
    blocks.forEach(function (block, index) {
      html += modifierBlockHTML(block, ctx, index + 1);
    });
    var sid = nid('addscope');
    var btnId = nid('addblock');
    html +=
      '<div class="chain-pool-row" style="margin-top:4px">' +
      '<span class="name">新增修正</span>' +
      '<select id="' + sid + '" style="flex:1;min-width:0;border:1px solid var(--line-strong);border-radius:4px;padding:4px 6px;background:#fffefb">' +
      S.modifierScopes.map(function (s) {
        return '<option value="' + APP.esc(s.key) + '">' + APP.esc(s.label) + '</option>';
      }).join('') +
      '</select>' +
      '<button type="button" class="btn btn-small" id="' + btnId + '">+ 添加</button>' +
      '</div>';
    on(btnId, 'click', function () {
      var sel = document.getElementById(sid);
      blocks.push(M.createModifierBlock(sel ? sel.value : 'province_modifier'));
      APP.touch();
      ctx.rerender();
    });
    return html;
  }

  function bindModifierBlocks(root, blocks, ctx) {
    blocks.forEach(function (block) {
      bindModifierBlock(root, block, blocks, ctx, blocks.indexOf(block) + 1);
    });
  }

  function tradeNeedHTML(need, index, ctx) {
    var html = '<div class="mod-block">';
    html += '<div class="mod-head"><span class="badge green">商品需求 ' + (index + 1) + '</span>';
    html += '<span class="actions"><button type="button" class="icon-btn" data-del-need="' + need.id + '" title="删除此需求">×</button></span></div>';
    html += '<div class="mod-body">';
    html += '<div class="field-grid">';
    html += text({
      label: '商品 trade_good',
      value: need.tradeGood,
      list: 'dl-tradeGoods',
      mono: true,
      placeholder: 'trade_good_copper',
      setter: function (v) { need.tradeGood = v; }
    });
    html += text({
      label: '商品类 trade_good_category',
      value: need.tradeGoodCategory,
      list: 'dl-tradeCategories',
      mono: true,
      placeholder: 'trade_category_base_metals',
      setter: function (v) { need.tradeGoodCategory = v; }
    });
    html += text({
      label: '数量 amount',
      value: need.amount,
      mono: true,
      setter: function (v) { need.amount = v; }
    });
    html += checkbox({
      label: '不从同市场内部满足 skip_internal_fullfilment',
      checked: !!need.skipInternalFullfilment,
      setter: function (v) { need.skipInternalFullfilment = v; }
    });
    html += '</div>';
    html += '<div class="gate-grid">';
    TRADE_GATE_KEYS.forEach(function (key) {
      var def = S.gateFields[key] || { label: key, type: 'text' };
      html += '<div class="field"><label>' + APP.esc(def.label) + '</label>';
      if (def.type === 'bool') {
        html += '<select data-need-gate="' + need.id + '" data-gate-key="' + key + '"><option value="">（不限）</option>' +
          '<option value="yes"' + (need.gate[key] === 'yes' ? ' selected' : '') + '>yes</option>' +
          '<option value="no"' + (need.gate[key] === 'no' ? ' selected' : '') + '>no</option></select>';
      } else {
        html += '<input data-need-gate="' + need.id + '" data-gate-key="' + key + '" type="' + (def.type === 'number' ? 'number' : 'text') +
          '" value="' + valueAttr(need.gate[key] || '') + '" placeholder="' + APP.esc(def.placeholder || '') + '" spellcheck="false">';
      }
      html += '</div>';
    });
    html += '</div>';
    html += '<div style="height:6px"></div>';
    html += modifierBlocksHTML(need.modifiers, ctx, '还没有“满足需求后”的修正块。');
    html += '</div></div>';
    return html;
  }

  function bindTradeNeeds(root, needs, ctx) {
    needs.forEach(function (need, index) {
      var del = root.querySelector('[data-del-need="' + need.id + '"]');
      if (del) {
        del.addEventListener('click', function () {
          needs.splice(index, 1);
          APP.touch();
          ctx.rerender();
        });
      }
      root.querySelectorAll('[data-need-gate="' + need.id + '"]').forEach(function (node) {
        node.addEventListener('input', function () {
          need.gate[this.getAttribute('data-gate-key')] = this.value;
          APP.touch();
        });
        node.addEventListener('change', function () {
          need.gate[this.getAttribute('data-gate-key')] = this.value;
          APP.touch();
        });
      });
      bindModifierBlocks(root, need.modifiers, {
        rerender: ctx.rerender
      });
    });
  }

  window.TAGA_FIELDS = {
    reset: reset,
    flush: flush,
    on: on,
    text: text,
    textarea: textarea,
    select: select,
    checkbox: checkbox,
    script: script,
    locPreview: locPreview,
    bindScriptToolbars: bindScriptToolbars,
    modifierBlocksHTML: modifierBlocksHTML,
    bindModifierBlocks: bindModifierBlocks,
    tradeNeedHTML: tradeNeedHTML,
    bindTradeNeeds: bindTradeNeeds,
    TRADE_GATE_KEYS: TRADE_GATE_KEYS
  };
})();
