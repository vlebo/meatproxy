// Apply theme before paint. Stored preference wins for anonymous visitors; members get their saved theme from the
// server (data-member), so an old local choice must not override their 'system'. Loaded from Base.astro <head>.
(function () {
  var d = document.documentElement, t;
  try { t = localStorage.getItem('mp-theme'); } catch { return; } // storage blocked: server defaults stand
  if (d.dataset.member === undefined && (!d.dataset.theme || d.dataset.theme === 'system')) d.dataset.theme = t || 'system';
  if (localStorage.getItem('mp-crt') === 'on') d.dataset.crt = 'on';
  var a = localStorage.getItem('mp-accent'); if (a) d.dataset.accent = a;
})();
