# 0002: Plain CSS design tokens instead of Tailwind in frontend/

Status: accepted

The design system here is a small set of tokens and components (`src/styles/global.css`:
panels, buttons, tags, terminal, forms) whose look *is* the product. Writing it as ~300 lines of CSS with custom
properties was smaller and clearer than utility classes plus config, and keeps Day/Night/CRT themes as token swaps.
Tailwind can be added later without conflict.
