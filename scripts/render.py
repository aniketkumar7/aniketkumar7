"""
Renders every README card into cards/*.svg from live GitHub data.
Runs daily via .github/workflows/render-cards.yml (needs GITHUB_TOKEN; locally falls back to `gh auth token`).

Design: near-black terminal windows, Schibsted Grotesk + JetBrains Mono, one yellow accent. Cards are opaque, so they read the same on
GitHub light and dark themes. Animations are SMIL (GitHub runs it inside <img> SVGs; no JS/CSS anims).

    python scripts/render.py
"""
import base64
import datetime as dt
import html
import json
import os
import subprocess
import urllib.request
from collections import Counter, OrderedDict


USER = "aniketkumar7"
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
OUT = os.path.join(ROOT, "cards")

# ---- content you edit -------------------------------------------------------
ROLE = "SOFTWARE ENGINEER @ CATALYZE-X"
FIRST = "Aniket"
TAGLINE = "Aniket Kumar, full-stack engineer. I design APIs, build backends and ship polished UI."
CHIPS = ["full-stack", "legal-tech", "dev tooling"]
SITE = "view portfolio →"
FOOTER = "loc: Uttar Pradesh, IN  ·  edu: B.Tech CSE '25  ·  offline: gaming"

STACK = OrderedDict([
    ("languages", ["TypeScript", "JavaScript", "Python", "C++", "HTML", "CSS"]),
    ("frontend", ["React", "Next.js", "React Router", "Tailwind", "Vite", "Redux", "Zustand"]),
    ("backend", ["FastAPI", "Node.js", "Express", "MongoDB", "MySQL", "Redis", "Supabase", "Firebase"]),
    ("tools", ["Docker", "GitHub Actions", "AWS", "Vercel", "Linux", "Git", "Figma"]),
])
DAILY = {"TypeScript", "Python", "React", "Next.js", "FastAPI", "MongoDB", "Docker"}

# name on GitHub (None = private, card links to demo), card title, blurb, stack, demo
FEATURED = [
    ("LinkVault", "LinkVault", "Save and organize links from Reels, Shorts, TikToks and the web. Collections, tags, auto metadata.",
     "React · Express · Supabase", "https://link-vault-two.vercel.app/"),
    ("Tydo", "Tydo", "Productivity workspace: todos, kanban, habits, focus timer, notes and analytics in one app.",
     "React · TanStack Query · Supabase · Hono", "https://tydo-rho.vercel.app"),
    (None, "Kaarigar Studio", "Business site for a laser cutting, CNC routing and engraving workshop.",
     "React Router v7 · Vite · Tailwind", "https://kaarigar-studio-mu.vercel.app"),
    ("NETFLIX_GPT", "Netflix GPT", "Netflix clone with GPT-powered movie search and recommendations.",
     "React · Redux Toolkit · Firebase · OpenAI", "https://netflix-gpt-jade-five.vercel.app"),
    ("Modern_Portfolio", "Modern Portfolio", "Responsive portfolio with dynamic themes and smooth motion.",
     "React · Vite · Framer Motion", "https://modern-portfolio-peach-ten.vercel.app/"),
]

# ---- palette ----------------------------------------------------------------
BG, BG2, PANEL, LINE = "#0e0e11", "#15151a", "#17171c", "#26262d"
INK, MUTED, DIM = "#f1f1ec", "#9d9da5", "#5c5c64"
AMBER = GREEN = "#fff500"  # single accent: yellow
SOFT = "#d8d39a"
HEAT = ["#1e1e25", "#3a380f", "#6e6a12", "#b8b20c", "#fff500"]
LANG_DOT = {"TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Python": "#3572a5", "CSS": "#663399",
            "HTML": "#e34c26", "C++": "#f34b7d", "Jupyter Notebook": "#da5b0b"}
W = 880


# ---- data -------------------------------------------------------------------
def token():
    return os.environ.get("GITHUB_TOKEN") or subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def gql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": f"bearer {token()}", "User-Agent": USER},
    )
    with urllib.request.urlopen(req) as r:
        body = json.load(r)
    if "errors" in body:
        raise RuntimeError(body["errors"])
    return body["data"]


