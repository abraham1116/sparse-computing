document.querySelectorAll("[data-copy]").forEach(function (btn) {
  btn.addEventListener("click", function () {
    var src = document.getElementById(btn.getAttribute("data-copy"));
    var text = src.innerText.replace(/\n{2,}/g, "\n").trim();
    var done = function (ok) {
      var fr = document.documentElement.lang === "fr";
      btn.textContent = ok ? (fr ? "Copié" : "Copied") : (fr ? "Sélectionnez" : "Select it");
      setTimeout(function () { btn.textContent = fr ? "Copier" : "Copy"; }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    } else { done(false); }
  });
});

(function () {                                  // the docs menu is open on a wide screen and folded on a narrow one
  var d = document.querySelector(".side details");
  if (!d || !window.matchMedia) return;
  var m = window.matchMedia("(max-width:860px)");
  var set = function () { d.open = !m.matches; };
  set();
  if (m.addEventListener) m.addEventListener("change", set);
})();

(function () {                                  // motion: small and once; nothing is hidden unless this script runs and motion is allowed
  if (!window.matchMedia || window.matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  var root = document.documentElement;
  var each = function (sel, fn) { Array.prototype.forEach.call(document.querySelectorAll(sel), fn); };
  var index = function (sel, step) { each(sel, function (el, i) { el.style.setProperty("--i", Math.min(i, step || 6)); }); };
  index(".hero-c>*", 6); index(".rc-row", 6); index(".heat i", 96);
  var targets = ".see .shotframe,.see .shot-note,.strip>div,.doors>*,.kitcol,.limits>*,.paths a,section .wrap>h2,section .wrap>.eyebrow";
  var els = document.querySelectorAll(targets);
  if (!("IntersectionObserver" in window) || !els.length) return;
  each(".strip,.doors,.kit,.limits,.paths", function (g) {
    Array.prototype.forEach.call(g.children, function (c, i) { c.style.setProperty("--i", Math.min(i, 5)); });
  });
  var io = new IntersectionObserver(function (items) {
    items.forEach(function (it) { if (it.isIntersecting) { it.target.classList.add("in"); io.unobserve(it.target); } });
  }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
  root.classList.add("motion");
  Array.prototype.forEach.call(els, function (el) { el.classList.add("rv"); io.observe(el); });
})();

(function () {                                  // light or dark theme: the choice is kept on this browser only
  var b = document.getElementById("theme");
  if (!b) return;
  var root = document.documentElement;
  var dark = function () {
    var t = root.dataset.theme;
    return t ? t === "dark" : !!(window.matchMedia && window.matchMedia("(prefers-color-scheme:dark)").matches);
  };
  b.addEventListener("click", function () {
    var next = dark() ? "light" : "dark";
    root.dataset.theme = next;
    try { localStorage.setItem("sparse-theme", next); } catch (e) {}
  });
})();

(function () {                                  // the product window: shows its loading state once, then the real values
  var w = document.getElementById("win");
  if (!w) return;
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion:reduce)").matches;
  if (calm) { w.classList.remove("loading"); return; }
  setTimeout(function () { w.classList.remove("loading"); }, 1300);
})();

(function () {                                  // the toolbox terminal: types the command, then prints the real output
  var out = document.getElementById("lab-out"), data = document.getElementById("lab-data");
  if (!out || !data) return;
  var demos = JSON.parse(data.textContent), tabs = document.querySelectorAll(".lab-tabs button");
  var calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion:reduce)").matches;
  var run = 0;
  var esc = function (s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;"); };
  var show = function (i, animate) {
    var d = demos[i], id = ++run;
    Array.prototype.forEach.call(tabs, function (t, n) { t.setAttribute("aria-selected", n === i ? "true" : "false"); });
    var lines = d.out.split("\n"), prompt = '<span class="p">$ </span>';
    if (!animate || calm) { out.innerHTML = prompt + esc(d.cmd) + "\n" + esc(d.out); return; }
    var typed = 0;
    (function type() {
      if (id !== run) return;
      out.innerHTML = prompt + esc(d.cmd.slice(0, typed)) + '<span class="cur"></span>';
      if (typed < d.cmd.length) { typed += 1; setTimeout(type, 22); return; }
      var shown = 0;
      (function print() {
        if (id !== run) return;
        shown += 1;
        out.innerHTML = prompt + esc(d.cmd) + "\n" + esc(lines.slice(0, shown).join("\n")) + (shown < lines.length ? '<span class="cur"></span>' : "");
        if (shown < lines.length) setTimeout(print, 70);
      })();
    })();
  };
  Array.prototype.forEach.call(tabs, function (t, n) { t.addEventListener("click", function () { show(n, true); }); });
  if ("IntersectionObserver" in window && !calm) {          // play the first demo once, when it comes into view
    var io = new IntersectionObserver(function (items) {
      if (items[0].isIntersecting) { io.disconnect(); show(0, true); }
    }, { threshold: 0.4 });
    io.observe(document.getElementById("lab"));
  }
})();

(function () {                                  // the download page: point out the visitor's own system (a guess from the browser; it cannot tell the Mac chip, so both Mac rows light up)
  var tag = document.getElementById("dl-os"), cfg = document.getElementById("dl-i18n");
  if (!tag || !cfg) return;
  var c = JSON.parse(cfg.textContent), ua = navigator.userAgent || "", pf = (navigator.platform || "");
  var os = /Win/i.test(pf + ua) ? "win" : /Linux|X11/i.test(pf + ua) && !/Android/i.test(ua) ? "lin" : /Mac/i.test(pf + ua) ? "mac" : "";
  if (!os) return;
  tag.textContent = c.detected.replace("{os}", c.names[os] || os);
  tag.hidden = false;
  Array.prototype.forEach.call(document.querySelectorAll(".dl-table tr[data-os]"), function (r) {
    var k = r.getAttribute("data-os");
    if (k === os || (os === "mac" && k === "macmi")) r.classList.add("me");
  });
})();

(function () {                                  // docs search: press Cmd or Ctrl + K (or "/"), type, arrow keys, Enter
  var raw = document.getElementById("docs-index");
  if (!raw) return;
  var items = JSON.parse(raw.textContent), fr = document.documentElement.lang === "fr";
  if (raw.dataset.src && window.fetch) {                // the full index (titles and page text) loads once, in the background
    fetch(raw.dataset.src).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) { if (j) items = j; }, function () {});
  }
  var modal = document.createElement("div");
  modal.className = "sm"; modal.hidden = true;
  modal.innerHTML = '<div role="dialog" aria-modal="true" aria-label="' + (fr ? "Rechercher" : "Search") + '"><input type="search" placeholder="' + (fr ? "Rechercher dans la documentation" : "Search the documentation") + '" aria-label="' + (fr ? "Rechercher" : "Search") + '"><ul></ul></div>';
  document.body.appendChild(modal);
  var input = modal.querySelector("input"), list = modal.querySelector("ul"), sel = 0, shown = [];
  var norm = function (s) { return s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); };
  var render = function () {
    var q = norm(input.value.trim());
    shown = items.filter(function (it) { return !q || norm(it.t + " " + it.g + " " + (it.k || "")).indexOf(q) !== -1; });
    if (q) shown.sort(function (a, b) { return (norm(a.t).indexOf(q) === -1) - (norm(b.t).indexOf(q) === -1); });   // title matches first
    sel = 0;
    list.innerHTML = shown.length ? shown.map(function (it, i) {
      return '<li><a href="' + it.h + '"' + (i === 0 ? ' class="on"' : "") + '>' + it.t.replace(/</g, "&lt;") + '<span>' + it.g.replace(/</g, "&lt;") + '</span></a></li>';
    }).join("") : '<li class="none">' + (fr ? "Aucune page ne correspond." : "No page matches.") + "</li>";
  };
  var mark = function () {
    Array.prototype.forEach.call(list.querySelectorAll("a"), function (a, i) { a.classList.toggle("on", i === sel); });
    var on = list.querySelector("a.on"); if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest" });
  };
  var open = function () { modal.hidden = false; input.value = ""; render(); input.focus(); };
  var close = function () { modal.hidden = true; };
  document.addEventListener("keydown", function (e) {
    var typing = /INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || "");
    if ((e.key === "k" || e.key === "K") && (e.metaKey || e.ctrlKey)) { e.preventDefault(); modal.hidden ? open() : close(); return; }
    if (e.key === "/" && !typing && modal.hidden) { e.preventDefault(); open(); return; }
    if (modal.hidden) return;
    if (e.key === "Escape") close();
    else if (e.key === "ArrowDown") { e.preventDefault(); sel = Math.min(sel + 1, shown.length - 1); mark(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); sel = Math.max(sel - 1, 0); mark(); }
    else if (e.key === "Enter" && shown[sel]) { location.href = shown[sel].h; }
  });
  input.addEventListener("input", render);
  modal.addEventListener("click", function (e) { if (e.target === modal) close(); });
  var b = document.getElementById("sbtn"); if (b) b.addEventListener("click", open);
  if (!/Mac|iPhone|iPad/.test(navigator.platform || "")) { var k = b && b.querySelector("kbd"); if (k) k.textContent = "Ctrl K"; }
})();

(function () {
  var tabs = document.querySelector(".ostabs"); if (!tabs) return;
  var ua = navigator.userAgent, def = /Windows/.test(ua) ? "win" : /Mac/.test(ua) ? "mac" : "lin";
  function show(os) {
    tabs.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-selected", String(b.dataset.os === os)); });
    document.querySelectorAll(".ospanel").forEach(function (p) { p.hidden = p.dataset.os !== os; });
  }
  tabs.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) show(b.dataset.os); });
  show(def);
})();
