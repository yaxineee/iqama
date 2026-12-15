// IQAMA single-page app: hash router + app shell (sidebar / mobile sheet).
import { api, post } from "./api.js";
import { applyLang, currentLang, setLang, t } from "./i18n.js";
import { navigate } from "./nav.js";
import { prefs, session } from "./session.js";
import { avatar, button, clear, dropdown, h, icon, menuItem, openDialog, startIconObserver, toast } from "./ui.js";

import * as admin from "./pages/admin.js";
import * as auth from "./pages/auth.js";
import * as dashboard from "./pages/dashboard.js";
import * as events from "./pages/events.js";
import * as home from "./pages/home.js";
import * as jobs from "./pages/jobs.js";
import * as lostfound from "./pages/lostfound.js";
import * as marketplace from "./pages/marketplace.js";
import * as profile from "./pages/profile.js";
import * as residence from "./pages/residence.js";
import * as wellbeing from "./pages/wellbeing.js";

const ALL = ["STUDENT", "ADMIN", "EMPLOYER"];
const SA = ["STUDENT", "ADMIN"];

// [pattern, page, {public, roles, nav}]
const ROUTES = [
  ["", home.render, { public: true, bare: true }],
  ["login", auth.login, { public: true, bare: true }],
  ["register", auth.registerStudent, { public: true, bare: true }],
  ["register/business", auth.registerEmployer, { public: true, bare: true }],
  ["dashboard", dashboard.render, { roles: ALL, nav: "dashboard" }],
  ["profile", profile.render, { roles: ALL }],

  ["marketplace", marketplace.list, { roles: SA, nav: "marketplace" }],
  ["marketplace/new", marketplace.create, { roles: ["STUDENT"], nav: "marketplace" }],
  ["marketplace/:id", marketplace.detail, { roles: SA, nav: "marketplace" }],
  ["marketplace/:id/edit", marketplace.edit, { roles: SA, nav: "marketplace" }],

  ["jobs", jobs.list, { roles: ALL, nav: "jobs" }],
  ["jobs/new", jobs.create, { roles: ["ADMIN", "EMPLOYER"], nav: "jobs" }],
  ["jobs/applications", jobs.applications, { roles: ALL, nav: "jobs" }],
  ["jobs/:id", jobs.detail, { roles: ALL, nav: "jobs" }],
  ["jobs/:id/edit", jobs.edit, { roles: ["ADMIN", "EMPLOYER"], nav: "jobs" }],

  ["lost-found", lostfound.list, { roles: SA, nav: "lostfound" }],
  ["lost-found/new", lostfound.create, { roles: ["STUDENT"], nav: "lostfound" }],
  ["lost-found/claims", lostfound.claims, { roles: SA, nav: "lostfound" }],
  ["lost-found/:id", lostfound.detail, { roles: SA, nav: "lostfound" }],
  ["lost-found/:id/edit", lostfound.edit, { roles: SA, nav: "lostfound" }],

  ["wellbeing", wellbeing.resources, { roles: SA, nav: "wellbeing" }],
  ["wellbeing/resources/new", wellbeing.createResource, { roles: ["ADMIN"], nav: "wellbeing" }],
  ["wellbeing/resources/:id", wellbeing.resourceDetail, { roles: SA, nav: "wellbeing" }],
  ["wellbeing/resources/:id/edit", wellbeing.editResource, { roles: ["ADMIN"], nav: "wellbeing" }],
  ["wellbeing/support", wellbeing.support, { roles: ["STUDENT"], nav: "wellbeing" }],
  ["wellbeing/support/new", wellbeing.newSupportRequest, { roles: ["STUDENT"], nav: "wellbeing" }],
  ["wellbeing/support/:id", wellbeing.supportDetail, { roles: ["STUDENT"], nav: "wellbeing" }],
  ["wellbeing/supporters", wellbeing.manageSupporters, { roles: ["ADMIN"], nav: "wellbeing" }],

  ["residence", residence.list, { roles: SA, nav: "residence" }],
  ["residence/new", residence.create, { roles: ["STUDENT"], nav: "residence" }],
  ["residence/:id", residence.detail, { roles: SA, nav: "residence" }],

  ["events", events.list, { roles: SA, nav: "events" }],
  ["events/new", events.create, { roles: ["ADMIN"], nav: "events" }],
  ["events/mine", events.mine, { roles: ["STUDENT"], nav: "events" }],
  ["events/:id", events.detail, { roles: SA, nav: "events" }],
  ["events/:id/edit", events.edit, { roles: ["ADMIN"], nav: "events" }],

  ["admin/users", admin.users, { roles: ["ADMIN"], nav: "users" }],
  ["admin/platform", admin.platform, { roles: ["ADMIN"], nav: "platform" }],
];

