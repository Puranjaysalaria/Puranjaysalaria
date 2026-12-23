"""Generates all 4 unified telemetry SVGs from one GitHub GraphQL snapshot.

Outputs:
  - stats-card.svg    (Total commits w/ private, PRs, issues, stars, repos, yearly bars)
  - streak-card.svg   (Exact total contributions, current streak, longest streak)
  - summary-card.svg  (Profile summary + smooth 12-month contribution area chart)
  - langs-card.svg    (Public repo language breakdown by bytes)

No private repository names or commit messages are ever queried or written.
"""

import datetime
import html
import json
import os
import urllib.request
from collections import defaultdict

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "Puranjaysalaria")
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")

PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    company
    createdAt
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: { field: SIZE, direction: DESC }) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    allPublicRepos: repositories(ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
    }
    pullRequests(states: [OPEN, MERGED, CLOSED]) {
      totalCount
    }
    issues(states: [OPEN, CLOSED]) {
      totalCount
    }
  }
}
"""

YEAR_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""

FALLBACK_COLORS = [
    "#00f3ff",
    "#a78bfa",
    "#ec4899",
    "#10b981",
    "#38bdf8",
    "#f59e0b",
    "#6366f1",
    "#94a3b8",
]


def graphql(query: str, variables: dict) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request("https://api.github.com/graphql", data=payload, method="POST")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", f"{USERNAME}-stats-updater")
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]


def compute_grade(total_commits: int, prs: int, stars: int) -> str:
    score = total_commits * 0.1 + prs * 4 + stars * 3
    if score >= 120:
        return "A+"
    if score >= 80:
        return "A"
    if score >= 50:
        return "A-"
    if score >= 30:
        return "B+"
    return "B"


def fmt_short(iso_date: str) -> str:
    d = datetime.date.fromisoformat(iso_date)
    return d.strftime("%b %d").replace(" 0", " ")


def compute_streaks(days_map: dict[str, int], today_iso: str) -> dict:
    if not days_map:
        return {
            "total": 0,
            "curr": 0,
            "curr_range": "—",
            "longest": 0,
            "longest_range": "—",
            "active_days_365": 0,
        }

    sorted_dates = sorted(d for d in days_map if d <= today_iso)
    total = sum(days_map[d] for d in sorted_dates)

    # Longest streak across entire history
    longest = 0
    longest_start = longest_end = None
    run = 0
    run_start = None
    prev_date = None

    for ds in sorted_dates:
        count = days_map[ds]
        d = datetime.date.fromisoformat(ds)
        if count > 0:
            if prev_date and (d - prev_date).days == 1 and run > 0:
                run += 1
            else:
                run = 1
                run_start = ds
            if run > longest:
                longest = run
                longest_start = run_start
                longest_end = ds
        else:
            run = 0
            run_start = None
        prev_date = d

    # Current streak (allow ending today OR yesterday so it doesn't show 0 early morning)
    today = datetime.date.fromisoformat(today_iso)
    anchor = today if days_map.get(today_iso, 0) > 0 else today - datetime.timedelta(days=1)
    curr = 0
    curr_end = None
    curr_start = None
    cursor = anchor
    while days_map.get(cursor.isoformat(), 0) > 0:
        if curr == 0:
            curr_end = cursor.isoformat()
        curr_start = cursor.isoformat()
        curr += 1
        cursor -= datetime.timedelta(days=1)

    cutoff = (today - datetime.timedelta(days=364)).isoformat()
    active_days_365 = sum(1 for ds in sorted_dates if ds >= cutoff and days_map[ds] > 0)

    def fmt_range(s: str | None, e: str | None) -> str:
        if not s or not e:
            return "—"
        return fmt_short(s) if s == e else f"{fmt_short(s)} – {fmt_short(e)}"

    return {
        "total": total,
        "curr": curr,
        "curr_range": fmt_range(curr_start, curr_end),
        "longest": longest,
        "longest_range": fmt_range(longest_start, longest_end),
        "active_days_365": active_days_365,
    }


def render_stats_svg(s: dict) -> str:
    recent = s["yearly"][-4:]
    max_y = max((v for _, v in recent), default=1) or 1
    bars = []
    for idx, (yr, val) in enumerate(recent):
        x = 315 + idx * 40
        h = max(4, int((val / max_y) * 44))
        y = 160 - h
        color = "#00f3ff" if idx == len(recent) - 1 else "#6366f1"
        bars.append(
            f'<rect x="{x}" y="{y}" width="20" height="{h}" rx="3" fill="{color}" opacity="0.9"/>'
            f'<text x="{x + 10}" y="174" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">{str(yr)[-2:]}</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 200" width="100%" height="100%">
  <defs>
    <linearGradient id="st-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1324"/>
      <stop offset="100%" stop-color="#080c18"/>
    </linearGradient>
    <linearGradient id="st-ring" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#00f3ff"/>
      <stop offset="100%" stop-color="#a78bfa"/>
    </linearGradient>
  </defs>

  <rect width="495" height="200" rx="8" fill="url(#st-bg)"/>
  <text x="24" y="34" font-family="'Segoe UI',-apple-system,sans-serif" font-size="15.5" font-weight="700" fill="#00f3ff">{html.escape(s["login"])}'s GitHub Stats</text>
  <rect x="330" y="18" width="142" height="22" rx="11" fill="#06231b" stroke="#10b981" stroke-opacity="0.55"/>
  <text x="401" y="32.5" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9.5" font-weight="700" fill="#6ee7b7">PUBLIC + PRIVATE</text>

  <g transform="translate(24, 66)" font-family="'Segoe UI',-apple-system,sans-serif" font-size="13">
    <text x="0" y="0" fill="#a78bfa" font-weight="700">★</text>
    <text x="22" y="0" fill="#cbd5e1" font-weight="600">Total Stars Earned</text>
    <text x="235" y="0" text-anchor="end" fill="#f8fafc" font-weight="700">{s["stars"]:,}</text>

    <text x="0" y="27" fill="#00f3ff" font-weight="700">⑂</text>
    <text x="22" y="27" fill="#cbd5e1" font-weight="600">Total Commits (All)</text>
    <text x="235" y="27" text-anchor="end" fill="#00f3ff" font-weight="700">{s["all_commits"]:,}</text>

    <text x="0" y="54" fill="#ec4899" font-weight="700">⇄</text>
    <text x="22" y="54" fill="#cbd5e1" font-weight="600">Total PRs</text>
    <text x="235" y="54" text-anchor="end" fill="#f8fafc" font-weight="700">{s["prs"]:,}</text>

    <text x="0" y="81" fill="#10b981" font-weight="700">◉</text>
    <text x="22" y="81" fill="#cbd5e1" font-weight="600">Total Issues</text>
    <text x="235" y="81" text-anchor="end" fill="#f8fafc" font-weight="700">{s["issues"]:,}</text>

    <text x="0" y="108" fill="#38bdf8" font-weight="700">◈</text>
    <text x="22" y="108" fill="#cbd5e1" font-weight="600">Public Repos</text>
    <text x="235" y="108" text-anchor="end" fill="#f8fafc" font-weight="700">{s["public_repos"]:,}</text>
  </g>

  <text x="24" y="191" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">{s["public_commits"]:,} public + {s["private_commits"]:,} private  ·  updated {s["updated"]}</text>

  <g transform="translate(385, 82)">
    <circle cx="0" cy="0" r="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <circle cx="0" cy="0" r="28" fill="none" stroke="url(#st-ring)" stroke-width="5" stroke-dasharray="145 180" stroke-linecap="round" transform="rotate(-90)"/>
    <text x="0" y="6" text-anchor="middle" font-family="'Segoe UI',-apple-system,sans-serif" font-size="18" font-weight="800" fill="#e2f1ff">{s["grade"]}</text>
  </g>
  {''.join(bars)}
  <text x="385" y="191" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">YEARLY ACTIVITY</text>
</svg>
"""