def fetch():
    names = [f[0] for f in FEATURED if f[0]]
    repo_q = "".join(
        f'r{i}: repository(owner:"{USER}", name:"{n}") {{ stargazerCount primaryLanguage {{ name }} }}'
        for i, n in enumerate(names)
    )
    d = gql(f"""{{
      user(login:"{USER}") {{
        contributionsCollection {{ contributionCalendar {{ totalContributions
          weeks {{ contributionDays {{ date contributionCount }} }} }}
          totalCommitContributions totalPullRequestReviewContributions restrictedContributionsCount }}
        repositories(ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false, first:100) {{
          totalCount nodes {{ stargazerCount forkCount languages(first:10) {{ edges {{ size node {{ name }} }} }} }} }}
        pullRequests {{ totalCount }}
        issues {{ totalCount }}
        followers {{ totalCount }}
        repositoriesContributedTo(contributionTypes:[COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) {{ totalCount }}
      }}
      {repo_q}
    }}""")
    u = d["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [(dt.date.fromisoformat(x["date"]), x["contributionCount"])
            for w in cal["weeks"] for x in w["contributionDays"]]
    langs = Counter()
    for node in u["repositories"]["nodes"]:
        for e in node["languages"]["edges"]:
            langs[e["node"]["name"]] += e["size"]
    repos = {n: d[f"r{i}"] for i, n in enumerate(names)}
    cc, nodes = u["contributionsCollection"], u["repositories"]["nodes"]
    gh = {
        "stars": sum(n["stargazerCount"] for n in nodes),
        "forks": sum(n["forkCount"] for n in nodes),
        "commits": cc["totalCommitContributions"] + cc["restrictedContributionsCount"],
        "prs": u["pullRequests"]["totalCount"],
        "issues": u["issues"]["totalCount"],
        "reviews": cc["totalPullRequestReviewContributions"],
        "contributed": u["repositoriesContributedTo"]["totalCount"],
        "followers": u["followers"]["totalCount"],
        "languages": len(langs),
    }
    return days, cal["totalContributions"], u["repositories"]["totalCount"], langs, repos, gh


def compute(days):
    today = days[-1][0]
    counts = dict(days)
    # current streak: today may still be empty, so start from yesterday in that case
    cur, d = 0, today if counts[today] else today - dt.timedelta(days=1)
    while counts.get(d, 0) > 0:
        cur, d = cur + 1, d - dt.timedelta(days=1)
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    months = OrderedDict()
    y, m = today.year, today.month
    for _ in range(12):
        months[(y, m)] = 0
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    months = OrderedDict(reversed(list(months.items())))
    for day, c in days:
        if (day.year, day.month) in months:
            months[(day.year, day.month)] += c
    return {
        "current": cur, "longest": longest, "active": sum(1 for _, c in days if c),
        "span": len(days), "busiest": max(c for _, c in days), "months": months,
    }


# ---- svg helpers ------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def fonts(*names):
    rules = []
    for n in names:
        with open(os.path.join(ROOT, "fonts", f"{n}.woff2"), "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        rules.append(f"@font-face{{font-family:'{n}';src:url(data:font/woff2;base64,{b64}) format('woff2')}}")
    return "<style>" + "".join(rules) + \
        ".m{font-family:'mono',ui-monospace,Menlo,Consolas,monospace}" \
        ".mb{font-family:'mono-bold',ui-monospace,Menlo,Consolas,monospace;font-weight:700}" \
        ".s{font-family:'sans',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;font-weight:500}" \
        ".si{font-family:'sans-bold',-apple-system,'Segoe UI',Helvetica,Arial,sans-serif;font-weight:800}</style>"


def svg(w, h, body, *font_names):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'{fonts(*font_names)}{body}</svg>')


