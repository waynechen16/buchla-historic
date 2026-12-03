// 258 iBOM additions (inserted by tools/gen_ibom.py as the plugin's user.js):
//  - an editable "Sourced website" column
//  - a Save button that downloads this same page with the ticks and the websites written into it (erb-edits),
//    so the saved file carries them to any browser. Between saves they are kept in the browser's localStorage.
(function () {
  var GONE = "JLCPCB placed?", WEB = "Sourced website";   // GONE: a checkbox of earlier pages (removed 2026-12-03)
  var pristine = null;

  function rd(k) { try { return localStorage.getItem(storagePrefix + k); } catch (e) { return null; } }
  function wr(k, v) { try { localStorage.setItem(storagePrefix + k, v); } catch (e) { } }
  function block(id) {
    var e = document.getElementById(id);
    try { return e ? JSON.parse(e.textContent) : null; } catch (x) { return null; }
  }
  function websites() { try { return JSON.parse(rd("erb_website") || "{}"); } catch (e) { return {}; } }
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
      wr("erb_website", JSON.stringify(saved.website || {}));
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
    var ri = columnIndex("References"), wi = columnIndex(WEB);
    if (ri < 0 || wi < 0) return;
    var w = websites();
    document.querySelectorAll("#bombody tr").forEach(function (tr) {
      var td = tr.children[wi], refs = tr.children[ri].textContent.split(",").map(function (s) { return s.trim(); });
      var vals = Array.from(new Set(refs.map(function (r) { return w[r] || ""; }))).filter(Boolean);
      td.classList.add("erb-webcell");
      show(td, refs, vals.join("\n"));
    });
  }

  // A cell shows its websites as links that wrap and open in a new tab, plus a ✎ button to edit them.
  // Several websites: one per line (or separated by spaces).
  function show(td, refs, value) {
    td.textContent = "";
    value.split(/\s+/).filter(Boolean).forEach(function (u) {
      var a = document.createElement("a");
      a.className = "erb-link"; a.target = "_blank"; a.rel = "noopener"; a.textContent = u;
      a.href = /^[a-z][a-z0-9+.-]*:/i.test(u) ? u : "https://" + u;
      a.onclick = function (e) { e.stopPropagation(); };
      td.appendChild(a);
    });
    var b = document.createElement("button");
    b.className = "erb-edit"; b.textContent = value ? "✎" : "＋"; b.title = value ? "編輯網址" : "加入網址";
    b.onclick = function (e) { e.stopPropagation(); edit(td, refs, value); };
    td.appendChild(b);
  }

  function edit(td, refs, value) {
    td.textContent = "";
    var t = document.createElement("textarea");
    t.className = "erb-web"; t.rows = 2; t.placeholder = "https://…（多個網址請換行）"; t.value = value;
    var done = false;
    function finish(keep) {
      if (done) return; done = true;
      var v = keep ? t.value.trim() : value;
      if (keep && v !== value) {
        var cur = websites();
        refs.forEach(function (r) { if (v) cur[r] = v; else delete cur[r]; });
        wr("erb_website", JSON.stringify(cur));
        changed();
      }
      show(td, refs, v);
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
    var data = { savedAt: new Date().toISOString(), checkboxes: cb, website: websites() };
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
