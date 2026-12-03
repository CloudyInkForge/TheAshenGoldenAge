/* TAGA 区划编辑器 — CK3 脚本文本工具 */
(function () {
  'use strict';

  function normalizeNewlines(text) {
    return String(text == null ? '' : text).replace(/\r\n?/g, '\n');
  }

  function splitLines(text) {
    return normalizeNewlines(text).split('\n');
  }

  function minIndent(lines) {
    var min = Infinity;
    for (var i = 0; i < lines.length; i++) {
      if (!lines[i].trim()) continue;
      var m = lines[i].match(/^[\t ]*/);
      min = Math.min(min, m ? m[0].length : 0);
    }
    return min === Infinity ? 0 : min;
  }

  function stripCommonIndent(text) {
    var lines = splitLines(text);
    while (lines.length && !lines[0].trim()) lines.shift();
    while (lines.length && !lines[lines.length - 1].trim()) lines.pop();
    var min = minIndent(lines);
    return lines
      .map(function (line) {
        return line.trim() ? line.slice(min) : '';
      })
      .join('\n');
  }

  // Re-indent a CK3 block body while keeping the author's line structure.
  function formatScript(text) {
    var lines = splitLines(stripCommonIndent(text));
    var depth = 0;
    var out = [];
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].trim();
      if (!line) {
        out.push('');
        continue;
      }
      var closes = (line.match(/^\}+/) || [''])[0].length;
      var opens = (line.match(/\{/g) || []).length;
      var allCloses = (line.match(/\}/g) || []).length;
      var lineDepth = Math.max(0, depth - closes);
      out.push('\t'.repeat(lineDepth) + line);
      depth = Math.max(0, depth + opens - allCloses);
    }
    return out.join('\n');
  }

  function indentText(text, indent) {
    return splitLines(text)
      .map(function (line) {
        return line.trim() ? indent + line : '';
      })
      .join('\n');
  }

  function countChar(text, ch) {
    var count = 0;
    var inString = false;
    var escaped = false;
    for (var i = 0; i < text.length; i++) {
      var c = text[i];
      if (inString) {
        if (escaped) escaped = false;
        else if (c === '\\') escaped = true;
        else if (c === '"') inString = false;
        continue;
      }
      if (c === '"') {
        inString = true;
        continue;
      }
      if (c === '#') {
        var nl = text.indexOf('\n', i);
        if (nl < 0) break;
        i = nl;
        continue;
      }
      if (c === ch) count++;
    }
    return { count: count, inString: inString };
  }

  function checkScript(text) {
    var problems = [];
    var raw = normalizeNewlines(text);
    if (!raw.trim()) return problems;
    var braces = countChar(raw, '{');
    var closes = countChar(raw, '}');
    if (braces.count !== closes.count) {
      problems.push('花括号不配对：{ ' + braces.count + ' 个，} ' + closes.count + ' 个');
    }
    if (braces.inString) {
      problems.push('存在未闭合的双引号');
    }
    var lines = splitLines(raw);
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].replace(/#.*$/, '');
      var open = (line.match(/\{/g) || []).length;
      var close = (line.match(/\}/g) || []).length;
      if (open !== close && !line.trim().startsWith('#')) {
        // informational only; nesting can legitimately span lines
      }
    }
    return problems;
  }

  function firstLine(text) {
    var lines = splitLines(text);
    for (var i = 0; i < lines.length; i++) {
      if (lines[i].trim()) return lines[i].trim();
    }
    return '';
  }

  function insertAtCursor(textarea, snippet) {
    if (!textarea) return false;
    var start = textarea.selectionStart || 0;
    var end = textarea.selectionEnd || 0;
    var value = textarea.value;
    var lineStart = value.lastIndexOf('\n', start - 1) + 1;
    var linePrefix = value.slice(lineStart, start);
    var baseIndent = (linePrefix.match(/^[\t ]*/) || [''])[0];
    var code = normalizeNewlines(snippet);
    var lines = code.split('\n');
    var indented = lines
      .map(function (line, index) {
        if (index === 0) return line;
        return line.trim() ? baseIndent + line : '';
      })
      .join('\n');
    textarea.value = value.slice(0, start) + indented + value.slice(end);
    var pos = start + indented.length;
    textarea.selectionStart = textarea.selectionEnd = pos;
    textarea.focus();
    textarea.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  }

  function roman(num) {
    var map = [
      [10, 'X'],
      [9, 'IX'],
      [5, 'V'],
      [4, 'IV'],
      [1, 'I']
    ];
    var n = Math.max(1, Math.min(20, parseInt(num, 10) || 1));
    var out = '';
    for (var i = 0; i < map.length; i++) {
      while (n >= map[i][0]) {
        out += map[i][1];
        n -= map[i][0];
      }
    }
    return out;
  }

  function ymlEscape(text) {
    return String(text == null ? '' : text)
      .replace(/\\/g, '\\\\')
      .replace(/"/g, '\\"')
      .replace(/\r?\n/g, '\\n');
  }

  window.TAGA_SCRIPT = {
    normalizeNewlines: normalizeNewlines,
    stripCommonIndent: stripCommonIndent,
    formatScript: formatScript,
    indentText: indentText,
    checkScript: checkScript,
    firstLine: firstLine,
    insertAtCursor: insertAtCursor,
    roman: roman,
    ymlEscape: ymlEscape
  };
})();
