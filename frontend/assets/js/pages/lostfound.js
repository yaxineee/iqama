// Lost & found (UC-STU-05/06/07, UC-ADM-06) + extension: private recovery requests.
import { del, get, patch, post } from "../api.js";
import { t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, breadcrumb, buildForm, button, confirmDialog, dataTable, dl, enumOptions, formatDate, formatDateTime, h, icon,
  meta, openDialog, pageHead, promptDialog, skeletonDetail, statusBadge, toast,
} from "../ui.js";
import { grid, listController, loadDetail } from "./common.js";

const BASE = "/lost-found";
const CATEGORIES = ["DOCUMENTS", "KEYS", "ELECTRONICS", "CLOTHING", "BAGS", "OTHER"];
const CAT_ICON = { DOCUMENTS: "id-card", KEYS: "key-round", ELECTRONICS: "smartphone", CLOTHING: "shirt", BAGS: "backpack", OTHER: "package" };

function card(r) {
  return h("a", { class: "card item-card report-card", href: `#/lost-found/${r.id}`, "data-type": r.report_type },
    h("div", { class: "spread" },
      h("span", { class: `badge ${r.report_type === "LOST" ? "badge-warning" : "badge-info"}` }, t(`enum.ReportType.${r.report_type}`)),
      r.status !== "OPEN" ? statusBadge("ReportStatus", r.status) : null),
    h("h3", { class: "line-clamp-2" }, r.title),
    h("p", { class: "line-clamp-2" }, r.description),
    h("div", { class: "meta" }, meta(CAT_ICON[r.category], t(`enum.ItemCategory.${r.category}`)), meta("map-pin", r.place),
      meta("calendar", formatDate(r.event_date)), r.pending_claims ? meta("bell", t("lf.pendingClaims", { n: r.pending_claims })) : null));
}

export function list(root, ctx) {
  root.append(pageHead(t("nav.lostfound"), t("lf.lead"), [
    session.isStudent && button(t("lf.new"), { href: "#/lost-found/new", iconName: "plus" }),
    button(t("lf.claimsTitle"), { href: "#/lost-found/claims", variant: "outline", iconName: "messages-square" }),
  ].filter(Boolean), { iconName: "search-check" }));
  listController(root, {
    load: (q) => get(`${BASE}/reports/`, q),
    renderResults: (items) => grid(items, card),
    search: t("lf.search"),
    tabs: {
      value: ctx.query.tab || "all",
      items: [["all", t("common.all")], ["LOST", t("enum.ReportType.LOST")], ["FOUND", t("enum.ReportType.FOUND")],
        ...(session.isStudent ? [["mine", t("lf.tabMine")]] : []), ...(session.isAdmin ? [["HIDDEN", t("market.tabHidden")]] : [])],
      query: (v) => (v === "mine" ? { mine: "true" } : v === "HIDDEN" ? { status: "HIDDEN" } : v === "all" ? {} : { report_type: v }),
    },
    filters: [
      { name: "category", label: t("fields.category"), allLabel: t("market.allCategories"), options: enumOptions("ItemCategory", CATEGORIES) },
      { name: "date_from", label: t("lf.since"), allLabel: t("lf.anyDate"), options: [
        [isoDaysAgo(7), t("lf.last7")], [isoDaysAgo(30), t("lf.last30")]] },
    ],
    empty: (tab) => tab === "mine"
      ? { iconName: "search-check", title: t("lf.emptyMineTitle"), text: t("lf.emptyMine"), action: button(t("lf.new"), { href: "#/lost-found/new", iconName: "plus" }) }
      : { iconName: "search-check", title: t("lf.emptyTitle"), text: t("lf.empty") },
  });
}

function isoDaysAgo(n) {
  const d = new Date(Date.now() - n * 86400000);
  return d.toISOString().slice(0, 10);
}