const NAV = [
  { key: "dashboard", href: "#/dashboard", iconName: "layout-dashboard", roles: ALL },
  { section: "services" },
  { key: "marketplace", href: "#/marketplace", iconName: "store", roles: SA },
  { key: "jobs", href: "#/jobs", iconName: "briefcase", roles: ALL },
  { key: "lostfound", href: "#/lost-found", iconName: "search-check", roles: SA },
  { key: "wellbeing", href: "#/wellbeing", iconName: "heart-handshake", roles: SA },
  { key: "residence", href: "#/residence", iconName: "wrench", roles: SA },
  { key: "events", href: "#/events", iconName: "calendar-days", roles: SA },
  { section: "administration", roles: ["ADMIN"] },
  { key: "users", href: "#/admin/users", iconName: "users", roles: ["ADMIN"] },
  { key: "platform", href: "#/admin/platform", iconName: "server", roles: ["ADMIN"] },
];

function match(path) {
  const parts = path.split("/").filter(Boolean);
  for (const [pattern, page, opts] of ROUTES) {
    const pp = pattern.split("/").filter(Boolean);
    if (pp.length !== parts.length) continue;
    const params = {};
    if (pp.every((seg, i) => (seg.startsWith(":") ? (params[seg.slice(1)] = decodeURIComponent(parts[i])) : seg === parts[i]))) {
      return { page, opts, params };
    }
  }
  return null;
}

function parseHash() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [path, qs = ""] = raw.split("?");
  return { path: path.replace(/\/$/, ""), query: Object.fromEntries(new URLSearchParams(qs)) };
}

/* ------------------------------------------------------------ shell */
function themeToggle() {
  const current = () => document.documentElement.dataset.theme
    || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  const btn = button(null, { variant: "ghost", iconName: current() === "dark" ? "sun" : "moon",
    "aria-label": t("common.toggleTheme"), "data-tooltip": t("common.toggleTheme") });
  btn.addEventListener("click", () => {
    const next = current() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    prefs.set("theme", next);
    render();
  });
  return btn;
}

function langToggle() {
  const next = currentLang() === "ar" ? "en" : "ar";
  return button(next === "ar" ? "العربية" : "English", {
    variant: "ghost", size: "sm", iconName: "languages", lang: next,
    "aria-label": t("common.switchLanguage"), onClick: () => setLang(next),
  });
}

export function publicControls() {
  return h("div", { class: "cluster" }, langToggle(), themeToggle());
}

function brand() {
  return h("a", { class: "brand", href: session.isAuthenticated ? "#/dashboard" : "#/" },
    h("span", { class: "brand-mark" }, icon("house")),
    h("span", { class: "brand-name" }, h("span", {}, "IQAMA"), h("small", {}, t("app.tagline"))));
}

function navLinks(active, onNavigate) {
  const role = session.role;
  return NAV.filter((n) => !n.roles || n.roles.includes(role)).map((n) => {
    if (n.section) return h("div", { class: "nav-section" }, t(`nav.${n.section}`));
    const label = role === "EMPLOYER" && n.key === "jobs" ? t("nav.myOffers") : t(`nav.${n.key}`);
    return h("a", { class: "nav-link", href: n.href, "aria-current": n.key === active ? "page" : null, onClick: onNavigate },
      icon(n.iconName), label);
  });
}

async function logout() {
  try { if (session.refresh) await post("/auth/logout/", { refresh: session.refresh }); } catch { /* already invalid */ }
  session.clear();
  navigate("login");
  toast(t("auth.loggedOut"), "info");
}

function openMobileNav(active) {
  const close = () => dlg.close();
  const sheet = h("div", { class: "sheet", role: "dialog", "aria-modal": "true", "aria-label": t("nav.menu") },
    h("div", { class: "sidebar-head", style: "justify-content:space-between" }, brand(),
      button(null, { variant: "ghost", iconName: "x", "aria-label": t("common.close"), onClick: close })),
    h("nav", { class: "nav", "aria-label": t("nav.main") }, navLinks(active, close)));
  const overlay = h("div", { class: "overlay sheet-overlay" }, sheet);
  const dlg = {
    close() { overlay.remove(); document.removeEventListener("keydown", onKey); document.body.style.overflow = ""; },
  };
  const onKey = (e) => e.key === "Escape" && dlg.close();
  overlay.addEventListener("mousedown", (e) => e.target === overlay && dlg.close());
  document.addEventListener("keydown", onKey);
  document.body.style.overflow = "hidden";
  document.body.append(overlay);
  sheet.querySelector(".nav-link")?.focus();
}

