"""SVG diagrams for the IQAMA handbook. Every diagram takes a label dictionary
so the same drawing is produced in English and in Arabic."""
from html import escape

TEAL = "#1d5653"
TEAL_SOFT = "#e3f1ef"
INK = "#14262b"
MUTED = "#5b6b70"
LINE = "#9fb4b2"
WARN = "#a8590c"
WARN_SOFT = "#fdf1e0"
RED = "#b3261e"
RED_SOFT = "#fbe9e7"
BLUE = "#1f5f8b"
BLUE_SOFT = "#e6f0f8"
GREY_SOFT = "#f2f4f4"

_counter = [0]


class Svg:
    def __init__(self, w, h, rtl=False):
        self.w, self.h, self.rtl = w, h, rtl
        self.parts = []
        _counter[0] += 1
        self.mid = f"arrow{_counter[0]}"

    def _text(self, x, y, text, size=13, weight=500, color=INK, anchor="middle", mono=False):
        family = "'Geist Mono', monospace" if mono else "inherit"
        # Set the direction explicitly: SVG text otherwise inherits the page direction,
        # which reorders slashes and colons in code-like labels.
        direction = ' direction="rtl" unicode-bidi="embed"' if (self.rtl and not mono) else ' direction="ltr" unicode-bidi="embed"'
        lines = str(text).split("\n")
        start = y - (len(lines) - 1) * (size * 0.62)
        for i, line in enumerate(lines):
            self.parts.append(
                f'<text x="{x}" y="{start + i * size * 1.25:.1f}" font-size="{size}" font-weight="{weight}" fill="{color}" '
                f'text-anchor="{anchor}" dominant-baseline="middle" font-family="{family}"{direction}>{escape(line)}</text>')

    def box(self, x, y, w, h, title, sub=None, fill=TEAL_SOFT, stroke=TEAL, color=INK, radius=10, size=14, dashed=False):
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{dash}/>')
        if sub:
            self._text(x + w / 2, y + h / 2 - 9, title, size=size, weight=650, color=color)
            self._text(x + w / 2, y + h / 2 + 11, sub, size=size - 3, weight=450, color=MUTED, mono=sub.startswith((":", "/", "db", "GET", "POST", "PUT", "DELETE")))
        else:
            self._text(x + w / 2, y + h / 2, title, size=size, weight=620, color=color)

    def db(self, x, y, w, label, color=TEAL):
        h = 34
        self.parts.append(
            f'<path d="M{x},{y+6} a{w/2},6 0 0,0 {w},0 a{w/2},6 0 0,0 {-w},0 v{h} a{w/2},6 0 0,0 {w},0 v{-h}" '
            f'fill="#ffffff" stroke="{color}" stroke-width="1.5"/>')
        self._text(x + w / 2, y + h / 2 + 8, label, size=10, color=MUTED, mono=True)

    def arrow(self, x1, y1, x2, y2, label=None, color=TEAL, dashed=False, label_dx=0, label_dy=-9, both=False, size=11):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        start = f' marker-start="url(#{self.mid}s{color[1:]})"' if both else ""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.6"{dash} '
                          f'marker-end="url(#{self.mid}{color[1:]})"{start}/>')
        if label:
            mx, my = (x1 + x2) / 2 + label_dx, (y1 + y2) / 2 + label_dy
            self._label(mx, my, label, color, size)

    def path(self, d, label=None, lx=0, ly=0, color=TEAL, dashed=False, size=11):
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.6"{dash} marker-end="url(#{self.mid}{color[1:]})"/>')
        if label:
            self._label(lx, ly, label, color, size)

    def _label(self, x, y, text, color, size=11):
        lines = str(text).split("\n")
        width = max(len(l) for l in lines) * size * 0.56 + 12
        height = len(lines) * size * 1.3 + 6
        self.parts.append(f'<rect x="{x - width/2:.1f}" y="{y - height/2:.1f}" width="{width:.1f}" height="{height:.1f}" rx="4" fill="#ffffff" opacity="0.94"/>')
        self._text(x, y, text, size=size, weight=560, color=color)

    def text(self, x, y, text, **kw):
        self._text(x, y, text, **kw)

    def circle(self, x, y, r, label, fill=TEAL, color="#ffffff", size=12):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}"/>')
        self._text(x, y + 1, label, size=size, weight=700, color=color)

    def render(self):
        markers = ""
        for c in (TEAL, MUTED, WARN, RED, BLUE, LINE):
            k = c[1:]
            markers += (f'<marker id="{self.mid}{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                        f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
                        f'<marker id="{self.mid}s{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
                        f'<path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>')
        return (f'<svg viewBox="0 0 {self.w} {self.h}" xmlns="http://www.w3.org/2000/svg" role="img" class="diagram">'
                f'<defs>{markers}</defs>{"".join(self.parts)}</svg>')


