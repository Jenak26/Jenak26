"""Builds the animated SVG cards in ../ used by the profile README.

    pip install fonttools brotli uharfbuzz
    python assets/src/build.py

Every card is one self-contained SVG: CSS animation only, fonts subset and
embedded, no scripts, no external requests (GitHub blocks both in images).
"""
import base64, io, json, math, random
from functools import lru_cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

HERE = Path(__file__).parent
OUT = HERE.parent
PAPER, INK, ORANGE, MUTED = "#f2f0e9", "#252720", "#ed5029", "#a9aa9f"
YELLOW, FOREST, PERI, STONE = "#f4b92e", "#17493a", "#b7c3ff", "#dbd8cb"
W, GAP, R = 1224, 12, 26

FACES = {"B": ("archivo-var", 750), "T": ("archivo-var", 500), "M": ("jetbrains-mono-var", 500)}


@lru_cache(None)
def face(key):
    name, wght = FACES[key]
    f = instantiateVariableFont(TTFont(HERE / "fonts" / f"{name}.woff2"), {"wght": wght})
    f.flavor = None
    buf = io.BytesIO()
    f.save(buf)
    return buf.getvalue()


def shape(key, text):
    font = hb.Font(hb.Face(face(key)))
    b = hb.Buffer()
    b.add_str(text)
    b.guess_segment_properties()
    hb.shape(font, b)
    return b, font.face.upem


def width(key, text, size):
    b, upem = shape(key, text)
    return sum(p.x_advance for p in b.glyph_positions) * size / upem


class Card:
    def __init__(self, name, w, h, alt, side=None, bg=INK, pad=GAP):
        self.name, self.w, self.h, self.alt, self.bg = name, w, h, alt, bg
        self.full = w + (GAP if side else 0)
        self.dx = GAP if side == "right" else 0
        self.pad, self.body, self.css, self.used, self.n = pad, [], [], {}, 0

    def add(self, *s):
        self.body += s

    def text(self, x, y, s, size, key="T", fill=PAPER, attrs="", maxw=None, anchor=None):
        w = width(key, s, size)
        room = maxw or self.w - float(x) - 30
        if not anchor and w > room:
            raise SystemExit(f"{self.name}: '{s}' is {w:.0f} wide, room is {room:.0f}")
        self.used.setdefault(key, set()).update(s)
        a = f' text-anchor="{anchor}"' if anchor else ""
        s = s.replace("&", "&amp;").replace("<", "&lt;")
        self.add(f'<text class="{key}" x="{x}" y="{y}" font-size="{size}" fill="{fill}"{a} {attrs} xml:space="preserve">{s}</text>')

    def anim(self, frames, dur, ease="linear", delay=0, extra=""):
        """frames: [(seconds, css)]; returns a class name."""
        self.n += 1
        c = f"a{self.n}"
        k = "".join(f"{t / dur * 100:.3f}%{{{s}}}" for t, s in frames)
        self.css.append(f"@keyframes {c}{{{k}}}.{c}{{animation:{c} {dur}s {ease} {delay:.3f}s infinite;{extra}}}")
        return c

    def show(self, spans, dur, fade=.15, on=1, off=0):
        """Class that is visible only inside the given [start, end] spans (may touch 0 / dur)."""
        fr = []
        for a, b in spans:
            fr += ([(0, on)] if a <= 0 else [(a, off), (a + fade, on)])
            fr += ([(dur, on)] if b >= dur else [(b, on), (b + fade, off)])
        if fr[0][0] > 0: fr.insert(0, (0, off))
        if fr[-1][0] < dur: fr.append((dur, off))
        return self.anim([(t, f"opacity:{o}") for t, o in fr], dur)

    def fonts(self):
        css = ""
        for key, chars in self.used.items():
            f = TTFont(io.BytesIO(face(key)))
            o = Options()
            o.layout_features, o.flavor, o.hinting = ["kern"], "woff2", False
            s = Subsetter(o)
            s.populate(text="".join(chars))
            s.subset(f)
            f.flavor = "woff2"
            buf = io.BytesIO()
            f.save(buf)
            fb = "monospace" if key == "M" else "Helvetica,Arial,sans-serif"
            css += (f"@font-face{{font-family:{key};src:url(data:font/woff2;base64,{base64.b64encode(buf.getvalue()).decode()})}}"
                    f".{key}{{font-family:{key},{fb}}}")
        return css

    def save(self):
        H = self.h + self.pad
        (OUT / f"{self.name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.full} {H}" role="img" aria-label="{self.alt}">'
            f"<title>{self.alt}</title><style>{self.fonts()}{''.join(self.css)}"
            "@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>"
            f'<defs><clipPath id="c"><rect width="{self.w}" height="{self.h}" rx="{min(R, self.h / 2)}"/></clipPath></defs>'
            f'<g transform="translate({self.dx} 0)"><g clip-path="url(#c)"><rect width="{self.w}" height="{self.h}" fill="{self.bg}"/>'
            + "".join(self.body) + "</g></g></svg>\n")


