# 0003: No uploads; deterministic pixel avatars and locally generated images

Status: accepted

Avatars are a small JSON config rendered to SVG by the same function on server and client. Share cards, Meat ID cards,
posters and buttons are generated in the browser (canvas/SVG). No upload storage, no image moderation, no EXIF leaks,
no external image hosts.
