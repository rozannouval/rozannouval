import datetime
import json
import os
import re
from pathlib import Path

ROWS = 6
COLS = 7
DATA_PATH = Path("data/connect4.json")
README_PATH = Path("README.md")
ASSETS_DIR = Path("assets")

THEMES = {
    "light": {
        "text": "#1F2328",
        "muted": "#59636E",
        "board_bg": "#F6F8FA",
        "board_border": "#D1D9E0",
        "slot_bg": "#FFFFFF",
        "slot_border": "#D8DEE4",
        "blue": "#4285F4",
        "red": "#EA4335",
        "yellow": "#FBBC04",
        "green": "#34A853",
    },
    "dark": {
        "text": "#E6EDF3",
        "muted": "#8B949E",
        "board_bg": "#161B22",
        "board_border": "#30363D",
        "slot_bg": "#0D1117",
        "slot_border": "#262C36",
        "blue": "#8AB4F8",
        "red": "#F28B82",
        "yellow": "#FDD663",
        "green": "#81C995",
    },
}


def empty_state() -> dict:
    return {
        "board": [[0 for _ in range(COLS)] for _ in range(ROWS)],
        "winner": 0,  # 0=playing, 1=visitor(blue), 2=bot(red), 3=draw
        "winning_cells": [],
        "last_moves": [],  # list of [row, col, player]
        "history": [],  # list of {"player": str, "col": int, "date": str}
        "games_won_visitors": 0,
        "games_won_bot": 0,
        "games_drawn": 0,
    }


def load_state() -> dict:
    if DATA_PATH.exists():
        return json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return empty_state()


def save_state(state: dict) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def get_valid_cols(board: list[list[int]]) -> list[int]:
    return [c for c in range(COLS) if board[0][c] == 0]


def drop_piece(board: list[list[int]], col: int, piece: int) -> int:
    for r in range(ROWS - 1, -1, -1):
        if board[r][col] == 0:
            board[r][col] = piece
            return r
    return -1


def check_winner(board: list[list[int]], piece: int) -> list[list[int]]:
    # Horizontal
    for r in range(ROWS):
        for c in range(COLS - 3):
            if all(board[r][c + i] == piece for i in range(4)):
                return [[r, c + i] for i in range(4)]
    # Vertical
    for c in range(COLS):
        for r in range(ROWS - 3):
            if all(board[r + i][c] == piece for i in range(4)):
                return [[r + i, c] for i in range(4)]
    # Diagonal down-right
    for r in range(ROWS - 3):
        for c in range(COLS - 3):
            if all(board[r + i][c + i] == piece for i in range(4)):
                return [[r + i, c + i] for i in range(4)]
    # Diagonal up-right
    for r in range(3, ROWS):
        for c in range(COLS - 3):
            if all(board[r - i][c + i] == piece for i in range(4)):
                return [[r - i, c + i] for i in range(4)]
    return []


def score_window(window: list[int], piece: int) -> int:
    opp = 1 if piece == 2 else 2
    if window.count(piece) == 4:
        return 100
    if window.count(piece) == 3 and window.count(0) == 1:
        return 6
    if window.count(piece) == 2 and window.count(0) == 2:
        return 2
    if window.count(opp) == 3 and window.count(0) == 1:
        return -8
    return 0