def arrow(x, y, s, color):
    return f'<path d="M{x} {y}l{s} {-s}M{x + s * .15} {y - s}h{s * .85}v{s * .85}" fill="none" stroke="{color}" stroke-width="3"/>'


def banner():
    T = 11
    c = Card("banner", W, 452, "Janak Kabra. I build systems, then try to break them. Third-year CS at VIT Vellore.", bg=ORANGE)
    name = "Janak Kabra"
    size = 1088 / width("B", name, 1)
    b, upem = shape("B", name)
    f = TTFont(io.BytesIO(face("B")))
    gs, order, k = f.getGlyphSet(), f.getGlyphOrder(), size / upem
    # letter index -> (time it is knocked out, dx, dy, degrees)
    hits = {2: (3.0, 6, 74, 24), 6: (3.35, -10, 58, -17), 9: (3.7, 12, 92, 38), 4: (4.1, 4, 40, 11)}
    x, base = 56.0, 232
    for i, (g, p) in enumerate(zip(b.glyph_infos, b.glyph_positions)):
        pen = SVGPathPen(gs, ntos=lambda v: f"{v:.0f}")
        gs[order[g.codepoint]].draw(pen)
        path = f'<path transform="translate({x:.1f} {base}) scale({k:.4f} {-k:.4f})" d="{pen.getCommands()}" fill="{PAPER}"/>'
        if i in hits:
            t, dx, dy, deg = hits[i]
            rest = "transform:translate(0,0) rotate(0)"
            down = f"transform:translate({dx}px,{dy}px) rotate({deg}deg)"
            cls = c.anim([(0, rest), (t, rest + ";animation-timing-function:cubic-bezier(.5,0,.9,.6)"),
                          (t + .38, down), (t + .5, f"transform:translate({dx}px,{dy - 9}px) rotate({deg - 3}deg)"), (t + .62, down),
                          (6.6 + t / 9, down + ";animation-timing-function:cubic-bezier(.2,1.5,.4,1)"),
                          (7.2 + t / 9, rest), (T, rest)], T,
                         extra=f"transform-origin:{x + p.x_advance * k / 2:.0f}px {base - 60}px")
            path = f'<g class="{cls}">{path}</g>'
        c.add(path)
        x += p.x_advance * k + (22 if name[i] == " " else 0)
    c.text(60, 378, "I build systems, then try to break them.", 47, "B", INK)
    c.text(60, 418, "Third-year CS at VIT Vellore", 27, "T", INK)
    c.save()


