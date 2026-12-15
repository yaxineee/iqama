// Internationalisation: one set of components, two dictionaries.
// Switching language swaps <html lang/dir>; the CSS uses logical properties,
// so the whole layout mirrors for Arabic without duplicated components.
import en from "./locales/en.js";
import ar from "./locales/ar.js";

const DICTS = { en, ar };
const STORAGE_KEY = "iqama.lang";
let lang = "en";

try {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved && DICTS[saved]) lang = saved;
  else if ((navigator.language || "").toLowerCase().startsWith("ar")) lang = "ar";
} catch { /* ignore */ }

export function currentLang() {
  return lang;
}

export function setLang(next) {
  if (!DICTS[next]) return;
  lang = next;
  try { localStorage.setItem(STORAGE_KEY, next); } catch { /* ignore */ }
  applyLang();
  window.dispatchEvent(new CustomEvent("iqama:lang"));
}

export function applyLang() {
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.title = t("app.title");
}

function lookup(dict, key) {
  return key.split(".").reduce((node, part) => (node && typeof node === "object" ? node[part] : undefined), dict);
}

/** Translated label for reference data (e.g. default categories), else the stored name. */
export function label(key, fallback) {
  const value = lookup(DICTS[lang], key);
  return value === undefined ? fallback : String(value);
}

export function t(key, vars = {}) {
  let value = lookup(DICTS[lang], key);
  if (value === undefined) value = lookup(en, key);
  if (value === undefined) {
    // Enum values without a translation fall back to a readable form of the code.
    const last = key.split(".").pop();
    return key.startsWith("enum.") ? last.replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase()) : key;
  }
  return String(value).replace(/\{(\w+)\}/g, (_, name) => (vars[name] ?? ""));
}

const locale = () => (lang === "ar" ? "ar-DZ" : "en-GB");

export function formatDate(value) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleDateString(locale(), { day: "numeric", month: "short", year: "numeric" });
}

export function formatDateTime(value) {
  if (!value) return "";
  const d = new Date(value);
  return Number.isNaN(d.getTime()) ? value : d.toLocaleString(locale(), { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function formatMoney(value) {
  if (value === null || value === undefined || value === "") return "";
  const n = Number(value);
  return `${n.toLocaleString(locale(), { maximumFractionDigits: 2 })} ${t("common.currency")}`;
}

export function relativeDays(value) {
  const d = new Date(value);
  const days = Math.round((d - new Date()) / 86400000);
  return new Intl.RelativeTimeFormat(locale(), { numeric: "auto" }).format(days, "day");
}
