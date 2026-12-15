// Shared UI kit: every page builds its DOM through these helpers so the six
// services share one look and one behaviour. All user content goes through
// textContent (never innerHTML), which prevents XSS from API data.
import { t, formatDate, formatDateTime, formatMoney } from "./i18n.js";

/* ------------------------------------------------------------ DOM builder */
// Pages compose optional children with `cond ? node : null`. Native append()
// would print "null"/"false", so empty values are dropped everywhere.
const nativeAppend = Element.prototype.append;
Element.prototype.append = function appendDefined(...nodes) {
  return nativeAppend.apply(this, nodes.flat(Infinity).filter((n) => n !== null && n !== undefined && n !== false));
};

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === false || value === null || value === undefined) continue;
    if (key === "class") el.className = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key.startsWith("on") && typeof value === "function") el.addEventListener(key.slice(2).toLowerCase(), value);
    else if (key === "html") throw new Error("raw HTML is not allowed");
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, value);
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

export function icon(name, attrs = {}) {
  return h("i", { "data-lucide": name, "aria-hidden": "true", ...attrs });
}

// Lucide renders <i data-lucide> placeholders; a MutationObserver keeps every new node covered.
let iconFrame = null;
export function startIconObserver() {
  const run = () => {
    iconFrame = null;
    if (window.lucide) window.lucide.createIcons({ attrs: { "stroke-width": 1.75 } });
  };
  new MutationObserver(() => {
    if (!iconFrame) iconFrame = requestAnimationFrame(run);
  }).observe(document.body, { childList: true, subtree: true });
  run();
}

export function clear(el) {
  while (el.firstChild) el.firstChild.remove();
  return el;
}

/* ------------------------------------------------------------ primitives */
export function button(label, { variant = "", size = "", iconName, type = "button", onClick, href, ...rest } = {}) {
  const cls = ["btn", variant && `btn-${variant}`, size && `btn-${size}`, !label && "btn-icon"].filter(Boolean).join(" ");
  const content = [iconName && icon(iconName), label && h("span", {}, label)];
  if (href) return h("a", { class: cls, href, ...rest }, content);
  return h("button", { class: cls, type, onClick, ...rest }, content);
}

export async function withLoading(btn, fn) {
  btn.dataset.loading = "true";
  btn.disabled = true;
  try {
    return await fn();
  } finally {
    btn.dataset.loading = "false";
    btn.disabled = false;
  }
}

const TONE = {
  // status value -> badge tone (shared semantics across services)
  ACTIVE: "success", OPEN: "success", PUBLISHED: "success", REGISTERED: "success", ACCEPTED: "success",
  RESOLVED: "success", UP: "success",
  PENDING_REVIEW: "warning", PENDING: "warning", IN_PROGRESS: "info", ASSIGNED: "info", SUBMITTED: "info",
  REVIEWED: "info", NEW: "primary", DRAFT: "outline",
  CLOSED: "", ARCHIVED: "", WITHDRAWN: "", CANCELLED: "danger", REJECTED: "danger", DECLINED: "danger",
  HIDDEN: "danger", DOWN: "danger",
};

export function statusBadge(enumName, value) {
  if (!value) return null;
  const tone = TONE[value] ?? "";
  return h("span", { class: `badge ${tone ? "badge-" + tone : ""}` }, t(`enum.${enumName}.${value}`));
}

export function badge(text, tone = "", iconName) {
  return h("span", { class: `badge ${tone ? "badge-" + tone : ""}` }, iconName && icon(iconName), text);
}

export function alert(tone, title, text, iconName = "info") {
  return h("div", { class: `alert alert-${tone}`, role: tone === "danger" ? "alert" : "status" },
    icon(iconName), h("div", {}, title && h("strong", {}, title), text && h("span", {}, text)));
}

export function emptyState({ iconName = "inbox", title, text, action }) {
  return h("div", { class: "empty" },
    h("div", { class: "empty-icon" }, icon(iconName)),
    h("h3", {}, title), text && h("p", {}, text), action);
}

