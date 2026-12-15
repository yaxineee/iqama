// Mental health & well-being: resource catalogue (UC-STU-08, UC-ADM-04) and
// extension: confidential peer support. Calm, low-density layout on purpose.
import { del, get, patch, post } from "../api.js";
import { label, t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, breadcrumb, buildForm, button, clear, confirmDialog, dataTable, dl, emptyState, enumOptions, errorState,
  formatDate, formatDateTime, h, icon, meta, openDialog, pageHead, skeletonCards, skeletonDetail, statusBadge, tabs, toast,
} from "../ui.js";
import { grid, listController, loadDetail } from "./common.js";

const BASE = "/wellbeing";
const TOPICS = ["STRESS", "LONELINESS", "ADAPTATION", "SLEEP", "STUDIES", "OTHER"];
const TYPE_ICON = { ARTICLE: "file-text", VIDEO: "circle-play", EXERCISE: "wind", LINK: "external-link" };

function sectionTabs(active) {
  const items = session.isAdmin
    ? [["resources", t("wb.resources"), "#/wellbeing"], ["supporters", t("wb.supportersAdmin"), "#/wellbeing/supporters"]]
    : [["resources", t("wb.resources"), "#/wellbeing"], ["support", t("wb.peerSupport"), "#/wellbeing/support"]];
  return h("nav", { class: "tabs", "aria-label": t("nav.wellbeing"), style: "margin-block-end:var(--space-6);inline-size:fit-content;max-inline-size:100%" },
    items.map(([key, label, href]) => h("a", { class: "tab", href, "aria-current": key === active ? "page" : null }, label)));
}

const disclaimer = () => alert("info", t("wb.disclaimerTitle"), t("wb.disclaimer"), "life-buoy");

// Quick exit: leaves the section without a history entry, so "Back" does not
// reopen a private conversation on a shared or watched screen.
const quickExit = () => button(t("wb.quickExit"), { variant: "ghost", iconName: "eye-off", title: t("wb.quickExitHint"),
  onClick: () => location.replace(`${location.pathname}#/dashboard`) });

/* ------------------------------------------------------------ resources */
function resourceCard(r) {
  return h("a", { class: "card item-card", href: `#/wellbeing/resources/${r.id}` },
    h("div", { class: "spread" }, h("span", { class: "badge badge-primary" }, icon(TYPE_ICON[r.resource_type]), t(`enum.ResourceType.${r.resource_type}`)),
      session.isAdmin && r.status !== "PUBLISHED" ? statusBadge("OfferStatus", r.status) : null),
    h("h3", {}, r.title),
    r.summary && h("p", { class: "line-clamp-3" }, r.summary),
    h("div", { class: "meta" }, meta("folder", label(`wbcat.${r.category_slug}`, r.category_name))));
}

export async function resources(root, ctx) {
  root.append(pageHead(t("nav.wellbeing"), t("wb.lead"), session.isAdmin ? [button(t("wb.newResource"), { href: "#/wellbeing/resources/new", iconName: "plus" })] : [],
    { iconName: "heart-handshake" }),
    sectionTabs("resources"), disclaimer(), h("div", { style: "block-size:var(--space-6)" }));
  let cats = [];
  try { cats = await get(`${BASE}/categories/`); } catch { /* list below shows the error */ }
  if (!cats.length && !session.isAdmin) {
    root.append(emptyState({ iconName: "leaf", title: t("wb.emptyTitle"), text: t("wb.empty") }));
    return;
  }
  listController(root, {
    load: (q) => get(`${BASE}/resources/`, q),
    renderResults: (items) => grid(items, resourceCard),
    search: t("wb.search"),
    tabs: { value: ctx.query.category || "", name: "category",
      items: [["", t("common.all")], ...cats.map((c) => [String(c.id), label(`wbcat.${c.slug}`, c.name), session.isAdmin ? null : c.resource_count])] },
    filters: [
      { name: "resource_type", label: t("wb.type"), allLabel: t("wb.allTypes"), options: enumOptions("ResourceType", ["ARTICLE", "VIDEO", "EXERCISE", "LINK"]) },
      ...(session.isAdmin ? [{ name: "status", label: t("fields.status"), allLabel: t("common.allStatuses"), options: enumOptions("OfferStatus", ["DRAFT", "PUBLISHED", "ARCHIVED"]) }] : []),
    ],
    empty: { iconName: "leaf", title: t("wb.emptyTitle"), text: t("wb.empty") },
  });
}

