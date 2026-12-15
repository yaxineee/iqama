// Administration: accounts (UC-ADM-01) and platform view (registry catalogue).
import { del, get, post } from "../api.js";
import { t } from "../i18n.js";
import { session } from "../session.js";
import {
  alert, button, buildForm, clear, confirmDialog, dataTable, enumOptions, errorState, formatDate, formatDateTime, h, icon,
  openDialog, pageHead, skeletonCards, statusBadge, toast,
} from "../ui.js";
import { listController } from "./common.js";

export function users(root) {
  root.append(pageHead(t("nav.users"), t("admin.usersLead"), [button(t("admin.newAccount"), { iconName: "user-plus", onClick: () => createAccount(() => ctrl.reload()) })]));
  const ctrl = listController(root, {
    load: (q) => get("/users/", q),
    search: t("admin.searchUsers"),
    filters: [
      { name: "role", label: t("profile.role"), allLabel: t("admin.allRoles"), options: enumOptions("Role", ["STUDENT", "EMPLOYER", "ADMIN"]) },
      { name: "is_active", label: t("fields.status"), allLabel: t("common.allStatuses"), options: [["true", t("admin.active")], ["false", t("admin.suspended")]] },
    ],
    renderResults: (items) => dataTable([
      { label: t("fields.name"), className: "primary-cell", render: (u) => h("div", {}, h("div", {}, u.full_name), h("div", { class: "muted", style: "font-size:var(--text-xs);font-weight:400" }, u.email)) },
      { label: t("profile.role"), render: (u) => h("span", { class: "badge badge-outline" }, t(`enum.Role.${u.role}`)) },
      { label: t("admin.details"), render: (u) => u.company_name || [u.residence, u.room].filter(Boolean).join(" · ") || "-" },
      { label: t("profile.memberSince"), render: (u) => formatDate(u.date_joined) },
      { label: t("fields.status"), render: (u) => h("span", { class: `badge ${u.is_active ? "badge-success" : "badge-danger"}` }, u.is_active ? t("admin.active") : t("admin.suspended")) },
      { label: t("common.actions"), className: "actions", render: (u) => userActions(u, ctrl) },
    ], items),
    empty: { iconName: "users", title: t("common.noResults"), text: t("common.noResultsText") },
  });
}

function userActions(u, ctrl) {
  if (String(u.id) === String(session.user?.id)) return h("span", { class: "muted", style: "font-size:var(--text-xs)" }, t("admin.you"));
  return h("div", { class: "cluster", style: "justify-content:flex-end" },
    u.is_active
      ? button(t("admin.suspend"), { variant: "outline", size: "sm", onClick: async () => {
        if (await confirmDialog({ title: t("admin.suspendTitle", { name: u.full_name }), text: t("admin.suspendText"), confirmLabel: t("admin.suspend") })) {
          await post(`/users/${u.id}/suspend/`); toast(t("admin.suspendedToast")); ctrl.reload();
        }
      } })
      : button(t("admin.reactivate"), { variant: "outline", size: "sm", onClick: async () => { await post(`/users/${u.id}/reactivate/`); toast(t("admin.reactivated")); ctrl.reload(); } }),
    button(null, { variant: "ghost", size: "sm", iconName: "trash-2", "aria-label": t("common.delete"), "data-tooltip": t("common.delete"), onClick: async () => {
      if (!(await confirmDialog({ title: t("admin.deleteTitle", { name: u.full_name }), text: t("admin.deleteText"), confirmLabel: t("common.delete"), danger: true }))) return;
      try {
        await del(`/users/${u.id}/`);
        toast(t("admin.deleted"));
      } catch (err) {
        // Partial failure: some services could not purge; the account was suspended instead.
        const failed = err.details?.failed_services?.join(", ");
        toast(failed ? t("admin.partialDelete", { services: failed }) : err.message, "error");
      }
      ctrl.reload();
    } }));
}

function createAccount(done) {
  const form = buildForm([
    { name: "role", label: t("profile.role"), type: "select", required: true, options: enumOptions("Role", ["ADMIN", "STUDENT", "EMPLOYER"]) },
    { name: "email", label: t("fields.email"), type: "email", required: true },
    { name: "first_name", label: t("fields.firstName"), required: true },
    { name: "last_name", label: t("fields.lastName"), required: true },
    { name: "company_name", label: t("fields.companyName"), help: t("admin.companyHelp") },
    { name: "student_number", label: t("fields.studentNumber"), nullIfEmpty: true },
    { name: "password", label: t("fields.password"), type: "password", required: true, autocomplete: "new-password" },
    { name: "password_confirm", label: t("fields.passwordConfirm"), type: "password", required: true, autocomplete: "new-password" },
  ], {
    values: { role: "ADMIN" }, submitLabel: t("admin.create"), cancel: () => dlg.close(),
    async onSubmit(data) { await post("/users/", data); dlg.close(); toast(t("admin.created")); done(); },
  });
  const dlg = openDialog({ title: t("admin.newAccount"), description: t("admin.newAccountLead"), body: form.form, size: "40rem" });
}

export async function platform(root) {
  root.append(pageHead(t("nav.platform"), t("admin.platformLead"), [button(t("common.refresh"), { variant: "outline", iconName: "rotate-cw", onClick: () => load() })]));
  const box = h("div", {});
  root.append(alert("primary", t("admin.registryTitle"), t("admin.registryText"), "network"), h("div", { style: "block-size:var(--space-6)" }), box);
  async function load() {
    clear(box).append(skeletonCards(4));
    try {
      const { services } = await get("/system/services/");
      clear(box).append(h("div", { class: "stack" }, services.map((s) => h("section", { class: "card card-pad stack" },
        h("div", { class: "spread" }, h("div", { class: "cluster" }, icon("box", { style: "inline-size:1.1rem;color:var(--primary)" }), h("h2", { class: "card-title" }, s.name)),
          h("div", { class: "cluster" }, statusBadge("Health", s.status), h("span", { class: "badge badge-outline num" }, t("admin.instances", { up: s.healthy_instances, total: s.instances.length })))),
        dataTable([
          { label: t("admin.instance"), className: "primary-cell", render: (i) => h("code", { style: "font-family:var(--font-mono);font-size:var(--text-xs)" }, i.instance_id) },
          { label: t("admin.address"), render: (i) => h("code", { style: "font-family:var(--font-mono);font-size:var(--text-xs)" }, i.base_url) },
          { label: t("admin.lastHeartbeat"), render: (i) => formatDateTime(i.last_heartbeat) },
          { label: t("admin.lastCheck"), render: (i) => (i.last_check ? formatDateTime(i.last_check) : "-") },
          { label: t("fields.status"), render: (i) => statusBadge("Health", i.status) },
        ], s.instances)))));
    } catch (err) {
      clear(box).append(errorState(err, load));
    }
  }
  load();
}
