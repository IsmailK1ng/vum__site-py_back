/*
 * Раскладка документа (счёт, спецификация) по листам A4 — и на экране, и при печати.
 *
 * Разметка:
 *   <article data-paginate> … блоки шапки …
 *     <table data-paginate-table> <thead>…</thead> <tbody>строки</tbody>
 *       [<tbody data-paginate-tail>«Итого», подписи</tbody>] </table>
 *     … блоки после таблицы (итоги, подписи) …
 *   </article>
 *
 * Шапка документа — только на первом листе, шапка таблицы — на каждом.
 * Строки не режутся; «хвост» (итог + подписи) не остаётся на листе один —
 * переносится вместе с последней строкой. Внизу листа «Стр. N из M».
 * Если скрипт не отработал — остаётся обычная вёрстка с печатными стилями.
 */
(function () {
  'use strict';

  function paginate() {
    var src = document.querySelector('[data-paginate]');
    if (!src || document.body.classList.contains('is-paged')) return;
    var table = src.querySelector('[data-paginate-table]');
    if (!table || table.parentNode !== src) return;

    var thead = table.tHead;
    var tailBody = table.querySelector('[data-paginate-tail]');
    var rows = [];
    Array.prototype.forEach.call(table.tBodies, function (tb) {
      if (tb !== tailBody) rows = rows.concat(Array.prototype.slice.call(tb.rows));
    });

    var head = [], after = [], seenTable = false;
    Array.prototype.forEach.call(src.children, function (el) {
      if (el === table) { seenTable = true; return; }
      (seenTable ? after : head).push(el);
    });

    var host = document.createElement('div');
    host.className = 'doc-sheets';
    src.parentNode.insertBefore(host, src);
    var sheets = [];

    function newSheet() {
      var sheet = document.createElement('div');
      sheet.className = src.className + ' doc-sheet';
      var body = document.createElement('div');
      body.className = 'doc-sheet__body';
      var foot = document.createElement('div');
      foot.className = 'doc-sheet__footer';
      sheet.appendChild(body);
      sheet.appendChild(foot);
      host.appendChild(sheet);
      sheets.push(sheet);
      return body;
    }
    function newTable(body) {
      var t = table.cloneNode(false);          // класс и атрибуты без содержимого
      t.removeAttribute('data-paginate-table');
      if (thead) t.appendChild(thead.cloneNode(true));
      var tb = document.createElement('tbody');
      t.appendChild(tb);
      body.appendChild(t);
      return tb;
    }
    function overflows(body) {
      return body.scrollHeight > body.clientHeight + 1;
    }

    var body = newSheet();
    head.forEach(function (el) { body.appendChild(el); });
    var tb = newTable(body);

    rows.forEach(function (row) {
      tb.appendChild(row);
      if (overflows(body) && tb.rows.length > 1) {
        body = newSheet();
        tb = newTable(body);
        tb.appendChild(row);
      }
    });

    // «Хвост»: итог + подписи. Не влез — на новый лист вместе с последней строкой.
    if (tailBody) tb.parentNode.appendChild(tailBody);
    after.forEach(function (el) { body.appendChild(el); });
    if (overflows(body)) {
      var last = tb.rows.length > 1 ? tb.rows[tb.rows.length - 1] : null;
      body = newSheet();
      tb = newTable(body);
      if (last) tb.appendChild(last);
      if (tailBody) tb.parentNode.appendChild(tailBody);
      after.forEach(function (el) { body.appendChild(el); });
    }

    src.parentNode.removeChild(src);
    if (sheets.length > 1) {
      sheets.forEach(function (s, i) {
        s.lastChild.textContent = 'Стр. ' + (i + 1) + ' из ' + sheets.length;
      });
    }
    document.body.classList.add('is-paged');
  }

  function run() {
    try { paginate(); } catch (e) { /* остаётся обычная вёрстка */ }
  }
  if (document.fonts && document.fonts.ready) {
    document.fonts.ready.then(run);
  } else {
    window.addEventListener('load', run);
  }
})();