def window(w, h, title, inset=6):
    """Rounded terminal window with traffic lights. Returns (markup, content_top_y)."""
    x, y, ww, hh = inset, inset, w - 2 * inset, h - 2 * inset
    dots = "".join(f'<circle cx="{x + 22 + i * 18}" cy="{y + 18}" r="5.5" fill="{c}"/>'
                   for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]))
    return (f'<defs><linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG2}"/>'
            f'<stop offset="1" stop-color="{BG}"/></linearGradient></defs>'
            f'<rect x="{x}" y="{y}" width="{ww}" height="{hh}" rx="14" fill="url(#bg)" stroke="{LINE}"/>'
            f'<line x1="{x}" y1="{y + 36}" x2="{x + ww}" y2="{y + 36}" stroke="{LINE}"/>{dots}'
            f'<text class="m" x="{w / 2}" y="{y + 22}" fill="{MUTED}" font-size="12" text-anchor="middle">'
            f'{esc(title)}</text>'), y + 36


def cursor(x, y, size, begin, color=AMBER):
    return (f'<rect x="{x}" y="{y - size + 2}" width="{size * 0.6}" height="{size}" fill="{color}" opacity="0">'
            f'<set attributeName="opacity" to="1" begin="{begin:.2f}s"/>'
            f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.51;1" dur="1s" '
            f'begin="{begin:.2f}s" repeatCount="indefinite"/></rect>')


def fade(begin, dur=0.5):
    return (f'<animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur="{dur}s" fill="freeze"/>')


def wrap(text, chars):
    lines, cur = [], ""
    for word in text.split():
        if len(cur) + len(word) + 1 > chars and cur:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return lines + [cur] if cur else lines


def save(name, content):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(content)
    print(f"  {name:28s} {len(content) // 1024:>4d} KB")


# ---- cards ------------------------------------------------------------------
def hero():
    h = 480
    frame, top = window(W, h, f"{USER}@github: ~/readme")
    b = [frame]
    x = 40
    b.append(f'<text class="m" x="{x}" y="{top + 44}" fill="{AMBER}" font-size="12" letter-spacing="1.5">'
             f'<tspan fill="{AMBER}">&#9656;</tspan> {esc(ROLE)}</text>')
    # "Hi, I'm" + name in a yellow box. Widths are advance widths measured from fonts/sans-bold.woff2
    # (3.18em and 3.32em); remeasure if FIRST changes.
    fs, ls, ny = 68, -2.4, top + 140
    bx = x - 3 + 3.18 * fs + 7 * ls + 0.25 * fs
    bw = 3.32 * fs + (len(FIRST) - 1) * ls + 26
    b.append(f'<g opacity="0">{fade(0.1, 0.8)}'
             f'<text class="si" x="{x - 3}" y="{ny}" fill="{INK}" font-size="{fs}" letter-spacing="{ls}">Hi, I&#8217;m</text>'
             f'<rect x="{bx:.1f}" y="{ny - 58}" width="{bw:.1f}" height="76" rx="12" fill="{AMBER}"/>'
             f'<text class="si" x="{bx + 12:.1f}" y="{ny}" fill="{BG}" font-size="{fs}" letter-spacing="{ls}">'
             f'{esc(FIRST)}</text></g>')
    for i, line in enumerate(wrap(TAGLINE, 44)):
        b.append(f'<text class="s" x="{x}" y="{top + 194 + i * 28}" fill="{MUTED}" font-size="20" opacity="0">'
                 f'{esc(line)}{fade(0.4 + i * 0.15)}</text>')
    cx, cy = x, top + 274
    for i, chip in enumerate(CHIPS):
        cw = len(chip) * 8.4 + 30
        b.append(f'<g opacity="0">{fade(0.9 + i * 0.1)}<rect x="{cx}" y="{cy}" width="{cw:.1f}" height="30" rx="15" '
                 f'fill="{PANEL}" stroke="{LINE}"/><circle cx="{cx + 14}" cy="{cy + 15}" r="3" fill="{AMBER}"/>'
                 f'<text class="m" x="{cx + 23}" y="{cy + 19.5}" fill="{INK}" font-size="13">{esc(chip)}</text></g>')
        cx += cw + 8
    pw = len(SITE) * 9.4 + 32
    b.append(f'<g opacity="0">{fade(1.3)}<rect x="{x}" y="{cy + 44}" width="{pw:.1f}" height="34" rx="17" fill="{AMBER}"/>'
             f'<text class="mb" x="{x + pw / 2:.1f}" y="{cy + 66}" fill="{BG}" font-size="14" text-anchor="middle">'
             f'{esc(SITE)}</text></g>')
    b.append(f'<line x1="6" y1="{h - 42}" x2="{W - 6}" y2="{h - 42}" stroke="{LINE}"/>'
             f'<text class="m" x="{x}" y="{h - 19}" fill="{MUTED}" font-size="11.5">{esc(FOOTER)}</text>')

    cx, cy, r = W - 190, top + 192, 140
    b.append(f'<circle cx="{cx}" cy="{cy}" r="{r + 10}" fill="none" stroke="{AMBER}" stroke-width="2" opacity="0">'
             f'{fade(0.4, 0.8)}</circle>{portrait_circle("portrait-bust.jpg", cx, cy, r)}')
    return svg(W, h, "".join(b), "mono", "mono-bold", "sans", "sans-bold")


