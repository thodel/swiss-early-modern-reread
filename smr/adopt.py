"""Take a reading by Claude (scripts/read_claude.py) over into pages.db. The reading it replaces is kept in the table `replaced`.

    python -m smr.adopt --volume JUSTINGER --readings data/claude/justinger_sonnet.jsonl
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from pathlib import Path

from . import config, loops


def clean(text: str) -> tuple[str, str]:
    """(text, status): no trailing blanks, one empty line between blocks; `[BLANK]` in whatever block is an empty page."""
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(x.rstrip() for x in text.strip().splitlines()))
    text = re.sub(r"^```\w*\n|\n```$", "", text)
    text = re.sub(r"^(\[[A-Z]+\])[ \t]+(?=\S)(?!\[BLANK)", r"\1\n", text, flags=re.MULTILINE)      # a label stands on a line of its own
    if re.fullmatch(r"(?:\[[A-Z]+\]\s*)?\[BLANK\]", text) or not text:
        return "[BLANK]", "blank"
    return text, "ok"


def adopt(con: sqlite3.Connection, volume: str, rows: list[dict]) -> dict[str, int]:
    con.execute("""CREATE TABLE IF NOT EXISTS replaced (volume TEXT, page INTEGER, model TEXT, prompt TEXT, variant TEXT, status TEXT, text TEXT,
                   updated TEXT, PRIMARY KEY (volume, page, model))""")
    n = {"ok": 0, "blank": 0, "truncated": 0}
    for r in rows:
        text, status = clean(r["text"])
        if r.get("stop") not in (None, "end_turn") or loops.reasons(text):
            status = "truncated"
        con.execute("INSERT OR IGNORE INTO replaced SELECT volume, page, model, prompt, variant, status, text, updated FROM pages "
                    "WHERE volume=? AND page=? AND text IS NOT NULL AND model!=?", (volume, r["page"], r["model"]))
        done = con.execute("UPDATE pages SET text=?, status=?, model=?, prompt=?, finish=?, error=NULL, updated=datetime('now') WHERE volume=? AND page=?",
                           (text, status, r["model"], r["prompt"], r.get("stop"), volume, r["page"]))
        if done.rowcount != 1:
            raise SystemExit(f"{volume} {r['page']}: no such page")
        n[status] += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--volume", required=True)
    ap.add_argument("--readings", type=Path, required=True)
    a = ap.parse_args()
    con = sqlite3.connect(config.DB_PATH)
    with con:
        print(a.volume, adopt(con, a.volume, [json.loads(x) for x in a.readings.open(encoding="utf-8")]))


if __name__ == "__main__":
    main()
