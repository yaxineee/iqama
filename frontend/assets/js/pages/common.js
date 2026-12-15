// Reusable list-page controller: search + filters + tabs + pagination with
// skeleton, empty and error states. Filtering happens in the service API
// (query parameters), never in the browser (UC-STU-14).
import { t } from "../i18n.js";
import { clear, debounce, emptyState, errorState, h, icon, pagination, skeletonCards, tabs } from "../ui.js";

/**
 * opts: {
 *   load(query) -> Promise<{count, results, next, previous}>,
 *   renderResults(results) -> Node,
 *   search: placeholder | false,
 *   filters: [{name, label, options:[[value,label]]}],
 *   tabs: {name, items:[[value,label]], value},
 *   empty: {iconName, title, text, action}, emptyFiltered: {...}
 *   initial: {} extra fixed query
 * }
 */
export function listController(container, opts) {
  const state = { page: 1, search: "", filters: {}, tab: opts.tabs?.value };
  const results = h("div", { class: "stack", "aria-live": "polite" });

  const searchInput = opts.search !== false
    ? h("input", { class: "input", type: "search", placeholder: opts.search || t("common.search"),
      "aria-label": opts.search || t("common.search") })
    : null;
  searchInput?.addEventListener("input", debounce(() => { state.search = searchInput.value.trim(); state.page = 1; load(); }, 300));

  const selects = (opts.filters || []).map((f) => {
    const select = h("select", { class: "select", "aria-label": f.label },
      h("option", { value: "" }, f.allLabel || f.label), f.options.map(([v, l]) => h("option", { value: v }, l)));
    if (f.value) { select.value = f.value; state.filters[f.name] = f.value; }
    select.addEventListener("change", () => { state.filters[f.name] = select.value; state.page = 1; load(); });
    return select;
  });

  const tabBar = h("div", {});
  const renderTabs = () => {
    // A tab bar with a single tab is noise: the query still applies.
    if (!opts.tabs || opts.tabs.items.length < 2) return;
    clear(tabBar).append(tabs(opts.tabs.items, state.tab, (value) => {
      state.tab = value; state.page = 1; renderTabs(); load();
    }));
  };
  renderTabs();

  const toolbar = (searchInput || selects.length)
    ? h("div", { class: "toolbar" }, searchInput && h("div", { class: "input-group" }, icon("search"), searchInput), selects)
    : null;
  container.append(opts.tabs ? h("div", { class: "toolbar-tabs" }, tabBar, opts.tabsAside || null) : null, toolbar, results);

  const isFiltered = () => Boolean(state.search || Object.values(state.filters).some(Boolean));

  async function load() {
    clear(results).append(skeletonCards(opts.skeleton || 6));
    const query = { ...(opts.initial || {}), page: state.page, search: state.search, ...state.filters };
    if (opts.tabs) Object.assign(query, opts.tabs.query ? opts.tabs.query(state.tab) : { [opts.tabs.name]: state.tab });
    try {
      const data = await opts.load(query);
      clear(results);
      const list = Array.isArray(data) ? data : data.results;
      if (!list.length) {
        const empty = isFiltered() ? (opts.emptyFiltered || { iconName: "search-x", title: t("common.noResults"), text: t("common.noResultsText") })
          : (typeof opts.empty === "function" ? opts.empty(state.tab) : opts.empty);
        results.append(emptyState(empty));
        return;
      }
      results.append(opts.renderResults(list));
      if (!Array.isArray(data)) {
        const pager = pagination(data, state.page, (p) => { state.page = p; load(); window.scrollTo({ top: 0, behavior: "smooth" }); });
        if (pager) results.append(pager);
      }
    } catch (err) {
      clear(results).append(errorState(err, load));
    }
  }
  load();
  return { reload: load, state };
}

/** Loads one resource with skeleton + error handling, then calls draw(data). */
export async function loadDetail(root, loader, draw, skeleton) {
  root.append(skeleton);
  try {
    const data = await loader();
    clear(root);
    await draw(data);
  } catch (err) {
    clear(root).append(errorState(err, () => { clear(root); loadDetail(root, loader, draw, skeleton); }));
  }
}

export function grid(items, render) {
  return h("div", { class: "grid-cards" }, items.map(render));
}