def heatmap(days, total):
    h = 400
    start = days[-1][0] - dt.timedelta(days=26 * 7)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to sunday so weeks line up
    days = [(d, c) for d, c in days if d >= start]
    total = sum(c for _, c in days)
    frame, top = window(W, h, f"{USER}@github: ~/contributions.sh")
    b = [frame]
    x0 = 52
    b.append(f'<text class="m" x="40" y="{top + 34}" fill="{GREEN}" font-size="13">$ ./contributions.sh '
             f'<tspan fill="{MUTED}">--last-6-months</tspan></text>')
    b.append(f'<text class="s" x="40" y="{top + 74}" fill="{INK}" font-size="34">{total:,} contributions '
             f'<tspan class="si" fill="{AMBER}">in the last 6 months</tspan></text>')
    b.append(f'<text class="m" x="{W - 40}" y="{top + 34}" fill="{DIM}" font-size="11" text-anchor="end" '
             f'letter-spacing="1.5">REFRESHED DAILY</text>')

    cell, gap = 24, 5
    gy = top + 104
    first = days[0][0]
    offset = (first.weekday() + 1) % 7  # sunday = row 0
    peak = max(c for _, c in days) or 1
    weeks = {}
    for i, (day, c) in enumerate(days):
        wk, wd = divmod(i + offset, 7)
        lvl = 0 if c == 0 else min(4, 1 + int(3 * c / peak + 0.5)) if c < peak else 4
        weeks.setdefault(wk, []).append(
            f'<rect x="{x0 + wk * (cell + gap):.1f}" y="{gy + wd * (cell + gap):.1f}" width="{cell}" '
            f'height="{cell}" rx="5" fill="{HEAT[lvl]}"/>')
        if day.day == 1 or i == 0:
            b.append(f'<text class="m" x="{x0 + wk * (cell + gap):.1f}" y="{gy - 8}" fill="{MUTED}" '
                     f'font-size="11">{day.strftime("%b")}</text>')
    for wk, cells in weeks.items():
        b.append(f'<g opacity="0">{"".join(cells)}{fade(0.2 + wk * 0.05, 0.35)}</g>')
    for wd, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        b.append(f'<text class="m" x="{x0 - 8}" y="{gy + wd * (cell + gap) + 16}" fill="{DIM}" font-size="10.5" '
                 f'text-anchor="end">{lab}</text>')
    ly = gy + 7 * (cell + gap) + 18
    lx = W - 40 - 5 * 14 - 34
    b.append(f'<text class="m" x="{lx - 8}" y="{ly + 9}" fill="{DIM}" font-size="10" text-anchor="end">less</text>')
    for i, c in enumerate(HEAT):
        b.append(f'<rect x="{lx + i * 14}" y="{ly}" width="10" height="10" rx="2" fill="{c}"/>')
    b.append(f'<text class="m" x="{lx + 5 * 14 + 4}" y="{ly + 9}" fill="{DIM}" font-size="10">more</text>')
    return svg(W, h, "".join(b), "mono", "sans", "sans-bold")


