// Events & activities (UC-STU-09/10/11, UC-ADM-03).
import { del, get, patch, post } from "../api.js";
import { currentLang, t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, breadcrumb, buildForm, button, confirmDialog, dataTable, dl, enumOptions, formatDate, formatDateTime, h, icon,
  meta, pageHead, promptDialog, skeletonDetail, statusBadge, toast,
} from "../ui.js";
import { listController, loadDetail } from "./common.js";

const BASE = "/events";
const CATEGORIES = ["CULTURAL", "SPORT", "ACADEMIC", "SOCIAL", "WORKSHOP", "COMPETITION", "OTHER"];
const CAT_ICON = { CULTURAL: "palette", SPORT: "trophy", ACADEMIC: "book-open", SOCIAL: "users", WORKSHOP: "hammer", COMPETITION: "medal", OTHER: "sparkles" };

function dateBlock(iso) {
  const d = new Date(iso);
  const loc = currentLang() === "ar" ? "ar-DZ" : "en-GB";
  return h("div", { class: "card", style: "display:grid;place-items:center;inline-size:3.5rem;block-size:3.75rem;flex:none;background:var(--primary-soft);border:0;color:var(--primary-soft-foreground)" },
    h("span", { style: "font-size:var(--text-xs);font-weight:600;text-transform:uppercase" }, d.toLocaleDateString(loc, { month: "short" })),
    h("span", { class: "num", style: "font-size:var(--text-xl);font-weight:680;line-height:1" }, d.toLocaleDateString(loc, { day: "numeric" })));
}

function placesText(e) {
  if (e.capacity === null || e.capacity === undefined) return t("ev.unlimited");
  return e.is_full ? t("ev.full") : t("ev.remaining", { n: e.remaining_places });
}

function card(e) {
  return h("a", { class: "card item-card", href: `#/events/${e.id}` },
    h("div", { style: "display:flex;gap:var(--space-4);align-items:flex-start" }, dateBlock(e.start_at),
      h("div", { class: "stack", style: "gap:var(--space-2);min-inline-size:0" },
        h("div", { class: "cluster" }, h("span", { class: "badge badge-outline" }, icon(CAT_ICON[e.category]), t(`enum.EventCategory.${e.category}`)),
          e.status !== "PUBLISHED" ? statusBadge("EventStatus", e.status) : null,
          e.my_registration_status === "REGISTERED" ? h("span", { class: "badge badge-success" }, icon("check"), t("ev.registered")) : null),
        h("h3", { class: "line-clamp-2" }, e.title))),
    h("div", { class: "meta" }, meta("clock", formatDateTime(e.start_at)), meta("map-pin", e.place), meta("users", placesText(e))));
}

export function list(root) {
  root.append(pageHead(t("nav.events"), t("ev.lead"), [
    session.isStudent && button(t("ev.mine"), { href: "#/events/mine", variant: "outline", iconName: "ticket" }),
    session.isAdmin && button(t("ev.new"), { href: "#/events/new", iconName: "plus" }),
  ].filter(Boolean), { iconName: "calendar-days" }));
  listController(root, {
    load: (q) => get(`${BASE}/`, q),
    renderResults: (items) => h("div", { class: "grid-cards" }, items.map(card)),
    search: t("ev.search"),
    tabs: {
      value: "upcoming",
      items: [["upcoming", t("ev.upcoming")], ["past", t("ev.past")], ...(session.isAdmin ? [["drafts", t("enum.EventStatus.DRAFT")], ["cancelled", t("enum.EventStatus.CANCELLED")]] : [])],
      query: (v) => (v === "drafts" ? { status: "DRAFT" } : v === "cancelled" ? { status: "CANCELLED" }
        : { when: v, ...(session.isAdmin ? { status: "PUBLISHED" } : {}), ordering: v === "past" ? "-start_at" : "start_at" }),
    },
    filters: [{ name: "category", label: t("fields.category"), allLabel: t("market.allCategories"), options: enumOptions("EventCategory", CATEGORIES) }],
    empty: (tab) => ({ iconName: "calendar-x", title: tab === "past" ? t("ev.noPastTitle") : t("ev.emptyTitle"), text: t("ev.empty"),
      action: session.isAdmin ? button(t("ev.new"), { href: "#/events/new", iconName: "plus" }) : null }),
  });
}

