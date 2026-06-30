---
trigger: always_on
---

# UI/UX & `/unslop` Design System Rules

1. **Direction — Archival Academic Ledger**: Character is `measured, archival, exact`. Warm parchment light theme (`#F7F4EE` / `#FDFBF7` / `#1F1B16`), charcoal dark theme (`#161513` / `#1C1A18` / `#EFE9DE`), single restrained accent **SUSL Crimson** (`#8C1D2C` light / `#D45265` dark).
2. **Typography**:
   - Display/page titles: `Newsreader` (weights 400–500).
   - Interface/body: `Instrument Sans` (weights 400–500–600).
   - Figures/codes/GPAs/ranks: `IBM Plex Mono` with `font-variant-numeric: tabular-nums`.
   - Sentence case everywhere. No uppercase tracked labels. No italic emphasis.
3. **Zero Slop**: No purple/indigo gradients, no gradient text, no glowing shadows, no emoji icons, no exclamation marks in UI copy, no `transition-all`, no `hover:scale` on cards.
4. **Icons**: Use `lucide-react` exclusively (16px or 18px, strokeWidth 1.5).
5. **Modern Web Primitives**:
   - Use native `<dialog>` (`showModal()`) for all modals and confirmations. Never use `alert()` or `confirm()`.
   - Use responsive `@container` tables with sticky headers and accessible labels.
   - Use `<meta name="color-scheme" content="light dark">` + CSS `light-dark()` tokens with FOUC-free persistence.
6. **4px Spacing Grid**: Keep all padding, gaps, and heights on the 4px rhythm. Nested radius = outer radius − padding (min 4px).
