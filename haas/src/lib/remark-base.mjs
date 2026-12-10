// Rewrites absolute in-site links (/docs/..., /console) and API URLs in markdown/MDX to include the base path,
// so the docs work unchanged under BASE_PATH=/haas. No-op for a root deployment.
export function remarkBase({ base, site }) {
  const b = base.replace(/\/$/, '');
  if (!b) return () => {};
  const origin = site.replace(/\/$/, '');
  const fix = (u) => (typeof u === 'string' && u.startsWith('/') && !u.startsWith('//') && !u.startsWith(b + '/') ? b + u : u);
  // "https://meatproxy.space/api/v1..." -> "<site><base>/api/v1...", and bare "/api/v1" -> "<base>/api/v1"
  const api = (s) =>
    s.replaceAll('https://meatproxy.space/api/v1', `${origin}${b}/api/v1`).replace(/(^|[\s`"'(=])\/api\/v1/g, `$1${b}/api/v1`);

  const walk = (node) => {
    if (node.type === 'link' || node.type === 'image' || node.type === 'definition') node.url = fix(node.url);
    if (node.type === 'code' || node.type === 'inlineCode' || node.type === 'text') node.value = api(node.value);
    if ((node.type === 'mdxJsxFlowElement' || node.type === 'mdxJsxTextElement') && node.attributes)
      for (const a of node.attributes)
        if (a.type === 'mdxJsxAttribute' && (a.name === 'href' || a.name === 'src')) a.value = fix(a.value);
    if (node.children) node.children.forEach(walk);
  };
  return () => (tree) => walk(tree);
}
