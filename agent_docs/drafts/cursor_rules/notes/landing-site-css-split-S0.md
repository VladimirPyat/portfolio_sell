# Draft note — landing-site.mdc CSS policy (S0)

**For human merge into `.cursor/rules/landing-site.mdc`.**

Replace / amend item 1 stack line «plain HTML + one CSS» with:

- Stack: plain HTML + **multiple** CSS files (e.g. `css/base.css`, `css/layout.css`, `css/components.css`, `css/pages/*`) + vanilla JS; no build, no CDN frameworks, no external fonts without user ✅.
- Markup: every visual element addressed via **class** (BEM-like). Avoid inline `style=` and bare tag selectors for layout/brand (reset-only exceptions in `base.css`).

Reason: Stage 0 designer-ready restyle without rewriting content HTML (user ✅ 2026-10-30).