def raft():
    T, D = 16, INK
    c = Card("raftkv", W, 540, "raftkv: five-node Raft cluster. The leader crashes, a new one is elected, and the crashed node catches up on its log.")
    cx, cy, r = 292, 286, 178
    P = [(cx + r * math.sin(i * math.tau / 5), cy - r * math.cos(i * math.tau / 5)) for i in range(5)]
    lead = {0: [(0, 4), (14, T)], 2: [(6, 12)]}
    down = {0: (4, 8), 2: (12, 15.2)}
    for i in range(5):
        for j in range(i):
            c.add(f'<path d="M{P[i][0]:.0f} {P[i][1]:.0f}L{P[j][0]:.0f} {P[j][1]:.0f}" stroke="#46483e" stroke-width="2"/>')

    def dot(a, b, trips, color, dur):
        dx, dy = P[b][0] - P[a][0], P[b][1] - P[a][1]
        fr = [(0, "opacity:0;transform:translate(0,0)")]
        for t in trips:
            fr += [(t - .01, "opacity:0;transform:translate(0,0)"), (t, "opacity:1;transform:translate(0,0)"),
                   (t + dur, f"opacity:1;transform:translate({dx:.0f}px,{dy:.0f}px)"),
                   (t + dur + .01, f"opacity:0;transform:translate({dx:.0f}px,{dy:.0f}px)"),
                   (t + dur + .02, "opacity:0;transform:translate(0,0)")]
        fr.append((T, "opacity:0;transform:translate(0,0)"))
        c.add(f'<circle class="{c.anim(fr, T)}" cx="{P[a][0]:.0f}" cy="{P[a][1]:.0f}" r="9" fill="{color}" opacity="0"/>')

    for L, starts in ((0, [.2, 1.2, 2.2, 3.2, 14.2, 15.2]), (2, [6.2, 7.2, 8.2, 9.2, 10.2, 11.2])):
        for j in range(5):
            if j != L:
                dn = down.get(j, (99, 99))
                dot(L, j, [t for t in starts if not dn[0] - .5 <= t < dn[1]], ORANGE, .5)
                if j in (1, 3, 4):  # vote request out, vote back
                    t0 = 5.2 if L == 2 else 13.2
                    dot(L, j, [t0], YELLOW, .32)
                    dot(j, L, [t0 + .36], YELLOW, .32)
    for i, (x, y) in enumerate(P):
        x, y = round(x), round(y)
        c.add(f'<circle cx="{x}" cy="{y}" r="47" fill="{PAPER}"/>')
        if i in lead:
            c.add(f'<circle class="{c.show(lead[i], T)}" cx="{x}" cy="{y}" r="54" fill="{ORANGE}" opacity="{int(i == 0)}"/>')
        c.text(x, y + 11, f"n{i + 1}", 32, "B", INK, anchor="middle")
        if i in lead:
            cand = (5, 6) if i == 2 else (13, 14)
            c.add(f'<circle class="{c.show([cand], T)}" cx="{x}" cy="{y}" r="58" fill="none" stroke="{YELLOW}" stroke-width="6" opacity="0"/>')
            c.add(f'<g class="{c.show([down[i]], T)}" opacity="0"><circle cx="{x}" cy="{y}" r="57" fill="{D}"/>'
                  f'<circle cx="{x}" cy="{y}" r="46" fill="{D}" stroke="{MUTED}" stroke-width="3" stroke-dasharray="7 8"/>')
            c.text(x, y + 11, f"n{i + 1}", 32, "B", MUTED, anchor="middle")
            c.add("</g>")
    X = 600
    c.text(X, 104, "raftkv", 78, "B")
    c.text(X, 152, "A key-value store on Raft, written from the", 28)
    c.text(X, 188, "paper in Go. I crash it on purpose, then check", 28)
    c.text(X, 224, "that every client still saw one correct history.", 28)
    for s, spans, col in (("n1 leads", [(0, 4), (14, T)], ORANGE), ("n1 crashed, electing", [(4, 6)], YELLOW),
                          ("n3 leads", [(6, 12)], ORANGE), ("n3 crashed, electing", [(12, 14)], YELLOW)):
        c.add(f'<g class="{c.show(spans, T, .01)}" opacity="{int(s == "n1 leads")}"><circle cx="{X + 9}" cy="282" r="9" fill="{col}"/>')
        c.text(X + 30, 291, s, 25, "M", col)
        c.add("</g>")
    commits = [.5, 1.5, 2.5, 3.5, 6.5, 7.5, 8.5, 9.5, 10.5, 11.5, 14.5, 15.0]
    for row in range(5):
        y = 322 + row * 38
        c.text(X, y + 22, f"n{row + 1}", 21, "M", MUTED)
        for k, t in enumerate(commits):
            x = X + 48 + k * 44
            c.add(f'<rect x="{x}" y="{y}" width="36" height="28" rx="5" fill="#34362d"/>')
            leader = 2 if 6 <= t < 12 else 0
            late = row in down and down[row][0] <= t < down[row][1]
            at = down[row][1] + .15 + (k % 4) * .08 if late else t if row == leader else t + .35
            col = YELLOW if late else PAPER
            c.add(f'<rect class="{c.show([(at, 15.72)], T, .1)}" x="{x}" y="{y}" width="36" height="28" rx="5" fill="{col}"/>')
    c.save()


def half(name, alt, side, bg, title, lines, ink=INK):
    c = Card(name, 600, 590, alt, side, bg)
    return c, lambda: (c.text(36, 474, title, 44, "B", ink), *(c.text(36, 516 + i * 34, l, 26, "T", ink) for i, l in enumerate(lines)), c.save())


