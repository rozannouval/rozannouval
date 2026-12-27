import datetime
import html
import os
import re
from pathlib import Path

README_PATH = Path("README.md")
ISSUE_TITLE = os.environ.get("ISSUE_TITLE", "").strip()
ISSUE_AUTHOR = os.environ.get("ISSUE_AUTHOR", "anonymous").strip()

SKILL_LABELS = {
    "frontend": "**Frontend Engineering** (React, Next.js, Tailwind)",
    "backend": "**Backend & APIs** (Node.js, Express, REST)",
    "architecture": "**System Design & Clean Architecture**",
}


def sanitize_message(raw: str) -> str:
    clean = re.sub(r"[\r\n\|<>`\[\]]+", " ", raw).strip()
    clean = re.sub(r"\s+", " ", clean)
    return html.escape(clean[:80])


def update_endorsement(content: str, skill_key: str) -> str:
    if skill_key not in SKILL_LABELS:
        return content
    label = SKILL_LABELS[skill_key]
    pattern = re.compile(
        r"(\| " + re.escape(label) + r" \| `)(\d+)(` \|)"
    )

    def repl(match: re.Match) -> str:
        count = int(match.group(2)) + 1
        return f"{match.group(1)}{count}{match.group(3)}"

    return pattern.sub(repl, content, count=1)


def update_guestbook(content: str, author: str, message: str) -> str:
    msg = sanitize_message(message)
    if not msg:
        return content
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    new_row = f"| [@{author}](https://github.com/{author}) | {msg} | {today} |"

    block_re = re.compile(
        r"(<!-- GUESTBOOK:START -->\n\| Visitor \| Message \| Date \|\n\| :--- \| :--- \| :--- \|\n)(.*?)(<!-- GUESTBOOK:END -->)",
        re.DOTALL,
    )
    match = block_re.search(content)
    if not match:
        return content

    existing_rows = [
        line for line in match.group(2).strip().splitlines() if line.strip().startswith("|")
    ]
    # Keep newest 5 entries
    updated_rows = [new_row] + existing_rows[:4]
    replacement = match.group(1) + "\n".join(updated_rows) + "\n" + match.group(3)
    return content[: match.start()] + replacement + content[match.end() :]


def main() -> None:
    if not README_PATH.exists():
        return
    content = README_PATH.read_text(encoding="utf-8")

    lower_title = ISSUE_TITLE.lower()
    if lower_title.startswith("endorse:"):
        skill_key = lower_title.split("endorse:", 1)[1].strip()
        updated = update_endorsement(content, skill_key)
    elif lower_title.startswith("guestbook:"):
        message = ISSUE_TITLE.split(":", 1)[1].strip()
        updated = update_guestbook(content, ISSUE_AUTHOR, message)
    else:
        return

    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
