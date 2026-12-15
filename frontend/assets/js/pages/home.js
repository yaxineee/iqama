// Public landing page (visitors). Only home, login and registration are public.
import { t } from "../i18n.js";
import { publicControls } from "../app.js";
import { button, h, icon } from "../ui.js";

const SERVICES = [
  ["marketplace", "store"],
  ["jobs", "briefcase"],
  ["lostfound", "search-check"],
  ["wellbeing", "heart-handshake"],
  ["residence", "wrench"],
  ["events", "calendar-days"],
];

export function render(root) {
  root.append(
    h("header", { class: "topbar" }, h("div", { class: "container" },
      h("a", { class: "brand", href: "#/" }, h("span", { class: "brand-mark" }, icon("house")),
        h("span", { class: "brand-name" }, h("span", {}, "IQAMA"), h("small", {}, t("app.tagline")))),
      h("div", { class: "cluster" }, publicControls(), button(t("auth.login"), { href: "#/login", variant: "outline", size: "sm" })))),
    h("main", { id: "main" },
      h("section", { class: "hero" }, h("div", { class: "container hero-grid" },
        h("div", {},
          h("h1", {}, t("home.title")),
          h("p", { class: "lead" }, t("home.lead")),
          h("div", { class: "cluster" },
            button(t("home.cta"), { href: "#/register", size: "lg" }),
            button(t("auth.login"), { href: "#/login", variant: "ghost", size: "lg" }))),
        h("figure", { class: "hero-visual", style: "margin:0" },
          h("img", { src: "assets/img/residence.jpg", alt: t("home.imageAlt"), width: "676", height: "292", fetchpriority: "high" })))),
      h("section", { class: "services-section" }, h("div", { class: "container" },
        h("h2", {}, t("home.servicesTitle")),
        h("div", { class: "service-grid" }, SERVICES.map(([key, ic]) =>
          h("article", { class: "card service-tile" },
            h("span", { class: "icon-tile" }, icon(ic)),
            h("h3", {}, t(`nav.${key}`)),
            h("p", {}, t(`home.services.${key}`))))))),
      h("section", { class: "audience" }, h("div", { class: "container" },
        h("div", { class: "audience-grid" },
          h("div", {}, icon("graduation-cap"), h("h3", {}, t("home.audience.studentsTitle")), h("p", {}, t("home.audience.students"))),
          h("div", {}, icon("store"), h("h3", {}, t("home.audience.businessTitle")), h("p", {}, t("home.audience.business")),
            h("a", { href: "#/register/business", class: "muted", style: "font-size:var(--text-sm)" }, t("home.audience.businessLink"))),
          h("div", {}, icon("shield-check"), h("h3", {}, t("home.audience.adminTitle")), h("p", {}, t("home.audience.admin"))))))),
    h("footer", { class: "site-footer" }, h("div", { class: "container spread" },
      h("span", {}, t("home.footer")), h("span", {}, t("home.disclaimer")))));
}
