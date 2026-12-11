# UI/UX Design Report

- **Design System**: `frontend/css/` (`tokens.css`, `light.css`, `dark.css`, `base.css`, `typography.css`, `components.css`, `layouts.css`, `animations.css`, `responsive.css`).
- **Brand & Tokens**: Cobalt primary (`#1558C9` light / `#3B82F6` dark), clinical light & high-contrast charcoal dark surfaces, tabular numerals, pure SVG icons (`frontend/js/utils/icons.js`), zero emojis, `prefers-reduced-motion` support.
- **Zero Unsafe DOM**: `frontend/js/utils/dom.js` builds nodes with `document.createElement` and `.textContent`.
- **Dashboards**: Full Investor workspace (10 views) and Admin workspace (4 views) navigated via History API without full-page reloads.
