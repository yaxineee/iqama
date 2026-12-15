// Residence requests (UC-STU-12/13, UC-ADM-05): submit, track with history, process.
import { get, post } from "../api.js";
import { t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, breadcrumb, buildForm, button, dataTable, dl, enumOptions, formatDate, formatDateTime, h, icon, openDialog,
  pageHead, skeletonDetail, statStrip, statusBadge, toast,
} from "../ui.js";
import { listController, loadDetail } from "./common.js";

const BASE = "/residence";
const STATUSES = ["NEW", "IN_PROGRESS", "RESOLVED", "REJECTED"];
const TYPES = ["MAINTENANCE", "COMPLAINT", "ADMINISTRATIVE"];
const CATEGORIES = {
  MAINTENANCE: ["PLUMBING", "ELECTRICITY", "FURNITURE", "CLEANING", "OTHER"],
  COMPLAINT: ["NOISE", "SECURITY", "CLEANING", "OTHER"],
  ADMINISTRATIVE: ["CERTIFICATE", "ROOM_CHANGE", "OTHER"],
};

export async function list(root) {
  root.append(pageHead(session.isAdmin ? t("res.adminTitle") : t("res.title"), session.isAdmin ? t("res.adminLead") : t("res.lead"),
    session.isStudent ? [button(t("res.new"), { href: "#/residence/new", iconName: "plus" })] : [], { iconName: "wrench" }));
  if (session.isAdmin) {
    // Workload at a glance: a compact strip, not four tall cards.
    const STATUS_ICON = { NEW: "inbox", IN_PROGRESS: "loader", RESOLVED: "circle-check", REJECTED: "circle-x" };
    try {
      const s = await get(`${BASE}/requests/summary/`);
      root.append(statStrip(STATUSES.map((st) => ({ label: t(`enum.RequestStatus.${st}`), value: s.by_status[st] || 0, iconName: STATUS_ICON[st] })),
        t("res.adminTitle")));
    } catch { /* the list below reports availability */ }
  }
  listController(root, {
    load: (q) => get(`${BASE}/requests/`, q),
    search: session.isAdmin ? t("res.searchAdmin") : t("res.search"),
    tabs: { value: session.isAdmin ? "NEW" : "", name: "status",
      items: [["", t("common.all")], ...STATUSES.map((s) => [s, t(`enum.RequestStatus.${s}`)])] },
    filters: [{ name: "request_type", label: t("res.type"), allLabel: t("res.allTypes"), options: enumOptions("RequestType", TYPES) }],
    renderResults: (items) => dataTable([
      { label: t("res.reference"), className: "primary-cell", render: (r) => h("div", {}, h("a", { href: `#/residence/${r.id}`, class: "num" }, r.reference),
        h("div", { class: "muted", style: "font-size:var(--text-sm);font-weight:450" }, r.title)) },
      { label: t("res.type"), render: (r) => `${t(`enum.RequestType.${r.request_type}`)} · ${t(`enum.RequestCategory.${r.category}`)}` },
      session.isAdmin ? { label: t("res.student"), render: (r) => r.student_name } : { label: t("res.location"), render: (r) => locationText(r) },
      session.isAdmin ? { label: t("res.location"), render: (r) => locationText(r) } : null,
      { label: t("fields.date"), render: (r) => formatDate(r.created_at) },
      { label: t("fields.status"), render: (r) => statusBadge("RequestStatus", r.status) },
    ].filter(Boolean), items, { onRow: (r) => navigate(`residence/${r.id}`) }),
    empty: { iconName: "clipboard-list", title: t("res.emptyTitle"), text: session.isAdmin ? t("res.emptyAdmin") : t("res.empty"),
      action: session.isStudent ? button(t("res.new"), { href: "#/residence/new", iconName: "plus" }) : null },
  });
}

function locationText(r) {
  if (r.area === "SHARED") return [t("enum.Area.SHARED"), r.block].filter(Boolean).join(" · ");
  return [r.block && `${t("res.block")} ${r.block}`, r.room && `${t("fields.room")} ${r.room}`].filter(Boolean).join(" · ") || "-";
}