export function errorState(error, retry) {
  if (error?.status === 404) {
    return h("div", { class: "empty" }, h("div", { class: "empty-icon" }, icon("file-question")),
      h("h3", {}, t("errors.notFoundTitle")), h("p", {}, error.message && error.message !== t("errors.generic") ? error.message : t("errors.notFound")),
      button(t("common.back"), { variant: "outline", iconName: "arrow-left", onClick: () => history.back() }));
  }
  return h("div", { class: "empty" },
    h("div", { class: "empty-icon" }, icon(error?.status === 503 ? "cloud-off" : "triangle-alert")),
    h("h3", {}, error?.status === 503 ? t("errors.unavailableTitle") : t("errors.genericTitle")),
    h("p", {}, error?.message || t("errors.generic")),
    retry && button(t("common.retry"), { variant: "outline", iconName: "rotate-cw", onClick: retry }));
}

export function skeletonCards(count = 6) {
  return h("div", { class: "grid-cards", "aria-busy": "true", "aria-label": t("common.loading") },
    Array.from({ length: count }, () => h("div", { class: "card card-pad stack" },
      h("div", { class: "skeleton skeleton-title" }),
      h("div", { class: "skeleton skeleton-line" }),
      h("div", { class: "skeleton skeleton-line", style: "inline-size:70%" }))));
}

export function skeletonDetail() {
  return h("div", { class: "stack", "aria-busy": "true" },
    h("div", { class: "skeleton", style: "block-size:2rem;inline-size:50%" }),
    h("div", { class: "skeleton skeleton-line" }), h("div", { class: "skeleton skeleton-line" }),
    h("div", { class: "skeleton skeleton-line", style: "inline-size:60%" }));
}

export function pageHead(title, description, actions = [], { iconName } = {}) {
  return h("header", { class: "page-head" },
    h("div", {}, h("div", { class: "page-title" }, iconName && h("span", { class: "service-mark", "aria-hidden": "true" }, icon(iconName)),
      h("h1", {}, title)), description && h("p", {}, description)),
    actions.length ? h("div", { class: "actions" }, actions) : null);
}

/** Compact counters. items: [{label, value, iconName, pressed, onClick}] */
export function statStrip(items, ariaLabel) {
  return h("div", { class: "stat-strip", role: ariaLabel ? "group" : null, "aria-label": ariaLabel }, items.map((it) =>
    h(it.onClick ? "button" : "div", { type: it.onClick ? "button" : null, onClick: it.onClick,
      "aria-pressed": it.onClick ? String(Boolean(it.pressed)) : null },
    h("span", { class: "k" }, it.iconName && icon(it.iconName), it.label), h("span", { class: "v" }, String(it.value)))));
}

/** Square tile with initials (company, seller) or a glyph. */
export function monogram(text = "", iconName) {
  const initials = text.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  return h("span", { class: "monogram", "aria-hidden": "true" }, iconName ? icon(iconName) : initials || "?");
}

export function breadcrumb(items) {
  const nodes = [];
  items.forEach(([label, href], i) => {
    if (i) nodes.push(icon("chevron-right"));
    nodes.push(href ? h("a", { href }, label) : h("span", { "aria-current": "page" }, label));
  });
  return h("nav", { class: "breadcrumb", "aria-label": t("common.breadcrumb") }, nodes);
}

export function meta(iconName, text) {
  return text ? h("span", {}, icon(iconName), text) : null;
}

export function dl(pairs) {
  return h("dl", { class: "dl" }, pairs.filter(([, v]) => v !== null && v !== undefined && v !== "")
    .map(([k, v]) => h("div", {}, h("dt", {}, k), h("dd", {}, v))));
}

export function avatar(name = "") {
  const initials = name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]).join("").toUpperCase();
  return h("span", { class: "avatar", "aria-hidden": "true" }, initials || "?");
}

export { formatDate, formatDateTime, formatMoney };

/* ------------------------------------------------------------ toast */
let toaster;
export function toast(message, tone = "success") {
  if (!toaster) {
    toaster = h("div", { class: "toaster", role: "region", "aria-live": "polite", "aria-label": t("common.notifications") });
    document.body.append(toaster);
  }
  const iconName = { success: "circle-check", error: "circle-x", info: "info" }[tone] || "info";
  const el = h("div", { class: `toast toast-${tone}`, role: tone === "error" ? "alert" : null }, icon(iconName), h("div", {}, message),
    h("button", { type: "button", "aria-label": t("common.close"), onClick: () => el.remove() }, icon("x")));
  toaster.append(el);
  while (toaster.children.length > 3) toaster.firstElementChild.remove();
  // The timer pauses while the pointer or focus is on the toast (WCAG 2.2.1).
  let timer;
  const arm = () => { timer = setTimeout(() => el.remove(), tone === "error" ? 7000 : 4000); };
  const hold = () => clearTimeout(timer);
  el.addEventListener("mouseenter", hold);
  el.addEventListener("mouseleave", arm);
  el.addEventListener("focusin", hold);
  el.addEventListener("focusout", arm);
  arm();
}

