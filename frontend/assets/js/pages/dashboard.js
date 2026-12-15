// Role-aware home. Every figure comes from a live API call; when a service is
// down its tile says so and the rest of the dashboard still works.
import { get } from "../api.js";
import { t } from "../i18n.js";
import { session } from "../session.js";
import { alert, button, clear, formatDate, formatDateTime, h, icon, statusBadge } from "../ui.js";

const TILES = [
  ["marketplace", "store", "#/marketplace", "marketplace"],
  ["jobs", "briefcase", "#/jobs", "jobs"],
  ["lostfound", "search-check", "#/lost-found", "lost-found"],
  ["wellbeing", "heart-handshake", "#/wellbeing", "mental-health"],
  ["residence", "wrench", "#/residence", "residence"],
  ["events", "calendar-days", "#/events", "events"],
];

function greeting() {
  const hour = new Date().getHours();
  return t(hour < 12 ? "dash.morning" : hour < 18 ? "dash.afternoon" : "dash.evening", { name: session.user?.first_name || "" });
}

async function statusMap() {
  try { return (await get("/system/status/")).services; } catch { return {}; }
}

function tile([key, ic, href, service], status) {
  const down = status[service] === "DOWN";
  return h("a", { class: "card dash-tile", href },
    h("div", { class: "head" }, icon(ic), down ? h("span", { class: "badge badge-danger" }, t("dash.unavailable")) : icon("arrow-up-right", { class: "go" })),
    h("h3", {}, t(`nav.${key}`)), h("p", {}, t(`dash.tiles.${key}`)));
}

function panel(title, href, body) {
  return h("section", { class: "card card-pad stack" },
    h("div", { class: "spread" }, h("h2", { class: "card-title" }, title), href && h("a", { href, class: "muted", style: "font-size:var(--text-sm)" }, t("common.viewAll"))),
    body);
}

function rows(items, render, emptyText) {
  if (!items?.length) return h("p", { class: "muted", style: "font-size:var(--text-sm)" }, emptyText);
  return h("div", { class: "stack", style: "gap:var(--space-3)" }, items.map(render));
}

const row = (href, title, sub, badge) => h("a", { href, class: "spread", style: "text-decoration:none;gap:var(--space-3)" },
  h("div", { style: "min-inline-size:0" }, h("div", { style: "font-weight:560;font-size:var(--text-sm)" }, title), h("div", { class: "muted", style: "font-size:var(--text-xs)" }, sub)), badge);

const safe = (promise) => promise.catch(() => null);

export async function render(root) {
  const head = h("header", { class: "page-head" }, h("div", {}, h("h1", {}, greeting()), h("p", {}, t(`dash.lead.${session.role}`))));
  root.append(head);
  const body = h("div", { class: "stack-lg" }, h("div", { class: "skeleton", style: "block-size:8rem" }));
  root.append(body);
  if (session.isAdmin) return adminDashboard(body);
  if (session.isEmployer) return employerDashboard(body);
  return studentDashboard(body);
}

async function studentDashboard(body) {
  const [status, events, requests, listings] = await Promise.all([
    statusMap(),
    safe(get("/events/my-registrations/", { status: "REGISTERED" })),
    safe(get("/residence/requests/", { page_size: 4 })),
    safe(get("/marketplace/listings/", { mine: "true", page_size: 4 })),
  ]);
  const down = Object.entries(status).filter(([, v]) => v === "DOWN").map(([k]) => k);
  const upcoming = (events?.results || []).filter((r) => new Date(r.event_start_at) > new Date() && r.event_status !== "CANCELLED").slice(0, 4);
  clear(body).append(
    down.length ? alert("warning", t("dash.degradedTitle"), t("dash.degraded", { services: down.join(", ") }), "cloud-off") : null,
    h("div", { class: "dash-grid" }, TILES.map((x) => tile(x, status))),
    h("div", { class: "grid-cards", style: "grid-template-columns:repeat(auto-fill,minmax(min(100%,20rem),1fr))" },
      panel(t("dash.upcomingEvents"), "#/events/mine", events === null ? alert("danger", null, t("errors.unavailable"), "cloud-off")
        : rows(upcoming, (r) => row(`#/events/${r.event}`, r.event_title, `${formatDateTime(r.event_start_at)} · ${r.event_place}`, icon("chevron-right")), t("dash.noEvents"))),
      panel(t("dash.myRequests"), "#/residence", requests === null ? alert("danger", null, t("errors.unavailable"), "cloud-off")
        : rows(requests.results.slice(0, 4), (r) => row(`#/residence/${r.id}`, r.title, `${r.reference} · ${formatDate(r.created_at)}`, statusBadge("RequestStatus", r.status)), t("dash.noRequests"))),
      panel(t("dash.myListings"), "#/marketplace?tab=mine", listings === null ? alert("danger", null, t("errors.unavailable"), "cloud-off")
        : rows(listings.results.slice(0, 4), (l) => row(`#/marketplace/${l.id}`, l.title, formatDate(l.created_at), statusBadge("ListingStatus", l.status)), t("dash.noListings")))));
}