def evaluate_board(board: list[list[int]], piece: int) -> int:
    score = 0
    center = [board[r][COLS // 2] for r in range(ROWS)]
    score += center.count(piece) * 3
    for r in range(ROWS):
        for c in range(COLS - 3):
            score += score_window(board[r][c : c + 4], piece)
    for c in range(COLS):
        col_vals = [board[r][c] for r in range(ROWS)]
        for r in range(ROWS - 3):
            score += score_window(col_vals[r : r + 4], piece)
    for r in range(ROWS - 3):
        for c in range(COLS - 3):
            score += score_window([board[r + i][c + i] for i in range(4)], piece)
            score += score_window([board[r + 3 - i][c + i] for i in range(4)], piece)
    return score


def minimax(board: list[list[int]], depth: int, alpha: int, beta: int, maximizing: bool) -> tuple[int | None, int]:
    valid = get_valid_cols(board)
    if check_winner(board, 2):
        return (None, 100000 + depth)
    if check_winner(board, 1):
        return (None, -100000 - depth)
    if not valid:
        return (None, 0)
    if depth == 0:
        return (None, evaluate_board(board, 2))

    order = sorted(valid, key=lambda c: abs(c - COLS // 2))
    if maximizing:
        best_val = -10**9
        best_col = order[0]
        for col in order:
            b_copy = [row[:] for row in board]
            drop_piece(b_copy, col, 2)
            _, val = minimax(b_copy, depth - 1, alpha, beta, False)
            if val > best_val:
                best_val = val
                best_col = col
            alpha = max(alpha, best_val)
            if alpha >= beta:
                break
        return (best_col, best_val)
    else:
        best_val = 10**9
        best_col = order[0]
        for col in order:
            b_copy = [row[:] for row in board]
            drop_piece(b_copy, col, 1)
            _, val = minimax(b_copy, depth - 1, alpha, beta, True)
            if val < best_val:
                best_val = val
                best_col = col
            beta = min(beta, best_val)
            if alpha >= beta:
                break
        return (best_col, best_val)


def render_board_svg(state: dict, mode: str) -> str:
    t = THEMES[mode]
    board = state["board"]
    win_set = {tuple(cell) for cell in state.get("winning_cells", [])}
    last_map = {(r, c): idx for idx, (r, c, _) in enumerate(state.get("last_moves", []))}

    cell = 44
    pad_x = 18
    pad_y = 26
    w = pad_x * 2 + COLS * cell
    h = pad_y + ROWS * cell + 16

    col_headers = []
    for c in range(COLS):
        cx = pad_x + c * cell + cell / 2
        col_headers.append(
            f'<text x="{cx:.1f}" y="16" text-anchor="middle" class="mono" font-size="11" font-weight="600" fill="{t["muted"]}">{c + 1}</text>'
        )

    discs = []
    for r in range(ROWS):
        for c in range(COLS):
            cx = pad_x + c * cell + cell / 2
            cy = pad_y + r * cell + cell / 2
            val = board[r][c]
            discs.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="15.5" fill="{t["slot_bg"]}" stroke="{t["slot_border"]}" stroke-width="1.2"/>'
            )
            if val in (1, 2):
                color = t["blue"] if val == 1 else t["red"]
                anim_cls = ""
                if (r, c) in last_map:
                    anim_cls = ' class="drop-visitor"' if val == 1 else ' class="drop-bot"'
                discs.append(f'<circle{anim_cls} cx="{cx:.1f}" cy="{cy:.1f}" r="13.2" fill="{color}"/>')
                if (r, c) in win_set:
                    discs.append(
                        f'<circle class="win-ring" cx="{cx:.1f}" cy="{cy:.1f}" r="16.5" fill="none" stroke="{t["yellow"]}" stroke-width="2.5"/>'
                    )

    return f"""<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" fill="none" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Interactive Connect 4 Board">
  <style>
    .mono {{ font-family: 'Roboto Mono', ui-monospace, SFMono-Regular, Menlo, monospace; }}
    @keyframes dropIn {{
      0% {{ transform: translateY(-180px); opacity: 0.2; }}
      70% {{ transform: translateY(3px); opacity: 1; }}
      100% {{ transform: translateY(0px); opacity: 1; }}
    }}
    @keyframes winPulse {{
      0%, 100% {{ opacity: 0.55; }}
      50% {{ opacity: 1; }}
    }}
    .drop-visitor {{ animation: dropIn 0.55s cubic-bezier(0.22, 1, 0.36, 1) 1; }}
    .drop-bot {{ animation: dropIn 0.55s cubic-bezier(0.22, 1, 0.36, 1) 0.35s both; }}
    .win-ring {{ animation: winPulse 1.6s ease-in-out infinite; }}
  </style>
  <rect x="1" y="22" width="{w - 2}" height="{h - 23}" rx="14" fill="{t['board_bg']}" stroke="{t['board_border']}" stroke-width="1.2"/>
  {"".join(col_headers)}
  {"".join(discs)}
</svg>
"""


def update_readme_game_block(state: dict) -> None:
    if not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")
    valid = set(get_valid_cols(state["board"]))
    winner = state["winner"]

    if winner == 0:
        col_links = []
        for c in range(COLS):
            num = c + 1
            if c in valid:
                url = f"https://github.com/rozannouval/rozannouval/issues/new?title=c4:col:{num}&body=Click+%22Submit+new+issue%22+to+drop+a+blue+disc+into+column+{num}."
                col_links.append(f"[**` {num} `**]({url})")
            else:
                col_links.append(f"~~` {num} `~~")
        controls = "Drop a blue disc: &nbsp;" + " &nbsp;".join(col_links)
        status = "Your move (**Blue**) vs. Minimax Bot (**Red**)."
    else:
        reset_url = "https://github.com/rozannouval/rozannouval/issues/new?title=c4:reset&body=Click+%22Submit+new+issue%22+to+start+a+fresh+Connect+4+board."
        controls = f"[**Start a new game**]({reset_url})"
        if winner == 1:
            status = "Game over — **Community (Blue) won!**"
        elif winner == 2:
            status = "Game over — **Minimax Bot (Red) won.**"
        else:
            status = "Game over — **Draw.**"

    score_line = (
        f"Scoreboard: Visitors `{state['games_won_visitors']}` · "
        f"Bot `{state['games_won_bot']}` · Draws `{state['games_drawn']}`"
    )

    recent_lines = []
    for item in state.get("history", [])[:5]:
        recent_lines.append(f"| {item['player']} | Column `{item['col']}` | {item['date']} |")
    if not recent_lines:
        recent_lines.append("| — | Opening position ready | — |")

    block = f"""<!-- CONNECT4:START -->
<p align="center">{controls}</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="./assets/connect4-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="./assets/connect4-light.svg" />
    <img alt="Connect 4 Board" src="./assets/connect4-light.svg" width="344" />
  </picture>
</p>

<p align="center">{status}<br/><sub>{score_line}</sub></p>

<details>
<summary>Recent moves</summary>

| Player | Move | Date |
| :--- | :---: | :--- |
{chr(10).join(recent_lines)}

</details>
<!-- CONNECT4:END -->"""

    pattern = re.compile(r"<!-- CONNECT4:START -->.*?<!-- CONNECT4:END -->", re.DOTALL)
    if pattern.search(content):
        README_PATH.write_text(pattern.sub(block, content, count=1), encoding="utf-8")


def apply_action(state: dict, title: str, author: str) -> dict:
    clean_title = title.strip().lower()
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    if clean_title == "c4:reset":
        fresh = empty_state()
        fresh["games_won_visitors"] = state["games_won_visitors"]
        fresh["games_won_bot"] = state["games_won_bot"]
        fresh["games_drawn"] = state["games_drawn"]
        return fresh

    m = re.match(r"^c4:col:([1-7])$", clean_title)
    if not m or state["winner"] != 0:
        return state

    col = int(m.group(1)) - 1
    row = drop_piece(state["board"], col, 1)
    if row == -1:
        return state

    state["last_moves"] = [[row, col, 1]]
    state["history"].insert(0, {"player": f"[@{author}](https://github.com/{author})", "col": col + 1, "date": today})
    state["history"] = state["history"][:10]

    win_cells = check_winner(state["board"], 1)
    if win_cells:
        state["winner"] = 1
        state["winning_cells"] = win_cells
        state["games_won_visitors"] += 1
        return state

    if not get_valid_cols(state["board"]):
        state["winner"] = 3
        state["games_drawn"] += 1
        return state

    # Bot counter-move (depth-4 minimax)
    bot_col, _ = minimax(state["board"], 4, -10**9, 10**9, True)
    if bot_col is not None:
        bot_row = drop_piece(state["board"], bot_col, 2)
        state["last_moves"].append([bot_row, bot_col, 2])
        state["history"].insert(0, {"player": "Minimax Bot", "col": bot_col + 1, "date": today})
        state["history"] = state["history"][:10]

        bot_win = check_winner(state["board"], 2)
        if bot_win:
            state["winner"] = 2
            state["winning_cells"] = bot_win
            state["games_won_bot"] += 1
        elif not get_valid_cols(state["board"]):
            state["winner"] = 3
            state["games_drawn"] += 1

    return state


def main() -> None:
    state = load_state()
    title = os.environ.get("ISSUE_TITLE", "")
    author = os.environ.get("ISSUE_AUTHOR", "visitor")
    if title:
        state = apply_action(state, title, author)

    save_state(state)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("light", "dark"):
        (ASSETS_DIR / f"connect4-{mode}.svg").write_text(render_board_svg(state, mode), encoding="utf-8")
    update_readme_game_block(state)


if __name__ == "__main__":
    main()
