# IQAMA design system

The visual and interaction system of the IQAMA frontend. Every page of the six
services (Marketplace, Jobs, Lost & Found, Well-being and peer support,
Residence, Events) is built from the tokens and components described here.

* Tokens: [`assets/css/tokens.css`](assets/css/tokens.css)
* Base styles: [`assets/css/base.css`](assets/css/base.css)
* Components: [`assets/css/components.css`](assets/css/components.css) + [`assets/js/ui.js`](assets/js/ui.js)
* Layouts and app shell: [`assets/css/layout.css`](assets/css/layout.css) + [`assets/js/app.js`](assets/js/app.js)

## 1. Foundation and stack decision

The technical specification requires HTML/CSS/JavaScript without a frontend
framework (see `QUESTIONS_AND_DECISIONS.md`, Q1 and D14). The frontend is
therefore vanilla ES modules with no build step, and React was **not**
introduced only to use shadcn/ui.

[shadcn/ui](https://ui.shadcn.com/) is used as the *design language*:

| shadcn/ui concept | IQAMA implementation |
|---|---|
| CSS variable theme (`--background`, `--primary`, `--muted`, `--accent`, `--ring`...) | Same token names in `tokens.css` |
| Component anatomy (`Button` variants, `Card` header/content/footer, `Dialog`, `Sheet`, `DropdownMenu`, `Tabs`, `Badge`, `Alert`, `Skeleton`, `Toast`/Sonner) | Same anatomy as CSS classes + JS builders in `ui.js` |
| Radix accessibility behaviour (focus trap, Escape, roving tab index, `aria-*`) | Re-implemented in `ui.js` (`openDialog`, `openDrawer`, `dropdown`, `tabs`) |
| Lucide icons | [Lucide](https://lucide.dev/) UMD build, pinned (`lucide@0.469.0`) |

Icons are always Lucide, stroke width 1.75, rendered from `<i data-lucide>`
placeholders by `icon(name)`. Never draw custom SVG icons.

**Design read:** a university product, used daily by students and by the
residence administration. Calm, trustworthy, quietly premium. Not a marketing
site: density is moderate, motion is feedback only.

## 2. Principles

1. **One accent.** Residence teal is the only brand color. Status colors carry
   meaning only (success, warning, danger, info) and are never decoration.
2. **Hierarchy through weight and color, not size.** Page titles are the only
   large type; everything else is 14-18px with weight steps.
3. **Cards only when they group something.** Lists of comparable things use
   rows (jobs, tables); browsable things use cards (listings, events).
4. **Every state is designed:** loading (skeleton matching the final shape),
   empty (icon, sentence, next action), error (cause + retry), disabled,
   focus, hover, active, selected.
5. **Mobile first, never shrunk.** Each layout declares its phone form
   explicitly (stacked table rows, 2x3 launcher, bottom-sheet dialogs).
6. **Direction agnostic.** Only logical CSS properties (`inline-start`,
   `block-end`...), so Arabic mirrors without a second stylesheet.
7. **Same identity, different voice per service.** Shared tokens and
   components; each service picks the information architecture that fits it.

## 3. Tokens

Three layers, all CSS custom properties on `:root`:

1. **Primitives** (`--teal-50..950`, `--gray-0..950`): the raw palette.
   Components never reference them.
2. **Semantic** (`--primary`, `--surface`, `--muted-foreground`...): what
   components use.
3. **Component** (`--control`, `--sidebar-width`, `--header-height`...).

### 3.1 Color

Light and dark values are declared together with `light-dark()`. The active
scheme follows the system; `<html data-theme="light|dark">` (theme toggle,
saved in `localStorage` as `iqama.theme`) forces one.

| Token | Role | Light | Dark |
|---|---|---|---|
| `--background` | Page | gray-50 | gray-950 |
| `--foreground` | Body text | near-black teal | off-white |
| `--surface` / `--card` | Cards, inputs, sidebar | gray-0 | gray-900 |
| `--surface-2` | Table heads, hovered rows, nested surfaces | gray-100 | gray-850 |
| `--popover` | Menus, dialogs, drawers, toasts | gray-0 | slightly raised |
| `--muted` | Tab track, secondary button, skeleton | gray-100 | |
| `--muted-foreground` | Secondary text (AA on background and surface) | gray-600 | |
| `--subtle-foreground` | Placeholders, nav section labels | gray-500 | |
| `--border` / `--border-strong` / `--input` | Hairlines / hovered controls / control borders | | |
| `--ring` | Focus ring | teal-500 | |
| `--primary` (+ `-hover`, `-foreground`) | CTAs, active nav, checked controls | teal-700 | teal 52% L |
| `--primary-soft` (+ `-foreground`) | Selected tab, info tiles, avatars | teal-50 | |
| `--secondary` (+ `-hover`, `-foreground`) | Neutral filled buttons | muted | |
| `--accent` (+ `-foreground`) | shadcn meaning: hover/focus background of menu items, ghost buttons | | |
| `--success`, `--warning`, `--danger`, `--info` (+ `-soft`) | Status text/icon and its tinted background | | |
| `--overlay` | Scrim behind dialogs and sheets | | |

Rules: no pure `#000`/`#fff`; shadows use `--shadow-tint` (teal-tinted, not
black); badge and alert text uses the strong status color on the soft one.

### 3.2 Typography

| Token | Size | Use |
|---|---|---|
| `--text-xs` | 12px | Meta, badges, table labels |
| `--text-sm` | 14px | UI text, labels, buttons, descriptions |
| `--text-base` | 16px | Body, card titles in lists, all inputs (avoids iOS zoom) |
| `--text-lg` | 18px | Card and dialog titles |
| `--text-xl` | 20px | Prices, compact stat values |
| `--text-2xl` | 22-26px fluid | Stat values, detail titles |
| `--text-3xl` | 26-34px fluid | Page titles |
| `--text-4xl` | 34-52px fluid | Landing hero only |

* Latin: **Geist** (400-700). Arabic: **IBM Plex Sans Arabic** (400-700). When
  `lang="ar"` the Arabic face leads the stack.
* Weights: `--weight-regular` 400, `--weight-medium` 520, `--weight-semibold`
  600, `--weight-bold` 660.
* Leading: `--leading-tight` 1.15 (headings), `--leading-snug` 1.35,
  `--leading-normal` 1.55 (1.7 in Arabic), `--leading-relaxed` 1.7 (1.85 in
  Arabic, well-being).
* Headings use `--tracking-tight` (-0.015em), set to `0` in Arabic because
  negative tracking breaks letter joining.
* Numbers that compare (prices, counters, references) use tabular figures
  (`.num`).
* User-generated text uses `unicode-bidi: plaintext` so an English title in
  the Arabic UI (and the reverse) keeps its own direction.

### 3.3 Spacing

4px base: `--space-1` 4, `-2` 8, `-3` 12, `-4` 16, `-5` 20, `-6` 24, `-8` 32,
`-10` 40, `-12` 48, `-16` 64. Gutters: 16px on phones, 32px from 768px.
Content max width 76rem; prose max 68ch.

### 3.4 Radius

One documented rule, applied everywhere:

| Token | Value | Used by |
|---|---|---|
| `--radius-sm` | 6px | Tabs inside the track, menu items, small inner parts |
| `--radius` | 8px | Buttons, inputs, selects, icon tiles |
| `--radius-lg` | 12px | Cards, dialogs, menus, alerts, tables, toasts |
| `--radius-xl` | 16px | Open edge of bottom sheets |
| `--radius-full` | pill | Badges, avatars |

### 3.5 Elevation

`--shadow-xs`, `--shadow-sm` (selected tab), `--shadow-md` (hovered card),
`--shadow-lg` (menus, dialogs, drawers, toasts). Resting cards have a border
and no shadow.

### 3.6 Motion

| Token | Value |
|---|---|
| `--duration-fast` | 120ms |
| `--duration` | 160ms (hover, color) |
| `--duration-slow` | 240ms (sheets, drawers; default inside well-being) |
| `--ease-out` | `cubic-bezier(0.16, 1, 0.3, 1)` |
| `--ease-in-out` | `cubic-bezier(0.65, 0, 0.35, 1)` |

Motion is used only for feedback (button press 1px, card lift 1px on hover)
and state change (dialog pop-in, sheet slide, toast entry). Only `transform`
and `opacity` animate. `prefers-reduced-motion: reduce` disables all of it.

### 3.7 Sizes and layers

* Controls: `--control-sm` 36px, `--control` 44px (default, comfortable touch
  target), `--control-lg` 48px.
* Icons: `--icon-sm` 14px, `--icon` 17px, `--icon-lg` 20px.
* Shell: `--sidebar-width` 16.5rem, `--header-height` 3.75rem.
* z-index scale: `--z-header` 20, `--z-dropdown` 30, `--z-sheet` 40,
  `--z-dialog` 50, `--z-toast` 60. No other z-index values.

## 4. Components

All builders are in `ui.js`; user content always goes through `textContent`
(`h()` refuses `html`), which is the XSS protection of the whole UI.

| Component | Builder / class | Variants and notes |
|---|---|---|
| Button | `button(label, {variant, size, iconName, href})`, `.btn` | `default` (primary), `secondary`, `outline`, `ghost`, `danger`; sizes `sm`, default, `lg`; icon-only when `label` is null (needs `aria-label`); `withLoading(btn, fn)` shows a spinner and disables |
| Input, select, textarea | `.input`, `.select`, `.textarea` | 44px, 16px text, hover border, focus ring 3px, `aria-invalid` turns the border red; select chevron sits at the inline end in both directions |
| Search field | `.input-group` | Leading icon |
| Checkbox, radio cards | `.check`, `.choice-group` / `.choice` | Radio cards for 2-4 mutually exclusive options |
| Form | `buildForm(spec, opts)` | Label above, help below, error below help; required check, API errors mapped back to fields, first invalid field focused |
| Card | `.card`, `.card-pad`, `.card-header`, `.card-title`, `.card-desc` | Border, no resting shadow |
| Item card | `.item-card` | Clickable card for grids, focus ring, 1px lift on hover |
| Row list | `.row-list` / `.row-item` + `monogram()` | Dense comparable items (job offers); collapses to 2 rows on phones |
| Badge | `badge(text, tone)`, `statusBadge(enum, value)` | `primary`, `success`, `warning`, `danger`, `info`, `outline`, neutral. One shared status-to-tone map for all services |
| Alert | `alert(tone, title, text, icon)` | `info`, `primary`, `success`, `warning`, `danger`; `role="alert"` for danger |
| Dialog | `openDialog`, `confirmDialog`, `promptDialog` | Focus trap, Escape, focus restored; bottom sheet under 640px with full-width actions |
| Drawer | `openDrawer({title, body, actions})`, `.drawer` | Inline-end side panel (mirrors in RTL); bottom sheet under 640px |
| Sheet | `.sheet` | Inline-start navigation panel on phones and tablets |
| Dropdown menu | `dropdown(trigger, items)`, `menuItem()` | Arrow keys, Escape, outside click |
| Tabs | `tabs(items, current, onSelect)` | ARIA tablist, roving tab index, Left/Right (mirrored in RTL), Home/End; scrolls inside its row on phones; hidden when only one tab |
| Page tabs | `nav.tabs` with `a.tab[aria-current]` | Section navigation (well-being) |
| Breadcrumb | `breadcrumb([[label, href]...])` | Chevron mirrors in RTL |
| Page header | `pageHead(title, lead, actions, {iconName})` | Service mark tile, actions stretch on phones (ghost actions stay compact) |
| Data table | `dataTable(columns, rows, {onRow})` | Table from 768px; under 768px each row becomes a labelled card |
| Pagination | `pagination(data, page, onPage)` | Count always shown, buttons only when there is more than one page |
| Status strip | `statStrip(items)` | Compact counters (residence workload); 2x2 on phones, one row from 640px |
| Toast | `toast(message, tone)` | `success`, `info`, `error`; max 3; timer pauses on hover and focus |
| Skeleton | `skeletonCards(n)`, `skeletonDetail()`, `.skeleton` | Same shape as the content it replaces |
| Empty state | `emptyState({iconName, title, text, action})` | Always says how to fill the list |
| Error state | `errorState(error, retry)` | 404, 503 (service down) and generic variants, with retry |
| Avatar, monogram | `avatar(name)`, `monogram(text, icon)` | Round for people, square for companies and categories |
| Definition list, timeline, chat thread, stat | `dl()`, `.timeline`, `.thread`/`.bubble`, `.stat` | |
| Privacy note, discreet text | `.privacy-note`, `.discreet` | Well-being only |

## 5. Layouts

* **Public:** sticky top bar, landing (split hero, asymmetric service grid),
  auth split screen (brand panel hidden under 1024px).
* **App shell:** sidebar from 1024px; below that a header with a menu button
  that opens the navigation sheet. The header keeps brand, language, theme and
  account on one line down to 320px (labels become icons under 480px).
* **List page:** page header, optional tabs, toolbar (search full row, filters
  two per row on phones, one row from 768px), results, pagination.
* **Detail page:** content + sticky aside from 1024px, stacked below.

Breakpoints (content-driven, mobile first): 480, 560, 640, 768, 1024px.
Verified at 320, 375, 430, 768, 1024 and 1440px in English and Arabic, with
no horizontal overflow on any route.

## 6. Service identities

Same tokens and components; the `<div class="shell" data-service="...">`
attribute lets a service adjust its voice.

| Service | Information architecture | Specific patterns |
|---|---|---|
| Marketplace | Browsable grid, tabs by kind (items, services, mine) | Listing card leads with the price, then title, category, seller row with avatar |
| Jobs | Job board: one offer per row | Company monogram, contract badge and status at the row end; applications table |
| Lost & Found | Card grid split by report type | Inline-start stripe: warning for lost, info for found; category icons; private recovery requests |
| Well-being and peer support | Calm reading layout, resources then conversations | `data-service="wellbeing"`: quieter background, softer borders, relaxed leading, slower motion. Disclaimer on every resource, emergency notice, privacy notes, blurred message previews until hover or focus, **Leave quickly** button that replaces the history entry |
| Residence | Work queue | Compact status strip (admin), table with reference, type, place, status; history timeline on the detail page |
| Events | Calendar-led cards | Date block (month/day), places left, registration state badge |

Well-being specifics are deliberate: the section is used for sensitive
conversations, possibly on shared or watched screens. Nothing in it is loud,
nothing reveals message content at a glance, and leaving does not leave a
trail in the browser history.

## 7. Internationalisation and RTL

* One set of components, two dictionaries (`locales/en.js`, `locales/ar.js`).
  `setLang()` swaps `<html lang dir>` and re-renders; the choice is saved.
* Only logical properties and `inset-inline-*`; physical left/right appear in
  exactly two places, both scoped with `[dir="rtl"]` (select chevron,
  slide-in keyframes).
* Directional Lucide icons (`arrow-left/right`, `chevron-left/right`,
  `arrow-up-right`, `log-out`, `send`) are mirrored with `scaleX(-1)` in RTL;
  symmetric icons are not.
* Tabs arrow keys follow the reading direction.
* Dates, numbers and currency use `Intl` with `ar-DZ` / `en-GB`.

## 8. Accessibility

* WCAG AA contrast for text in both themes, including muted text and
  placeholders.
* Visible focus ring (`--ring`, 2px, offset 2px) on every interactive element;
  inputs use a 3px soft ring.
* Skip link, landmarks (`header`, `nav`, `main`, `aside`), focus moved to
  `main` after navigation.
* Dialogs, drawers and the nav sheet trap focus, close on Escape and restore
  focus.
* Form errors are linked with `aria-describedby`, invalid fields get
  `aria-invalid`, the first invalid field receives focus.
* Live regions for result lists, chat threads and toasts.
* Touch targets 44px by default (36px only for dense secondary controls).
* `prefers-reduced-motion` and `prefers-reduced-transparency` respected.

## 9. Rules for new UI

1. Use a semantic token; never a raw color, size or radius.
2. Reuse a `ui.js` builder before writing markup; add a builder when a pattern
   appears twice.
3. Design loading, empty, error and disabled states with the default state.
4. Write the phone layout first, then add columns with `min-width` queries.
5. Use logical properties only; check the page in Arabic before finishing.
6. One primary button per view; destructive actions use `danger` and a
   confirmation dialog.
7. No decorative gradients, glassmorphism, glows or emoji.
