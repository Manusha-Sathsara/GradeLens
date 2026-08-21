# Unslop Design System — GradeLens v2.0

GradeLens v2.0 strictly adheres to the `/unslop` design philosophy, rejecting AI-generated UI clichés (purple gradients, glowing blobs, uppercase tracked labels, emoji icons) in favor of an authentic **Archival Academic Ledger** aesthetic.

---

## 🏛️ 5-Line Archival Academic Ledger Direction

1. **Character**: Measured, archival, exact.
2. **Color Palette**: Warm parchment light theme (`#F7F4EE` background, `#1F1B16` text) and charcoal dark theme (`#161513` background, `#EFE9DE` text).
3. **Accent**: Single restrained **SUSL Crimson** (`#8C1D2C` light / `#D45265` dark).
4. **Typography**: Display serif (`Newsreader`), clean body (`Instrument Sans`), and tabular figures (`IBM Plex Mono` with `font-variant-numeric: tabular-nums`).
5. **No Slop**: Zero purple/indigo gradients, zero glowing shadows, zero emoji labels, zero exclamation marks in UI copy.

---

## 🎨 Color Tokens & Tailwind Configuration

| Token | Light Theme | Dark Theme | Purpose |
| :--- | :--- | :--- | :--- |
| `background` | `#F7F4EE` | `#161513` | Page canvas background |
| `surface` | `#FDFBF7` | `#1C1A18` | Cards, tables, modals |
| `text-primary` | `#1F1B16` | `#EFE9DE` | Primary headings & body text |
| `text-muted` | `#6B6358` | `#A39B8E` | Captions, secondary labels |
| `accent` | `#8C1D2C` | `#D45265` | SUSL Crimson brand & interactive accents |
| `border` | `#E2DBD0` | `#2D2A26` | Subtle structural borders |

---

## 🔠 Typography Hierarchy

- **Page Titles & Headers**: `Newsreader` (weights 400–500), elegant serif lending an authoritative academic feel.
- **Interface & Body Text**: `Instrument Sans` (weights 400–500–600), clean, legible sans-serif.
- **Figures, GPAs, Ranks, Codes**: `IBM Plex Mono` with tabular numeric alignment (`font-variant-numeric: tabular-nums`) for precise table comparisons.

---

## 🧩 Modern Web Guidance Primitives

- **Native Dialogs**: Use HTML `<dialog>` (`showModal()`) for all modals and confirmations. Never use `alert()` or `confirm()`.
- **Responsive Tables**: Container queries (`@container`) with sticky headers and accessible column labels.
- **Icons**: `lucide-react` exclusively (16px or 18px, `strokeWidth={1.5}`).
- **Spacing Grid**: Strict 4px rhythm for all padding, margins, and gaps.

---
*GradeLens v2.0 — Unslop Design System Documentation*