export function resourceDetail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/resources/${ctx.params.id}/`), (r) => {
    const act = async (path, msg) => { await post(`${BASE}/resources/${r.id}/${path}/`); toast(msg); navigate(`wellbeing/resources/${r.id}?r=${Date.now()}`); };
    const admin = session.isAdmin ? h("div", { class: "cluster" },
      button(t("common.edit"), { href: `#/wellbeing/resources/${r.id}/edit`, variant: "outline", iconName: "pencil" }),
      r.status !== "PUBLISHED" ? button(t("jobs.publish"), { iconName: "megaphone", onClick: () => act("publish", t("jobs.publishedToast")) }) : null,
      r.status !== "ARCHIVED" ? button(t("jobs.archive"), { variant: "outline", iconName: "archive", onClick: () => act("archive", t("jobs.archived")) }) : null,
      button(t("common.delete"), { variant: "danger", iconName: "trash-2", onClick: async () => {
        if (await confirmDialog({ title: t("wb.deleteTitle"), text: t("common.irreversible"), confirmLabel: t("common.delete"), danger: true })) {
          await del(`${BASE}/resources/${r.id}/`); toast(t("common.deleted")); navigate("wellbeing");
        }
      } })) : null;
    root.append(breadcrumb([[t("nav.wellbeing"), "#/wellbeing"], [r.title]]), h("div", { style: "block-size:var(--space-4)" }),
      h("article", { class: "stack-lg", style: "max-inline-size:46rem" },
        h("div", { class: "stack" },
          h("div", { class: "cluster" }, h("span", { class: "badge badge-primary" }, icon(TYPE_ICON[r.resource_type]), t(`enum.ResourceType.${r.resource_type}`)),
            h("span", { class: "badge badge-outline" }, label(`wbcat.${r.category_slug}`, r.category_name)), session.isAdmin ? statusBadge("OfferStatus", r.status) : null),
          h("h1", { style: "font-size:var(--text-3xl)" }, r.title),
          r.summary && h("p", { class: "muted", style: "font-size:var(--text-lg)" }, r.summary)),
        admin,
        r.content && h("div", { class: "prose" }, r.content),
        r.url && button(t("wb.openLink"), { href: r.url, target: "_blank", rel: "noopener noreferrer", variant: "outline", iconName: "external-link" }),
        // UC-STU-08: the notice is shown on every resource page.
        alert("info", t("wb.disclaimerTitle"), r.disclaimer, "life-buoy")));
  }, skeletonDetail());
}

async function resourceForm(root, resource) {
  const cats = await get(`${BASE}/categories/`);
  const form = buildForm([
    { name: "title", label: t("fields.title"), required: true, full: true },
    { name: "category", label: t("fields.category"), type: "select", required: true, options: cats.map((c) => [c.id, label(`wbcat.${c.slug}`, c.name)]) },
    { name: "resource_type", label: t("wb.type"), type: "select", required: true, options: enumOptions("ResourceType", ["ARTICLE", "VIDEO", "EXERCISE", "LINK"]) },
    { name: "summary", label: t("wb.summary"), full: true },
    { name: "content", label: t("wb.content"), type: "textarea", help: t("wb.contentHelp") },
    { name: "url", label: t("wb.link"), type: "url", full: true, placeholder: "https://" },
  ], {
    values: resource,
    submitLabel: resource ? t("common.saveChanges") : t("jobs.saveDraft"),
    cancel: () => history.back(),
    async onSubmit(data) {
      const saved = resource ? await patch(`${BASE}/resources/${resource.id}/`, data) : await post(`${BASE}/resources/`, data);
      toast(t("common.saved"));
      navigate(`wellbeing/resources/${saved.id}`);
    },
  });
  root.append(breadcrumb([[t("nav.wellbeing"), "#/wellbeing"], [resource ? t("common.edit") : t("wb.newResource")]]),
    h("div", { style: "block-size:var(--space-4)" }), pageHead(resource ? t("wb.editResource") : t("wb.newResource"), t("wb.resourceFormLead")),
    h("div", { class: "card card-pad", style: "max-inline-size:48rem" }, form.form));
}

export const createResource = (root) => resourceForm(root);
export const editResource = (root, ctx) => loadDetail(root, () => get(`${BASE}/resources/${ctx.params.id}/`), (r) => resourceForm(root, r), skeletonDetail());

