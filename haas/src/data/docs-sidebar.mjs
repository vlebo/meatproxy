// Docs sidebar. Order inside each group comes from `sidebar.order` in each page's frontmatter.
const group = (label, dir) => ({ label, items: [{ autogenerate: { directory: `docs/${dir}` } }] });

export const docsSidebar = [
  { label: 'Overview', link: '/docs/' },
  group('Getting Started', 'getting-started'),
  group('Human Compute', 'human-compute'),
  group('Networking', 'networking'),
  group('Clusters', 'clusters'),
  group('Developer Tools', 'developer-tools'),
  group('Operations', 'operations'),
  group('Security', 'security'),
  group('Reference', 'reference'),
];