def activity(st, total):
    h = 320
    frame, top = window(W, h, f"{USER}@github: ~/stats")
    b = [frame]
    b.append(f'<text class="m" x="40" y="{top + 34}" fill="{GREEN}" font-size="13">$ git log --since="12 months" '
             f'<tspan fill="{MUTED}">| stats</tspan></text>')
    b.append(f'<text class="s" x="40" y="{top + 78}" fill="{INK}" font-size="40">{total:,} '
             f'<tspan class="si">contributions</tspan></text>')

    months = st["months"]
    peak = max(months.values()) or 1
    bx, base, maxh, bw, step = 40, h - 46, 118, 30, 40
    for i, ((y, m), c) in enumerate(months.items()):
        hh = max(3, maxh * c / peak) if c else 3
        x = bx + i * step
        col = AMBER if c == peak else (LINE if c == 0 else SOFT)
        d = 0.3 + i * 0.07
        b.append(f'<rect x="{x}" y="{base}" width="{bw}" height="0" rx="3" fill="{col}">'
                 f'<animate attributeName="height" from="0" to="{hh:.1f}" begin="{d:.2f}s" dur="0.6s" fill="freeze" '
                 f'calcMode="spline" keySplines="0.2 0.8 0.2 1" keyTimes="0;1"/>'
                 f'<animate attributeName="y" from="{base}" to="{base - hh:.1f}" begin="{d:.2f}s" dur="0.6s" '
                 f'fill="freeze" calcMode="spline" keySplines="0.2 0.8 0.2 1" keyTimes="0;1"/></rect>')
        b.append(f'<text class="m" x="{x + bw / 2}" y="{base + 18}" fill="{MUTED}" font-size="10" '
                 f'text-anchor="middle">{dt.date(y, m, 1).strftime("%b")}</text>')
        if c == peak:
            b.append(f'<text class="m" x="{x + bw / 2}" y="{base - hh - 8:.1f}" fill="{AMBER}" font-size="11" '
                     f'text-anchor="middle" opacity="0">{c:,}{fade(d + 0.5)}</text>')

    rx = 560
    rows = [
        (f"{st['current']}", "days", f"current streak · longest {st['longest']}"),
        (f"{st['active']}", f"/ {st['span']}", "days with a contribution"),
        (f"{st['busiest']}", "", "on the busiest day"),
    ]
    for i, (big, unit, lab) in enumerate(rows):
        y = top + 60 + i * 74
        b.append(f'<g opacity="0">{fade(0.6 + i * 0.2)}'
                 f'<text class="s" x="{rx}" y="{y}" fill="{INK}" font-size="38">{big}'
                 f'<tspan class="si" fill="{MUTED}" font-size="26"> {unit}</tspan></text>'
                 f'<text class="m" x="{rx}" y="{y + 22}" fill="{MUTED}" font-size="11">{esc(lab)}</text></g>')
        if i < 2:
            b.append(f'<line x1="{rx}" y1="{y + 40}" x2="{W - 40}" y2="{y + 40}" stroke="{LINE}"/>')
    return svg(W, h, "".join(b), "mono", "sans", "sans-bold")


def block(name, color, ink, label, big, unit, desc):
    w, h, p = W / 2, 210, 6
    b = [f'<rect x="{p}" y="{p}" width="{w - 2 * p:.1f}" height="{h - 2 * p}" rx="14" fill="{color}"/>',
         f'<text class="mb" x="26" y="40" fill="{ink}" font-size="11" letter-spacing="1.8">{esc(label)}</text>',
         f'<text class="m" x="{w - 26:.1f}" y="40" fill="{ink}" font-size="13" text-anchor="end">&#8594;</text>',
         f'<text class="si" x="24" y="112" fill="{ink}" font-size="46" letter-spacing="-1.5">{esc(big)}'
         f'<tspan class="s" font-size="24" letter-spacing="0"> {esc(unit)}</tspan></text>']
    for i, line in enumerate(wrap(desc, 52)):
        b.append(f'<text class="m" x="26" y="{148 + i * 17}" fill="{ink}" font-size="11.5" opacity="0.92">{esc(line)}</text>')
    save(name, svg(round(w, 2), h, "".join(b), "mono", "mono-bold", "sans", "sans-bold"))