/* ------------------------------------------------------------ dialog */
export function openDialog({ title, description, body, actions = [], onClose, size }) {
  const previous = document.activeElement;
  const titleId = `dlg-${Math.random().toString(36).slice(2)}`;
  const dialog = h("div", { class: "dialog", role: "dialog", "aria-modal": "true", "aria-labelledby": titleId,
    style: size ? `inline-size:min(${size},100%)` : null },
  h("div", { class: "dialog-header" }, h("h2", { class: "dialog-title", id: titleId }, title),
    description && h("p", { class: "card-desc" }, description)),
  body && h("div", { class: "dialog-body" }, body),
  actions.length ? h("div", { class: "dialog-footer" }, actions) : null);
  const overlay = h("div", { class: "overlay" }, dialog);
  const close = () => {
    overlay.remove();
    document.removeEventListener("keydown", onKey);
    document.body.style.overflow = "";
    previous?.focus?.();
    onClose?.();
  };
  const onKey = (e) => {
    if (e.key === "Escape") close();
    if (e.key === "Tab") trapFocus(e, dialog);
  };
  overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
  document.addEventListener("keydown", onKey);
  document.body.style.overflow = "hidden";
  document.body.append(overlay);
  requestAnimationFrame(() => (dialog.querySelector("input,select,textarea,button.btn:not(.btn-ghost)") || dialog).focus?.());
  return { close, dialog };
}

/* ------------------------------------------------------------ drawer */
/** Side panel from the inline-end edge (bottom sheet on phones). */
export function openDrawer({ title, description, body, actions = [], onClose }) {
  const previous = document.activeElement;
  const titleId = `drw-${Math.random().toString(36).slice(2)}`;
  const drawer = h("div", { class: "drawer", role: "dialog", "aria-modal": "true", "aria-labelledby": titleId },
    h("div", { class: "drawer-header" },
      h("div", { class: "stack", style: "gap:var(--space-1)" }, h("h2", { class: "dialog-title", id: titleId }, title),
        description && h("p", { class: "card-desc" }, description)),
      button(null, { variant: "ghost", size: "sm", iconName: "x", "aria-label": t("common.close"), onClick: () => close() })),
    h("div", { class: "drawer-body" }, body),
    actions.length ? h("div", { class: "drawer-footer" }, actions) : null);
  const overlay = h("div", { class: "overlay drawer-overlay" }, drawer);
  const onKey = (e) => {
    if (e.key === "Escape") close();
    if (e.key === "Tab") trapFocus(e, drawer);
  };
  function close() {
    overlay.remove();
    document.removeEventListener("keydown", onKey);
    document.body.style.overflow = "";
    previous?.focus?.();
    onClose?.();
  }
  overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
  document.addEventListener("keydown", onKey);
  document.body.style.overflow = "hidden";
  document.body.append(overlay);
  requestAnimationFrame(() => (drawer.querySelector(".drawer-body input,.drawer-body select,.drawer-body textarea,.drawer-body a,.drawer-body button") || drawer.querySelector("button"))?.focus());
  return { close, drawer };
}

function trapFocus(e, root) {
  const focusables = [...root.querySelectorAll("a[href],button:not([disabled]),input,select,textarea,[tabindex]:not([tabindex='-1'])")];
  if (!focusables.length) return;
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  if (e.shiftKey && document.activeElement === first) { last.focus(); e.preventDefault(); }
  else if (!e.shiftKey && document.activeElement === last) { first.focus(); e.preventDefault(); }
}

