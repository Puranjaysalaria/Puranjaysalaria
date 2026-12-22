"""Updates the Recent Shipping Log in README.md from the GitHub REST API."""

import json
import os
import re
import urllib.request

USERNAME = os.environ.get("GITHUB_REPOSITORY_OWNER", "Puranjaysalaria")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = "README.md"
START_MARKER = "<!-- RECENT-ACTIVITY:START -->"
END_MARKER = "<!-- RECENT-ACTIVITY:END -->"
SKIP_REPOS = {USERNAME.lower()}


def api_get(url: str):
    req = urllib.request.Request(url)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", f"{USERNAME}-readme-updater")
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    repos = api_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=30&sort=pushed")
    rows = []
    for repo in repos:
        if repo.get("fork") or repo.get("name", "").lower() in SKIP_REPOS:
            continue
        name = repo["name"]
        html_url = repo["html_url"]
        lang = repo.get("language") or "—"
        pushed = (repo.get("pushed_at") or "")[:10]
        try:
            commits = api_get(f"https://api.github.com/repos/{USERNAME}/{name}/commits?per_page=1")
            msg = (commits[0]["commit"]["message"].splitlines()[0] if commits else "").strip()
        except Exception:
            msg = ""
        if len(msg) > 72:
            msg = msg[:69].rstrip() + "..."
        msg = msg.replace("|", "\\|")
        rows.append(f"| `{pushed}` | [**{name}**]({html_url}) | {msg or 'Updated repository'} | `{lang}` |")
        if len(rows) >= 5:
            break

    if not rows:
        print("No repositories found; skipping README update.")
        return

    table = "\n".join(
        [
            START_MARKER,
            "| Date | Repository | Latest Commit | Lang |",
            "| :--- | :--- | :--- | :--- |",
            *rows,
            END_MARKER,
        ]
    )

    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.DOTALL)
    if not pattern.search(content):
        print("Markers not found in README.md.")
        return

    updated = pattern.sub(table, content, count=1)
    if updated != content:
        with open(README_PATH, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README.md activity log updated.")
    else:
        print("README.md activity log already up to date.")


if __name__ == "__main__":
    main()