async function employerDashboard(body) {
  const [offers, apps] = await Promise.all([safe(get("/jobs/offers/", { mine: "true", page_size: 50 })), safe(get("/jobs/applications/", { status: "SUBMITTED" }))]);
  const list = offers?.results || [];
  const count = (s) => list.filter((o) => o.status === s).length;
  clear(body).append(
    alert("primary", t("dash.employerInfoTitle"), t("dash.employerInfo"), "store"),
    h("div", { class: "stats-grid" },
      ["PUBLISHED", "PENDING_REVIEW", "DRAFT"].map((s) => h("div", { class: "card card-pad stat" }, h("span", { class: "label" }, t(`enum.OfferStatus.${s}`)), h("span", { class: "value" }, String(count(s))))),
      h("a", { class: "card card-pad stat", href: "#/jobs/applications", style: "text-decoration:none" }, h("span", { class: "label" }, t("dash.newApplications")), h("span", { class: "value" }, String(apps?.count ?? "-")))),
    h("div", { class: "cluster" }, button(t("jobs.new"), { href: "#/jobs/new", iconName: "plus" }), button(t("nav.myOffers"), { href: "#/jobs", variant: "outline" })));
}

async function adminDashboard(body) {
  const [stats, pendingJobs, newRequests] = await Promise.all([
    safe(get("/system/stats/")), safe(get("/jobs/offers/", { status: "PENDING_REVIEW" })), safe(get("/residence/requests/", { status: "NEW" })),
  ]);
  const s = stats?.services || {};
  const val = (svc, fn) => (s[svc]?.available ? fn(s[svc].data) : null);
  const figures = [
    ["users", "users", t("dash.stats.users"), val("identity", (d) => d.users.total), val("identity", (d) => t("dash.stats.usersDetail", d.users)), "#/admin/users"],
    ["store", "marketplace", t("dash.stats.listings"), val("marketplace", (d) => d.listings.total), val("marketplace", (d) => t("dash.stats.activeN", { n: d.listings.by_status.ACTIVE || 0 })), "#/marketplace"],
    ["briefcase", "jobs", t("dash.stats.offers"), val("jobs", (d) => d.offers.total), val("jobs", (d) => t("dash.stats.applicationsN", { n: d.applications })), "#/jobs"],
    ["search-check", "lost-found", t("dash.stats.reports"), val("lost-found", (d) => d.reports.total), val("lost-found", (d) => t("dash.stats.openN", { n: d.reports.by_status.OPEN || 0 })), "#/lost-found"],
    ["heart-handshake", "mental-health", t("dash.stats.resources"), val("mental-health", (d) => d.resources.published), val("mental-health", (d) => t("dash.stats.supportN", { n: Object.values(d.support_requests).reduce((a, b) => a + b, 0) })), "#/wellbeing"],
    ["wrench", "residence", t("dash.stats.requests"), val("residence", (d) => d.requests.total), val("residence", (d) => t("dash.stats.newN", { n: d.requests.by_status.NEW || 0 })), "#/residence"],
    ["calendar-days", "events", t("dash.stats.events"), val("events", (d) => d.events.upcoming), val("events", (d) => t("dash.stats.registrationsN", { n: d.registrations })), "#/events"],
  ];
  clear(body).append(
    stats === null ? alert("danger", t("errors.unavailableTitle"), t("dash.statsDown"), "cloud-off") : null,
    h("div", { class: "stats-grid" }, figures.map(([ic, svc, label, value, detail, href]) => h("a", { class: "card card-pad stack", href, style: "text-decoration:none;gap:var(--space-2)" },
      h("div", { class: "spread" }, h("span", { class: "muted", style: "font-size:var(--text-sm);font-weight:540" }, label), icon(ic, { style: "inline-size:1.1rem;color:var(--primary)" })),
      value === null ? h("span", { class: "badge badge-danger", style: "justify-self:start" }, t("dash.unavailable"))
        : h("span", { class: "num", style: "font-size:var(--text-2xl);font-weight:650" }, String(value)),
      detail && h("span", { class: "muted", style: "font-size:var(--text-xs)" }, detail)))),
    h("div", { class: "grid-cards", style: "grid-template-columns:repeat(auto-fill,minmax(min(100%,22rem),1fr))" },
      panel(t("dash.toReview"), "#/jobs", pendingJobs === null ? alert("danger", null, t("errors.unavailable"), "cloud-off")
        : rows(pendingJobs.results.slice(0, 5), (o) => row(`#/jobs/${o.id}`, o.title, o.company_name, statusBadge("OfferStatus", o.status)), t("dash.nothingToReview"))),
      panel(t("dash.newResidenceRequests"), "#/residence", newRequests === null ? alert("danger", null, t("errors.unavailable"), "cloud-off")
        : rows(newRequests.results.slice(0, 5), (r) => row(`#/residence/${r.id}`, r.title, `${r.reference} · ${r.student_name}`, statusBadge("RequestStatus", r.status)), t("dash.noNewRequests")))));
}