def stack(langs):
    """Live language split bar (bytes across public repos) on top, then the hand-picked tool list.
    Daily drivers get a yellow ring and dot, the rest stay grey."""
    shades = ["#fff500", "#d8d39a", "#b8b20c", "#6e6a12", "#3a380f"]
    total = sum(langs.values()) or 1
    split = [(n, v / total) for n, v in langs.most_common(5)]
    rest = 1 - sum(f for _, f in split)
    if rest > 0.005:
        split.append(("other", rest))
    h = 160 + 46 * len(STACK) + 24
    frame, top = window(W, h, f"{USER}@github: ~/stack")
    b = [frame, f'<text class="m" x="40" y="{top + 34}" fill="{GREEN}" font-size="13">$ ls ~/stack '
                f'<tspan fill="{MUTED}">--by-code</tspan></text>']

    bx, by, bw, gap = 40, top + 56, W - 80, 3
    usable = bw - gap * (len(split) - 1)
    x = bx
    lx, ly = 40, by + 44
    for i, (name, frac) in enumerate(split):
        col = LINE if name == "other" else shades[i]
        sw = max(usable * frac, 2)
        d = 0.2 + i * 0.12
        b.append(f'<rect x="{x:.1f}" y="{by}" width="0" height="14" rx="4" fill="{col}">'
                 f'<animate attributeName="width" from="0" to="{sw:.1f}" begin="{d:.2f}s" dur="0.5s" fill="freeze" '
                 f'calcMode="spline" keySplines="0.2 0.8 0.2 1" keyTimes="0;1"/></rect>')
        x += sw + gap
        pct = f"{frac * 100:.0f}%" if frac >= 0.01 else "<1%"
        label = f"{name} {pct}"
        b.append(f'<g opacity="0">{fade(d + 0.3)}<rect x="{lx}" y="{ly - 10}" width="10" height="10" rx="2" fill="{col}"/>'
                 f'<text class="m" x="{lx + 16}" y="{ly}" fill="{INK}" font-size="12.5">{esc(name)} '
                 f'<tspan fill="{MUTED}">{pct}</tspan></text></g>')
        lx += len(label) * 7.5 + 40
    b.append(f'<line x1="6" y1="{ly + 26}" x2="{W - 6}" y2="{ly + 26}" stroke="{LINE}"/>')

    y = ly + 70
    for group, items in STACK.items():
        b.append(f'<text class="m" x="40" y="{y + 5}" fill="{MUTED}" font-size="12.5">{group}/</text>')
        x = 160
        for it in items:
            pw = len(it) * 7.2 + 24
            daily = it in DAILY
            b.append(f'<g><rect x="{x}" y="{y - 13}" width="{pw:.1f}" height="26" rx="13" fill="{PANEL}" '
                     f'stroke="{AMBER if daily else LINE}"/>'
                     f'<circle cx="{x + 12}" cy="{y}" r="3" fill="{AMBER if daily else DIM}"/>'
                     f'<text class="m" x="{x + 20}" y="{y + 4}" fill="{INK if daily else MUTED}" font-size="12">'
                     f'{esc(it)}</text></g>')
            x += pw + 8
        y += 46
    return svg(W, h, "".join(b), "mono")


def strip(name, cmd, sub):
    h = 76
    b = [f'<rect x="6" y="6" width="{W - 12}" height="{h - 12}" rx="14" fill="{BG}" stroke="{LINE}"/>',
         f'<text class="m" x="34" y="{h / 2 + 5}" fill="{GREEN}" font-size="14">{esc(cmd)}</text>',
         f'<text class="si" x="{W - 34}" y="{h / 2 + 9}" fill="{INK}" font-size="28" text-anchor="end">{esc(sub)}</text>']
    save(name, svg(W, h, "".join(b), "mono", "sans-bold"))