function formPage(root, ev) {
  const form = buildForm([
    { name: "title", label: t("fields.title"), required: true, full: true },
    { name: "category", label: t("fields.category"), type: "select", required: true, options: enumOptions("EventCategory", CATEGORIES) },
    { name: "organizer", label: t("ev.organizer"), help: t("ev.organizerHelp") },
    { name: "start_at", label: t("ev.start"), type: "datetime-local", required: true },
    { name: "end_at", label: t("ev.end"), type: "datetime-local", required: true },
    { name: "place", label: t("ev.place"), required: true },
    { name: "capacity", label: t("ev.capacity"), type: "number", attrs: { min: 1 }, help: t("ev.capacityHelp") },
    { name: "description", label: t("fields.description"), type: "textarea", required: true },
  ], {
    values: ev,
    submitLabel: ev ? t("common.saveChanges") : t("jobs.saveDraft"),
    cancel: () => history.back(),
    async onSubmit(data) {
      const saved = ev ? await patch(`${BASE}/${ev.id}/`, data) : await post(`${BASE}/`, data);
      toast(t("common.saved"));
      navigate(`events/${saved.id}`);
    },
  });
  root.append(breadcrumb([[t("nav.events"), "#/events"], [ev ? t("common.edit") : t("ev.new")]]), h("div", { style: "block-size:var(--space-4)" }),
    pageHead(ev ? t("ev.editTitle") : t("ev.new"), t("ev.formLead")), h("div", { class: "card card-pad", style: "max-inline-size:48rem" }, form.form));
}

export const create = (root) => formPage(root);
export const edit = (root, ctx) => loadDetail(root, () => get(`${BASE}/${ctx.params.id}/`), (e) => formPage(root, e), skeletonDetail());

