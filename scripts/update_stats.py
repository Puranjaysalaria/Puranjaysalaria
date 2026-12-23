"""Generates stats-card.svg including anonymized private commit counts via GitHub GraphQL."""

import datetime
import json
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "Puranjaysalaria")
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = "stats-card.svg"

PROFILE_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes { stargazerCount }
    }
    repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE]) {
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
      totalPullRequestContributions
      totalIssueContributions
    }
  }
}
"""


def graphql(query: str, variables: dict) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request("https://api.github.com/graphql", data=payload, method="POST")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", f"{USERNAME}-stats-updater")
    with urllib.request.urlopen(req, timeout=20) as resp:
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


def render_svg(stats: dict) -> str:
    yearly = stats["yearly"]
    max_y = max((v for _, v in yearly), default=1) or 1
    bar_svg = []
    # Show up to last 4 years neatly across bottom right
    recent = yearly[-4:]
    start_x = 315
    spacing = 40
    for idx, (yr, val) in enumerate(recent):
        x = start_x + idx * spacing
        h = max(4, int((val / max_y) * 44))
        y = 160 - h
        color = "#00f3ff" if idx == len(recent) - 1 else "#6366f1"
        bar_svg.append(
            f'<rect x="{x}" y="{y}" width="20" height="{h}" rx="3" fill="{color}" opacity="0.9"/>'
            f'<text x="{x + 10}" y="174" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">{str(yr)[-2:]}</text>'
        )

    updated = datetime.datetime.now(datetime.timezone.utc).strftime("%b %d, %Y")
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

  <!-- Header -->
  <text x="24" y="34" font-family="'Segoe UI',-apple-system,sans-serif" font-size="16" font-weight="700" fill="#00f3ff">
    {USERNAME}'s GitHub Stats
  </text>
  <rect x="330" y="18" width="142" height="22" rx="11" fill="#06231b" stroke="#10b981" stroke-opacity="0.55"/>
  <text x="401" y="32.5" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9.5" font-weight="700" fill="#6ee7b7">PUBLIC + PRIVATE</text>

  <!-- Left Metrics List -->
  <g transform="translate(24, 66)" font-family="'Segoe UI',-apple-system,sans-serif" font-size="13">
    <text x="0" y="0" fill="#a78bfa" font-weight="700">★</text>
    <text x="22" y="0" fill="#cbd5e1" font-weight="600">Total Stars Earned</text>
    <text x="235" y="0" text-anchor="end" fill="#f8fafc" font-weight="700">{stats["stars"]:,}</text>

    <text x="0" y="27" fill="#00f3ff" font-weight="700">⑂</text>
    <text x="22" y="27" fill="#cbd5e1" font-weight="600">Total Commits (All)</text>
    <text x="235" y="27" text-anchor="end" fill="#00f3ff" font-weight="700">{stats["all_commits"]:,}</text>

    <text x="0" y="54" fill="#ec4899" font-weight="700">⇄</text>
    <text x="22" y="54" fill="#cbd5e1" font-weight="600">Total PRs</text>
    <text x="235" y="54" text-anchor="end" fill="#f8fafc" font-weight="700">{stats["prs"]:,}</text>

    <text x="0" y="81" fill="#10b981" font-weight="700">◉</text>
    <text x="22" y="81" fill="#cbd5e1" font-weight="600">Total Issues</text>
    <text x="235" y="81" text-anchor="end" fill="#f8fafc" font-weight="700">{stats["issues"]:,}</text>

    <text x="0" y="108" fill="#38bdf8" font-weight="700">◈</text>
    <text x="22" y="108" fill="#cbd5e1" font-weight="600">Public Repos</text>
    <text x="235" y="108" text-anchor="end" fill="#f8fafc" font-weight="700">{stats["public_repos"]:,}</text>
  </g>

  <!-- Subtle Breakdown Subtitle -->
  <text x="24" y="191" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">
    {stats["public_commits"]:,} public + {stats["private_commits"]:,} private  ·  updated {updated}
  </text>

  <!-- Right Rank Ring + Yearly Bars -->
  <g transform="translate(385, 82)">
    <circle cx="0" cy="0" r="28" fill="none" stroke="#1e293b" stroke-width="5"/>
    <circle cx="0" cy="0" r="28" fill="none" stroke="url(#st-ring)" stroke-width="5" stroke-dasharray="145 180" stroke-linecap="round" transform="rotate(-90)"/>
    <text x="0" y="6" text-anchor="middle" font-family="'Segoe UI',-apple-system,sans-serif" font-size="18" font-weight="800" fill="#e2f1ff">{stats["grade"]}</text>
  </g>

  {''.join(bar_svg)}
  <text x="385" y="191" text-anchor="middle" font-family="ui-monospace,Consolas,monospace" font-size="9" fill="#64748b">YEARLY ACTIVITY</text>
</svg>
"""


def main():
    if not TOKEN:
        raise SystemExit("Missing STATS_TOKEN or GITHUB_TOKEN.")

    prof = graphql(PROFILE_QUERY, {"login": USERNAME})["user"]
    start_year = int(prof["createdAt"][:4])
    current_year = datetime.datetime.now(datetime.timezone.utc).year

    stars = sum(n["stargazerCount"] for n in prof["repositories"]["nodes"])
    public_repos = prof["repositories"]["totalCount"]
    prs = prof["pullRequests"]["totalCount"]
    issues = prof["issues"]["totalCount"]

    public_commits = 0
    private_commits = 0
    yearly = []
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

    all_commits = public_commits + private_commits
    stats = {
        "stars": stars,
        "public_commits": public_commits,
        "private_commits": private_commits,
        "all_commits": all_commits,
        "prs": prs,
        "issues": issues,
        "public_repos": public_repos,
        "grade": compute_grade(all_commits, prs, stars),
        "yearly": yearly,
    }

    svg = render_svg(stats)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"Wrote {OUTPUT_PATH}: {public_commits} public + {private_commits} private = {all_commits} commits, {prs} PRs, {stars} stars")


if __name__ == "__main__":
    main()