def render_streak_svg(s: dict) -> str:
    joined = datetime.date.fromisoformat(s["created_date"]).strftime("%b %d, %Y").replace(" 0", " ")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 200" width="100%" height="100%">
  <defs>
    <linearGradient id="sk-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1324"/>
      <stop offset="100%" stop-color="#080c18"/>
    </linearGradient>
    <linearGradient id="sk-ring" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#00f3ff"/>
      <stop offset="100%" stop-color="#ec4899"/>
    </linearGradient>
  </defs>

  <rect width="495" height="200" rx="8" fill="url(#sk-bg)"/>
  <line x1="165" y1="30" x2="165" y2="168" stroke="#1e293b" stroke-width="1.2"/>
  <line x1="330" y1="30" x2="330" y2="168" stroke="#1e293b" stroke-width="1.2"/>

  <!-- Left: Total Contributions -->
  <g transform="translate(82, 0)" text-anchor="middle" font-family="'Segoe UI',-apple-system,sans-serif">
    <text x="0" y="92" font-size="34" font-weight="800" fill="#e2f1ff">{s["total_contributions"]:,}</text>
    <text x="0" y="118" font-size="12.5" font-weight="600" fill="#94a3b8">Total Contributions</text>
    <text x="0" y="138" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="#10b981">{joined} – Present</text>
  </g>

  <!-- Center: Current Streak -->
  <g transform="translate(247.5, 0)" text-anchor="middle" font-family="'Segoe UI',-apple-system,sans-serif">
    <circle cx="0" cy="76" r="40" fill="none" stroke="#1e293b" stroke-width="5"/>
    <circle cx="0" cy="76" r="40" fill="none" stroke="url(#sk-ring)" stroke-width="5" stroke-dasharray="212 260" stroke-linecap="round" transform="rotate(-122 0 76)"/>
    <circle cx="0" cy="36" r="8" fill="#080c18"/>
    <text x="0" y="40" font-size="13" fill="#ec4899">●</text>
    <text x="0" y="88" font-size="32" font-weight="800" fill="#00f3ff">{s["curr_streak"]:,}</text>
    <text x="0" y="138" font-size="12.5" font-weight="700" fill="#00f3ff">Current Streak</text>
    <text x="0" y="156" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="#94a3b8">{html.escape(s["curr_range"])}</text>
  </g>

  <!-- Right: Longest Streak -->
  <g transform="translate(412, 0)" text-anchor="middle" font-family="'Segoe UI',-apple-system,sans-serif">
    <text x="0" y="92" font-size="34" font-weight="800" fill="#e2f1ff">{s["longest_streak"]:,}</text>
    <text x="0" y="118" font-size="12.5" font-weight="600" fill="#94a3b8">Longest Streak</text>
    <text x="0" y="138" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="#a78bfa">{html.escape(s["longest_range"])}</text>
  </g>

  <text x="247.5" y="191" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">synced from GitHub contribution graph  ·  updated {s["updated"]}</text>