/* ------------------------------------------------------------ peer support (extension) */
function requestCard(r) {
  const who = r.viewer_role === "STUDENT" ? t("wb.youAsked") : (r.student_name || t("wb.anonymousStudent"));
  return h("a", { class: "card item-card", href: `#/wellbeing/support/${r.id}` },
    h("div", { class: "spread" }, h("span", { class: "badge badge-outline" }, t(`enum.Topic.${r.topic}`)), statusBadge("SupportStatus", r.status)),
    // Message previews stay blurred until hovered or focused (shoulder-surfing).
    h("p", { class: "line-clamp-3 discreet", style: "color:var(--foreground)", "aria-label": r.message }, r.message),
    h("div", { class: "meta" }, meta(r.viewer_role === "STUDENT" ? "user-round" : "shield", who),
      r.supporter_name && meta("heart-handshake", r.supporter_name), meta("messages-square", String(r.message_count)), meta("clock", formatDate(r.updated_at))));
}

export async function support(root) {
  root.append(pageHead(t("wb.peerSupport"), t("wb.supportLead"),
    [quickExit(), button(t("wb.askSupport"), { href: "#/wellbeing/support/new", iconName: "message-circle-heart" })], { iconName: "heart-handshake" }),
    sectionTabs("support"),
    h("p", { class: "privacy-note", style: "margin-block-end:var(--space-4)" }, icon("lock"), t("wb.privateNote")),
    alert("warning", t("wb.emergencyTitle"), t("wb.emergency"), "phone-call"), h("div", { style: "block-size:var(--space-6)" }));
  let me = { is_supporter: false };
  try { me = await get(`${BASE}/supporters/me/`); } catch { /* treated as non-supporter */ }
  const items = [["mine", t("wb.myRequests")]];
  if (me.is_supporter) items.push(["assigned", t("wb.assignedToMe")], ["queue", t("wb.queue")]);
  if (me.is_supporter) root.append(alert("primary", t("wb.youAreSupporter"), t("wb.supporterNotice"), "heart-handshake"), h("div", { style: "block-size:var(--space-4)" }));
  listController(root, {
    load: (q) => get(`${BASE}/support-requests/`, q),
    renderResults: (list) => grid(list, requestCard),
    search: false,
    tabs: { value: "mine", name: "scope", items },
    filters: [{ name: "status", label: t("fields.status"), allLabel: t("common.allStatuses"), options: enumOptions("SupportStatus", ["OPEN", "ASSIGNED", "CLOSED"]) }],
    empty: (tab) => (tab === "queue"
      ? { iconName: "coffee", title: t("wb.queueEmptyTitle"), text: t("wb.queueEmpty") }
      : { iconName: "message-circle-heart", title: t("wb.noRequestsTitle"), text: t("wb.noRequests"),
        action: tab === "mine" ? button(t("wb.askSupport"), { href: "#/wellbeing/support/new", iconName: "plus" }) : null }),
  });
}

export async function newSupportRequest(root) {
  let supporters = [];
  try { supporters = (await get(`${BASE}/supporters/`)).results || []; } catch { /* optional */ }
  supporters = supporters.filter((s) => String(s.user_id ?? "") !== String(session.user?.id));
  const form = buildForm([
    { name: "topic", label: t("wb.topic"), type: "select", required: true, options: enumOptions("Topic", TOPICS) },
    { name: "preferred_supporter", label: t("wb.preferredSupporter"), type: "select", nullIfEmpty: true,
      placeholder: t("wb.anySupporter"), options: supporters.map((s) => [s.id, s.display_name]), help: t("wb.preferredHelp") },
    { name: "message", label: t("wb.message"), type: "textarea", required: true, help: t("wb.messageHelp") },
    { name: "is_anonymous", label: t("wb.anonymous"), type: "checkbox", help: t("wb.anonymousHelp") },
  ], {
    values: { is_anonymous: true },
    submitLabel: t("wb.send"),
    cancel: () => history.back(),
    async onSubmit(data) {
      const created = await post(`${BASE}/support-requests/`, data);
      toast(t("wb.requestSent"));
      navigate(`wellbeing/support/${created.id}`);
    },
  });
  root.append(breadcrumb([[t("wb.peerSupport"), "#/wellbeing/support"], [t("wb.askSupport")]]), h("div", { style: "block-size:var(--space-4)" }),
    pageHead(t("wb.askSupport"), t("wb.askLead"), [quickExit()]),
    h("div", { class: "stack", style: "max-inline-size:44rem" },
      alert("primary", t("wb.privacyTitle"), t("wb.privacy"), "lock"),
      h("div", { class: "card card-pad" }, form.form),
      alert("warning", t("wb.emergencyTitle"), t("wb.emergency"), "phone-call")));
}