def vault():
    c, end = half("cryptovault", "CryptoVault: text encrypts letter by letter, then again under a different cipher.", "left", YELLOW,
                  "CryptoVault", ["Secrets vault in Java. The cipher can be", "swapped without breaking old secrets."])
    T, rnd = 14, random.Random(26)
    rows = ["the code", "is not  ", "in here."]
    enc = [(2, 5.6), (8.6, 12.2)]
    one, two = c.show(enc[:1], T, .05), c.show(enc[1:], T, .05)
    plain = c.show([(0, 2), (5.6, 8.6), (12.2, T)], T, .05)
    c.css.append("".join(f".d{i}{{animation-delay:{i * .06 - T:.2f}s}}" for i in range(24)))
    for r, row in enumerate(rows):
        for k, ch in enumerate(row):
            i, x, y = r * 8 + k, 36 + k * 66.6, 108 + r * 88
            c.add(f'<rect x="{x:.1f}" y="{y}" width="60" height="78" rx="8" fill="{INK}"/>')
            mx = x + 30
            if ch != " ":
                c.text(f"{mx:.1f}", y + 54, ch, 44, "M", PAPER, f'class2="" ', anchor="middle")
                c.body[-1] = c.body[-1].replace('class="M"', f'class="M {plain} d{i}"').replace('class2=""', "")
            for cls, col in ((one, ORANGE), (two, PERI)):
                c.add(f'<g class="{cls} d{i}" opacity="0"><rect x="{x:.1f}" y="{y}" width="60" height="78" rx="8" fill="{col}"/>')
                c.text(f"{mx:.1f}", y + 54, rnd.choice("0123456789abcdef"), 44, "M", INK, anchor="middle")
                c.add("</g>")
    for s, spans, o in (("plaintext", [(0, 2), (6.4, 8.6), (13, T)], 1), ("AES-256-GCM", [(2, 6.4)], 0), ("ChaCha20-Poly1305", [(8.6, 13)], 0)):
        c.add(f'<g class="{c.show(spans, T, .01)}" opacity="{o}">')
        c.text(36, 74, s, 32, "M", INK)
        c.add("</g>")
    end()


def algo():
    c, end = half("algo-debugger", "Algorithm debugger: a sort runs step by step, then rewinds along its timeline.", "right", PAPER,
                  "Algorithm Debugger", ["Every step is recorded, so you can scrub", "a sort backwards like a video."])
    vals = [5, 8, 2, 9, 4, 7, 1, 6, 3]
    order, swaps = list(range(9)), []
    for i in range(1, 9):
        j = i
        while j and vals[order[j - 1]] > vals[order[j]]:
            order[j - 1], order[j] = order[j], order[j - 1]
            swaps.append((order[j - 1], order[j], j))
            j -= 1
    n, st, t0 = len(swaps), .36, .8
    fwd = t0 + n * st
    back = fwd + 1.4
    T = back + 2.4
    rew = lambda s: back + (1 - s / n) * 1.8  # time at which the rewind passes step s
    slot, bw = 59, 50
    pos = {b: [(0, b)] for b in range(9)}
    for s, (l, rgt, j) in enumerate(swaps):
        pos[l].append((s + 1, j - 1)); pos[rgt].append((s + 1, j))
    for b in range(9):
        p, f, rv = pos[b], [], []
        tr = lambda k: f"transform:translateX({(k - b) * slot}px)"
        f.append((0, tr(b)))
        for (s0, a), (s1, z) in zip(p, p[1:]):
            f += [(t0 + (s1 - 1) * st, tr(a)), (t0 + (s1 - .25) * st, tr(z))]
            rv += [(rew(s1 - 1), tr(a)), (rew(s1), tr(z))]
        rv.sort(key=lambda q: q[0])
        f += rv + [(T, tr(b))]
        h, x = 28 + vals[b] * 28, 38 + b * slot
        g = c.anim(f, T)
        hot = [(t0 + s * st, t0 + (s + 1) * st - .06) for s, w in enumerate(swaps) if w[0] == b]
        c.add(f'<g class="{g}"><rect x="{x}" y="{338 - h}" width="{bw}" height="{h}" rx="6" fill="{INK}"/>')
        if hot:
            c.add(f'<rect class="{c.show(hot, T, .05)}" x="{x}" y="{338 - h}" width="{bw}" height="{h}" rx="6" fill="{ORANGE}" opacity="0"/>')
        c.add("</g>")
    x0, x1 = 38, 560
    for s in range(n + 1):
        x = x0 + (x1 - x0) * s / n
        c.add(f'<path d="M{x:.1f} 372v16" stroke="#aaa99e" stroke-width="3"/>')
    head = c.anim([(0, "transform:translateX(0)"), (t0, "transform:translateX(0)"), (fwd, f"transform:translateX({x1 - x0}px)"),
                   (back, f"transform:translateX({x1 - x0}px)"), (back + 1.8, "transform:translateX(0)"), (T, "transform:translateX(0)")], T)
    c.add(f'<rect class="{head}" x="{x0 - 5}" y="362" width="10" height="36" rx="5" fill="{ORANGE}"/>')
    end()