function formPage(root, report) {
  const today = new Date().toISOString().slice(0, 10);
  const form = buildForm([
    { name: "report_type", label: t("lf.type"), type: "choice", required: true,
      options: [["LOST", t("lf.iLost"), "circle-help"], ["FOUND", t("lf.iFound"), "hand-heart"]] },
    { name: "title", label: t("fields.title"), required: true, full: true, placeholder: t("lf.titlePlaceholder") },
    { name: "category", label: t("fields.category"), type: "select", required: true, options: enumOptions("ItemCategory", CATEGORIES) },
    { name: "event_date", label: t("lf.date"), type: "date", required: true, attrs: { max: today } },
    { name: "place", label: t("lf.place"), full: true },
    { name: "description", label: t("fields.description"), type: "textarea", required: true, help: t("lf.descriptionHelp") },
    { name: "contact_info", label: t("fields.contact"), required: true, full: true, help: t("lf.contactHelp") },
  ], {
    values: report || { event_date: today, contact_info: session.user?.phone || session.user?.email || "" },
    submitLabel: report ? t("common.saveChanges") : t("lf.publish"),
    cancel: () => history.back(),
    async onSubmit(data) {
      const saved = report ? await patch(`${BASE}/reports/${report.id}/`, data) : await post(`${BASE}/reports/`, data);
      toast(report ? t("common.saved") : t("lf.published"));
      navigate(`lost-found/${saved.id}`);
    },
  });
  root.append(breadcrumb([[t("nav.lostfound"), "#/lost-found"], [report ? t("common.edit") : t("lf.new")]]),
    h("div", { style: "block-size:var(--space-4)" }), pageHead(report ? t("lf.editTitle") : t("lf.new"), t("lf.formLead")),
    h("div", { class: "card card-pad", style: "max-inline-size:48rem" }, form.form));
}

export const create = (root) => formPage(root);
export const edit = (root, ctx) => loadDetail(root, () => get(`${BASE}/reports/${ctx.params.id}/`), (r) => formPage(root, r), skeletonDetail());

function claimDialog(r, done) {
  const form = buildForm([
    { name: "message", label: r.report_type === "FOUND" ? t("lf.proof") : t("lf.whereFound"), type: "textarea", required: true },
    { name: "claimant_contact", label: t("fields.contact"), required: true },
  ], {
    columns: 1, submitLabel: t("lf.sendClaim"), values: { claimant_contact: session.user?.phone || session.user?.email },
    cancel: () => dlg.close(),
    async onSubmit(data) {
      await post(`${BASE}/reports/${r.id}/claim/`, data);
      dlg.close(); toast(t("lf.claimSent")); done();
    },
  });
  const dlg = openDialog({ title: r.report_type === "FOUND" ? t("lf.claimFound") : t("lf.claimLost"), description: t("lf.claimLead"), body: form.form });
}

async function claimsPanel(r) {
  const claims = await get(`${BASE}/reports/${r.id}/claims/`);
  if (!claims.length) return h("div", { class: "card card-pad" }, h("p", { class: "muted" }, t("lf.noClaims")));
  return h("div", { class: "stack" }, claims.map((c) => h("div", { class: "card card-pad stack" },
    h("div", { class: "spread" }, h("strong", {}, c.claimant_name), statusBadge("ClaimStatus", c.status)),
    h("p", { class: "prose", style: "font-size:var(--text-sm)" }, c.message),
    h("p", { class: "muted", style: "font-size:var(--text-sm)" }, icon("phone", { style: "display:inline;inline-size:1rem" }), " ", c.claimant_contact),
    c.status === "PENDING" && !session.isAdmin ? h("div", { class: "cluster" },
      button(t("lf.accept"), { size: "sm", onClick: async () => { await post(`${BASE}/claims/${c.id}/accept/`); toast(t("lf.accepted")); navigate(`lost-found/${r.id}?r=${Date.now()}`); } }),
      button(t("lf.decline"), { size: "sm", variant: "outline", onClick: async () => { await post(`${BASE}/claims/${c.id}/decline/`); toast(t("common.saved")); navigate(`lost-found/${r.id}?r=${Date.now()}`); } }))
      : null)));
}

