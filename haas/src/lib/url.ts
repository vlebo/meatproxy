/** Base path without trailing slash: '' for a root deployment, '/haas' under BASE_PATH=/haas. */
export const BASE = import.meta.env.BASE_URL.replace(/\/$/, '');

/** Prefixes an absolute in-app path with the base path. External URLs and anchors pass through. */
export const url = (path: string): string => (path.startsWith('/') && !path.startsWith('//') ? BASE + path : path);
