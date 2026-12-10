import type { APIRoute } from 'astro';
export const prerender = true;
const body = `/* TEAM */
Network Operator: one sysadmin, on call
Contributors: see the project's contributor list
Location: Earth (approximately)

/* THANKS */
Everyone who ever made a personal homepage, signed a guestbook, ran a forum, kept a webring alive
or answered a stranger's question at 3am.

/* SITE */
Established: approximately 300,000 BC
Architecture: Carbon64
Firmware: still in beta
Standards: HTML, CSS, a little JavaScript, RSS
Components: Astro, Vue, FastAPI, PostgreSQL, Caddy
Fonts: Space Grotesk, IBM Plex Mono, IBM Plex Sans, Silkscreen (all self-hosted)
GPUs required: 0

/* NOTE */
Robots are welcome. Humans are the point.
`;
export const GET: APIRoute = () => new Response(body, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