export function detail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/${ctx.params.id}/`), async (e) => {
    const refresh = () => navigate(`events/${e.id}?r=${Date.now()}`);
    const act = async (path, msg, body) => { await post(`${BASE}/${e.id}/${path}/`, body); toast(msg); refresh(); };
    const side = [];
    if (session.isStudent) {
      if (e.my_registration_status === "REGISTERED") {
        side.push(alert("success", t("ev.youAreRegistered"), null, "circle-check"));
        if (!e.is_past && e.status === "PUBLISHED") side.push(button(t("ev.cancelRegistration"), { variant: "outline", class: "btn btn-outline btn-block", onClick: async () => {
          if (await confirmDialog({ title: t("ev.cancelRegTitle"), text: t("ev.cancelRegText"), confirmLabel: t("ev.cancelRegistration") })) await act("cancel-registration", t("ev.registrationCancelled"));
        } }));
      } else if (e.status === "PUBLISHED") {
        const blocked = e.is_past ? t("ev.started") : e.is_full ? t("ev.full") : null;
        side.push(button(blocked || t("ev.register"), { iconName: blocked ? null : "ticket-check", class: "btn btn-block btn-lg", disabled: Boolean(blocked),
          onClick: () => act("register", t("ev.registeredToast")) }));
      }
    }
    if (session.isAdmin) {
      side.push(button(t("common.edit"), { href: `#/events/${e.id}/edit`, variant: "outline", iconName: "pencil", class: "btn btn-outline btn-block" }));
      if (e.status === "DRAFT") side.push(button(t("jobs.publish"), { iconName: "megaphone", class: "btn btn-block", onClick: () => act("publish", t("jobs.publishedToast")) }));
      if (e.status !== "CANCELLED") side.push(button(t("ev.cancelEvent"), { variant: "outline", iconName: "calendar-x", class: "btn btn-outline btn-block", onClick: async () => {
        const reason = await promptDialog({ title: t("ev.cancelEventTitle"), text: t("ev.cancelEventText"), label: t("moderation.reason"), confirmLabel: t("ev.cancelEvent"), danger: true });
        if (reason !== null) await act("cancel", t("ev.eventCancelled"), { reason });
      } }));
      if (!e.registered_count) side.push(button(t("common.delete"), { variant: "danger", iconName: "trash-2", class: "btn btn-danger btn-block", onClick: async () => {
        if (await confirmDialog({ title: t("ev.deleteTitle"), text: t("common.irreversible"), confirmLabel: t("common.delete"), danger: true })) {
          await del(`${BASE}/${e.id}/`); toast(t("common.deleted")); navigate("events");
        }
      } }));
    }
    let participants = null;
    if (session.isAdmin) {
      try {
        const regs = await get(`${BASE}/${e.id}/registrations/`);
        participants = h("section", {}, h("h2", { class: "section-title" }, t("ev.participants", { n: regs.filter((r) => r.status === "REGISTERED").length })),
          regs.length ? dataTable([
            { label: t("fields.name"), className: "primary-cell", key: "student_name" },
            { label: t("fields.email"), render: (r) => h("a", { href: `mailto:${r.student_email}` }, r.student_email) },
            { label: t("ev.registeredOn"), render: (r) => formatDateTime(r.registered_at) },
            { label: t("fields.status"), render: (r) => statusBadge("RegistrationStatus", r.status) },
          ], regs) : h("p", { class: "muted" }, t("ev.noParticipants")));
      } catch { participants = null; }
    }
    root.append(breadcrumb([[t("nav.events"), "#/events"], [e.title]]), h("div", { style: "block-size:var(--space-4)" }),
      h("div", { class: "detail" },
        h("article", { class: "stack-lg" },
          h("div", { style: "display:flex;gap:var(--space-4);align-items:center" }, dateBlock(e.start_at),
            h("div", { class: "stack", style: "gap:var(--space-2)" },
              h("div", { class: "cluster" }, h("span", { class: "badge badge-outline" }, icon(CAT_ICON[e.category]), t(`enum.EventCategory.${e.category}`)), statusBadge("EventStatus", e.status)),
              h("h1", {}, e.title))),
          e.status === "CANCELLED" ? alert("danger", t("ev.cancelledTitle"), e.cancel_reason || t("ev.cancelledText"), "calendar-x") : null,
          dl([[t("ev.start"), formatDateTime(e.start_at)], [t("ev.end"), formatDateTime(e.end_at)], [t("ev.place"), e.place],
            [t("ev.organizer"), e.organizer], [t("ev.places"), placesText(e)]]),
          h("p", { class: "prose" }, e.description),
          participants),
        h("aside", { class: "stack" }, side.length ? h("div", { class: "card card-pad stack" }, side) : null)));
  }, skeletonDetail());
}

export function mine(root) {
  root.append(breadcrumb([[t("nav.events"), "#/events"], [t("ev.mine")]]), h("div", { style: "block-size:var(--space-4)" }),
    pageHead(t("ev.mine"), t("ev.mineLead")));
  listController(root, {
    load: (q) => get(`${BASE}/my-registrations/`, q),
    search: false,
    tabs: { value: "REGISTERED", name: "status", items: [["REGISTERED", t("enum.RegistrationStatus.REGISTERED")], ["CANCELLED", t("enum.RegistrationStatus.CANCELLED")]] },
    renderResults: (items) => dataTable([
      { label: t("nav.events"), className: "primary-cell", render: (r) => h("a", { href: `#/events/${r.event}` }, r.event_title) },
      { label: t("ev.start"), render: (r) => formatDateTime(r.event_start_at) },
      { label: t("ev.place"), key: "event_place" },
      { label: t("fields.status"), render: (r) => (r.event_status === "CANCELLED" ? statusBadge("EventStatus", "CANCELLED") : statusBadge("RegistrationStatus", r.status)) },
    ], items, { onRow: (r) => navigate(`events/${r.event}`) }),
    empty: { iconName: "ticket", title: t("ev.noRegistrationsTitle"), text: t("ev.noRegistrations"), action: button(t("ev.browse"), { href: "#/events", variant: "outline" }) },
  });
}
