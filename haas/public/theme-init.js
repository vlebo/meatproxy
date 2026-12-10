// Shared with Starlight docs: same key, same attribute. A blocking external file (not inline) so the page's
// hash-based CSP allows it, and still runs before first paint to avoid a theme flash.
(() => {
  let t = null;
  try {
    t = localStorage.getItem('starlight-theme');
  } catch {}
  document.documentElement.dataset.theme =
    t === 'dark' || t === 'light' ? t : matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
})();
