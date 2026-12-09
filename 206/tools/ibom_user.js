// 206 iBOM additions (copied from 258/tools/ibom_user.js) (inserted by tools/gen_ibom.py as the plugin's user.js):
//  - an editable "Sourced website" column
//  - an editable "Unit price" for the parts without a JLCPCB price (cells the generator left empty),
//    and "Total" = Unit price x Quantity worked out from it
//  - a Save button that downloads this same page with the ticks, the prices and the websites written into it (erb-edits),
//    so the saved file carries them to any browser. Between saves they are kept in the browser's localStorage.
(function () {
  var GONE = "JLCPCB placed?";   // a checkbox of earlier pages (removed 2026-12-03)
  // editable columns: name, localStorage key (after storagePrefix), key in erb-edits, links or plain text
  var COLS = [
    { name: "Unit price", store: "erb_price", key: "price", links: false, onlyEmpty: true,
      css: "erb-pricecell", ph: "例：NT$3.5（Taobao）", add: "加入單價", fix: "編輯單價" },
    { name: "Sourced website", store: "erb_website", key: "website", links: true, onlyEmpty: false,
      css: "erb-webcell", ph: "https://…（多個網址請換行）", add: "加入網址", fix: "編輯網址" }
  ];
  var pristine = null;

  function rd(k) { try { return localStorage.getItem(storagePrefix + k); } catch (e) { return null; } }
  function wr(k, v) { try { localStorage.setItem(storagePrefix + k, v); } catch (e) { } }
  function block(id) {
    var e = document.getElementById(id);
    try { return e ? JSON.parse(e.textContent) : null; } catch (x) { return null; }
  }
  function values(col) { try { return JSON.parse(rd(col.store) || "{}"); } catch (e) { return {}; } }
  function status(text, dirty) {
    var s = document.getElementById("erb-status");
    if (s) { s.textContent = text; s.className = dirty ? "erb-dirty" : ""; }
  }
  function changed() { status("有未存檔的修改（瀏覽器暫存中）", true); }

  // Runs before iBOM's window.onload reads its settings.
  document.addEventListener("DOMContentLoaded", function () {
    pristine = "<!DOCTYPE html>\n" + document.documentElement.outerHTML;
    var saved = block("erb-edits");
    var cbs = rd("bomCheckboxes");                             // the browser remembers the checkbox list: drop the old one
    if (cbs !== null && cbs.split(",").indexOf(GONE) >= 0) wr("bomCheckboxes", config.checkboxes);
    if (saved && rd("erb_loadedFrom") !== saved.savedAt) {      // a saved copy opened for the first time: it wins
      for (var k in saved.checkboxes) if (k !== GONE) wr("checkbox_" + k, saved.checkboxes[k]);
      COLS.forEach(function (c) { wr(c.store, JSON.stringify(saved[c.key] || {})); });
      wr("erb_loadedFrom", saved.savedAt);
    }
    var bar = document.getElementById("erb-bar"), top = document.getElementById("topmostdiv");
    if (bar && top) top.insertBefore(bar, top.firstChild);   // inside iBOM's flex column: dark mode and height follow
    var btn = document.getElementById("erb-save");
    if (btn) btn.onclick = save;
    status(saved ? "上次存檔：" + new Date(saved.savedAt).toLocaleString() : "尚未存檔", false);
  });

  function columnIndex(name) {          // td index in a BOM row, the same walk as populateBomBody
    var i = 1, cols = settings.columnOrder.filter(function (c) { return settings.hiddenColumns.indexOf(c) < 0; });
    for (var c of cols) {
      if (c === name) return i;
      if (c === "checkboxes") i += settings.checkboxes.length;
      else if (c === "References") i += 1;
      else if (c === "Quantity") i += settings.bommode === "grouped" ? 1 : 0;
      else if (config.fields.indexOf(c) >= 0) i += 1;
    }
    return -1;
  }

  function decorate() {
    if (settings.bommode === "netlist") return;
    var ri = columnIndex("References");
    if (ri < 0) return;
    COLS.forEach(function (col) {
      var ci = columnIndex(col.name);
      if (ci < 0) return;
      var w = values(col);
      document.querySelectorAll("#bombody tr").forEach(function (tr) {
        var td = tr.children[ci];
        if (col.onlyEmpty && td.textContent.trim()) return;      // a JLCPCB price: fixed
        var refs = tr.children[ri].textContent.split(",").map(function (s) { return s.trim(); });
        var vals = Array.from(new Set(refs.map(function (r) { return w[r] || ""; }))).filter(Boolean);
        // nothing typed on the page: keep what the generator wrote (gen_ibom.py SOURCED)
        if (!vals.length && !col.onlyEmpty && td.textContent.trim()) vals = [td.textContent.trim()];
        td.classList.add(col.css);
        show(col, td, refs, vals.join("\n"));
      });
    });
    document.querySelectorAll("#bombody tr").forEach(total);
    boardTotal();
  }

  // "$0.0207" / "NT$3.5 (Taobao)" -> {cur: "$" / "NT$", n: 0.0207 / 3.5, dec}; null when there is no number
  function price(text) {
    var m = String(text || "").trim().match(/^([^\d]*?)(\d[\d,]*(?:\.\d+)?)/);
    if (!m) return null;
    return { cur: m[1].trim(), n: parseFloat(m[2].replace(/,/g, "")),
             dec: Math.min(4, Math.max(2, (m[2].split(".")[1] || "").length)) };
  }

  // Header bar: the price of one board = every part's unit price added up, whatever the BOM filter shows;
  // one sum per currency, and how many parts have no price yet.
  function boardTotal() {
    var el = document.getElementById("erb-board-total");
    if (!el || !window.pcbdata || !pcbdata.bom) return;
    var fi = config.fields.indexOf(COLS[0].name), typed = values(COLS[0]), sums = {}, order = [], none = 0, n = 0;
    pcbdata.bom.both.forEach(function (group) {
      group.forEach(function (r) {
        n++;
        var p = price((fi >= 0 && pcbdata.bom.fields[r[1]][fi]) || typed[r[0]]);
        if (!p) { none++; return; }
        if (!(p.cur in sums)) { sums[p.cur] = 0; order.push(p.cur); }
        sums[p.cur] += p.n;
      });
    });
    var parts = order.map(function (c) { return c + sums[c].toFixed(2); });
    el.textContent = "每片總價：" + (parts.length ? parts.join(" + ") : "—") +
      (none ? "（" + none + " / " + n + " 顆未填單價）" : "（全部 " + n + " 顆已填單價）");
  }

  // Total = Unit price x Quantity (the parts in this row): the first number in the price times the row's references,
  // with the currency written before it ("$", "NT$") kept. Empty when the price has no number.
  function total(tr) {
    var pi = columnIndex(COLS[0].name), ti = columnIndex("Total"), ri = columnIndex("References");
    if (pi < 0 || ti < 0 || ri < 0 || !tr.children[ti]) return;
    var text = Array.from(tr.children[pi].childNodes)
      .filter(function (n) { return n.nodeName !== "BUTTON" && n.nodeName !== "TEXTAREA"; })
      .map(function (n) { return n.textContent; }).join(" ").trim();
    var p = price(text), td = tr.children[ti];
    td.classList.add("erb-total");
    if (!p) { td.textContent = ""; return; }
    td.textContent = p.cur + (p.n * tr.children[ri].textContent.split(",").length).toFixed(p.dec);
  }

  // A website cell shows links that wrap and open in a new tab (several: one per line, or separated by spaces);
  // a price cell shows its text. Both get a ✎ / ＋ button to edit.
  function show(col, td, refs, value) {
    td.textContent = "";
    if (col.links) {
      value.split(/\s+/).filter(Boolean).forEach(function (u) {
        var a = document.createElement("a");
        a.className = "erb-link"; a.target = "_blank"; a.rel = "noopener"; a.textContent = u;
        a.href = /^[a-z][a-z0-9+.-]*:/i.test(u) ? u : "https://" + u;
        a.onclick = function (e) { e.stopPropagation(); };
        td.appendChild(a);
      });
    } else if (value) {
      var s = document.createElement("span");
      s.className = "erb-text"; s.textContent = value;
      td.appendChild(s);
    }
    var b = document.createElement("button");
    b.className = "erb-edit"; b.textContent = value ? "✎" : "＋"; b.title = value ? col.fix : col.add;
    b.onclick = function (e) { e.stopPropagation(); edit(col, td, refs, value); };
    td.appendChild(b);
  }

  function edit(col, td, refs, value) {
    td.textContent = "";
    var t = document.createElement("textarea");
    t.className = "erb-web"; t.rows = col.links ? 2 : 1; t.placeholder = col.ph; t.value = value;
    var done = false;
    function finish(keep) {
      if (done) return; done = true;
      var v = keep ? t.value.trim() : value;
      if (keep && v !== value) {
        var cur = values(col);
        refs.forEach(function (r) { if (v) cur[r] = v; else delete cur[r]; });
        wr(col.store, JSON.stringify(cur));
        changed();
      }
      show(col, td, refs, v);
      if (td.parentElement) total(td.parentElement);
      boardTotal();
    }
    t.onclick = function (e) { e.stopPropagation(); };
    t.onkeydown = function (e) {
      e.stopPropagation();                                   // keep iBOM's shortcuts (n, arrows) out of the text
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); finish(true); }
      else if (e.key === "Escape") { e.preventDefault(); finish(false); }
    };
    t.onblur = function () { finish(true); };
    td.appendChild(t);
    t.focus();
  }

  function save() {
    var cb = {};
    settings.checkboxes.forEach(function (c) {
      var v = settings.checkboxStoredRefs[c];
      cb[c] = v !== undefined ? v : (rd("checkbox_" + c) || "");
    });
    var data = { savedAt: new Date().toISOString(), checkboxes: cb };
    COLS.forEach(function (c) { data[c.key] = values(c); });
    var json = JSON.stringify(data).replace(/</g, "\\u003c");
    var html = pristine.replace(/(<script id="erb-edits" type="application\/json">)[\s\S]*?(<\/script>)/,
      function (_, a, b) { return a + json + b; });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([html], { type: "text/html" }));
    a.download = decodeURIComponent(location.pathname.split("/").pop() || "ibom.html");
    document.body.appendChild(a); a.click(); a.remove();
    wr("erb_loadedFrom", data.savedAt);
    status("已存檔 " + new Date(data.savedAt).toLocaleString() + "（下載後覆蓋原檔）", false);
  }

  EventHandler.registerCallback(IBOM_EVENT_TYPES.BOM_BODY_CHANGE_EVENT, decorate);
  EventHandler.registerCallback(IBOM_EVENT_TYPES.CHECKBOX_CHANGE_EVENT, changed);
})();
