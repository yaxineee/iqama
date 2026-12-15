// Login and registration (Identity service through the gateway).
import { api } from "../api.js";
import { t } from "../i18n.js";
import { publicControls } from "../app.js";
import { navigate } from "../nav.js";
import { session } from "../session.js";
import { alert, buildForm, h, icon, toast } from "../ui.js";

function layout(root, card) {
  root.append(h("div", { class: "auth" },
    h("aside", { class: "auth-aside" },
      h("a", { class: "brand", href: "#/" }, h("span", { class: "brand-mark" }, icon("house")),
        h("span", { class: "brand-name" }, h("span", {}, "IQAMA"), h("small", {}, t("app.tagline")))),
      h("blockquote", {}, t("auth.asideQuote")),
      h("img", { src: "assets/img/residence.jpg", alt: "", width: "676", height: "292" })),
    h("main", { class: "auth-main", id: "main" },
      h("div", { class: "auth-top" },
        h("a", { class: "brand", href: "#/" }, h("span", { class: "brand-mark" }, icon("house")), h("span", {}, "IQAMA")),
        publicControls()),
      card)));
}

export function login(root, ctx) {
  const form = buildForm([
    { name: "email", label: t("fields.email"), type: "email", required: true, autocomplete: "email" },
    { name: "password", label: t("fields.password"), type: "password", required: true },
  ], {
    columns: 1,
    submitLabel: t("auth.login"),
    async onSubmit(data) {
      const res = await api("/auth/login/", { method: "POST", body: data, auth: false });
      session.setTokens(res.access, res.refresh);
      session.setUser(res.user);
      toast(t("auth.welcome", { name: res.user.first_name }));
      const next = sessionStorage.getItem("iqama.next");
      sessionStorage.removeItem("iqama.next");
      // UC-USR-01 step 4: administrators land on the administration dashboard.
      navigate(next || "dashboard");
    },
  });
  form.submit.classList.add("btn-block");
  layout(root, h("div", { class: "auth-card" },
    h("div", { class: "stack", style: "gap:var(--space-2)" }, h("h1", {}, t("auth.loginTitle")), h("p", { class: "muted" }, t("auth.loginLead"))),
    ctx.query.registered ? alert("success", t("auth.registeredTitle"), t("auth.registered"), "circle-check") : null,
    form.form,
    h("p", { class: "muted", style: "font-size:var(--text-sm)" }, t("auth.noAccount"), " ",
      h("a", { href: "#/register" }, t("auth.createStudent")), " · ", h("a", { href: "#/register/business" }, t("auth.createBusiness")))));
}

function passwordFields() {
  return [
    { name: "password", label: t("fields.password"), type: "password", required: true, autocomplete: "new-password", help: t("auth.passwordHelp") },
    { name: "password_confirm", label: t("fields.passwordConfirm"), type: "password", required: true, autocomplete: "new-password" },
  ];
}

export function registerStudent(root) {
  const form = buildForm([
    { name: "first_name", label: t("fields.firstName"), required: true, autocomplete: "given-name" },
    { name: "last_name", label: t("fields.lastName"), required: true, autocomplete: "family-name" },
    { name: "email", label: t("fields.email"), type: "email", required: true, autocomplete: "email", full: true },
    { name: "student_number", label: t("fields.studentNumber"), required: true },
    { name: "phone", label: t("fields.phone"), type: "tel", autocomplete: "tel" },
    { name: "residence", label: t("fields.residence"), required: true },
    { name: "room", label: t("fields.room") },
    ...passwordFields(),
  ], {
    submitLabel: t("auth.createAccount"),
    async onSubmit(data) {
      await api("/auth/register/", { method: "POST", body: data, auth: false });
      navigate("login?registered=1");
    },
  });
  form.submit.classList.add("btn-block");
  layout(root, h("div", { class: "auth-card wide" },
    h("div", { class: "stack", style: "gap:var(--space-2)" }, h("h1", {}, t("auth.registerTitle")), h("p", { class: "muted" }, t("auth.registerLead"))),
    form.form,
    h("p", { class: "muted", style: "font-size:var(--text-sm)" }, t("auth.haveAccount"), " ", h("a", { href: "#/login" }, t("auth.login")))));
}

export function registerEmployer(root) {
  const form = buildForm([
    { name: "company_name", label: t("fields.companyName"), required: true, full: true },
    { name: "first_name", label: t("fields.contactFirstName"), required: true },
    { name: "last_name", label: t("fields.contactLastName"), required: true },
    { name: "email", label: t("fields.email"), type: "email", required: true },
    { name: "phone", label: t("fields.phone"), type: "tel" },
    ...passwordFields(),
  ], {
    submitLabel: t("auth.createAccount"),
    async onSubmit(data) {
      await api("/auth/register/employer/", { method: "POST", body: data, auth: false });
      navigate("login?registered=1");
    },
  });
  form.submit.classList.add("btn-block");
  layout(root, h("div", { class: "auth-card wide" },
    h("div", { class: "stack", style: "gap:var(--space-2)" }, h("h1", {}, t("auth.businessTitle")), h("p", { class: "muted" }, t("auth.businessLead"))),
    alert("info", null, t("auth.businessNotice"), "info"),
    form.form,
    h("p", { class: "muted", style: "font-size:var(--text-sm)" }, t("auth.haveAccount"), " ", h("a", { href: "#/login" }, t("auth.login")))));
}