export function confirmDialog({ title, text, confirmLabel, danger = false }) {
  return new Promise((resolve) => {
    let settled = false;
    const done = (value) => { if (!settled) { settled = true; resolve(value); } };
    const dlg = openDialog({
      title, description: text, onClose: () => done(false),
      actions: [
        button(t("common.cancel"), { variant: "outline", onClick: () => dlg.close() }),
        button(confirmLabel || t("common.confirm"), { variant: danger ? "danger" : "", onClick: () => { done(true); dlg.close(); } }),
      ],
    });
  });
}

/** Dialog with a single text area (reason / note / comment). Resolves with the text or null. */
export function promptDialog({ title, text, label, required = false, confirmLabel, danger = false }) {
  return new Promise((resolve) => {
    let settled = false;
    const area = h("textarea", { class: "textarea", id: "prompt-text", rows: 3 });
    const err = h("p", { class: "error-text", hidden: true }, t("forms.required"));
    const dlg = openDialog({
      title, description: text,
      onClose: () => { if (!settled) resolve(null); },
      body: h("div", { class: "field" }, h("label", { class: "label", for: "prompt-text" }, label,
        required && h("span", { class: "req" }, "*")), area, err),
      actions: [
        button(t("common.cancel"), { variant: "outline", onClick: () => dlg.close() }),
        button(confirmLabel || t("common.confirm"), {
          variant: danger ? "danger" : "",
          onClick: () => {
            const value = area.value.trim();
            if (required && !value) { err.hidden = false; area.setAttribute("aria-invalid", "true"); area.focus(); return; }
            settled = true; resolve(value); dlg.close();
          },
        }),
      ],
    });
  });
}

/* ------------------------------------------------------------ dropdown */
export function dropdown(trigger, items) {
  const panel = h("div", { class: "menu-panel", role: "menu", hidden: true }, items);
  const wrap = h("div", { class: "menu" }, trigger, panel);
  trigger.setAttribute("aria-haspopup", "menu");
  trigger.setAttribute("aria-expanded", "false");
  const close = () => { panel.hidden = true; trigger.setAttribute("aria-expanded", "false"); };
  trigger.addEventListener("click", (e) => {
    e.stopPropagation();
    const open = panel.hidden;
    panel.hidden = !open;
    trigger.setAttribute("aria-expanded", String(open));
    if (open) panel.querySelector(".menu-item")?.focus();
  });
  panel.addEventListener("click", () => close());
  document.addEventListener("click", (e) => { if (!wrap.contains(e.target)) close(); });
  wrap.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { close(); trigger.focus(); }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      const list = [...panel.querySelectorAll(".menu-item")];
      const i = list.indexOf(document.activeElement);
      list[(i + (e.key === "ArrowDown" ? 1 : -1) + list.length) % list.length]?.focus();
      e.preventDefault();
    }
  });
  return wrap;
}

export function menuItem(label, iconName, onClick, href) {
  return href
    ? h("a", { class: "menu-item", role: "menuitem", href }, icon(iconName), label)
    : h("button", { class: "menu-item", role: "menuitem", type: "button", onClick }, icon(iconName), label);
}

/* ------------------------------------------------------------ tabs */
// WAI-ARIA tabs: one tab stop (roving tabindex), arrows move and select,
// Home/End jump. Arrow direction follows the reading direction in RTL.
export function tabs(items, current, onSelect) {
  const list = h("div", { class: "tabs", role: "tablist" }, items.map(([value, label, count]) =>
    h("button", { class: "tab", role: "tab", type: "button", "aria-selected": String(value === current),
      tabindex: value === current ? "0" : "-1", dataset: { value },
      onClick: () => onSelect(value) }, label, count !== undefined && count !== null ? h("span", { class: "count num" }, count) : null)));
  if (!items.some(([value]) => value === current)) list.querySelector(".tab")?.setAttribute("tabindex", "0");
  list.addEventListener("keydown", (e) => {
    const all = [...list.querySelectorAll(".tab")];
    const i = all.indexOf(document.activeElement);
    if (i < 0) return;
    const rtl = getComputedStyle(list).direction === "rtl";
    const step = { ArrowRight: rtl ? -1 : 1, ArrowLeft: rtl ? 1 : -1 }[e.key];
    let next = null;
    if (step) next = all[(i + step + all.length) % all.length];
    else if (e.key === "Home") next = all[0];
    else if (e.key === "End") next = all[all.length - 1];
    if (!next) return;
    e.preventDefault();
    next.click();
    // Callers may re-render the bar on select; restore focus on the new instance.
    const fresh = document.querySelector(`.tabs .tab[data-value="${CSS.escape(next.dataset.value)}"][aria-selected="true"]`);
    (fresh?.isConnected ? fresh : next).focus();
  });
  return list;
}

