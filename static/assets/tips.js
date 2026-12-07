/* GoalScoreLab – közösségi tippek. Regisztráció nélkül: a böngésző egy véletlen azonosítót kap (localStorage). */
(function () {
  var meta = document.querySelector('meta[name="gsl-tips"]');
  var API = meta && meta.content ? meta.content.replace(/\/$/, "") : "";
  if (!API) { window.GSLTips = { scan: function () {} }; return; }
  var EN = (document.documentElement.lang || "hu") === "en";
  var L = EN ? {
    ask: "What's your call?", h: "Home", d: "Draw", a: "Away", vis: "Visitors", tip: "pick", tips: "picks",
    first: "Pick one to see what other visitors think.", change: "You can change it until kick-off.",
    closed: "Picking is closed.", none: "No visitor picks for this match.", err: "Couldn't save it right now – please try again.",
    early: "Picking opens two weeks before kick-off.", yours: "Your pick"
  } : {
    ask: "Te mit tippelsz?", h: "Hazai", d: "Döntetlen", a: "Vendég", vis: "Látogatók", tip: "tipp", tips: "tipp",
    first: "Tippelj, és meglátod, mit gondolnak a többiek.", change: "Kezdésig módosíthatod.",
    closed: "A tippelés lezárult.", none: "Erre a meccsre nem érkezett tipp.", err: "Most nem sikerült elmenteni, próbáld újra.",
    early: "A tippelés a kezdés előtti két hétben nyílik meg.", yours: "A te tipped"
  };
  var LBL = { h: "1", d: "X", a: "2" };

  var css = ".ctip{margin-top:12px;padding-top:12px;border-top:1px dashed var(--line)}.card>.ctip:first-child{margin-top:0;padding-top:0;border-top:0}" +
    ".ctip .q{font-size:12.5px;color:var(--muted);margin-bottom:8px;display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap}" +
    ".ctip .bt{display:flex;gap:6px}.ctip button{flex:1;min-height:38px;border:1px solid var(--line);background:transparent;color:var(--ink);" +
    "border-radius:10px;font:600 14px Inter,system-ui,sans-serif;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:6px}" +
    ".ctip button small{font-weight:500;color:var(--muted);font-size:11.5px}" +
    ".ctip button:hover{border-color:var(--pitch)}.ctip button.on{background:var(--pitch);border-color:var(--pitch);color:#06120c}" +
    ".ctip button.on small{color:#06120c}.ctip button:disabled{cursor:default;opacity:.9}" +
    ".ctip .cb{display:flex;height:7px;border-radius:99px;overflow:hidden;margin-top:9px;background:var(--line)}" +
    ".ctip .cb i{display:block;height:100%}.ctip .cb i.h{background:#5aa9e6}.ctip .cb i.d{background:#8a948f}.ctip .cb i.a{background:#e8b04a}" +
    ".ctip .cl{font-size:12.5px;color:var(--muted);margin-top:6px}.ctip .cl b{color:var(--ink)}.ctip .er{color:#e5484d;font-size:12.5px;margin-top:6px}";
  var st = document.createElement("style"); st.textContent = css; document.head.appendChild(st);

  function store(k, v) { try { if (v === undefined) return JSON.parse(localStorage.getItem(k) || "null"); localStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } }
  function voter() {
    var v = store("gsl_voter");
    if (!v) {
      var r = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : (Date.now().toString(36) + Math.random().toString(36).slice(2) + Math.random().toString(36).slice(2));
      v = r.toLowerCase().replace(/[^a-z0-9-]/g, "").slice(0, 64); store("gsl_voter", v);
    }
    return v;
  }
  var mine = store("gsl_tips") || {};
  var counts = {}, errs = {};

  function pct(c, k) { var n = c.h + c.d + c.a; return n ? Math.round(c[k] * 100 / n) : 0; }
  function render(el) {
    var id = el.getAttribute("data-id"), ko = Date.parse(el.getAttribute("data-ko"));
    var open = Date.now() < ko, my = mine[id], c = counts[id] || { h: 0, d: 0, a: 0 }, n = c.h + c.d + c.a;
    var showC = n > 0 && (my || !open);
    if (el.hasAttribute("data-compact") && !open && !n) { el.innerHTML = ""; el.style.display = "none"; return; }
    el.style.display = "";
    var h = '<div class="q"><span>' + (open ? L.ask : L.vis) + "</span>" +
      (open && my ? "<span>" + L.change + "</span>" : !open && my ? "<span>" + L.yours + ": <b>" + LBL[my] + "</b></span>" : "") + "</div>";
    if (open) {
      h += '<div class="bt">' + ["h", "d", "a"].map(function (k) {
        return '<button type="button" data-k="' + k + '" class="' + (my === k ? "on" : "") + '" aria-pressed="' + (my === k) + '">' +
          LBL[k] + " <small>" + L[k] + "</small></button>";
      }).join("") + "</div>";
    }
    if (showC) {
      h += '<div class="cb" aria-hidden="true">' + ["h", "d", "a"].map(function (k) { return '<i class="' + k + '" style="width:' + (c[k] * 100 / n) + '%"></i>'; }).join("") + "</div>" +
        '<div class="cl">' + L.vis + ": <b>" + pct(c, "h") + "%</b> · <b>" + pct(c, "d") + "%</b> · <b>" + pct(c, "a") + "%</b> (" + n + " " + (n === 1 ? L.tip : L.tips) + ")</div>";
    } else if (open) {
      h += '<div class="cl">' + L.first + "</div>";
    } else {
      h += '<div class="cl">' + (el.hasAttribute("data-loaded") ? L.none : L.closed) + "</div>";
    }
    if (errs[id]) h += '<div class="er">' + errs[id] + "</div>";
    el.innerHTML = h;
  }

  function send(el, k) {
    var id = el.getAttribute("data-id");
    var prev = mine[id];
    mine[id] = k; render(el);
    fetch(API + "/tip", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: Number(id), pick: k, voter: voter() }) })
      .then(function (r) { return r.json().then(function (j) { return [r.ok, j]; }); })
      .then(function (x) {
        if (x[0] && x[1].counts) { counts[id] = x[1].counts; delete errs[id]; store("gsl_tips", mine); }
        else { if (prev) mine[id] = prev; else delete mine[id]; errs[id] = x[1].error === "not_open" ? L.early : x[1].error === "closed" ? L.closed : L.err; }
        document.querySelectorAll('.ctip[data-id="' + id + '"]').forEach(render);
      })
      .catch(function () {
        if (prev) mine[id] = prev; else delete mine[id];
        errs[id] = L.err; document.querySelectorAll('.ctip[data-id="' + id + '"]').forEach(render);
      });
  }

  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest(".ctip button[data-k]");
    if (!b) return;
    e.preventDefault(); e.stopPropagation();
    send(b.closest(".ctip"), b.getAttribute("data-k"));
  }, true);

  function scan() {
    var els = Array.prototype.slice.call(document.querySelectorAll(".ctip[data-id]"));
    if (!els.length) return;
    els.forEach(render);
    var need = els.map(function (e) { return e.getAttribute("data-id"); }).filter(function (id, i, a) { return !(id in counts) && a.indexOf(id) === i; });
    for (var i = 0; i < need.length; i += 100) {
      (function (chunk) {
        fetch(API + "/tips?ids=" + chunk.join(","))
          .then(function (r) { return r.ok ? r.json() : {}; })
          .then(function (d) {
            chunk.forEach(function (id) { counts[id] = d[id] || { h: 0, d: 0, a: 0 }; });
            document.querySelectorAll(".ctip[data-id]").forEach(function (e) {
              if (chunk.indexOf(e.getAttribute("data-id")) >= 0) { e.setAttribute("data-loaded", ""); render(e); }
            });
          }).catch(function () {});
      })(need.slice(i, i + 100));
    }
    // már betöltött számok: azonnal "betöltöttnek" jelöljük
    els.forEach(function (e) { if (e.getAttribute("data-id") in counts) { e.setAttribute("data-loaded", ""); render(e); } });
  }
  window.GSLTips = { scan: scan };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan); else scan();
})();
