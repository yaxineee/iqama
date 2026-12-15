// My account (UC-USR-03): profile and password change.
import { get, patch, post } from "../api.js";
import { t } from "../i18n.js";
import { session } from "../session.js";
import { buildForm, dl, formatDate, h, pageHead, skeletonDetail, toast } from "../ui.js";
import { loadDetail } from "./common.js";

export function render(root) {
  return loadDetail(root, () => get("/users/me/"), (me) => {
    session.setUser(me);
    const isStudent = me.role === "STUDENT";
    const profile = buildForm([
      { name: "first_name", label: t("fields.firstName"), required: true },
      { name: "last_name", label: t("fields.lastName"), required: true },
      { name: "email", label: t("fields.email"), type: "email", required: true },
      { name: "phone", label: t("fields.phone"), type: "tel" },
      isStudent && { name: "residence", label: t("fields.residence") },
      isStudent && { name: "room", label: t("fields.room") },
      me.role === "EMPLOYER" && { name: "company_name", label: t("fields.companyName"), required: true },
    ].filter(Boolean), {
      values: me,
      submitLabel: t("common.saveChanges"),
      async onSubmit(data) {
        session.setUser(await patch("/users/me/", data));
        toast(t("common.saved"));
      },
    });
    const password = buildForm([
      { name: "current_password", label: t("profile.currentPassword"), type: "password", required: true, full: true },
      { name: "new_password", label: t("profile.newPassword"), type: "password", required: true, autocomplete: "new-password", help: t("auth.passwordHelp") },
      { name: "new_password_confirm", label: t("fields.passwordConfirm"), type: "password", required: true, autocomplete: "new-password" },
    ], {
      submitLabel: t("profile.changePassword"),
      async onSubmit(data, form) {
        await post("/users/me/password/", data);
        form.form.reset();
        toast(t("profile.passwordChanged"));
      },
    });
    root.append(pageHead(t("nav.profile"), t("profile.lead")),
      h("div", { class: "detail" },
        h("div", { class: "stack-lg" },
          h("section", { class: "card card-pad" }, h("div", { class: "card-header" }, h("h2", { class: "card-title" }, t("profile.info"))), profile.form),
          h("section", { class: "card card-pad" }, h("div", { class: "card-header" }, h("h2", { class: "card-title" }, t("profile.security")),
            h("p", { class: "card-desc" }, t("profile.securityLead"))), password.form)),
        h("aside", { class: "card card-pad" }, dl([[t("profile.role"), t(`enum.Role.${me.role}`)], [t("fields.studentNumber"), me.student_number],
          [t("profile.memberSince"), formatDate(me.date_joined)]]))));
  }, skeletonDetail());
}