</svg>
"""


def render_summary_svg(s: dict) -> str:
    months = s["monthly"]  # list of (label, count)
    max_m = max((v for _, v in months), default=1) or 1
    x0, x1 = 232, 470
    y_bot, y_top = 152, 66
    step = (x1 - x0) / max(1, len(months) - 1)
    pts = []
    for i, (_, v) in enumerate(months):
        px = x0 + i * step
        py = y_bot - (v / max_m) * (y_bot - y_top)
        pts.append((px, py))

    line_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    area_d = f"{line_d} L {pts[-1][0]:.1f} {y_bot} L {pts[0][0]:.1f} {y_bot} Z"

    labels = []
    for i in (0, 3, 6, 9, len(months) - 1):
        if 0 <= i < len(months):
            px = x0 + i * step
            labels.append(
                f'<text x="{px:.1f}" y="168" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="8.5" fill="#64748b">{months[i][0]}</text>'
            )

    last_x, last_y = pts[-1]
    display_name = html.escape(s["name"] or s["login"])
    company = html.escape((s["company"] or "TIET Patiala").lstrip("@"))

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 200" width="100%" height="100%">
  <defs>
    <linearGradient id="sm-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1324"/>
      <stop offset="100%" stop-color="#080c18"/>
    </linearGradient>
    <linearGradient id="sm-area" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#a78bfa" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#00f3ff" stop-opacity="0.04"/>
    </linearGradient>
    <linearGradient id="sm-line" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#00f3ff"/>
      <stop offset="100%" stop-color="#a78bfa"/>
    </linearGradient>
  </defs>

  <rect width="495" height="200" rx="8" fill="url(#sm-bg)"/>
  <text x="24" y="34" font-family="'Segoe UI',-apple-system,sans-serif" font-size="15.5" font-weight="700" fill="#00f3ff">{display_name}</text>
  <text x="471" y="34" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="#6ee7b7">last 12 months</text>

  <!-- Left Summary Rows -->
  <g transform="translate(24, 68)" font-family="'Segoe UI',-apple-system,sans-serif" font-size="12.5">
    <text x="0" y="0" fill="#a78bfa">●</text>
    <text x="16" y="0" fill="#cbd5e1"><tspan font-weight="700" fill="#f8fafc">{s["total_contributions"]:,}</tspan> Contributions</text>

    <text x="0" y="28" fill="#00f3ff">●</text>
    <text x="16" y="28" fill="#cbd5e1"><tspan font-weight="700" fill="#f8fafc">{s["public_repos"]:,}</tspan> Public Repos</text>

    <text x="0" y="56" fill="#10b981">●</text>
    <text x="16" y="56" fill="#cbd5e1"><tspan font-weight="700" fill="#f8fafc">{s["active_days_365"]:,}</tspan> Active Days (1y)</text>

    <text x="0" y="84" fill="#ec4899">●</text>
    <text x="16" y="84" fill="#cbd5e1">{company}</text>
  </g>

  <!-- Right Area Chart -->
  <line x1="{x0}" y1="{y_bot}" x2="{x1}" y2="{y_bot}" stroke="#1e293b" stroke-width="1"/>
  <path d="{area_d}" fill="url(#sm-area)"/>
  <path d="{line_d}" fill="none" stroke="url(#sm-line)" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>
  <circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3.5" fill="#00f3ff"/>
  {''.join(labels)}

  <text x="24" y="191" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">@{html.escape(s["login"])}  ·  joined {s["created_date"][:4]}  ·  updated {s["updated"]}</text>
</svg>
"""


