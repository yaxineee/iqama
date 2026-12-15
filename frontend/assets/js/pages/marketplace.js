// Marketplace & services (UC-STU-01/02/03, UC-STU-14, UC-ADM-06).
import { del, get, patch, post } from "../api.js";
import { label, t } from "../i18n.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import {
  alert, avatar, breadcrumb, buildForm, button, confirmDialog, dl, enumOptions, formatDate, formatMoney, h, icon, meta,
  pageHead, promptDialog, skeletonDetail, statusBadge, toast,
} from "../ui.js";
import { grid, listController, loadDetail } from "./common.js";

const BASE = "/marketplace";
let categoriesCache = null;

async function categories() {
  categoriesCache ||= await get(`${BASE}/categories/`);
  return categoriesCache;
}

function typeLabel(l) {
  return l.listing_type === "ITEM" ? t(`enum.Transaction.${l.transaction_type}`) : t(`enum.Direction.${l.service_direction}`);
}

function priceLabel(l) {
  if (l.listing_type === "ITEM" && l.transaction_type === "EXCHANGE") return t("market.exchange");
  if (l.price) return formatMoney(l.price);
  if (l.budget) return t("market.budgetValue", { value: formatMoney(l.budget) });
  return t("market.priceOnRequest");
}

// Buyers scan price first, then what it is, then who sells it.
function card(l) {
  const priced = Boolean(l.price || l.budget) && !(l.listing_type === "ITEM" && l.transaction_type === "EXCHANGE");
  return h("a", { class: "card item-card listing-card", href: `#/marketplace/${l.id}` },
    h("div", { class: "spread" },
      h("span", { class: `price num${priced ? "" : " soft"}` }, priceLabel(l)),
      l.status !== "ACTIVE" ? statusBadge("ListingStatus", l.status) : h("span", { class: "badge badge-outline" }, typeLabel(l))),
    h("h3", { class: "line-clamp-2" }, l.title),
    h("p", { class: "line-clamp-2" }, l.description),
    h("div", { class: "meta" }, meta(l.listing_type === "ITEM" ? "package" : "hand-helping", label(`cat.${l.category_slug}`, l.category_name))),
    h("div", { class: "seller" }, avatar(l.owner_name), h("span", {}, l.owner_name), h("time", { datetime: l.created_at }, formatDate(l.created_at))));
}

export async function list(root, ctx) {
  const cats = await categories().catch(() => []);
  const mineTab = session.isStudent;
  root.append(pageHead(t("nav.marketplace"), t("market.lead"),
    session.isStudent ? [button(t("market.new"), { href: "#/marketplace/new", iconName: "plus" })] : [], { iconName: "store" }));
  if (session.isAdmin) root.append(alert("primary", null, t("market.adminNotice"), "shield-check"), h("div", { style: "block-size:var(--space-4)" }));
  listController(root, {
    load: (q) => get(`${BASE}/listings/`, q),
    renderResults: (items) => grid(items, card),
    search: t("market.search"),
    tabs: {
      value: ctx.query.tab || "all",
      items: [["all", t("market.tabAll")], ["ITEM", t("market.tabItems")], ["SERVICE", t("market.tabServices")],
        ...(mineTab ? [["mine", t("market.tabMine")]] : []),
        ...(session.isAdmin ? [["hidden", t("market.tabHidden")]] : [])],
      query: (tab) => (tab === "mine" ? { mine: "true" } : tab === "hidden" ? { status: "HIDDEN" }
        : tab === "all" ? (session.isAdmin ? {} : {}) : { listing_type: tab }),
    },
    filters: [
      { name: "category", label: t("fields.category"), allLabel: t("market.allCategories"), options: cats.map((c) => [c.id, label(`cat.${c.slug}`, c.name)]) },
      { name: "ordering", label: t("common.sort"), allLabel: t("common.newest"), options: [["price", t("market.priceAsc")], ["-price", t("market.priceDesc")]] },
    ],
    empty: (tab) => tab === "mine"
      ? { iconName: "package-open", title: t("market.emptyMineTitle"), text: t("market.emptyMine"), action: button(t("market.new"), { href: "#/marketplace/new", iconName: "plus" }) }
      : { iconName: "store", title: t("market.emptyTitle"), text: t("market.empty") },
  });
}