export function supportDetail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/support-requests/${ctx.params.id}/`), async (r) => {
    const refresh = () => navigate(`wellbeing/support/${r.id}?r=${Date.now()}`);
    const thread = h("div", { class: "thread", "aria-live": "polite" });
    const canTalk = r.viewer_role === "STUDENT" || r.supporter;
    const loadThread = async () => {
      clear(thread).append(h("div", { class: "skeleton", style: "block-size:3rem;inline-size:60%" }));
      try {
        const msgs = await get(`${BASE}/support-requests/${r.id}/messages/`);
        clear(thread);
        if (!msgs.length) thread.append(h("p", { class: "muted", style: "font-size:var(--text-sm)" }, t("wb.noMessages")));
        msgs.forEach((m) => thread.append(h("div", { class: `bubble ${m.is_mine ? "bubble-mine" : "bubble-theirs"}` },
          m.body, h("span", { class: "when" }, `${t(`enum.Author.${m.author_role}`)} · ${formatDateTime(m.created_at)}`))));
      } catch (err) {
        clear(thread).append(err.status === 403 ? h("p", { class: "muted" }, t("wb.claimToRead")) : errorState(err, loadThread));
      }
    };
    const composer = r.status !== "CLOSED" ? buildForm([{ name: "body", label: t("wb.reply"), type: "textarea", required: true, attrs: { rows: 3 } }], {
      columns: 1, submitLabel: t("wb.sendMessage"),
      async onSubmit(data, f) { await post(`${BASE}/support-requests/${r.id}/messages/`, data); f.controls.body.el.value = ""; loadThread(); },
    }) : null;

    const actions = [];
    if (r.viewer_role === "SUPPORTER" && r.status === "OPEN") {
      actions.push(button(t("wb.take"), { iconName: "hand-heart", onClick: async () => { await post(`${BASE}/support-requests/${r.id}/claim/`); toast(t("wb.taken")); refresh(); } }));
    }
    if (r.status !== "CLOSED" && (r.viewer_role === "STUDENT" || r.status === "ASSIGNED")) {
      actions.push(button(t("wb.closeConversation"), { variant: "outline", iconName: "circle-check-big", onClick: async () => {
        if (await confirmDialog({ title: t("wb.closeTitle"), text: t("wb.closeText"), confirmLabel: t("wb.closeConversation") })) {
          await post(`${BASE}/support-requests/${r.id}/close/`); toast(t("wb.closed")); refresh();
        }
      } }));
    }
    root.append(h("div", { class: "spread" }, breadcrumb([[t("wb.peerSupport"), "#/wellbeing/support"], [t(`enum.Topic.${r.topic}`)]]), quickExit()),
      h("div", { style: "block-size:var(--space-2)" }),
      h("div", { class: "detail" },
        h("section", { class: "stack-lg" },
          h("div", { class: "stack" }, h("div", { class: "cluster" }, h("span", { class: "badge badge-outline" }, t(`enum.Topic.${r.topic}`)), statusBadge("SupportStatus", r.status)),
            h("h1", { style: "font-size:var(--text-2xl)" }, r.viewer_role === "STUDENT" ? t("wb.yourRequest") : t("wb.requestFrom", { name: r.student_name || t("wb.anonymousStudent") })),
            h("p", { class: "privacy-note" }, icon("lock"), t("wb.privateNote"))),
          h("div", { class: "card card-pad stack" }, h("strong", {}, t("wb.initialMessage")), h("p", { class: "prose", style: "font-size:var(--text-sm)" }, r.message)),
          canTalk ? h("div", { class: "stack" }, h("h2", { class: "section-title", style: "margin:0" }, t("wb.conversation")), thread, composer?.form) : null),
        h("aside", { class: "stack" },
          h("div", { class: "card card-pad stack" }, dl([[t("wb.supporter"), r.supporter_name || t("wb.waitingSupporter")],
            [t("wb.visibility"), r.is_anonymous ? t("wb.anonymousShort") : t("wb.namedShort")], [t("fields.date"), formatDate(r.created_at)]])),
          actions.length ? h("div", { class: "card card-pad stack" }, actions.map((b) => { b.classList.add("btn-block"); return b; })) : null,
          alert("warning", t("wb.emergencyTitle"), t("wb.emergency"), "phone-call"))));
    if (canTalk) loadThread();
  }, skeletonDetail());
}

/* ------------------------------------------------------------ admin: supporters */
export async function manageSupporters(root) {
  root.append(pageHead(t("nav.wellbeing"), t("wb.adminLead"), [button(t("wb.addSupporter"), { iconName: "user-plus", onClick: () => addSupporter(reload) })]),
    sectionTabs("supporters"));
  const overview = h("div", {});
  const listBox = h("div", {});
  root.append(alert("primary", t("wb.confidentialTitle"), t("wb.confidentialAdmin"), "lock"), h("div", { style: "block-size:var(--space-4)" }), overview,
    h("h2", { class: "section-title" }, t("wb.supportersAdmin")), listBox);

  async function reload() {
    clear(overview).append(skeletonCards(3));
    try {
      const o = await get(`${BASE}/support-requests/overview/`);
      clear(overview).append(h("div", { class: "stats-grid" },
        ["OPEN", "ASSIGNED", "CLOSED"].map((s) => h("div", { class: "card card-pad stat" },
          h("span", { class: "label" }, t(`enum.SupportStatus.${s}`)), h("span", { class: "value" }, String(o.by_status[s] || 0)))),
        h("div", { class: "card card-pad stat" }, h("span", { class: "label" }, t("wb.availableSupporters")), h("span", { class: "value" }, String(o.available_supporters)))));
    } catch (err) { clear(overview).append(errorState(err, reload)); }
    clear(listBox).append(skeletonCards(2));
    try {
      const data = await get(`${BASE}/supporters/`);
      const rows = data.results || data;
      clear(listBox).append(rows.length ? dataTable([
        { label: t("fields.name"), className: "primary-cell", key: "display_name" },
        { label: t("wb.topics"), render: (s) => (s.topics ? s.topics.split(",").map((x) => t(`enum.Topic.${x}`)).join(", ") : t("common.all")) },
        { label: t("wb.activeConversations"), render: (s) => h("span", { class: "num" }, String(s.active_requests)) },
        { label: t("fields.status"), render: (s) => h("span", { class: `badge ${s.is_available ? "badge-success" : ""}` }, s.is_available ? t("wb.available") : t("wb.unavailable")) },
        { label: t("common.actions"), className: "actions", render: (s) => h("div", { class: "cluster", style: "justify-content:flex-end" },
          button(s.is_available ? t("wb.pause") : t("wb.resume"), { variant: "outline", size: "sm", onClick: async () => {
            await patch(`${BASE}/supporters/${s.id}/`, { is_available: !s.is_available }); toast(t("common.saved")); reload();
          } }),
          button(null, { variant: "ghost", size: "sm", iconName: "trash-2", "aria-label": t("common.delete"), onClick: async () => {
            if (await confirmDialog({ title: t("wb.removeSupporter"), text: t("wb.removeSupporterText"), confirmLabel: t("common.delete"), danger: true })) {
              await del(`${BASE}/supporters/${s.id}/`); toast(t("common.deleted")); reload();
            }
          } })) },
      ], rows) : emptyState({ iconName: "heart-handshake", title: t("wb.noSupportersTitle"), text: t("wb.noSupporters") }));
    } catch (err) { clear(listBox).append(errorState(err, reload)); }
  }
  reload();
}

function addSupporter(done) {
  const form = buildForm([
    { name: "email", label: t("wb.studentEmail"), type: "email", required: true, help: t("wb.studentEmailHelp") },
    { name: "bio", label: t("wb.bio") },
    { name: "topics", label: t("wb.topics"), help: t("wb.topicsHelp"), placeholder: "STRESS, SLEEP" },
  ], {
    columns: 1, submitLabel: t("wb.addSupporter"), cancel: () => dlg.close(),
    async onSubmit(data) { await post(`${BASE}/supporters/`, data); dlg.close(); toast(t("wb.supporterAdded")); done(); },
  });
  const dlg = openDialog({ title: t("wb.addSupporter"), description: t("wb.addSupporterLead"), body: form.form });
}