def render_langs_svg(s: dict) -> str:
    langs = s["langs"]
    total = sum(sz for _, sz, _ in langs) or 1
    bar_x = 24
    bar_w = 447
    segs = []
    cur = bar_x
    for idx, (name, sz, color) in enumerate(langs):
        w = bar_w * (sz / total)
        if idx == len(langs) - 1:
            w = (bar_x + bar_w) - cur
        segs.append(f'<rect x="{cur:.1f}" y="58" width="{max(1, w):.1f}" height="10" fill="{color}"/>')
        cur += w

    legend = []
    for idx, (name, sz, color) in enumerate(langs):
        pct = (sz / total) * 100
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 230
        ly = 96 + row * 28
        legend.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 18}" y="{ly}" font-family="\'Segoe UI\',-apple-system,sans-serif" font-size="12.5" font-weight="600" fill="#e2f1ff">{html.escape(name)}</text>'
            f'<text x="{lx + 210}" y="{ly}" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="11.5" fill="#94a3b8">{pct:.1f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 495 200" width="100%" height="100%">
  <defs>
    <linearGradient id="lg-bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0d1324"/>
      <stop offset="100%" stop-color="#080c18"/>
    </linearGradient>
    <clipPath id="lg-bar-clip">
      <rect x="24" y="58" width="447" height="10" rx="5"/>
    </clipPath>
  </defs>

  <rect width="495" height="200" rx="8" fill="url(#lg-bg)"/>
  <text x="24" y="34" font-family="'Segoe UI',-apple-system,sans-serif" font-size="15.5" font-weight="700" fill="#00f3ff">Most Used Languages</text>
  <text x="471" y="34" text-anchor="end" font-family="ui-monospace,Consolas,monospace" font-size="9.5" fill="#94a3b8">{s["own_nonfork_repos"]} own public repos</text>

  <rect x="24" y="58" width="447" height="10" rx="5" fill="#1e293b"/>
  <g clip-path="url(#lg-bar-clip)">
    {''.join(segs)}
  </g>

  {''.join(legend)}

  <text x="24" y="191" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">computed by repo code bytes  ·  updated {s["updated"]}</text>