/* ------------------------------------------------------------ pagination */
export function pagination(data, page, onPage) {
  if (!data || !data.count) return null;
  const size = data.results.length;
  const pageSize = page === 1 ? size : Math.ceil((data.count - size) / Math.max(page - 1, 1)) || size;
  const start = (page - 1) * (pageSize || 12) + 1;
  return h("nav", { class: "pagination", "aria-label": t("common.pagination") },
    h("span", { class: "info num" }, t("common.showing", { from: start, to: start + size - 1, total: data.count })),
    (data.next || data.previous) && h("div", { class: "controls" },
      button(t("common.previous"), { variant: "outline", size: "sm", iconName: "chevron-left", disabled: !data.previous, onClick: () => onPage(page - 1) }),
      button(t("common.next"), { variant: "outline", size: "sm", iconName: "chevron-right", disabled: !data.next, onClick: () => onPage(page + 1) })));
}

/* ------------------------------------------------------------ data table */
export function dataTable(columns, rows, { onRow } = {}) {
  return h("div", { class: "table-wrap" }, h("table", { class: "table" },
    h("thead", {}, h("tr", {}, columns.map((c) => h("th", { scope: "col", class: c.className }, c.label)))),
    h("tbody", {}, rows.map((row) => {
      const tr = h("tr", {}, columns.map((c) => h("td", { "data-label": c.label, class: c.className },
        c.render ? c.render(row) : row[c.key])));
      if (onRow) {
        tr.dataset.href = "1";
        tr.addEventListener("click", (e) => { if (!e.target.closest("button,a")) onRow(row); });
      }
      return tr;
    }))));
}

/* ------------------------------------------------------------ forms */
let fieldSeq = 0;

/**
 * Builds a form from a field spec and maps API validation errors back to fields.
 * spec item: {name, label, type, required, options:[[value,label]], help, placeholder, attrs, full}
 */