export function create(root) {
  let type = "MAINTENANCE";
  const holder = h("div", {});
  const draw = () => {
    const form = buildForm([
      { name: "category", label: t("fields.category"), type: "select", required: true, options: enumOptions("RequestCategory", CATEGORIES[type]) },
      type !== "ADMINISTRATIVE" && { name: "area", label: t("res.area"), type: "select", required: true, options: enumOptions("Area", ["ROOM", "SHARED"]) },
      { name: "residence", label: t("fields.residence") },
      { name: "block", label: t("res.block") },
      { name: "room", label: t("fields.room"), help: t("res.roomHelp") },
      { name: "title", label: t("fields.title"), required: true, full: true, placeholder: t("res.titlePlaceholder") },
      { name: "description", label: t("fields.description"), type: "textarea", required: true },
    ].filter(Boolean), {
      values: { residence: session.user?.residence, room: session.user?.room, area: "ROOM" },
      submitLabel: t("res.submit"),
      cancel: () => history.back(),
      async onSubmit(data) {
        const created = await post(`${BASE}/requests/`, { ...data, request_type: type, area: data.area || "ROOM" });
        toast(t("res.submitted", { ref: created.reference }));
        navigate(`residence/${created.id}`);
      },
    });
    holder.replaceChildren(form.form);
  };
  const picker = h("div", { class: "field" }, h("span", { class: "label", id: "rtype" }, t("res.type")),
    h("div", { class: "choice-group", role: "radiogroup", "aria-labelledby": "rtype" },
      [["MAINTENANCE", "wrench"], ["COMPLAINT", "megaphone"], ["ADMINISTRATIVE", "file-text"]].map(([v, ic]) =>
        h("label", { class: "choice" }, h("input", { type: "radio", name: "rtype", value: v, checked: v === type, onChange: () => { type = v; draw(); } }),
          icon(ic), t(`enum.RequestType.${v}`)))));
  draw();
  root.append(breadcrumb([[t("res.title"), "#/residence"], [t("res.new")]]), h("div", { style: "block-size:var(--space-4)" }),
    pageHead(t("res.new"), t("res.formLead")),
    h("div", { class: "card card-pad stack", style: "max-inline-size:48rem" }, picker, holder));
}

function statusDialog(r, done) {
  const form = buildForm([
    { name: "status", label: t("res.newStatus"), type: "select", required: true, options: r.allowed_transitions.map((s) => [s, t(`enum.RequestStatus.${s}`)]) },
    { name: "comment", label: t("res.comment"), type: "textarea", help: t("res.commentHelp") },
  ], {
    columns: 1, submitLabel: t("res.update"), cancel: () => dlg.close(),
    async onSubmit(data) {
      await post(`${BASE}/requests/${r.id}/status/`, data);
      dlg.close(); toast(t("res.updated")); done();
    },
  });
  const dlg = openDialog({ title: t("res.processTitle", { ref: r.reference }), description: t("res.processLead"), body: form.form });
}

const HISTORY_ICON = { NEW: "inbox", IN_PROGRESS: "loader", RESOLVED: "check", REJECTED: "x" };

export function detail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/requests/${ctx.params.id}/`), (r) => {
    const refresh = () => navigate(`residence/${r.id}?r=${Date.now()}`);
    root.append(breadcrumb([[session.isAdmin ? t("res.adminTitle") : t("res.title"), "#/residence"], [r.reference]]), h("div", { style: "block-size:var(--space-4)" }),
      h("div", { class: "detail" },
        h("article", { class: "stack-lg" },
          h("div", { class: "stack" },
            h("div", { class: "cluster" }, h("span", { class: "badge badge-outline num" }, r.reference), statusBadge("RequestStatus", r.status)),
            h("h1", {}, r.title)),
          dl([[t("res.type"), t(`enum.RequestType.${r.request_type}`)], [t("fields.category"), t(`enum.RequestCategory.${r.category}`)],
            [t("res.location"), locationText(r)], [t("fields.residence"), r.residence], [t("res.submittedOn"), formatDateTime(r.created_at)],
            session.isAdmin ? [t("res.student"), `${r.student_name} (${r.student_email})`] : null].filter(Boolean)),
          h("p", { class: "prose" }, r.description),
          h("section", {}, h("h2", { class: "section-title" }, t("res.history")),
            h("ol", { class: "timeline" }, r.history.map((entry) => h("li", {},
              h("span", { class: "dot" }, icon(HISTORY_ICON[entry.new_status] || "circle")),
              h("div", {},
                h("div", { class: "cluster" }, statusBadge("RequestStatus", entry.new_status),
                  h("span", { class: "when" }, `${formatDateTime(entry.changed_at)} · ${t(`enum.Role.${entry.changed_by_role}`)}`)),
                entry.comment ? h("div", { class: "comment" }, entry.comment) : null)))))),
        h("aside", { class: "stack" },
          session.isAdmin && r.allowed_transitions.length
            ? h("div", { class: "card card-pad stack" }, h("strong", {}, t("res.process")), h("p", { class: "muted", style: "font-size:var(--text-sm)" }, t("res.processHint")),
              button(t("res.changeStatus"), { iconName: "arrow-right-left", class: "btn btn-block", onClick: () => statusDialog(r, refresh) }))
            : null,
          ["RESOLVED", "REJECTED"].includes(r.status)
            ? alert(r.status === "RESOLVED" ? "success" : "danger", t(`enum.RequestStatus.${r.status}`), t("res.finalNotice"), r.status === "RESOLVED" ? "circle-check" : "circle-x")
            : alert("info", null, session.isAdmin ? t("res.transitionsInfo") : t("res.trackInfo"), "info"))));
  }, skeletonDetail());
}