def repo_card(i, gh_name, title, blurb, tech, demo, info, width):
    h, p = 200, 6
    lang = (info or {}).get("primaryLanguage") or {}
    lang = lang.get("name") if lang else None
    dot = LANG_DOT.get(lang, AMBER)
    stars = (info or {}).get("stargazerCount")
    b = [f'<rect x="{p}" y="{p}" width="{width - 2 * p:.1f}" height="{h - 2 * p}" rx="14" fill="{PANEL}" stroke="{LINE}"/>',
         f'<text class="m" x="26" y="38" fill="{DIM}" font-size="11">./{i + 1:02d}{"" if gh_name else "  · private repo"}</text>',
         f'<text class="m" x="{width - 26:.1f}" y="38" fill="{AMBER}" font-size="11" text-anchor="end">live &#8599;</text>',
         f'<circle cx="31" cy="67" r="5" fill="{dot}"/>',
         f'<text class="mb" x="44" y="72" fill="{INK}" font-size="16">{esc(title)}</text>']
    for j, line in enumerate(wrap(blurb, int((width - 52) / 7.1))[:3]):
        b.append(f'<text class="m" x="26" y="{100 + j * 17}" fill="{MUTED}" font-size="11.5">{esc(line)}</text>')
    meta = tech + (f"  ★ {stars}" if stars else "")
    b.append(f'<line x1="{p}" y1="{h - 42}" x2="{width - p:.1f}" y2="{h - 42}" stroke="{LINE}"/>')
    b.append(f'<text class="m" x="26" y="{h - 19}" fill="{DIM}" font-size="10.5">{esc(meta)}</text>')
    return svg(round(width, 2), h, "".join(b), "mono", "mono-bold")


def img_b64(name):
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        return None
    mime = "image/jpeg" if name.endswith(".jpg") else "image/png"
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode()


def portrait_circle(name, cx, cy, r):
    """Round illustrated portrait (already circular art) clipped to a circle, gently floating."""
    data = img_b64(name)
    disc = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{PANEL}"/>'
    if not data:
        return disc
    s = 2 * r * 1.04  # art's own circle sits ~2% inside its square, so overscan then clip
    y0 = cy - s / 2
    return (f'{disc}<clipPath id="pc"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>'
            f'<g clip-path="url(#pc)"><image href="{data}" x="{cx - s / 2:.1f}" y="{y0:.1f}" width="{s:.1f}" height="{s:.1f}">'
            f'<animate attributeName="y" values="{y0:.1f};{y0 - 2:.1f};{y0:.1f}" dur="4s" repeatCount="indefinite"/>'
            f'</image></g>')


def footer():
    """Sign-off banner: full-bleed illustration, dark fade on the left carrying the copy."""
    h = 420
    data = img_b64("footer-scene.jpg")
    b = [f'<defs><clipPath id="card"><rect x="6" y="6" width="{W - 12}" height="{h - 12}" rx="14"/></clipPath>'
         f'<linearGradient id="fadeL" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{BG}" stop-opacity="0.92"/>'
         f'<stop offset="0.45" stop-color="{BG}" stop-opacity="0.55"/><stop offset="0.7" stop-color="{BG}" stop-opacity="0"/></linearGradient>'
         f'<linearGradient id="fadeB" x1="0" y1="0" x2="0" y2="1"><stop offset="0.6" stop-color="{BG}" stop-opacity="0"/>'
         f'<stop offset="1" stop-color="{BG}" stop-opacity="0.6"/></linearGradient></defs>',
         f'<g clip-path="url(#card)"><rect width="{W}" height="{h}" fill="{BG}"/>']
    if data:
        iw = W + 24  # cover the width (+ room for a slow pan); crop top/bottom evenly
        ih = iw * 619 / 1100
        y0 = (h - ih) / 2
        b.append(f'<image href="{data}" x="-24" y="{y0:.1f}" width="{iw}" height="{ih:.1f}">'
                 f'<animate attributeName="x" values="-24;0;-24" dur="18s" repeatCount="indefinite"/></image>')
    b.append(f'<rect width="{W}" height="{h}" fill="url(#fadeL)"/><rect width="{W}" height="{h}" fill="url(#fadeB)"/>'
             f'<text class="m" x="44" y="96" fill="{GREEN}" font-size="13">$ ./connect --all</text>'
             f'<text class="s" x="40" y="168" fill="#ffffff" font-size="60">Let&#8217;s build</text>'
             f'<text class="si" x="40" y="234" fill="{AMBER}" font-size="60">something.</text>'
             f'<text class="m" x="44" y="276" fill="{INK}" font-size="12.5">side projects · collabs · good ideas</text>'
             f'<text class="m" x="44" y="302" fill="{GREEN}" font-size="12.5">$<tspan fill="{INK}"> reply within a day</tspan></text>'
             f'{cursor(214, 302, 12.5, 0.5)}')
    b.append(f'</g><rect x="6" y="6" width="{W - 12}" height="{h - 12}" rx="14" fill="none" stroke="{LINE}"/>')
    return svg(W, h, "".join(b), "mono", "sans", "sans-bold")