function formSpec(cats, type) {
  const isItem = type === "ITEM";
  return [
    { name: "title", label: t("fields.title"), required: true, full: true, attrs: { maxlength: 120 } },
    { name: "description", label: t("fields.description"), type: "textarea", required: true, attrs: { maxlength: 4000 } },
    { name: "category", label: t("fields.category"), type: "select", required: true,
      options: cats.filter((c) => c.kind === type).map((c) => [c.id, label(`cat.${c.slug}`, c.name)]) },
    isItem
      ? { name: "transaction_type", label: t("market.transaction"), type: "select", required: true, options: enumOptions("Transaction", ["SALE", "EXCHANGE"]) }
      : { name: "service_direction", label: t("market.direction"), type: "select", required: true, options: enumOptions("Direction", ["OFFER", "REQUEST"]) },
    isItem && { name: "condition", label: t("market.condition"), type: "select", options: enumOptions("Condition", ["NEW", "GOOD", "FAIR"]) },
    { name: "price", label: t("market.price"), type: "number", attrs: { min: 0, step: "0.01", inputmode: "decimal" }, help: t("market.priceHelp") },
    isItem && { name: "exchange_wish", label: t("market.exchangeWish"), help: t("market.exchangeWishHelp") },
    !isItem && { name: "budget", label: t("market.budget"), type: "number", attrs: { min: 0, step: "0.01" }, help: t("market.budgetHelp") },
    { name: "contact_info", label: t("fields.contact"), required: true, help: t("market.contactHelp"), full: true },
  ].filter(Boolean);
}

function formPage(root, { listing } = {}) {
  return categories().then((cats) => {
    let type = listing?.listing_type || "ITEM";
    const holder = h("div", {});
    const typePicker = h("div", { class: "field" },
      h("span", { class: "label", id: "type-label" }, t("market.kind")),
      h("div", { class: "choice-group", role: "radiogroup", "aria-labelledby": "type-label" },
        [["ITEM", t("market.tabItems"), "package"], ["SERVICE", t("market.tabServices"), "hand-helping"]].map(([v, l, ic]) =>
          h("label", { class: "choice" }, h("input", { type: "radio", name: "listing-type", value: v, checked: v === type, disabled: Boolean(listing),
            onChange: () => { type = v; draw(); } }), icon(ic), l))));
    const draw = () => {
      const form = buildForm(formSpec(cats, type), {
        values: listing || { contact_info: session.user?.phone || session.user?.email || "" },
        submitLabel: listing ? t("common.saveChanges") : t("market.publish"),
        cancel: () => history.back(),
        async onSubmit(data) {
          const body = { ...data, listing_type: type };
          for (const k of ["price", "budget"]) if (body[k] === "" || body[k] === undefined) body[k] = null;
          const saved = listing ? await patch(`${BASE}/listings/${listing.id}/`, body) : await post(`${BASE}/listings/`, body);
          toast(listing ? t("common.saved") : t("market.published"));
          navigate(`marketplace/${saved.id}`);
        },
      });
      holder.replaceChildren(form.form);
    };
    draw();
    root.append(
      breadcrumb([[t("nav.marketplace"), "#/marketplace"], [listing ? t("common.edit") : t("market.new")]]),
      h("div", { style: "block-size:var(--space-4)" }),
      pageHead(listing ? t("market.editTitle") : t("market.new"), t("market.formLead")),
      h("div", { class: "card card-pad stack", style: "max-inline-size:48rem" }, typePicker, holder));
  });
}

export const create = (root) => formPage(root);