# ---------------------------------------------------------------- diagrams
def monolith_vs_micro(L, rtl):
    s = Svg(760, 300, rtl)
    s.text(185, 22, L["monolith"], size=15, weight=700)
    s.box(40, 40, 290, 200, "", fill=GREY_SOFT, stroke=MUTED)
    for i, name in enumerate(L["modules"]):
        s.box(58 + (i % 2) * 135, 55 + (i // 2) * 48, 120, 38, name, fill="#ffffff", stroke=LINE, size=11)
    s.db(155, 200, 60, "1 db")
    s.text(185, 270, L["monolith_note"], size=11, color=MUTED)
    s.text(565, 22, L["micro"], size=15, weight=700)
    for i, name in enumerate(L["modules"]):
        x = 400 + (i % 3) * 120
        y = 45 + (i // 3) * 110
        s.box(x, y, 105, 40, name, size=11)
        s.db(x + 32, y + 50, 40, "db")
    s.text(565, 270, L["micro_note"], size=11, color=MUTED)
    return s.render()


def architecture(L, rtl):
    s = Svg(800, 470, rtl)
    s.box(20, 190, 120, 70, L["browser"], "HTML · CSS · JS", fill="#ffffff", stroke=INK)
    s.box(200, 190, 140, 70, L["gateway"], ":8000", fill=TEAL, stroke=TEAL, color="#ffffff")
    s.arrow(140, 225, 200, 225, "/api/v1/…")
    s.box(200, 360, 140, 64, L["registry"], ":8500", fill=WARN_SOFT, stroke=WARN)
    s.db(245, 428, 50, "db")
    s.arrow(270, 260, 270, 360, L["where"], color=WARN, label_dx=-38)
    services = [("identity", ":8001"), ("marketplace", ":8002"), ("jobs", ":8003"), ("lost-found", ":8004"),
                ("mental-health", ":8005"), ("residence", ":8006"), ("events", ":8007")]
    for i, (name, port) in enumerate(services):
        y = 20 + i * 62
        fill, stroke = (BLUE_SOFT, BLUE) if name == "identity" else (TEAL_SOFT, TEAL)
        s.box(470, y, 170, 48, name, port, fill=fill, stroke=stroke, size=13)
        s.db(670, y + 4, 56, "db")
        s.arrow(340, 225, 470, y + 24, color=TEAL if name != "identity" else BLUE)
        s.arrow(640, y + 24, 668, y + 24, color=MUTED)
    s.path("M 470 420 C 420 445, 380 420, 342 400", L["register"], 430, 450, color=WARN, dashed=True)
    s.text(555, 462, L["each_own_db"], size=11, color=MUTED)
    return s.render()


def request_journey(L, rtl):
    s = Svg(800, 330, rtl)
    s.box(20, 120, 120, 70, L["browser"], fill="#ffffff", stroke=INK)
    s.box(250, 120, 140, 70, L["gateway"], fill=TEAL, stroke=TEAL, color="#ffffff")
    s.box(250, 250, 140, 56, L["registry"], fill=WARN_SOFT, stroke=WARN)
    s.box(560, 120, 160, 70, "events", ":8007", size=14)
    s.db(615, 210, 50, "db")
    s.arrow(140, 140, 250, 140, None)
    s.circle(195, 126, 11, "1")
    s.arrow(320, 190, 320, 250, None, color=WARN)
    s.circle(335, 215, 11, "2", fill=WARN)
    s.arrow(390, 140, 560, 140, None)
    s.circle(475, 126, 11, "3")
    s.arrow(640, 190, 640, 210, None, color=MUTED)
    s.circle(668, 200, 11, "4", fill=MUTED)
    s.arrow(560, 172, 390, 172, None, color=BLUE)
    s.circle(475, 186, 11, "5", fill=BLUE)
    s.arrow(250, 172, 140, 172, None, color=BLUE)
    s.circle(195, 186, 11, "6", fill=BLUE)
    for i, line in enumerate(L["steps"]):
        s.text(30 if not rtl else 770, 22 + i * 17, line, size=11, anchor="start", color=INK)
    return s.render()


def jwt_flow(L, rtl):
    s = Svg(800, 300, rtl)
    s.box(20, 110, 120, 64, L["browser"], fill="#ffffff", stroke=INK)
    s.box(330, 20, 150, 64, "identity", ":8001", fill=BLUE_SOFT, stroke=BLUE)
    s.box(330, 200, 150, 64, "marketplace", ":8002")
    s.box(600, 110, 170, 64, L["key"], "JWT_SIGNING_KEY", fill=GREY_SOFT, stroke=MUTED, size=12)
    s.arrow(140, 125, 330, 45, L["login"], color=BLUE, label_dy=-12)
    s.arrow(330, 70, 140, 140, L["tokens"], color=BLUE, label_dy=14)
    s.arrow(140, 160, 330, 225, L["call"], label_dy=14)
    s.arrow(480, 52, 600, 130, L["signs"], color=MUTED, dashed=True)
    s.arrow(600, 155, 480, 225, L["checks"], color=MUTED, dashed=True)
    return s.render()


def token_anatomy(L, rtl):
    s = Svg(800, 200, rtl)
    s.box(20, 30, 230, 60, L["header"], '{"alg": "HS256"}', fill=GREY_SOFT, stroke=MUTED, size=13)
    s.box(285, 30, 230, 60, L["payload"], "user_id · role · name · exp", fill=TEAL_SOFT, stroke=TEAL, size=13)
    s.box(550, 30, 230, 60, L["signature"], "HMAC(header.payload, key)", fill=WARN_SOFT, stroke=WARN, size=13)
    s.text(400, 125, "eyJhbGciOi…  .  eyJ1c2VyX2lkIjo3LCJyb2xl…  .  Xk3fP0q…", size=12, mono=True, color=MUTED)
    s.text(400, 160, L["note"], size=12, color=INK)
    return s.render()


def registry_lifecycle(L, rtl):
    s = Svg(800, 290, rtl)
    s.box(20, 110, 150, 60, L["start"], fill="#ffffff", stroke=INK)
    s.box(260, 110, 150, 60, "UP", fill="#e5f4ea", stroke="#1d7a46", color="#1d7a46", size=18)
    s.box(520, 110, 150, 60, "DOWN", fill=RED_SOFT, stroke=RED, color=RED, size=18)
    s.box(560, 225, 220, 50, L["removed"], fill=GREY_SOFT, stroke=MUTED, size=12)
    s.arrow(170, 140, 260, 140, L["register"], label_dy=-12)
    s.path("M 300 110 C 290 50, 380 50, 370 108", L["heartbeat"], 335, 38)
    s.arrow(410, 128, 520, 128, L["fail"], color=RED, label_dy=-14)
    s.arrow(520, 155, 410, 155, L["back"], color="#1d7a46" if False else TEAL, label_dy=16)
    s.arrow(620, 170, 650, 225, L["5min"], color=MUTED, label_dx=60)
    s.path("M 335 170 C 335 250, 520 260, 558 250", L["sigterm"], 420, 262, color=MUTED, dashed=True)
    return s.render()


def load_balancing(L, rtl):
    s = Svg(800, 260, rtl)
    s.box(40, 95, 150, 64, L["gateway"], fill=TEAL, stroke=TEAL, color="#ffffff")
    s.box(470, 25, 200, 56, "marketplace-8002", "http://127.0.0.1:8002", size=13)
    s.box(470, 175, 200, 56, "marketplace-8102", "http://127.0.0.1:8102", size=13)
    s.arrow(190, 115, 470, 53, L["r1"], label_dy=-10)
    s.arrow(190, 140, 470, 203, L["r2"], label_dy=12)
    s.text(330, 130, L["rr"], size=12, color=MUTED)
    s.text(570, 130, L["failover"], size=11, color=RED)
    return s.render()


def account_deletion(L, rtl):
    s = Svg(800, 360, rtl)
    s.box(20, 150, 120, 60, L["admin"], fill="#ffffff", stroke=INK)
    s.box(220, 150, 150, 60, "identity", "DELETE /users/42/", fill=BLUE_SOFT, stroke=BLUE, size=13)
    s.arrow(140, 180, 220, 180, None, color=BLUE)
    names = ["marketplace", "jobs", "lost-found", "mental-health", "residence", "events"]
    for i, n in enumerate(names):
        y = 12 + i * 57
        s.box(520, y, 150, 44, n, size=12)
        s.arrow(370, 180, 520, y + 22, color=BLUE)
        s.db(700, y + 2, 50, "db")
        s.arrow(670, y + 22, 698, y + 22, color=MUTED)
    s.text(445, 352, "DELETE /internal/v1/users/42/data/  (Service JWT)", size=11, mono=True, color=BLUE)
    s.text(140, 270, L["ok"], size=11, color="#1d7a46", anchor="middle")
    s.text(140, 300, L["fail"], size=11, color=RED, anchor="middle")
    return s.render()


def supporter_lookup(L, rtl):
    s = Svg(800, 220, rtl)
    s.box(20, 80, 120, 60, L["admin"], fill="#ffffff", stroke=INK)
    s.box(250, 80, 170, 60, "mental-health", "POST /supporters/", size=13)
    s.box(560, 80, 190, 60, "identity", "/internal/v1/users/lookup/", fill=BLUE_SOFT, stroke=BLUE, size=13)
    s.arrow(140, 110, 250, 110, "email")
    s.arrow(420, 98, 560, 98, L["ask"], color=BLUE, label_dy=-12)
    s.arrow(560, 125, 420, 125, L["answer"], color=BLUE, label_dy=14)
    s.text(400, 190, L["note"], size=12, color=MUTED)
    return s.render()


def stats_composition(L, rtl):
    s = Svg(800, 260, rtl)
    s.box(20, 100, 120, 60, L["admin"], fill="#ffffff", stroke=INK)
    s.box(210, 100, 150, 60, L["gateway"], "/system/stats/", fill=TEAL, stroke=TEAL, color="#ffffff", size=13)
    s.arrow(140, 130, 210, 130, None)
    names = ["identity", "marketplace", "jobs", "lost-found", "mental-health", "residence", "events"]
    for i, n in enumerate(names):
        y = 8 + i * 35
        down = n == "jobs"
        s.box(470, y, 150, 28, n + ("  ✕" if down else ""), fill=RED_SOFT if down else TEAL_SOFT, stroke=RED if down else TEAL, size=11, radius=6)
        s.arrow(360, 130, 470, y + 14, color=RED if down else TEAL)
    s.text(710, 130, L["merge"], size=11, color=MUTED)
    return s.render()


def database_per_service(L, rtl):
    s = Svg(800, 250, rtl)
    s.box(40, 30, 170, 56, "marketplace", fill=TEAL_SOFT)
    s.db(95, 100, 60, "db")
    s.box(320, 30, 170, 56, "events", fill=TEAL_SOFT)
    s.db(375, 100, 60, "db")
    s.box(590, 30, 170, 56, "identity", fill=BLUE_SOFT, stroke=BLUE)
    s.db(645, 100, 60, "db")
    s.path("M 155 118 C 230 190, 330 190, 372 130", L["forbidden"], 260, 200, color=RED, dashed=True)
    s.arrow(210, 58, 320, 58, L["api"], label_dy=-12)
    s.text(400, 232, L["rule"], size=12, color=INK)
    return s.render()


def inside_service(L, rtl):
    s = Svg(800, 150, rtl)
    steps = [("urls.py", L["u"]), ("authentication", L["a"]), ("permissions", L["p"]), ("views.py", L["v"]),
             ("serializers.py", L["s"]), ("models.py", L["m"])]
    for i, (f, d) in enumerate(steps):
        x = 10 + i * 130
        s.box(x, 30, 118, 64, f, None, size=12, fill=TEAL_SOFT if i % 2 == 0 else "#ffffff")
        s.text(x + 59, 112, d, size=10, color=MUTED)
        if i < len(steps) - 1:
            s.arrow(x + 118, 62, x + 130, 62)
    return s.render()


def state_machine(states, transitions, rtl, w=800, h=200):
    """states: [(key, label, x, y, color)], transitions: [(from, to, label, curve)]"""
    s = Svg(w, h, rtl)
    pos = {}
    for key, label, x, y, color in states:
        fill = {"g": "#e5f4ea", "r": RED_SOFT, "b": BLUE_SOFT, "w": WARN_SOFT, "t": TEAL_SOFT, "n": GREY_SOFT}[color]
        stroke = {"g": "#1d7a46", "r": RED, "b": BLUE, "w": WARN, "t": TEAL, "n": MUTED}[color]
        s.box(x, y, 140, 46, label, fill=fill, stroke=stroke, size=12)
        pos[key] = (x, y)
    for a, b, label, dy in transitions:
        ax, ay = pos[a]
        bx, by = pos[b]
        if ay == by:
            ldy = 16 if dy > 0 else -16
            if bx > ax:
                s.arrow(ax + 140, ay + 23 + dy, bx, by + 23 + dy, label, label_dy=ldy, size=10)
            else:
                s.arrow(ax, ay + 23 + dy, bx + 140, by + 23 + dy, label, label_dy=ldy, size=10)
        else:
            s.arrow(ax + 70, ay + (46 if by > ay else 0), bx + 70, by + (0 if by > ay else 46), label, size=10, label_dx=0)
    return s.render()


def frontend_layers(L, rtl):
    s = Svg(800, 170, rtl)
    items = [("pages/*.js", L["pages"]), ("ui.js", L["ui"]), ("api.js", L["api"]), ("session.js", L["session"]), ("i18n.js", L["i18n"])]
    for i, (f, d) in enumerate(items):
        x = 15 + i * 157
        s.box(x, 20, 140, 60, f, None, size=13, fill=TEAL_SOFT if f != "api.js" else BLUE_SOFT, stroke=TEAL if f != "api.js" else BLUE)
        s.text(x + 70, 100, d, size=10, color=MUTED)
    s.arrow(400, 125, 400, 160, None)
    s.text(400, 150, "", size=1)
    s.text(560, 145, L["to_gateway"], size=11, color=BLUE)
    return s.render()
