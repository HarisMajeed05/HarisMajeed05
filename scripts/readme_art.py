"""Draws the pictures of my README from my live GitHub data. Standard library only.

  python scripts/readme_art.py                 fetch data (needs GITHUB_TOKEN), then draw
  python scripts/readme_art.py --data x.json   draw from saved data, no network
  python scripts/readme_art.py --save x.json   fetch, save the data, then draw

Letter shapes: Mona Sans (SIL OFL 1.1). Tool icons: Simple Icons (CC0). Both live in readme_kit.json.
"""
import json, math, os, sys, time, urllib.request
from collections import Counter, deque
from datetime import datetime

USER = "HarisMajeed05"
BOT = "41898282+github-actions[bot]@users.noreply.github.com"  # my workflows commit as this one
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "readme")
KIT = json.load(open(os.path.join(HERE, "readme_kit.json"), encoding="utf8"))

# GitHub's own neutrals and one blue. heat goes from an empty day to the busiest
THEME = {
    "dark": dict(ink="#f0f6fc", soft="#9198a1", line="#30363d", panel="#11161d", accent="#4493f8", empty="#1e252e", heat=["#1e252e", "#173a66", "#1c4f94", "#2f74d0", "#5fa5fb", "#b3d7ff"]),
    "light": dict(ink="#1f2328", soft="#59636e", line="#d1d9e0", panel="#fafbfc", accent="#0969da", empty="#e9edf1", heat=["#e9edf1", "#c5e0ff", "#9accff", "#4f9ff0", "#1a6fd0", "#0a3f86"]),
}

# GitHub rewrites "dark and narrow" rules in a README when an account has a fixed theme, and then shows the
# phone picture on wide screens. So there is one phone picture, and it picks its own colours
AUTO = {k: [f"var(--h{i})" for i in range(6)] if k == "heat" else f"var(--{k})" for k in THEME["dark"]}
AUTO_CSS = [":root{" + "".join(f"--h{i}:{c};" for i, c in enumerate(T["heat"])) + "".join(f"--{k}:{v};" for k, v in T.items() if k != "heat") + "}" for T in (THEME["light"], THEME["dark"])]


# ---------------------------------------------------------------- data
def ask(q):
    r = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": q}).encode(),
                               {"Authorization": "bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "readme-art"})
    for wait in (2, 8, 0):  # GitHub is slow now and then, so try three times
        try:
            d = json.load(urllib.request.urlopen(r, timeout=30))
            break
        except OSError:
            if not wait:
                raise
            time.sleep(wait)
    if d.get("errors"):
        raise SystemExit(d["errors"])
    return d["data"]


def fetch():
    # public things only, so the numbers do not depend on whose token asks
    d = ask('{pr:search(query:"author:%s is:pr is:public",type:ISSUE){issueCount} is:search(query:"author:%s is:issue is:public",type:ISSUE){issueCount} user(login:"%s"){id contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel weekday}}}}'
            ' repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,orderBy:{field:CREATED_AT,direction:ASC}){nodes{name createdAt stargazerCount primaryLanguage{name}}}}}' % (USER, USER, USER))
    u, commits = d["user"], 0
    repos, cal = u["repositories"]["nodes"], u["contributionsCollection"]["contributionCalendar"]
    for at in range(0, len(repos), 8):
        got = ask("{" + "".join('r%d:repository(owner:"%s",name:"%s"){defaultBranchRef{target{...on Commit{me:history(author:{id:"%s"}){totalCount} bot:history(author:{emails:["%s"]}){totalCount}}}}}'
                                % (i, USER, r["name"], u["id"], BOT) for i, r in enumerate(repos[at:at + 8])) + "}")
        commits += sum(v["defaultBranchRef"]["target"][k]["totalCount"] for v in got.values() if v["defaultBranchRef"] for k in ("me", "bot"))
    return dict(weeks=cal["weeks"], total=cal["totalContributions"], prs=d["pr"]["issueCount"], issues=d["is"]["issueCount"], commits=commits,
                stars=sum(r["stargazerCount"] for r in repos), repos=[[r["createdAt"][:10], (r["primaryLanguage"] or {}).get("name", "Other")] for r in repos])


# ---------------------------------------------------------------- drawing
def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def width(t, size, f="r"):
    return sum(KIT["type"][f][c][0] for c in t) * size / 1000


def text(x, y, t, size, color, f="r", anchor="start", extra=""):
    if anchor != "start":
        x -= width(t, size, f) * (1 if anchor == "end" else .5)
    out, pen = [], 0
    for c in t:
        w, d = KIT["type"][f][c]
        if d:
            out.append(f'<path transform="translate({pen})" d="{d}"/>')
        pen += w
    return f'<g fill="{color}" transform="translate({n(x)} {n(y)}) scale({size / 1000:.4f})"{extra}>{"".join(out)}</g>'


def wrap(t, size, w, f="r"):
    lines, cur = [], ""
    for word in t.split():
        nxt = (cur + " " + word).strip()
        if width(nxt, size, f) > w and cur:
            lines.append(cur)
            cur = word
        else:
            cur = nxt
    return lines + [cur]


def cell(x, y, p, color, extra="", h=None, w=None):
    g = p * .16
    return f'<rect x="{n(x + g / 2)}" y="{n(y + g / 2)}" width="{n((w or p) - g)}" height="{n((h or p) - g)}" rx="{n(p * .18)}" fill="{color}"{extra}/>'


def svg(w, h, body, title, css="", defs=""):
    if "var(--" in body + css + defs:
        css = AUTO_CSS[0] + "@media(prefers-color-scheme:dark){" + AUTO_CSS[1] + "}" + css
    css += "@media(prefers-reduced-motion:reduce){*{animation:none!important}}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{n(w)}" height="{n(h)}" viewBox="0 0 {n(w)} {n(h)}" role="img"><title>{title}</title>'
            f"<style>{css}</style><defs>{defs}</defs>{body}</svg>\n")