export function buildForm(spec, { values = {}, onSubmit, submitLabel, cancel, columns = 2 } = {}) {
  const controls = {};
  const errors = {};
  const formError = h("div", { hidden: true });
  const rows = [];
  let pair = [];

  for (const f of spec) {
    if (f.when === false) continue;
    const id = `f-${f.name}-${++fieldSeq}`;
    const errId = `${id}-err`;
    const helpId = f.help ? `${id}-help` : null;
    let control;
    const common = { id, name: f.name, "aria-describedby": [helpId, errId].filter(Boolean).join(" "),
      required: f.required, ...(f.attrs || {}) };
    if (f.type === "textarea") control = h("textarea", { class: "textarea", ...common, placeholder: f.placeholder });
    else if (f.type === "select") {
      control = h("select", { class: "select", ...common },
        h("option", { value: "" }, f.placeholder || t("common.choose")),
        f.options.map(([v, l]) => h("option", { value: v }, l)));
    } else if (f.type === "checkbox") {
      control = h("input", { type: "checkbox", ...common, required: false });
    } else if (f.type === "choice") {
      control = h("div", { class: "choice-group", role: "radiogroup", id, "aria-describedby": common["aria-describedby"] },
        f.options.map(([v, l, ic]) => h("label", { class: "choice" },
          h("input", { type: "radio", name: `${id}-r`, value: v, required: f.required }), ic && icon(ic), l)));
    } else {
      control = h("input", { class: "input", type: f.type || "text", ...common, placeholder: f.placeholder,
        autocomplete: f.autocomplete || (f.type === "password" ? "current-password" : null) });
    }
    controls[f.name] = { el: control, spec: f };
    errors[f.name] = h("p", { class: "error-text", id: errId, hidden: true });

    let block;
    if (f.type === "checkbox") {
      block = h("div", { class: "field" }, h("label", { class: "check", for: id }, control, h("span", {}, f.label)),
        f.help && h("p", { class: "help", id: helpId }, f.help), errors[f.name]);
    } else {
      block = h("div", { class: "field" },
        h(f.type === "choice" ? "span" : "label", { class: "label", for: f.type === "choice" ? null : id, id: `${id}-label` },
          f.label, f.required && h("span", { class: "req", "aria-hidden": "true" }, "*")),
        control, f.help && h("p", { class: "help", id: helpId }, f.help), errors[f.name]);
      if (f.type === "choice") control.setAttribute("aria-labelledby", `${id}-label`);
    }
    if (f.full || columns === 1 || ["textarea", "choice", "checkbox"].includes(f.type)) {
      if (pair.length) { rows.push(h("div", { class: "field-row" }, pair)); pair = []; }
      rows.push(block);
    } else {
      pair.push(block);
      if (pair.length === 2) { rows.push(h("div", { class: "field-row" }, pair)); pair = []; }
    }
  }
  if (pair.length) rows.push(h("div", { class: "field-row" }, pair));

  const submit = button(submitLabel || t("common.save"), { type: "submit" });
  const form = h("form", { class: "stack", novalidate: true }, formError, rows,
    h("div", { class: "cluster", style: "justify-content:flex-end;margin-block-start:var(--space-2)" },
      cancel && button(t("common.cancel"), { variant: "outline", onClick: cancel }), submit));

  const api = {
    form, submit, controls,
    getData() {
      const data = {};
      for (const [name, { el, spec: f }] of Object.entries(controls)) {
        if (f.type === "checkbox") data[name] = el.checked;
        else if (f.type === "choice") data[name] = el.querySelector("input:checked")?.value || "";
        else if (f.type === "number") data[name] = el.value === "" ? null : el.value;
        else if (f.type === "datetime-local") data[name] = el.value ? new Date(el.value).toISOString() : null;
        else data[name] = el.value.trim();
        if (f.nullIfEmpty && data[name] === "") data[name] = null;
      }
      return data;
    },
    setValues(vals) {
      for (const [name, value] of Object.entries(vals || {})) {
        const c = controls[name];
        if (!c || value === undefined || value === null) continue;
        if (c.spec.type === "checkbox") c.el.checked = Boolean(value);
        else if (c.spec.type === "choice") { const r = c.el.querySelector(`input[value="${CSS.escape(String(value))}"]`); if (r) r.checked = true; }
        else if (c.spec.type === "datetime-local") c.el.value = toLocalInput(value);
        else c.el.value = value;
      }
    },
    clearErrors() {
      formError.hidden = true;
      clear(formError);
      for (const [name, el] of Object.entries(errors)) {
        el.hidden = true;
        controls[name].el.removeAttribute("aria-invalid");
      }
    },
    showError(err) {
      api.clearErrors();
      const details = err?.details || {};
      let firstInvalid = null;
      let unmatched = [];
      for (const [name, messages] of Object.entries(details)) {
        const text = Array.isArray(messages) ? messages.join(" ") : String(messages);
        if (errors[name]) {
          errors[name].textContent = text;
          errors[name].hidden = false;
          controls[name].el.setAttribute("aria-invalid", "true");
          firstInvalid ||= controls[name].el;
        } else unmatched.push(text);
      }
      if (!Object.keys(details).length || unmatched.length) {
        formError.hidden = false;
        formError.append(alert("danger", null, unmatched.join(" ") || err?.message || t("errors.generic"), "circle-alert"));
      }
      (firstInvalid?.querySelector?.("input") || firstInvalid || formError).focus?.();
    },
    validateRequired() {
      api.clearErrors();
      const details = {};
      for (const [name, { spec: f }] of Object.entries(controls)) {
        const value = api.getData()[name];
        if (f.required && (value === "" || value === null)) details[name] = [t("forms.required")];
      }
      if (Object.keys(details).length) { api.showError({ details }); return false; }
      return true;
    },
  };
  api.setValues(values);
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!api.validateRequired()) return;
    await withLoading(submit, async () => {
      try {
        await onSubmit(api.getData(), api);
      } catch (err) {
        api.showError(err);
      }
    });
  });
  return api;
}

function toLocalInput(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** Converts an enum to select options using translations. */
export function enumOptions(enumName, values) {
  return values.map((v) => [v, t(`enum.${enumName}.${v}`)]);
}

export function debounce(fn, ms = 300) {
  let id;
  return (...args) => { clearTimeout(id); id = setTimeout(() => fn(...args), ms); };
}
