"""Issue-driven Tic-Tac-Toe engine for the GitHub profile README."""

import json
import os
import re
import urllib.parse
import urllib.request

REPO = os.environ.get("GITHUB_REPOSITORY", "Puranjaysalaria/Puranjaysalaria")
TITLE = os.environ.get("ISSUE_TITLE", "").strip()
ISSUE_NUMBER = os.environ.get("ISSUE_NUMBER", "")
ACTOR = os.environ.get("ISSUE_ACTOR", "visitor")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

STATE_PATH = "game/tictactoe.json"
README_PATH = "README.md"
START_MARKER = "<!-- TICTACTOE:START -->"
END_MARKER = "<!-- TICTACTOE:END -->"

WIN_LINES = [
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
]


def gh_request(method: str, path: str, payload: dict | None = None):
    if not TOKEN or not ISSUE_NUMBER:
        return
    url = f"https://api.github.com/repos/{REPO}/{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Authorization", f"Bearer {TOKEN}")
    req.add_header("User-Agent", "readme-tictactoe-bot")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15):
            pass
    except Exception as exc:
        print(f"GitHub API warning: {exc}")


def check_winner(board: list[str]) -> str | None:
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    if all(cell for cell in board):
        return "DRAW"
    return None


def issue_link(title: str, body: str) -> str:
    params = urllib.parse.urlencode({"title": title, "body": body})
    return f"https://github.com/{REPO}/issues/new?{params}"


def render_markdown(state: dict) -> str:
    board = state["board"]
    winner = state["winner"]
    turn = state["turn"]
    last = state.get("last_player")

    if winner == "DRAW":
        status = f"**Game over — Draw!** *(last move by @{last})*"
    elif winner in ("X", "O"):
        symbol = "❌" if winner == "X" else "⭕"
        status = f"**{symbol} {winner} wins!** *(winning move by @{last})*"
    else:
        symbol = "❌" if turn == "X" else "⭕"
        tail = f" · last move by **@{last}**" if last else ""
        status = f"Next turn: **{symbol} {turn}**{tail}"

    def cell_md(idx: int) -> str:
        val = board[idx]
        if val == "X":
            return "❌"
        if val == "O":
            return "⭕"
        if winner:
            return "·"
        r, c = divmod(idx, 3)
        url = issue_link(
            f"tictactoe|{r}|{c}",
            f"Just hit **Submit new issue** to place **{turn}** at row {r + 1}, column {c + 1}!",
        )
        return f"[Play]({url})"

    reset_url = issue_link("tictactoe|reset", "Just hit **Submit new issue** to start a fresh match!")
    rows = [
        "| | | |",
        "| :---: | :---: | :---: |",
        f"| {cell_md(0)} | {cell_md(1)} | {cell_md(2)} |",
        f"| {cell_md(3)} | {cell_md(4)} | {cell_md(5)} |",
        f"| {cell_md(6)} | {cell_md(7)} | {cell_md(8)} |",
    ]
    return "\n".join(
        [
            START_MARKER,
            f"{status} &nbsp;·&nbsp; [Reset Game]({reset_url})",
            "",
            *rows,
            "",
            f"<sub>{state['moves']} moves played · powered by GitHub Actions — click any cell and submit the pre-filled issue</sub>",
            END_MARKER,
        ]
    )


def update_readme(state: dict):
    with open(README_PATH, "r", encoding="utf-8") as f:
        content = f.read()
    pattern = re.compile(rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}", re.DOTALL)
    updated = pattern.sub(render_markdown(state), content, count=1)
    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(updated)


def main():
    with open(STATE_PATH, "r", encoding="utf-8") as f:
        state = json.load(f)

    parts = [p.strip().lower() for p in TITLE.split("|")]
    reply = ""

    if len(parts) == 2 and parts[0] == "tictactoe" and parts[1] == "reset":
        state = {"board": [""] * 9, "turn": "X", "winner": None, "moves": 0, "last_player": ACTOR}
        reply = f"Thanks @{ACTOR} — the board has been reset! Head back to the [profile README](https://github.com/{REPO}) to play."
    elif len(parts) == 3 and parts[0] == "tictactoe":
        try:
            r, c = int(parts[1]), int(parts[2])
            if r not in (0, 1, 2) or c not in (0, 1, 2):
                raise ValueError("out of bounds")
            idx = r * 3 + c
            if state["winner"]:
                reply = f"This match is already over! Click **Reset Game** on the [profile README](https://github.com/{REPO})."
            elif state["board"][idx]:
                reply = f"Cell ({r + 1}, {c + 1}) is already taken! Pick an open square on the [profile README](https://github.com/{REPO})."
            else:
                mark = state["turn"]
                state["board"][idx] = mark
                state["moves"] += 1
                state["last_player"] = ACTOR
                state["winner"] = check_winner(state["board"])
                state["turn"] = "O" if mark == "X" else "X"
                if state["winner"] in ("X", "O"):
                    reply = f"🎉 Nice move @{ACTOR}! You won as **{mark}**! View the board on the [profile README](https://github.com/{REPO})."
                elif state["winner"] == "DRAW":
                    reply = f"🤝 Good game @{ACTOR} — it's a draw! View the board on the [profile README](https://github.com/{REPO})."
                else:
                    reply = f"Done @{ACTOR}! Placed **{mark}** at row {r + 1}, col {c + 1}. Refresh the [profile README](https://github.com/{REPO}) in ~15 seconds."
        except ValueError:
            reply = "Invalid move format. Please use the clickable links on the profile README."
    else:
        return

    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
        f.write("\n")

    update_readme(state)

    if reply:
        gh_request("POST", f"issues/{ISSUE_NUMBER}/comments", {"body": reply})
        gh_request("PATCH", f"issues/{ISSUE_NUMBER}", {"state": "closed", "state_reason": "completed"})


if __name__ == "__main__":
    main()