function shell(active, content) {
  const user = session.user || {};
  const userMenu = dropdown(
    h("button", { class: "user-chip", type: "button", "aria-label": t("nav.account") }, avatar(user.full_name),
      h("span", { class: "who" }, h("b", {}, user.full_name), h("span", {}, t(`enum.Role.${user.role}`)))),
    [h("div", { class: "menu-label" }, user.email),
      menuItem(t("nav.profile"), "user-round", null, "#/profile"),
      h("div", { class: "menu-sep" }),
      menuItem(t("auth.logout"), "log-out", logout)]);

  return h("div", { class: "shell", "data-service": active || null },
    h("a", { class: "skip-link", href: "#main" }, t("common.skip")),
    h("aside", { class: "sidebar" },
      h("div", { class: "sidebar-head" }, brand()),
      h("nav", { class: "nav", "aria-label": t("nav.main") }, navLinks(active)),
      h("div", { class: "sidebar-foot" }, button(t("auth.logout"), { variant: "ghost", iconName: "log-out", class: "btn btn-ghost btn-block", onClick: logout }))),
    h("div", {},
      h("header", { class: "app-header" },
        button(null, { variant: "ghost", iconName: "menu", class: "btn btn-ghost btn-icon menu-toggle", "aria-label": t("nav.menu"), onClick: () => openMobileNav(active) }),
        brand(), h("span", { class: "header-spacer" }),
        langToggle(), themeToggle(), userMenu),
      h("main", { class: "main", id: "main", tabindex: "-1" }, h("div", { class: "container" }, content))));
}

/* ------------------------------------------------------------ render */
const app = document.getElementById("app");
let renderSeq = 0;

export async function render() {
  const seq = ++renderSeq;
  const { path, query } = parseHash();
  const found = match(path);

  if (!found) {
    clear(app).append(session.isAuthenticated
      ? shell(null, notFound())
      : h("div", { class: "container", style: "padding-block:4rem" }, notFound()));
    return;
  }
  const { page, opts, params } = found;
  if (!opts.public && !session.isAuthenticated) {
    sessionStorage.setItem("iqama.next", path);
    return navigate("login");
  }
  if (opts.public && session.isAuthenticated && ["", "login", "register", "register/business"].includes(path)) {
    return navigate("dashboard");
  }
  if (opts.roles && !opts.roles.includes(session.role)) {
    clear(app).append(shell(opts.nav, forbidden()));
    return;
  }

  const root = h("div", {});
  clear(app).append(opts.bare ? root : shell(opts.nav, root));
  if (!opts.bare) window.scrollTo({ top: 0 });
  const ctx = { params, query, isCurrent: () => seq === renderSeq };
  try {
    await page(root, ctx);
  } catch (err) {
    console.error(err);
    if (seq === renderSeq) clear(root).append(h("div", { class: "empty" }, h("h3", {}, t("errors.genericTitle")), h("p", {}, err.message || t("errors.generic"))));
  }
  if (!opts.bare) document.getElementById("main")?.focus({ preventScroll: true });
}

function notFound() {
  return h("div", { class: "empty" }, h("div", { class: "empty-icon" }, icon("map-pin-off")),
    h("h3", {}, t("errors.notFoundTitle")), h("p", {}, t("errors.notFound")),
    button(t("nav.dashboard"), { href: session.isAuthenticated ? "#/dashboard" : "#/", variant: "outline" }));
}

function forbidden() {
  return h("div", { class: "empty" }, h("div", { class: "empty-icon" }, icon("shield-alert")),
    h("h3", {}, t("errors.forbiddenTitle")), h("p", {}, t("errors.forbidden")),
    button(t("nav.dashboard"), { href: "#/dashboard", variant: "outline" }));
}

/* ------------------------------------------------------------ boot */
const savedTheme = prefs.get("theme");
if (savedTheme) document.documentElement.dataset.theme = savedTheme;
applyLang();
startIconObserver();
window.addEventListener("hashchange", render);
window.addEventListener("iqama:lang", render);
window.addEventListener("iqama:logout", (e) => {
  if (e.detail?.expired) toast(t("auth.sessionExpired"), "info");
  navigate("login");
});

// Refresh the cached profile once per load so role changes/suspensions are picked up.
if (session.isAuthenticated) {
  api("/users/me/").then((me) => session.setUser(me)).catch(() => {});
}
render();

