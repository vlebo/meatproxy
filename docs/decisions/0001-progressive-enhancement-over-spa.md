# 0001: Server-rendered pages + one enhancement script; Vue only for real interactivity

Status: accepted

Community pages are Astro SSR calling FastAPI server-side. Writes use plain `<form data-api=…>` markup submitted as
JSON by `src/lib/enhance.ts` (CSRF header included). Vue islands are reserved for MeatLab tools, the avatar builder and
ID cards. Result: content is readable without JS, very little JS ships on most pages, and there is one place to audit
how the browser talks to the API.