export function edit(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/listings/${ctx.params.id}/`), (listing) => {
    if (!listing.is_owner) { root.append(alert("danger", t("errors.forbiddenTitle"), t("market.notOwner"), "shield-alert")); return null; }
    return formPage(root, { listing });
  }, skeletonDetail());
}

export function detail(root, ctx) {
  return loadDetail(root, () => get(`${BASE}/listings/${ctx.params.id}/`), (l) => {
    const actions = [];
    const act = async (path, msg, body) => {
      await post(`${BASE}/listings/${l.id}/${path}/`, body);
      toast(msg);
      navigate(`marketplace/${l.id}?r=${Date.now()}`);
    };
    if (l.is_owner) {
      if (l.status !== "HIDDEN") actions.push(button(t("common.edit"), { href: `#/marketplace/${l.id}/edit`, variant: "outline", iconName: "pencil" }));
      if (l.status === "ACTIVE") actions.push(button(t("market.close"), { variant: "outline", iconName: "circle-check-big", onClick: () => act("close", t("market.closed")) }));
      if (l.status === "CLOSED") actions.push(button(t("market.reopen"), { variant: "outline", iconName: "rotate-ccw", onClick: () => act("reopen", t("market.reopened")) }));
    }
    if (session.isAdmin) {
      if (l.status === "HIDDEN") actions.push(button(t("moderation.restore"), { variant: "outline", iconName: "eye", onClick: () => act("restore", t("moderation.restored")) }));
      else actions.push(button(t("moderation.hide"), { variant: "outline", iconName: "eye-off", onClick: async () => {
        const reason = await promptDialog({ title: t("moderation.hideTitle"), text: t("moderation.hideText"), label: t("moderation.reason") });
        if (reason !== null) await act("hide", t("moderation.hidden"), { reason });
      } }));
    }
    if (l.is_owner || session.isAdmin) {
      actions.push(button(t("common.delete"), { variant: "danger", iconName: "trash-2", onClick: async () => {
        if (await confirmDialog({ title: t("market.deleteTitle"), text: t("common.irreversible"), confirmLabel: t("common.delete"), danger: true })) {
          await del(`${BASE}/listings/${l.id}/`);
          toast(t("common.deleted"));
          navigate("marketplace");
        }
      } }));
    }
    root.append(
      breadcrumb([[t("nav.marketplace"), "#/marketplace"], [l.title]]),
      h("div", { style: "block-size:var(--space-4)" }),
      h("div", { class: "detail" },
        h("article", { class: "stack-lg" },
          h("div", { class: "stack" },
            h("div", { class: "cluster" }, h("span", { class: "badge badge-outline" }, typeLabel(l)), statusBadge("ListingStatus", l.status),
              l.condition ? h("span", { class: "badge" }, t(`enum.Condition.${l.condition}`)) : null),
            h("h1", {}, l.title),
            h("p", { class: "num", style: "font-size:var(--text-2xl);font-weight:650" }, priceLabel(l))),
          l.status === "HIDDEN" ? alert("danger", t("moderation.hiddenTitle"), l.moderation_reason || t("moderation.hiddenText"), "eye-off") : null,
          h("p", { class: "prose" }, l.description),
          dl([[t("fields.category"), label(`cat.${l.category_slug}`, l.category_name)], [t("market.exchangeWish"), l.exchange_wish],
            [t("market.budget"), l.budget ? formatMoney(l.budget) : ""], [t("common.published"), formatDate(l.created_at)]])),
        h("aside", { class: "stack" },
          h("div", { class: "card card-pad stack" },
            h("div", { class: "cluster" }, h("span", { class: "avatar" }, (l.owner_name || "?")[0]),
              h("div", {}, h("strong", {}, l.owner_name), h("p", { class: "muted", style: "font-size:var(--text-xs)" }, t("market.owner")))),
            h("div", { class: "field" }, h("span", { class: "label" }, t("fields.contact")), h("p", { style: "overflow-wrap:anywhere" }, l.contact_info)),
            h("p", { class: "help" }, t("market.noPayment"))),
          actions.length ? h("div", { class: "card card-pad stack" }, h("strong", {}, t("common.actions")), ...actions.map((b) => { b.classList.add("btn-block"); return b; })) : null)));
  }, skeletonDetail());
}