export function detail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/reports/${ctx.params.id}/`), async (r) => {
    const refresh = () => navigate(`lost-found/${r.id}?r=${Date.now()}`);
    const act = async (path, msg, body) => { await post(`${BASE}/reports/${r.id}/${path}/`, body); toast(msg); refresh(); };
    const actions = [];
    if (r.is_owner && r.status === "OPEN") {
      actions.push(button(t("lf.resolve"), { iconName: "circle-check-big", onClick: async () => {
        if (await confirmDialog({ title: t("lf.resolveTitle"), text: t("lf.resolveText"), confirmLabel: t("lf.resolve") })) await act("resolve", t("lf.resolved"));
      } }), button(t("common.edit"), { href: `#/lost-found/${r.id}/edit`, variant: "outline", iconName: "pencil" }));
    }
    if (session.isStudent && !r.is_owner && r.status === "OPEN" && !r.my_claim_status) {
      actions.push(button(r.report_type === "FOUND" ? t("lf.itsMine") : t("lf.iFoundIt"), { iconName: "hand", onClick: () => claimDialog(r, refresh) }));
    }
    if (session.isAdmin) {
      actions.push(r.status === "HIDDEN"
        ? button(t("moderation.restore"), { variant: "outline", iconName: "eye", onClick: () => act("restore", t("moderation.restored")) })
        : button(t("moderation.hide"), { variant: "outline", iconName: "eye-off", onClick: async () => {
          const reason = await promptDialog({ title: t("moderation.hideTitle"), text: t("moderation.hideText"), label: t("moderation.reason") });
          if (reason !== null) await act("hide", t("moderation.hidden"), { reason });
        } }));
    }
    if (r.is_owner || session.isAdmin) {
      actions.push(button(t("common.delete"), { variant: "danger", iconName: "trash-2", onClick: async () => {
        if (await confirmDialog({ title: t("lf.deleteTitle"), text: t("common.irreversible"), confirmLabel: t("common.delete"), danger: true })) {
          await del(`${BASE}/reports/${r.id}/`); toast(t("common.deleted")); navigate("lost-found");
        }
      } }));
    }
    const claims = r.is_owner || session.isAdmin ? await claimsPanel(r).catch(() => null) : null;
    root.append(
      breadcrumb([[t("nav.lostfound"), "#/lost-found"], [r.title]]),
      h("div", { style: "block-size:var(--space-4)" }),
      h("div", { class: "detail" },
        h("article", { class: "stack-lg" },
          h("div", { class: "stack" },
            h("div", { class: "cluster" }, h("span", { class: `badge ${r.report_type === "LOST" ? "badge-warning" : "badge-info"}` }, t(`enum.ReportType.${r.report_type}`)),
              statusBadge("ReportStatus", r.status)),
            h("h1", {}, r.title)),
          r.status === "HIDDEN" ? alert("danger", t("moderation.hiddenTitle"), r.moderation_reason || t("moderation.hiddenText"), "eye-off") : null,
          r.my_claim_status ? alert("primary", t("lf.yourClaim"), t(`enum.ClaimStatus.${r.my_claim_status}`) + (r.my_claim_status === "ACCEPTED" ? ` · ${t("lf.acceptedNext")}` : ""), "hand") : null,
          dl([[t("fields.category"), t(`enum.ItemCategory.${r.category}`)], [t("lf.date"), formatDate(r.event_date)], [t("lf.place"), r.place],
            [t("common.published"), formatDateTime(r.created_at)]]),
          h("p", { class: "prose" }, r.description),
          claims ? h("section", { class: "stack" }, h("h2", { class: "section-title", style: "margin:0" }, t("lf.claimsReceived")), claims) : null),
        h("aside", { class: "stack" },
          h("div", { class: "card card-pad stack" },
            h("div", { class: "cluster" }, h("span", { class: "avatar" }, (r.author_name || "?")[0]),
              h("div", {}, h("strong", {}, r.author_name), h("p", { class: "muted", style: "font-size:var(--text-xs)" }, t("lf.author")))),
            h("div", { class: "field" }, h("span", { class: "label" }, t("fields.contact")), h("p", { style: "overflow-wrap:anywhere" }, r.contact_info)),
            h("p", { class: "help" }, t("lf.safety"))),
          actions.length ? h("div", { class: "card card-pad stack" }, actions.map((b) => { b.classList.add("btn-block"); return b; })) : null)));
  }, skeletonDetail());
}

export function claims(root) {
  root.append(breadcrumb([[t("nav.lostfound"), "#/lost-found"], [t("lf.claimsTitle")]]), h("div", { style: "block-size:var(--space-4)" }),
    pageHead(t("lf.claimsTitle"), t("lf.claimsLead")));
  listController(root, {
    load: (q) => get(`${BASE}/claims/`, q),
    search: false,
    filters: [{ name: "status", label: t("fields.status"), allLabel: t("common.allStatuses"), options: enumOptions("ClaimStatus", ["PENDING", "ACCEPTED", "DECLINED"]) }],
    renderResults: (items) => dataTable([
      { label: t("lf.report"), className: "primary-cell", render: (c) => h("a", { href: `#/lost-found/${c.report}` }, c.report_title) },
      { label: t("lf.direction"), render: (c) => (String(c.claimant_id) === String(session.user?.id) ? t("lf.sent") : t("lf.received")) },
      { label: t("lf.from"), key: "claimant_name" },
      { label: t("fields.date"), render: (c) => formatDate(c.created_at) },
      { label: t("fields.status"), render: (c) => statusBadge("ClaimStatus", c.status) },
    ], items, { onRow: (c) => navigate(`lost-found/${c.report}`) }),
    empty: { iconName: "messages-square", title: t("lf.noClaimsTitle"), text: t("lf.noClaimsText") },
  });
}