def backtest():
    c, end = half("backtester", "Event-driven backtester: the equity curve is revealed one bar at a time. Sharpe is minus 1.25 after costs.", "left", FOREST,
                  "Event-Driven Backtester", ["The strategy never sees the next bar.", "It loses money, and the README says so."], PAPER)
    # real out-of-sample equity curve, read off the tearsheet in the backtester repo
    pts = json.loads((HERE / "backtest_curve.json").read_text())
    x = lambda u: 36 + u * 528
    y = lambda v: 130 + (100300 - v) / 5900 * 236
    c.text(36, 74, "Sharpe after costs", 27, "T", "#a9cbbb")
    c.text(564, 80, "\u22121.25", 50, "B", YELLOW, anchor="end")
    c.add(f'<path d="M36 {y(100000):.0f}H564" stroke="#4d7c6c" stroke-width="2" stroke-dasharray="3 7"/>')
    d = "M" + "L".join(f"{x(u):.1f} {y(v):.1f}" for u, v in pts)
    c.add(f'<path d="{d}" fill="none" stroke="{YELLOW}" stroke-width="4" stroke-linejoin="round"/>')
    T, S = 12, 40
    fr = [(0, "transform:translateX(0);animation-timing-function:steps(%d,end)" % S), (8.5, "transform:translateX(536px)"), (11.4, "transform:translateX(536px)"), (T, "transform:translateX(0)")]
    cls = c.anim(fr, T)
    bars = "".join(f"M{40 + i * 13.2:.1f} 104V384" for i in range(1, 41))
    c.add(f'<clipPath id="k"><rect x="30" y="100" width="540" height="290"/></clipPath><g clip-path="url(#k)"><g class="{cls}" transform="translate(536 0)"><rect x="34" y="102" width="600" height="286" fill="{FOREST}"/>'
          f'<path d="{bars}" stroke="#235a48" stroke-width="4"/><path d="M36 102V388" stroke="{PAPER}" stroke-width="4"/></g></g>')
    end()


def vol():
    c, end = half("vol-surface", "Volatility Surface Engine: volatility smiles across maturities, rising and falling together as a surface.", "right", PERI,
                  "Volatility Surface Engine", ["Prices options with a Heston solver,", "built up from Black-Scholes."])
    N, T = 12, 7
    for i in range(N):
        u = i / (N - 1)                       # 0 = longest maturity (back), 1 = shortest (front)
        half_w, base, mid = 168 + 92 * u, 176 + 208 * u, 300
        curve, rho, m, sig = .42 + .4 * u ** 1.3, -.24, .06, .16 + .12 * (1 - u)   # SVI smile
        f = lambda k: curve * (rho * (k - m) + math.sqrt((k - m) ** 2 + sig ** 2))
        lo = min(f(-1 + j / 30) for j in range(61))
        P = [(mid + (-1 + j / 24) * half_w, base - 24 - (f(-1 + j / 24) - lo) * 118) for j in range(49)]
        line = "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in P)
        t = lambda a, b: round(a + (b - a) * u)
        fill = f"rgb({t(214, 92)},{t(221, 112)},{t(255, 226)})"
        cls = c.anim([(0, "transform:scaleY(.6)"), (T / 2, "transform:scaleY(1.12)"), (T, "transform:scaleY(.6)")], T,
                     "cubic-bezier(.45,0,.55,1)", -T + i * .26, f"transform-origin:300px {base:.0f}px;animation-timing-function:cubic-bezier(.45,0,.55,1)")
        c.add(f'<g class="{cls}"><path d="{line}V{base + 40:.0f}H{P[0][0]:.1f}Z" fill="{fill}"/>'
              f'<path d="{line}" fill="none" stroke="{INK}" stroke-width="3" stroke-linejoin="round"/></g>')
    c.add(f'<rect x="20" y="408" width="560" height="60" fill="{PERI}"/>')
    end()


