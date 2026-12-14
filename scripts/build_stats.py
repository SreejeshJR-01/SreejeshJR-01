#!/usr/bin/env python3
"""Rebuild assets/stats.svg and assets/contrib.svg from live GitHub data.

Usage: GH_TOKEN=<token> python3 scripts/build_stats.py
Only the Python standard library is needed.
"""
import datetime, json, os, time, urllib.error, urllib.request

LOGIN = os.environ.get("PROFILE_LOGIN", "SreejeshJR-01")
TOKEN = os.environ["GH_TOKEN"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
# Generated platform boilerplate (Flutter runners etc.) is not counted as a language.
SKIP_LANGS = {"C++", "CMake", "C", "Swift", "Kotlin", "Objective-C", "Shell", "Ruby"}

F = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
M = "ui-monospace,SFMono-Regular,Menlo,Consolas,'Liberation Mono',monospace"
BG, PANEL, LINE, INK, MUTE, ACC, ACC2 = "#11110f", "#181815", "#2c2b26", "#efeadd", "#8c887c", "#ff6a3d", "#f4c95d"


def api(path, data=None):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        data=json.dumps(data).encode() if data else None,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github+json", "User-Agent": "profile-stats"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))


def paged(path):
    out, page = [], 1
    while True:
        try:
            chunk = api(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        except urllib.error.HTTPError as e:
            if e.code == 409:  # empty repository
                return out
            raise
        out += chunk
        if len(chunk) < 100:
            return out
        page += 1


def wrap(w, h, label, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}"><title>{label}</title>'
        f'<defs><clipPath id="card"><rect width="{w}" height="{h}" rx="20"/></clipPath>{defs}</defs>'
        f'<rect width="{w}" height="{h}" rx="20" fill="{BG}"/><g clip-path="url(#card)">{body}</g>'
        f'<rect x=".75" y=".75" width="{w-1.5}" height="{h-1.5}" rx="19.25" fill="none" stroke="{LINE}" stroke-width="1.5"/></svg>'
    )


def mono(x, y, t, size=13, fill=MUTE, anchor="start", ls=2.2):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{M}" font-size="{size}" letter-spacing="{ls}" fill="{fill}">{t}</text>'


def gather():
    try:
        owner = api("/user").get("login", "").lower() == LOGIN.lower()
    except Exception:
        owner = False
    repos = paged("/user/repos?affiliation=owner") if owner else paged(f"/users/{LOGIN}/repos")
    repos = [r for r in repos if not r["fork"]]
    commits, langs = 0, {}
    for r in repos:
        commits += len(paged(f"/repos/{r['full_name']}/commits"))
        for k, v in api(f"/repos/{r['full_name']}/languages").items():
            if k not in SKIP_LANGS:
                langs[k] = langs.get(k, 0) + v
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:4]
    total = sum(v for _, v in top) or 1
    q = 'query($l:String!){user(login:$l){createdAt contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}'
    u = api("/graphql", {"query": q, "variables": {"l": LOGIN}})["data"]["user"]
    return {
        "owner": owner,
        "repos": len(repos),
        "commits": commits,
        "langs": [(k, round(100 * v / total, 1)) for k, v in top],
        "since": u["createdAt"][:4],
        "cal": u["contributionsCollection"]["contributionCalendar"],
    }


def roll(i, x, y, n):
    """A number that rolls up to its value, repeating every 8 seconds."""
    seq = list(range(max(0, n - 6), n + 1))
    steps = len(seq) - 1
    col = "".join(
        f'<text x="{x+22}" y="{y+56+j*64}" font-family="{F}" font-size="52" font-weight="800" letter-spacing="-2" fill="{INK}">{v}</text>'
        for j, v in enumerate(seq)
    )
    anim = (
        f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -{steps*64};0 -{steps*64}" keyTimes="0;.18;1" '
        f'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1" dur="8s" begin="{i*.25}s" repeatCount="indefinite"/>' if steps else ""
    )
    return f'<clipPath id="c{i}"><rect x="{x}" y="{y+8}" width="220" height="60"/></clipPath><g clip-path="url(#c{i})"><g>{col}{anim}</g></g>'