ICONS = {
    # 24x24 line icons, stroked
    "globe": '<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18M5 7h14M5 17h14"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    "linkedin": '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 10v7M8 7v.01M12 17v-4a2 2 0 0 1 4 0v4M12 10v7"/>',
    "youtube": '<rect x="2" y="5" width="20" height="14" rx="4"/><path d="M10 9l5 3-5 3z" fill="currentColor"/>',
}


def link_card(name, icon, color, label, handle):
    w, h, p = W / 4, 128, 6
    b = [f'<rect x="{p}" y="{p}" width="{w - 2 * p:.1f}" height="{h - 2 * p}" rx="14" fill="{PANEL}" stroke="{LINE}"/>',
         f'<rect x="22" y="22" width="40" height="40" rx="10" fill="{color}" opacity="0.14"/>',
         f'<g transform="translate(30 30)" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
         f'stroke-linejoin="round" color="{color}">{ICONS[icon]}</g>',
         f'<text class="m" x="{w - 24:.1f}" y="40" fill="{MUTED}" font-size="14" text-anchor="end">&#8599;</text>',
         f'<text class="si" x="22" y="92" fill="{INK}" font-size="24">{esc(label)}</text>',
         f'<text class="m" x="22" y="110" fill="{MUTED}" font-size="10.5">{esc(handle)}</text>']
    save(name, svg(round(w, 2), h, "".join(b), "mono", "sans-bold"))


def main():
    os.makedirs(OUT, exist_ok=True)
    days, total, repo_count, langs, repos, gh = fetch()
    st = compute(days)

    save("hero.svg", hero())
    save("heatmap.svg", heatmap(days, total))
    save("activity.svg", activity(st, total))
    block("ship.svg", INK, BG, "SHIP", f"{repo_count}", "repos",
          "Public projects, most live on Vercel. Idea to deployed in a weekend.")
    block("commit.svg", AMBER, BG, "COMMIT", f"{st['active']}", "days",
          f"Active in the last year. Longest streak: {st['longest']} days.")
    save("stack-list.svg", stack(langs))
    strip("title-projects.svg", "$ ls ~/projects --featured", "What I've built")
    save("connect-scene.svg", footer())
    link_card("link-portfolio.svg", "globe", AMBER, "Portfolio", "modern-portfolio.vercel.app")
    link_card("link-email.svg", "mail", AMBER, "Email", "aniketkumar639597@gmail")
    link_card("link-linkedin.svg", "linkedin", AMBER, "LinkedIn", "in/aniketkumar07")
    link_card("link-youtube.svg", "youtube", AMBER, "YouTube", "watch my builds")
    for i, f in enumerate(FEATURED):
        width = W / 3 if i < 3 else W / 2
        save(f"repo-{i + 1}.svg", repo_card(i, *f, repos.get(f[0]), width))


if __name__ == "__main__":
    main()
