// Job offers (UC-STU-04, UC-ADM-02) + extension: local businesses and applications.
import { del, get, patch, post } from "../api.js";
import { t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, breadcrumb, buildForm, button, confirmDialog, dataTable, dl, enumOptions, formatDate, h, meta, monogram, openDialog,
  pageHead, promptDialog, skeletonDetail, statusBadge, toast,
} from "../ui.js";
import { listController, loadDetail } from "./common.js";

const BASE = "/jobs";
const CONTRACTS = ["PART_TIME", "TEMPORARY", "INTERNSHIP", "FREELANCE", "FULL_TIME", "OTHER"];

// Job board: one offer per row so title, employer and deadline compare at a glance.
function card(o) {
  return h("a", { class: "row-item", href: `#/jobs/${o.id}` },
    monogram(o.company_name),
    h("div", { class: "row-main" },
      h("h3", { class: "line-clamp-2" }, o.title),
      h("span", { class: "row-sub" }, o.company_name),
      h("div", { class: "meta" }, meta("map-pin", o.location),
      o.deadline && meta("calendar-clock", t("jobs.deadlineValue", { date: formatDate(o.deadline) })),
      o.my_application_status && meta("send", t(`enum.ApplicationStatus.${o.my_application_status}`)),
      o.applications_count !== null && o.applications_count !== undefined && meta("users", t("jobs.applicationsCount", { n: o.applications_count })))),
    h("div", { class: "row-side" }, h("span", { class: "badge badge-primary" }, t(`enum.Contract.${o.contract_type}`)),
      o.status !== "PUBLISHED" ? statusBadge("OfferStatus", o.status) : o.is_closed ? h("span", { class: "badge" }, t("jobs.closed")) : null));
}

export function list(root) {
  const manage = session.isAdmin || session.isEmployer;
  root.append(pageHead(session.isEmployer ? t("nav.myOffers") : t("nav.jobs"),
    session.isEmployer ? t("jobs.employerLead") : t("jobs.lead"),
    [manage && button(t("jobs.new"), { href: "#/jobs/new", iconName: "plus" }),
      button(session.isStudent ? t("jobs.myApplications") : t("jobs.applications"), { href: "#/jobs/applications", variant: "outline", iconName: "inbox" })].filter(Boolean),
    { iconName: "briefcase" }));

  const tabs = session.isAdmin
    ? { value: "PUBLISHED", items: [["PUBLISHED", t("enum.OfferStatus.PUBLISHED")], ["PENDING_REVIEW", t("jobs.toReview")], ["DRAFT", t("enum.OfferStatus.DRAFT")], ["ARCHIVED", t("enum.OfferStatus.ARCHIVED")]], name: "status" }
    : session.isEmployer
      ? { value: "mine", items: [["mine", t("jobs.tabMine")], ["all", t("jobs.tabAll")]], query: (v) => (v === "mine" ? { mine: "true" } : { status: "PUBLISHED" }) }
      : { value: "open", items: [["open", t("jobs.tabOpen")], ["all", t("jobs.tabAllPublished")]], query: (v) => (v === "open" ? { open: "true" } : {}) };
  listController(root, {
    load: (q) => get(`${BASE}/offers/`, q),
    renderResults: (items) => h("div", { class: "row-list" }, items.map(card)),
    search: t("jobs.search"),
    tabs,
    filters: [{ name: "contract_type", label: t("jobs.contract"), allLabel: t("jobs.allContracts"), options: enumOptions("Contract", CONTRACTS) }],
    empty: { iconName: "briefcase", title: t("jobs.emptyTitle"), text: session.isEmployer ? t("jobs.emptyEmployer") : t("jobs.empty"),
      action: manage ? button(t("jobs.new"), { href: "#/jobs/new", iconName: "plus" }) : null },
  });
}

function spec() {
  return [
    { name: "title", label: t("fields.title"), required: true, full: true },
    session.isAdmin && { name: "company_name", label: t("fields.companyName"), required: true },
    { name: "location", label: t("jobs.location"), required: true },
    { name: "contract_type", label: t("jobs.contract"), type: "select", required: true, options: enumOptions("Contract", CONTRACTS) },
    { name: "deadline", label: t("jobs.deadline"), type: "date", nullIfEmpty: true },
    { name: "salary_info", label: t("jobs.salary"), help: t("jobs.salaryHelp") },
    { name: "description", label: t("fields.description"), type: "textarea", required: true },
    { name: "accepts_applications", label: t("jobs.acceptsApplications"), type: "checkbox", help: t("jobs.acceptsApplicationsHelp") },
    { name: "how_to_apply", label: t("jobs.howToApply"), help: t("jobs.howToApplyHelp"), full: true },
  ].filter(Boolean);
}

