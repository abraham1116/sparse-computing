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
  index(".lp-hero .hl>*", 6); index(".rc-row", 6); index(".heat i", 96);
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