def panel(T, x, y, w, h):
    return f'<rect x="{n(x + .5)}" y="{n(y + .5)}" width="{n(w - 1)}" height="{n(h - 1)}" rx="10" fill="{T["panel"]}" stroke="{T["line"]}"/>'


def rule(T, x1, y1, x2, y2):
    return f'<path d="M{n(x1)} {n(y1)}L{n(x2)} {n(y2)}" stroke="{T["line"]}"/>'


# ---------------------------------------------------------------- header: tracked objects on a calibrated ground plane
def hero(T, phone):
    W, H = (390, 250) if phone else (846, 184)
    cx, hy, f, k = (215, 122, 120, 142) if phone else (590, 18, 170, 182)
    P = lambda X, Z: (cx + f * X / Z, hy + k / Z)
    b = panel(T, 0, 0, W, H)
    lines = "".join("M{} {}L{} {}".format(*map(n, P(X, 14) + P(X, .8))) for X in range(-16, 17))
    lines += "".join("M{} {}L{} {}".format(*map(n, P(-16, Z) + P(16, Z))) for Z in (1, 1.25, 1.6, 2, 2.6, 3.4, 4.5, 6, 8.5, 14))
    g = f'<path d="{lines}" stroke="{T["line"]}" fill="none"/>'
    css = ""
    tracks = [((-1.2, 5.5), (.4, 3), (1.1, 1.75), (.55, 1.25)), ((3.6, 4.6), (2.2, 3.4), (2.3, 2.3), (1.45, 1.5)), ((5.2, 7.5), (3.2, 6), (.6, 6.5), (-1.4, 4.2)), ((-.7, 2.1), (.2, 2.3), (1.6, 3), (4.2, 3.6))]
    for i, c in enumerate(tracks):
        bez = lambda t: tuple(sum(w * q[a] for w, q in zip(((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3), c)) for a in (0, 1))
        pts = [P(*bez(j / 60)) for j in range(61)]
        d = [0]
        for u, v in zip(pts, pts[1:]):
            d.append(d[-1] + math.dist(u, v))
        # equal steps along the picture, so the dot and its trail stay together
        ev = [pts[min(range(61), key=lambda j: abs(d[j] - d[-1] * m / 16))] for m in range(17)]
        path = "M" + "L".join(f"{n(x)} {n(y)}" for x, y in ev)
        kf = "".join(f"{n(m / 16 * 80)}%{{transform:translate({n(x)}px,{n(y)}px)}}" for m, (x, y) in enumerate(ev))
        t = 11 + i * 1.7
        mx, my = ev[11]
        css += (f"@keyframes a{i}{{{kf}100%{{transform:translate({n(ev[-1][0])}px,{n(ev[-1][1])}px)}}}}"
                f".a{i}{{transform:translate({n(mx)}px,{n(my)}px);animation:a{i} {t}s linear -{t * .5:.1f}s infinite}}.o{i}{{animation:o {t}s linear -{t * .5:.1f}s infinite}}")
        g += (f'<g class="o{i}"><path d="{path}" fill="none" stroke="{T["accent"]}" stroke-opacity=".28" stroke-width="1.5"/>'
              f'<g class="a{i}"><circle r="9" fill="{T["accent"]}" fill-opacity=".18"/><circle r="4" fill="{T["accent"]}"/></g></g>')
    css += "@keyframes o{0%{opacity:0}8%,78%{opacity:1}88%,100%{opacity:0}}"
    if phone:
        fade = '<linearGradient id="f" x2="0" y2="1"><stop offset=".5" stop-color="#000"/><stop offset=".72" stop-color="#fff"/></linearGradient>'
    else:
        fade = '<linearGradient id="f"><stop offset=".36" stop-color="#000"/><stop offset=".72" stop-color="#fff"/></linearGradient>'
    defs = fade + f'<mask id="m"><rect width="{W}" height="{H}" fill="url(#f)"/></mask><clipPath id="c"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="9.5"/></clipPath>'
    b += f'<g clip-path="url(#c)"><g mask="url(#m)">{g}</g></g>'
    if phone:
        b += text(22, 50, "Haris Majeed Raja", 31, T["ink"], "b") + text(23, 78, "Computer Vision and AI Engineer", 17, T["ink"]) + text(23, 101, "Lahore, Pakistan", 15, T["soft"])
    else:
        b += text(28, 86, "Haris Majeed Raja", 36, T["ink"], "b") + text(29, 115, "Computer Vision and AI Engineer", 18, T["ink"]) + text(29, 139, "Lahore, Pakistan", 15, T["soft"])
    return svg(W, H, b, "Haris Majeed Raja, Computer Vision and AI Engineer, Lahore, Pakistan", css, defs)


# ---------------------------------------------------------------- selected work
PROJECTS = {
    "hygiene": ("Hygiene AI", "MLBench", "I own the backend of a CCTV system that counts surface touches and flags what needs cleaning.", "1,700+", "automated tests"),
    "kitchen": ("Kitchen monitoring on the edge", "Orzeh Technologies", "I run glove, sleeve, cap and hand washing checks on a four-core ARM box without a GPU.", "94.5%", "agreement with hand labels"),
    "forms": ("Form field detection", "MLBench", "I replaced a client's chain of three models with one fine-tuned RF-DETR that finds more fields.", "0.890", "F1, up from 0.857"),
    "deepfake": ("Explainable deepfake detection", "Final year project", "I detect the fake, explain it in plain language, and score how faithful the explanation is.", "80%+", "smaller than prior 7B and 11B models"),
    "football": ("Football match analytics", "Computer vision demo", "I map one panning camera onto the pitch to get positions, speed, possession and space control.", "0.33 m", "median pitch line error"),
    "taekwondo": ("Taekwondo analytics", "Computer vision demo", "I follow both athletes, measure their joints and detect kicks, with no training clips.", "13", "joints measured per athlete"),
}


def card(T, phone, key):
    title, where, desc, big, small = PROJECTS[key]
    right = list(PROJECTS).index(key) % 2
    W, pw = (330, 330) if phone else (422, 416)
    x, pad = 0 if phone or not right else W - pw, 22
    lines = wrap(desc, 15.5, pw - 2 * pad)
    fs = min(19, 19 * (pw - 2 * pad) / width(title, 19, "b"))
    t = text(pad, 42, title, fs, T["ink"], "b") + text(pad, 65, where, 14.5, T["soft"])
    t += "".join(text(pad, 98 + i * 22.5, l, 15.5, T["ink"]) for i, l in enumerate(lines))
    y = 98 + 22.5 * (len(lines) if phone else max(2, len(lines))) - 2
    t += rule(T, pad, y, pw - pad, y) + text(pad, y + 40, big, 27, T["accent"], "b")
    bw = width(big, 27, "b") + 12
    l = wrap(small, 14.5, pw - 2 * pad - bw)
    t += "".join(text(pad + bw, y + 39 - (len(l) - 1 - i) * 18, z, 14.5, T["soft"]) for i, z in enumerate(l))
    H = y + 62
    return svg(W, H + 6, f'<g transform="translate({x} 0)">{panel(T, 0, 0, pw, H)}{t}</g>', f"{title}, {where}. {desc} {big} {small}.")


# ---------------------------------------------------------------- activity
def activity(T, phone, D):
    W, pad = (390, 20) if phone else (846, 24)
    lw = W - 2 * pad if phone else 500
    wk = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in D["weeks"]]
    days = sum(d["contributionCount"] > 0 for w in D["weeks"] for d in w["contributionDays"])
    b = text(pad, 37, "Contributions per week", 17, T["ink"], "b")
    y0, h = 198, 112  # base line and height of the chart
    X = lambda i: pad + lw * i / (len(wk) - 1)
    Y = lambda v: y0 - h * v / max(wk)
    pts = [(X(i), Y(v)) for i, v in enumerate(wk)]
    d = f"M{n(pts[0][0])} {n(pts[0][1])}"
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):  # flat tangents, so the curve never goes past a value
        m = (x1 + x2) / 2
        d += f"C{n(m)} {n(y1)} {n(m)} {n(y2)} {n(x2)} {n(y2)}"
    b += f'<path d="{d}V{y0}H{n(pad)}z" fill="url(#g)"/>' + rule(T, pad, y0, pad + lw, y0) + f'<path d="{d}" fill="none" stroke="{T["accent"]}" stroke-width="2" stroke-linejoin="round"/>'
    top = max(range(len(wk)), key=wk.__getitem__)
    a = "end" if top > len(wk) * .85 else "middle"
    b += f'<circle cx="{n(X(top))}" cy="{n(Y(wk[top]))}" r="4" fill="{T["accent"]}" stroke="{T["panel"]}" stroke-width="2"/>' + text(X(top) + (4 if a == "end" else 0), Y(wk[top]) - 11, str(wk[top]), 13.5, T["ink"], "b", a)
    last, lx = None, -99
    for i, w in enumerate(D["weeks"]):
        m = datetime.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b")
        if m != last and X(i) - lx > (62 if phone else 74) and X(i) < pad + lw - 20:
            b += text(X(i), y0 + 20, m, 13, T["soft"])
            lx = X(i)
        last = m
    langs = [z for z in Counter(l for _, l in D["repos"] if l != "Other").most_common(4)]
    langs.append(("Other", len(D["repos"]) - sum(v for _, v in langs)))
    ox, oy, rw = (pad, 292, lw) if phone else (pad + lw + 48, 37, W - 2 * pad - lw - 48)
    b += rule(T, *((pad, 254, W - pad, 254) if phone else (pad + lw + 24, 24, pad + lw + 24, 222)))
    b += text(ox, oy, "Repositories by language", 17, T["ink"], "b")
    nw = max(width(l, 14.5) for l, _ in langs) + 14
    for i, (l, v) in enumerate(langs):
        y = oy + 38 + i * 30
        full = rw - nw - 28
        b += text(ox, y, l, 14.5, T["ink"]) + f'<rect x="{n(ox + nw)}" y="{n(y - 9)}" width="{n(max(4, full * v / max(v for _, v in langs)))}" height="8" rx="2" fill="{T["accent"]}"/>' + text(ox + rw, y, str(v), 14.5, T["soft"], anchor="end")
    fy = oy + 38 + 5 * 30 + 8 if phone else 246
    b += rule(T, pad, fy, W - pad, fy)
    facts = [(D["total"], "contributions"), (D["commits"], "commits incl. bots"), (len(D["repos"]), "public repositories"), (days, "active days")]
    cw, H = (W - 2 * pad) / (2 if phone else 4), fy + (116 if phone else 66)
    for i, (v, k) in enumerate(facts):
        x, y = pad + (i % 2 if phone else i) * cw, fy + 39 + (i // 2 * 42 if phone else 0)
        b += text(x, y, str(v), 21, T["ink"], "b") + text(x + width(str(v), 21, "b") + 7, y, k if not phone or i != 2 else "public repos", 14, T["soft"])
    defs = f'<linearGradient id="g" x2="0" y2="1"><stop stop-color="{T["accent"]}" stop-opacity=".28"/><stop offset="1" stop-color="{T["accent"]}" stop-opacity="0"/></linearGradient>'
    return svg(W, H, panel(T, 0, 0, W, H) + b, "The last 12 months: " + ", ".join(f"{v} {k}" for v, k in facts) + ". Repositories by language: " + ", ".join(f"{l} {v}" for l, v in langs), "", defs)


LV = {"NONE": 0, "FIRST_QUARTILE": 2, "SECOND_QUARTILE": 3, "THIRD_QUARTILE": 4, "FOURTH_QUARTILE": 5}  # day -> colour


def snake(T, phone, D):
    pad, head = 18 if phone else 24, 56
    full = 390 if phone else 846
    W = full - 2 * pad
    weeks = D["weeks"][-23:] if phone else D["weeks"]
    nw = len(weeks)
    p = W / nw
    top, step, body_len = 24, .075, 6
    heat = {(i, d["weekday"]): LV[d["contributionLevel"]] for i, w in enumerate(weeks) for d in w["contributionDays"]}
    # the snake walks to the nearest busy day, never through its own body
    todo, pos, path = {k for k, v in heat.items() if v}, (body_len - 1, 3), [(i, 3) for i in range(body_len)]
    eaten = {}
    while todo:
        ban, seen, q = set(path[-body_len:-1]), {pos: None}, deque([pos])
        goal = None
        while q:
            c = q.popleft()
            if c in todo:
                goal = c
                break
            for dx, dy in ((1, 0), (0, 1), (0, -1), (-1, 0)):
                m = (c[0] + dx, c[1] + dy)
                if m not in seen and -1 <= m[0] <= nw and 0 <= m[1] < 7 and m not in ban:
                    seen[m] = c
                    q.append(m)
        if goal is None:
            path = path[:-1] + [pos]
            goal = min(todo, key=lambda c: abs(c[0] - pos[0]) + abs(c[1] - pos[1]))
            while pos != goal:
                pos = (pos[0] + (goal[0] > pos[0]) - (goal[0] < pos[0]), pos[1]) if pos[0] != goal[0] else (pos[0], pos[1] + (1 if goal[1] > pos[1] else -1))
                path.append(pos)
        else:
            walk = []
            while goal != pos:
                walk.append(goal)
                goal = seen[goal]
            path += walk[::-1]
            pos = path[-1]
        for k in [pos] + path[-1:]:
            if k in todo:
                todo.discard(k)
                eaten[k] = len(path) - 1
    while pos[0] < nw + body_len + 1:
        pos = (pos[0] + 1, pos[1])
        path.append(pos)
    rest = 26
    N = len(path) + rest
    pc = lambda i: n(100 * i / N) + "%"
    xy = lambda c: f"translate({n(c[0] * p)}px,{n(top + c[1] * p)}px)"
    kf = [f"0%{{transform:{xy(path[0])}}}"]
    for i in range(1, len(path) - 1):
        a, b, c = path[i - 1:i + 2]
        if (b[0] - a[0], b[1] - a[1]) != (c[0] - b[0], c[1] - b[1]):
            kf.append(f"{pc(i)}{{transform:{xy(b)}}}")
    kf.append(f"{pc(len(path) - 1)},100%{{transform:{xy(path[-1])}}}")
    css = f"@keyframes p{{{''.join(kf)}}}.b{{animation:p {n(N * step)}s linear infinite}}"
    cells, month = "", ""
    last, lastx = None, -99
    for i, w in enumerate(weeks):
        m = datetime.fromisoformat(w["contributionDays"][0]["date"]).strftime("%b")
        if m != last and i * p - lastx > 34 and i < nw - 1:
            month += text(i * p + 1, 14, m, 12, T["soft"])
            lastx = i * p
        last = m
    for (i, d), v in heat.items():
        k = eaten.get((i, d))
        a = ""
        if k is not None:
            css += f"@keyframes e{k}{{0%,{pc(k)}{{fill:{T['heat'][v]}}}{n(100 * (k + .6) / N)}%,97%{{fill:{T['empty']}}}100%{{fill:{T['heat'][v]}}}}}"
            a = f' style="animation:e{k} {n(N * step)}s linear infinite;animation-delay:-{n((body_len - 1) * step)}s"'
        cells += cell(i * p, top + d * p, p, T["heat"][v], a)
    seg = "".join(f'<g class="b" style="animation-delay:-{n((body_len - 1 - i) * step)}s;transform:{xy(path[body_len - 1 - i])}"><rect x="{n(p * (.06 + i * .035))}" y="{n(p * (.06 + i * .035))}" width="{n(p * (.88 - i * .07))}" height="{n(p * (.88 - i * .07))}" rx="{n(p * .28)}" fill="{T["ink"]}"/>'
                  + (f'<circle cx="{n(p * .62)}" cy="{n(p * .34)}" r="{n(p * .1)}" fill="{T["panel"]}"/><circle cx="{n(p * .62)}" cy="{n(p * .66)}" r="{n(p * .1)}" fill="{T["panel"]}"/>' if i == 0 else "") + "</g>" for i in range(body_len))
    y = top + 7 * p + 24
    foot = text(0, y, "Last 12 months" if not phone else "Last 23 weeks", 14, T["soft"])
    q = 12
    lx = W - 5 * q - width("More", 13) - 6
    foot += text(lx - 7, y, "Less", 13, T["soft"], anchor="end") + "".join(cell(lx + j * q, y - 10.5, q, c) for j, c in enumerate([T["heat"][0]] + T["heat"][2:])) + text(W, y, "More", 13, T["soft"], anchor="end")
    clip = f'<clipPath id="c"><rect y="{top - 2}" width="{W}" height="{n(7 * p + 4)}"/></clipPath>'
    b = panel(T, 0, 0, full, y + 22 + head) + text(pad, 37, "Contribution graph", 17, T["ink"], "b")
    return svg(full, y + 22 + head, b + f'<g transform="translate({pad} {head})">' + month + cells + f'<g clip-path="url(#c)">{seg}</g>' + foot + "</g>", "A snake eats my contribution graph of the last year", css, clip)


# ---------------------------------------------------------------- tools
STACK = [("Languages", ["Python", "C++", "C", "JavaScript", "TypeScript", "Kotlin", "Java"]),
         ("Vision and ML", ["PyTorch", "OpenCV", "YOLO", "ONNX", "MediaPipe", "Hugging Face", "LangChain", "scikit-learn", "NumPy"]),
         ("Backend and web", ["FastAPI", "Django", "Flask", "Node.js", "React", "MongoDB", "Redis", "Docker", "Linux"])]


def stack(T, phone):
    W, pad = (390, 20) if phone else (846, 24)
    b, y = "", 0
    for k, (name, items) in enumerate(STACK):
        if k:
            b += rule(T, pad, y, W - pad, y)
        y += 36
        b += text(pad, y, name, 15.5, T["ink"], "b")
        x0 = pad if phone else 172
        if phone:
            y += 32
        cols = 2 if phone else 5
        cw = (W - pad - x0) / cols
        for i, it in enumerate(items):
            x, yy = x0 + (i % cols) * cw, y + (i // cols) * 32
            b += f'<path fill="{T["soft"]}" transform="translate({n(x)} {n(yy - 14)}) scale(.75)" d="{KIT["icons"][it]}"/>' + text(x + 27, yy, it, 15, T["ink"])
        y += (math.ceil(len(items) / cols) - 1) * 32 + 24
    return svg(W, y, panel(T, 0, 0, W, y) + b, ". ".join(f"{a}: {', '.join(i)}" for a, i in STACK))


# ---------------------------------------------------------------- experience
CAREER = [("Computer Vision Engineer", "Orzeh Technologies", "Dec 2026 to now", "I bring kitchen monitoring models to small ARM devices.", 1),
          ("AI Engineer", "MLBench", "Jun 2026 to now", "I own the Hygiene AI backend and train detection models for clients.", 1),
          ("Teaching Assistant", "ITU Lahore", "Aug 2025 to Jun 2026", "I taught software engineering and AI, and mentored project groups.", 0),
          ("Front-End Intern", "Certura", "Jul to Aug 2025", "I built responsive web apps, one of them on a live weather API.", 0),
          ("Machine Learning Intern", "Arch Technologies", "Jun to Aug 2025", "I trained classification and regression models with scikit-learn.", 0),
          ("Salesforce Admin Intern", "Incredibles", "Jun to Sep 2024", "", 0),
          ("BS Computer Science", "ITU Lahore", "Aug 2022 to Jun 2026", "CGPA 3.28 out of 4.", 0)]


def career(T, phone):
    W, pad = (390, 20) if phone else (846, 24)
    x, tx = (pad + 6, pad + 30) if phone else (222, 252)
    b, y, dots = "", 40, []
    for role, org, when, say, now in CAREER:
        dots.append((y - 6, now))
        if phone:
            b += text(tx, y, role, 17, T["ink"], "b") + text(tx, y + 22, org, 15, T["ink"]) + text(tx, y + 43, when, 14, T["soft"])
            l = wrap(say, 14.5, W - pad - tx) if say else []
            b += "".join(text(tx, y + 66 + i * 20, z, 14.5, T["soft"]) for i, z in enumerate(l))
            y += 84 + len(l) * 20
        else:
            b += text(pad, y, when, 14.5, T["soft"]) + text(tx, y, role, 17, T["ink"], "b") + text(tx + width(role, 17, "b") + 10, y, org, 16, T["soft"])
            if say:
                b += text(tx, y + 23, say, 15, T["ink"])
            y += 60 if say else 40
    H = y - (14 if phone else 14)
    line = rule(T, x, dots[0][0], x, dots[-1][0])
    for yy, now in dots:
        line += f'<circle cx="{x}" cy="{n(yy)}" r="5" fill="{T["accent"] if now else T["panel"]}" stroke="{T["accent"] if now else T["soft"]}" stroke-width="2"/>'
    return svg(W, H, panel(T, 0, 0, W, H) + line + b, "Experience and education, newest first: " + ". ".join(f"{a}, {o}, {w}" for a, o, w, *_ in CAREER))


def button(T, phone, label, first):
    fs, side = (14, 9) if phone else (15, 17)
    w = round(width(label, fs, "b") + 2 * side)
    box = f'<rect width="{w}" height="38" rx="7" fill="{T["ink"]}"/>' if first else f'<rect x=".5" y=".5" width="{w - 1}" height="37" rx="6.5" fill="{T["panel"]}" stroke="{T["line"]}"/>'
    return svg(w, 38, box + text(side, 24.2, label, fs, T["panel"] if first else T["ink"], "b"), label)


def main():
    a = sys.argv[1:]
    D = json.load(open(a[1], encoding="utf8")) if a[:1] == ["--data"] else fetch()
    if a[:1] == ["--save"]:
        json.dump(D, open(a[1], "w", encoding="utf8"))
    os.makedirs(OUT, exist_ok=True)
    for name, T in {**THEME, "phone": AUTO}.items():
        ph = name == "phone"
        pics = {k: button(T, ph, l, k == "portfolio") for k, l in (("portfolio", "Portfolio"), ("resume", "Résumé"), ("linkedin", "LinkedIn"), ("email", "Email"))}
        pics.update({"header": hero(T, ph), "activity": activity(T, ph, D), "snake": snake(T, ph, D), "career": career(T, ph), "stack": stack(T, ph)})
        pics.update({k: card(T, ph, k) for k in PROJECTS})
        for k, v in pics.items():
            open(os.path.join(OUT, f"{k}-{name}.svg"), "w", encoding="utf8", newline="\n").write(v)


if __name__ == "__main__":
    main()