function formPage(root, offer) {
  const form = buildForm(spec(), {
    values: offer || { company_name: session.user?.company_name },
    submitLabel: offer ? t("common.saveChanges") : t("jobs.saveDraft"),
    cancel: () => history.back(),
    async onSubmit(data) {
      if (session.isEmployer) data.company_name = session.user?.company_name || offer?.company_name || "";
      const saved = offer ? await patch(`${BASE}/offers/${offer.id}/`, data) : await post(`${BASE}/offers/`, data);
      toast(offer ? t("common.saved") : t("jobs.draftSaved"));
      navigate(`jobs/${saved.id}`);
    },
  });
  root.append(breadcrumb([[t("nav.jobs"), "#/jobs"], [offer ? t("common.edit") : t("jobs.new")]]),
    h("div", { style: "block-size:var(--space-4)" }),
    pageHead(offer ? t("jobs.editTitle") : t("jobs.new"), session.isEmployer ? t("jobs.employerFormLead") : t("jobs.formLead")),
    offer?.status === "PUBLISHED" && session.isEmployer ? alert("warning", null, t("jobs.editReReview"), "triangle-alert") : null,
    h("div", { class: "card card-pad", style: "max-inline-size:48rem;margin-block-start:var(--space-4)" }, form.form));
}

export const create = (root) => formPage(root);
export const edit = (root, ctx) => loadDetail(root, () => get(`${BASE}/offers/${ctx.params.id}/`), (o) => formPage(root, o), skeletonDetail());

function applyDialog(offer, done) {
  const form = buildForm([
    { name: "message", label: t("jobs.motivation"), type: "textarea", required: true, help: t("jobs.motivationHelp") },
    { name: "contact_phone", label: t("fields.phone"), type: "tel" },
  ], {
    columns: 1, submitLabel: t("jobs.apply"), values: { contact_phone: session.user?.phone },
    cancel: () => dlg.close(),
    async onSubmit(data) {
      await post(`${BASE}/offers/${offer.id}/apply/`, data);
      dlg.close();
      toast(t("jobs.applied"));
      done();
    },
  });
  const dlg = openDialog({ title: t("jobs.applyTitle", { title: offer.title }), description: t("jobs.applyLead", { company: offer.company_name }), body: form.form });
}

export function detail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/offers/${ctx.params.id}/`), (o) => {
    const refresh = () => navigate(`jobs/${o.id}?r=${Date.now()}`);
    const act = async (path, msg, body) => { await post(`${BASE}/offers/${o.id}/${path}/`, body); toast(msg); refresh(); };
    const canManage = session.isAdmin || o.is_mine;
    const actions = [];
    if (session.isStudent && o.accepts_applications) {
      if (!o.my_application_status || o.my_application_status === "WITHDRAWN") {
        actions.push(button(t("jobs.apply"), { iconName: "send", disabled: o.is_closed, onClick: () => applyDialog(o, refresh) }));
      }
    }
    if (canManage) {
      if (o.status !== "ARCHIVED") actions.push(button(t("common.edit"), { href: `#/jobs/${o.id}/edit`, variant: "outline", iconName: "pencil" }));
      if (session.isEmployer && o.status === "DRAFT") actions.push(button(t("jobs.submit"), { iconName: "send", onClick: () => act("submit", t("jobs.submitted")) }));
      if (session.isAdmin && ["DRAFT", "PENDING_REVIEW", "ARCHIVED"].includes(o.status)) actions.push(button(t("jobs.publish"), { iconName: "megaphone", onClick: () => act("publish", t("jobs.publishedToast")) }));
      if (session.isAdmin && o.status === "PENDING_REVIEW") actions.push(button(t("jobs.reject"), { variant: "outline", iconName: "undo-2", onClick: async () => {
        const note = await promptDialog({ title: t("jobs.rejectTitle"), text: t("jobs.rejectText"), label: t("moderation.reason"), required: true });
        if (note) await act("reject", t("jobs.rejected"), { note });
      } }));
      if (o.status !== "ARCHIVED") actions.push(button(t("jobs.archive"), { variant: "outline", iconName: "archive", onClick: () => act("archive", t("jobs.archived")) }));
      actions.push(button(t("common.delete"), { variant: "danger", iconName: "trash-2", onClick: async () => {
        if (await confirmDialog({ title: t("jobs.deleteTitle"), text: t("common.irreversible"), confirmLabel: t("common.delete"), danger: true })) {
          await del(`${BASE}/offers/${o.id}/`); toast(t("common.deleted")); navigate("jobs");
        }
      } }));
    }
    root.append(
      breadcrumb([[t("nav.jobs"), "#/jobs"], [o.title]]),
      h("div", { style: "block-size:var(--space-4)" }),
      h("div", { class: "detail" },
        h("article", { class: "stack-lg" },
          h("div", { class: "stack" },
            h("div", { class: "cluster" }, h("span", { class: "badge badge-primary" }, t(`enum.Contract.${o.contract_type}`)),
              statusBadge("OfferStatus", o.status), o.is_closed && h("span", { class: "badge" }, t("jobs.closed"))),
            h("h1", {}, o.title),
            h("p", { class: "muted", style: "font-size:var(--text-lg)" }, o.company_name)),
          o.review_note ? alert("warning", t("jobs.reviewNote"), o.review_note, "message-square-warning") : null,
          o.status === "PENDING_REVIEW" && o.is_mine ? alert("info", null, t("jobs.pendingInfo"), "hourglass") : null,
          o.my_application_status ? alert("primary", t("jobs.yourApplication"), t(`enum.ApplicationStatus.${o.my_application_status}`), "send") : null,
          dl([[t("jobs.location"), o.location], [t("jobs.salary"), o.salary_info], [t("jobs.deadline"), formatDate(o.deadline)],
            [t("common.published"), formatDate(o.published_at)]]),
          h("p", { class: "prose" }, o.description)),
        h("aside", { class: "stack" },
          h("div", { class: "card card-pad stack" },
            h("strong", {}, t("jobs.howToApply")),
            h("p", { style: "overflow-wrap:anywhere" }, o.accepts_applications ? t("jobs.applyOnIqama") : o.how_to_apply),
            o.accepts_applications && o.how_to_apply ? h("p", { class: "help" }, o.how_to_apply) : null),
          actions.length ? h("div", { class: "card card-pad stack" }, actions.map((b) => { b.classList.add("btn-block"); return b; })) : null,
          canManage && o.applications_count ? button(t("jobs.viewApplications", { n: o.applications_count }), { href: `#/jobs/applications?offer=${o.id}`, variant: "outline", class: "btn btn-outline btn-block" }) : null)));
  }, skeletonDetail());
}