</svg>
"""


def main():
    if not TOKEN:
        raise SystemExit("Missing STATS_TOKEN or GITHUB_TOKEN.")

    prof = graphql(PROFILE_QUERY, {"login": USERNAME})["user"]
    created_date = prof["createdAt"][:10]
    start_year = int(created_date[:4])
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    current_year = now_utc.year
    today_iso = now_utc.date().isoformat()
    updated = now_utc.strftime("%b %d, %Y · %H:%M UTC")

    owned_nodes = prof["repositories"]["nodes"]
    stars = sum(n["stargazerCount"] for n in owned_nodes)
    public_repos = prof["allPublicRepos"]["totalCount"]
    prs = prof["pullRequests"]["totalCount"]
    issues = prof["issues"]["totalCount"]

    # Language bytes across owned non-fork public repos
    lang_bytes: dict[str, int] = defaultdict(int)
    lang_colors: dict[str, str] = {}
    for repo in owned_nodes:
        for edge in repo["languages"]["edges"]:
            lname = edge["node"]["name"]
            lang_bytes[lname] += edge["size"]
            if edge["node"].get("color"):
                lang_colors[lname] = edge["node"]["color"]

    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]
    langs = [
        (name, size, lang_colors.get(name) or FALLBACK_COLORS[i % len(FALLBACK_COLORS)])
        for i, (name, size) in enumerate(top_langs)
    ]

    # Yearly commits + daily contribution calendar across all years since signup
    public_commits = 0
    private_commits = 0
    yearly = []
    days_map: dict[str, int] = {}

    for y in range(start_year, current_year + 1):
        col = graphql(
            YEAR_QUERY,
            {"login": USERNAME, "from": f"{y}-01-01T00:00:00Z", "to": f"{y}-12-31T23:59:59Z"},
        )["user"]["contributionsCollection"]
        pub = col["totalCommitContributions"]
        priv = col["restrictedContributionsCount"]
        public_commits += pub
        private_commits += priv
        yearly.append((y, pub + priv))
        for week in col["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                days_map[day["date"]] = day["contributionCount"]

    streak = compute_streaks(days_map, today_iso)

    # Monthly buckets for last 12 months
    monthly = []
    cur_y, cur_m = now_utc.year, now_utc.month
    for offset in range(11, -1, -1):
        m = cur_m - offset
        y = cur_y
        while m <= 0:
            m += 12
            y -= 1
        prefix = f"{y:04d}-{m:02d}-"
        cnt = sum(v for d, v in days_map.items() if d.startswith(prefix) and d <= today_iso)
        lbl = datetime.date(y, m, 1).strftime("%b")
        monthly.append((lbl, cnt))

    all_commits = public_commits + private_commits
    stats = {
        "name": prof.get("name") or USERNAME,
        "login": prof.get("login") or USERNAME,
        "company": prof.get("company") or "TIET Patiala",
        "created_date": created_date,
        "updated": updated,
        "stars": stars,
        "public_commits": public_commits,
        "private_commits": private_commits,
        "all_commits": all_commits,
        "prs": prs,
        "issues": issues,
        "public_repos": public_repos,
        "own_nonfork_repos": len(owned_nodes),
        "grade": compute_grade(all_commits, prs, stars),
        "yearly": yearly,
        "total_contributions": streak["total"],
        "curr_streak": streak["curr"],
        "curr_range": streak["curr_range"],
        "longest_streak": streak["longest"],
        "longest_range": streak["longest_range"],
        "active_days_365": streak["active_days_365"],
        "monthly": monthly,
        "langs": langs,
    }

    outputs = {
        "stats-card.svg": render_stats_svg(stats),
        "streak-card.svg": render_streak_svg(stats),
        "summary-card.svg": render_summary_svg(stats),
        "langs-card.svg": render_langs_svg(stats),
    }
    for fname, svg in outputs.items():
        with open(fname, "w", encoding="utf-8") as f:
            f.write(svg)

    print(
        f"Updated 4 SVGs: {streak['total']} contributions, "
        f"{public_commits} public + {private_commits} private = {all_commits} commits, "
        f"streak={streak['curr']} (longest {streak['longest']}), "
        f"{public_repos} public repos, {prs} PRs, {stars} stars"
    )


if __name__ == "__main__":
    main()