def stats_svg(d, stamp):
    W, H = 1200, 330
    tiles = [(d["repos"], "REPOSITORIES"), (d["commits"], "COMMITS"), (len(d["langs"]), "LANGUAGES"), (d["since"], "ON GITHUB SINCE")]
    ts = ""
    for i, (n, l) in enumerate(tiles):
        x, y = 56 + (i % 2) * 250, 96 + (i // 2) * 108
        num = roll(i, x, y, n) if isinstance(n, int) else (
            f'<text x="{x+22}" y="{y+56}" font-family="{F}" font-size="52" font-weight="800" letter-spacing="-2" fill="{INK}">{n}</text>')
        ts += (f'<rect x="{x}" y="{y}" width="234" height="94" rx="10" fill="{PANEL}" stroke="{LINE}" stroke-width="1.5"/>'
               f'<rect x="{x}" y="{y+18}" width="4" height="58" fill="{ACC}"/>{num}' + mono(x + 22, y + 80, l, size=11.5, ls=1.8))
    bs, full = "", 360
    top = d["langs"][0][1] if d["langs"] else 1
    for i, ((n, p), c) in enumerate(zip(d["langs"], [ACC, ACC2, INK, MUTE])):
        y, w = 112 + i * 50, round(full * p / top)
        bs += (f'<text x="600" y="{y+5}" font-family="{F}" font-size="17" font-weight="600" fill="{INK}">{n}</text>'
               f'<rect x="716" y="{y-8}" width="{full}" height="16" rx="3" fill="{PANEL}" stroke="{LINE}"/>'
               f'<rect x="716" y="{y-8}" width="{w}" height="16" rx="3" fill="{c}"><animate attributeName="width" values="0;{w};{w}" keyTimes="0;.2;1" '
               f'calcMode="spline" keySplines=".2 .8 .2 1;0 0 1 1" dur="8s" begin="{i*.2}s" repeatCount="indefinite"/></rect>'
               + mono(1144, y + 5, f"{p}%", size=15, fill=INK, anchor="end", ls=0))
    body = (mono(56, 62, "GITHUB STATS", fill=ACC) + mono(1144, 62, f"UPDATED / {stamp}", anchor="end", size=11.5)
            + f'<circle cx="198" cy="57.5" r="4" fill="{ACC}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>'
            + ts + mono(600, 84, "LANGUAGES BY CODE SIZE", size=11.5, ls=1.8) + f'<path d="M560 96V300" stroke="{LINE}" stroke-width="1.5"/>' + bs)
    label = (f"GitHub stats, updated {stamp.title()}: {d['repos']} repositories, {d['commits']} commits, {len(d['langs'])} languages, "
             f"on GitHub since {d['since']}. Languages by code size: " + ", ".join(f"{n} {p}%" for n, p in d["langs"]))
    return wrap(W, H, label, body), label


def contrib_svg(cal, stamp):
    W, H, P, X0, Y0, DUR = 1200, 300, 20, 86, 100, 48
    weeks = cal["weeks"]
    ncol = len(weeks)
    shade = {"NONE": "#1e1d19", "FIRST_QUARTILE": "#5c3020", "SECOND_QUARTILE": "#99472a", "THIRD_QUARTILE": "#cc5933", "FOURTH_QUARTILE": ACC}
    length = ncol * 120 + (ncol - 1) * P
    cells, months, last = "", "", None
    for c, wk in enumerate(weeks):
        for day in wk["contributionDays"]:
            r = (datetime.date.fromisoformat(day["date"]).weekday() + 1) % 7  # Sunday first, as on GitHub
            x, y = X0 + c * P, Y0 + r * P
            col = shade[day["contributionLevel"]]
            eat = ""
            if day["contributionCount"]:
                dist = c * 140 + (r * P if c % 2 == 0 else (6 - r) * P)
                f = min(max(dist / length, .002), .955)
                eat = (f'<animate attributeName="fill" values="{col};{col};{shade["NONE"]};{shade["NONE"]};{col}" '
                       f'keyTimes="0;{f:.4f};{f+.004:.4f};.97;1" dur="{DUR}s" repeatCount="indefinite"/>')
            cells += f'<rect x="{x}" y="{y}" width="16" height="16" rx="3.5" fill="{col}">{eat}</rect>'
        m = datetime.date.fromisoformat(wk["contributionDays"][0]["date"]).strftime("%b").upper()
        if m != last and c < ncol - 1:
            months += mono(X0 + c * P, Y0 - 12, m, size=10.5, ls=1.5)
            last = m
    days = "".join(mono(X0 - 14, Y0 + r * P + 12, t, size=10.5, anchor="end", ls=1) for r, t in [(1, "MON"), (3, "WED"), (5, "FRI")])
    pts = []
    for c in range(ncol):
        x = X0 + c * P + 8
        a, b = (Y0 + 8, Y0 + 6 * P + 8) if c % 2 == 0 else (Y0 + 6 * P + 8, Y0 + 8)
        pts += [f"{x} {a}", f"{x} {b}"]
    path = "M" + "L".join(pts)
    snake = ""
    for i in range(6, -1, -1):  # tail first so the head is drawn on top
        s = 14 - i * 1.2
        snake += (f'<rect x="{-s/2:.1f}" y="{-s/2:.1f}" width="{s:.1f}" height="{s:.1f}" rx="3.5" fill="{INK if i == 0 else ACC}" opacity="{1 - i * .12:.2f}" visibility="hidden">'
                  f'<set attributeName="visibility" to="visible" begin="{i*.13:.2f}s"/><animateMotion path="{path}" dur="{DUR}s" begin="{i*.13:.2f}s" repeatCount="indefinite"/></rect>')
    legend = mono(972, 268, "LESS", size=10.5, anchor="end", ls=1.5) + "".join(
        f'<rect x="{984 + i * 22}" y="256" width="16" height="16" rx="3.5" fill="{c}"/>' for i, c in enumerate(shade.values())) + mono(1100, 268, "MORE", size=10.5, ls=1.5)
    total = cal["totalContributions"]
    body = (mono(56, 58, "CONTRIBUTIONS", fill=ACC)
            + f'<circle cx="208" cy="53.5" r="4" fill="{ACC}"><animate attributeName="opacity" values="1;.2;1" dur="1.4s" repeatCount="indefinite"/></circle>'
            + mono(1144, 58, f"{total} IN THE LAST YEAR", anchor="end", size=11.5) + months + days + cells + snake
            + mono(56, 268, f"UPDATED / {stamp}", size=10.5, ls=1.5) + legend)
    label = f"Contribution calendar: {total} contributions in the last year, with an animated snake crossing the grid"
    return wrap(W, H, label, body), label


if __name__ == "__main__":
    d = gather()
    stamp = datetime.date.today().strftime("%d %b %Y").upper()
    cards = {"contrib": contrib_svg(d["cal"], stamp)}
    if d["owner"] or os.environ.get("STATS_PUBLIC_ONLY"):
        cards["stats"] = stats_svg(d, stamp)
    else:
        # Without the owner's token only public repositories are visible, which would
        # shrink the numbers, so the stats card is left as it is.
        print("stats -> skipped (no owner token; add a STATS_TOKEN secret to refresh it)")
    for name, (svg, label) in cards.items():
        with open(os.path.join(OUT, name + ".svg"), "w") as fh:
            fh.write(svg)
        print(name, "->", label)