export function applications(root, ctx) {
  root.append(breadcrumb([[t("nav.jobs"), "#/jobs"], [session.isStudent ? t("jobs.myApplications") : t("jobs.applications")]]),
    h("div", { style: "block-size:var(--space-4)" }),
    pageHead(session.isStudent ? t("jobs.myApplications") : t("jobs.applications"), session.isStudent ? t("jobs.myApplicationsLead") : t("jobs.applicationsLead")));
  const ctrl = listController(root, {
    load: (q) => get(`${BASE}/applications/`, { ...q, offer: ctx.query.offer }),
    search: false,
    filters: [{ name: "status", label: t("fields.status"), allLabel: t("common.allStatuses"),
      options: enumOptions("ApplicationStatus", ["SUBMITTED", "REVIEWED", "ACCEPTED", "REJECTED", "WITHDRAWN"]) }],
    renderResults: (items) => dataTable([
      { label: t("jobs.offer"), className: "primary-cell", render: (a) => h("a", { href: `#/jobs/${a.offer}` }, a.offer_title) },
      session.isStudent ? { label: t("fields.companyName"), key: "company_name" }
        : { label: t("jobs.applicant"), render: (a) => h("div", {}, h("div", {}, a.student_name), h("a", { href: `mailto:${a.student_email}`, class: "muted", style: "font-size:var(--text-xs)" }, a.student_email)) },
      { label: t("fields.date"), render: (a) => formatDate(a.created_at) },
      { label: t("fields.status"), render: (a) => statusBadge("ApplicationStatus", a.status) },
      { label: t("common.actions"), className: "actions", render: (a) => applicationActions(a, ctrl) },
    ], items),
    empty: { iconName: "inbox", title: t("jobs.noApplicationsTitle"), text: session.isStudent ? t("jobs.noApplicationsStudent") : t("jobs.noApplications") },
  });
}

function applicationActions(a, ctrl) {
  const view = button(null, { variant: "ghost", size: "sm", iconName: "eye", "aria-label": t("common.view"), "data-tooltip": t("common.view"), onClick: () => {
    const dlg = openDialog({
      title: a.offer_title, description: `${a.student_name} · ${formatDate(a.created_at)}`,
      body: h("div", { class: "stack" }, h("p", { class: "prose" }, a.message),
        dl([[t("fields.phone"), a.contact_phone], [t("fields.email"), a.student_email], [t("jobs.employerNote"), a.employer_note]])),
      actions: [button(t("common.close"), { variant: "outline", onClick: () => dlg.close() })],
    });
  } });
  const nodes = [view];
  const closed = ["ACCEPTED", "REJECTED", "WITHDRAWN"].includes(a.status);
  if (session.isStudent && !closed) {
    nodes.push(button(t("jobs.withdraw"), { variant: "ghost", size: "sm", onClick: async () => {
      if (await confirmDialog({ title: t("jobs.withdrawTitle"), text: t("jobs.withdrawText"), confirmLabel: t("jobs.withdraw") })) {
        await post(`${BASE}/applications/${a.id}/withdraw/`); toast(t("jobs.withdrawn")); ctrl.reload();
      }
    } }));
  }
  if (!session.isStudent && !closed) {
    const decide = async (status) => {
      const note = await promptDialog({ title: t(`jobs.decide.${status}`), label: t("jobs.employerNote") });
      if (note === null) return;
      await post(`${BASE}/applications/${a.id}/decide/`, { status, note }); toast(t("common.saved")); ctrl.reload();
    };
    nodes.push(button(t("jobs.accept"), { variant: "outline", size: "sm", onClick: () => decide("ACCEPTED") }),
      button(t("jobs.decline"), { variant: "ghost", size: "sm", onClick: () => decide("REJECTED") }));
  }
  return h("div", { class: "cluster", style: "justify-content:flex-end" }, nodes);
}
