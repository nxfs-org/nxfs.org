/* Christmas dress until 6 January 2027: lights, a hat and a little snow.
   No dependencies, no network requests; no snow for reduced motion. */
(function () {
  "use strict";
  if (Date.now() >= Date.UTC(2027, 0, 6, 18, 30)) return;   // 7 January in India
  document.documentElement.classList.add("xmas");
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  var cv = document.createElement("canvas");
  cv.className = "xmas-snow";
  cv.setAttribute("aria-hidden", "true");
  document.body.appendChild(cv);
  var g = cv.getContext("2d"), w = 0, h = 0, flakes = [], last = 0;
  function flake(anywhere) {
    var z = Math.random();
    return { x: Math.random() * w, y: anywhere ? Math.random() * h : -6,
             s: 1.5 + 2.5 * z, v: 12 + 26 * z, a: 0.18 + 0.4 * z, p: Math.random() * 6.3 };
  }
  function size() {
    var r = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth; h = window.innerHeight;
    cv.width = w * r; cv.height = h * r;
    g.setTransform(r, 0, 0, r, 0, 0);
    var n = Math.min(70, Math.round(w * h / 16000));
    while (flakes.length < n) flakes.push(flake(true));
    flakes.length = n;
  }
  function draw(ts) {
    var dt = Math.min(0.05, (ts - last) / 1000 || 0);
    last = ts;
    g.clearRect(0, 0, w, h);
    g.fillStyle = "#dceaff";
    for (var i = 0; i < flakes.length; i++) {
      var f = flakes[i];
      f.y += f.v * dt;
      if (f.y > h + 6) f = flakes[i] = flake(false);
      g.globalAlpha = f.a;                                    // square, like blocks
      g.fillRect(f.x + Math.sin(ts / 1800 + f.p) * 10, f.y, f.s, f.s);
    }
    requestAnimationFrame(draw);                              // pauses in a hidden tab
  }
  window.addEventListener("resize", size);
  size();
  requestAnimationFrame(draw);
})();