def rattle():
    c = Card("rattle-ready", W, 500, "rattle-ready: a terminal checks the memchr crate and reports 16 blockers.", bg=STONE)
    c.text(48, 118, "rattle-ready", 64, "B", INK, maxw=420)
    for i, l in enumerate(["Checks whether a Rust project", "is ready for Rattle, Anthropic's", "verified language. Paste a", "repo and it runs in your", "browser as WebAssembly."]):
        c.text(48, 172 + i * 38, l, 28, "T", INK, maxw=430)
    x, T = 500, 13
    c.add(f'<rect x="{x}" y="44" width="680" height="412" rx="14" fill="{INK}"/>')
    cmd = "cargo rattle-ready"
    cw = width("M", "0", 25)
    c.text(x + 32, 98, "$", 25, "M", ORANGE)
    c.text(x + 32 + 2 * cw, 98, cmd, 25, "M")
    n, a, b = len(cmd), .8, 2.4
    w = n * cw
    cls = c.anim([(0, "transform:translateX(0)"), (a, f"transform:translateX(0);animation-timing-function:steps({n},end)"),
                  (b, f"transform:translateX({w:.1f}px)"), (T - .3, f"transform:translateX({w:.1f}px)"), (T - .29, "transform:translateX(0)"), (T, "transform:translateX(0)")], T)
    c.add(f'<g class="{cls}" transform="translate({w:.1f} 0)"><rect x="{x + 32 + 2 * cw:.1f}" y="72" width="{w + 6:.0f}" height="34" fill="{INK}"/>'
          f'<rect x="{x + 34 + 2 * cw:.1f}" y="75" width="13" height="29" fill="{PAPER}"/></g>')
    out = [(150, "memchr \u00b7 45 files", MUTED, 3.0), (192, "NOT READY  16 blockers in 2 kinds", ORANGE, 3.5),
           (250, "R001  `union` is not supported  \u00d72", PAPER, 4.3), (288, "R005  `core::arch` is not supported  \u00d714", PAPER, 4.9),
           (346, "If you moved to plain Rattle:", MUTED, 5.8), (384, "279   proofs for operators", YELLOW, 6.2), (422, "112   unsafe blocks to prove by hand", YELLOW, 6.6)]
    for y, s, col, t in out:
        c.add(f'<g class="{c.show([(t, T - .4)], T, .05)}">')
        c.text(x + 32, y, s, 24, "M", col, maxw=625)
        c.add("</g>")
    c.save()


def small():
    def pill(name, label, w, side, bg=INK, fg=PAPER, pad=30):
        c = Card(name, w, 66, label, side, bg, pad)
        tw = width("B", label, 25)
        x = (w - tw - 30) / 2
        c.text(f"{x:.1f}", 42, label, 25, "B", fg, anchor="start")
        c.add(arrow(x + tw + 14, 41, 14, fg))
        c.save()

    for side in ("left", "right"):
        pill(f"btn-code-{side}", "Code", 294, side)
        pill(f"btn-live-{side}", "Live demo", 294, side)
        pill(f"btn-code-wide-{side}", "Code", 600, side)
        pill(f"btn-live-wide-{side}", "Live demo", 600, side)
    pill("btn-browser", "Try it in your browser", 600, "right")
    pill("link-website", "janakkabra.in", 294, "left", ORANGE, INK)
    pill("link-linkedin", "LinkedIn", 294, "left")
    pill("link-x", "X", 294, "right")
    pill("link-email", "Email", 294, "right")

    for name, title, desc in (
        ("row-snaporder", "SnapOrder", "Photograph a dish, an agent orders it. Powered by Swiggy."),
        ("row-internship", "InternshipGOAT", "Telegram alert when any of 53 companies opens an intern role."),
        ("row-opensource", "Open source", "Pull requests sent to Airflow, Beam, Spark, Hamilton, Libcloud."),
    ):
        c = Card(name, W, 92, f"{title}: {desc}")
        c.text(36, 57, title, 32, "B")
        c.text(312, 56, desc, 27, "T", "#d3d2c8", maxw=830)
        c.add(arrow(1164, 55, 18, PAPER))
        c.save()


if __name__ == "__main__":
    for fn in (banner, raft, vault, algo, backtest, vol, rattle, small):
        fn()
    for p in sorted(OUT.glob("*.svg")):
        print(f"{p.stat().st_size / 1024:6.1f} KB  {p.name}")
