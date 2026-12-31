"""Check a reading by Claude before it is taken over: pages missing, cut off, looping; printed line numbers that do not fit the lines read;
printed page numbers out of order; signs the edition does not have; text that only the reading in pages.db has.

    python scripts/check_reading.py ANSHELM_1 data/claude/anshelm_1_opus.jsonl [--min 6]
"""
import argparse
import difflib
import itertools
import json
import re
import sqlite3
from pathlib import Path

from compare_readings import words

from smr import config, loops
from smr.adopt import clean


def blocks(text):
    return [(m[1], m[2]) for m in re.finditer(r"^\[([A-Z]+)\]\n(.*?)(?=^\[[A-Z]+\]$|\Z)", text + "\n", re.DOTALL | re.MULTILINE)]


def line_faults(text):
    """[(from, to, lines read)] where two printed line numbers stand a wrong number of lines apart."""
    lines = [x for name, b in blocks(text) if name not in ("HEADER", "NOTES") for x in b.splitlines() if x.strip()]
    at = [(int(m[1]), i) for i, x in enumerate(lines) for m in [re.match(r"⟦(\d+)⟧", x)] if m]
    return [(a, b, j - i) for (a, i), (b, j) in itertools.pairwise(at) if b - a != j - i] + ([(0, at[0][0], at[0][1] + 1)] if at and at[0][0] != at[0][1] + 1 else [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("volume")
    ap.add_argument("readings", type=Path)
    ap.add_argument("--min", type=int, default=6)
    ap.add_argument("--show", type=int, default=15)
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    old = {p: (s, t or "") for p, s, t in con.execute("SELECT page, status, text FROM pages WHERE volume=?", (a.volume,))}
    new = {r["page"]: r for r in map(json.loads, a.readings.open(encoding="utf-8"))}
    out = {k: [] for k in ("missing", "cut or looping", "blank, old reading has text", "line numbers", "page number", "foreign signs", "only in the old reading", "only in the new reading")}
    out["missing"] = [(p,) for p, (s, _) in old.items() if s != "skip" and p not in new]
    n = changed = 0
    offsets = {}
    for p, r in sorted(new.items()):
        text, status = clean(r["text"])
        if r.get("stop") != "end_turn" or loops.reasons(text):
            out["cut or looping"].append((p, r.get("stop"), loops.reasons(text)))
        o = old.get(p, ("", ""))[1]
        if status == "blank":
            if len(words(o)) > 5:
                out["blank, old reading has text"].append((p, o[:80]))
            continue
        if f := line_faults(text):
            out["line numbers"].append((p, f))
        head = " ".join(b for name, b in blocks(text)[:1] if name == "HEADER")
        nums = [int(x) for x in re.findall(r"(?<![\d\[])\d{1,3}(?!\d)", head)]
        offsets[p] = [p - x for x in nums]
        if s := re.findall(r"\S*[åôâ]\S*", text):
            out["foreign signs"].append((p, s[:6]))
        x, y = words(o), words(text)
        n += len(y)
        for op, i, j, k, m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
            d = (m - k) - (j - i)
            if op != "equal" and abs(d) >= a.min:
                out["only in the new reading" if d > 0 else "only in the old reading"].append((p, abs(d), " ".join(y[k:m] if d > 0 else x[i:j])[:90]))
            elif op != "equal":
                changed += max(j - i, m - k)
    for p, o in offsets.items():
        near = [x for q in range(p - 4, p + 5) if q != p for x in offsets.get(q, [])]
        common = max(set(near), key=near.count) if near else None
        if common is not None and near.count(common) >= 3 and common not in o:
            out["page number"].append((p, f"expected {p - common}, read {[p - x for x in o]}"))
    print(f"{a.volume}: {len(new)} pages, {n} words, {changed} read differently ({changed / max(n, 1):.1%}), {sum(r['usd'] or 0 for r in new.values()):.2f} USD")
    for k, v in out.items():
        print(f"  {k}: {len(v)}" + (f", {sum(x[1] for x in v)} words" if k.startswith("only") else ""))
        for x in (sorted(v, key=lambda x: -x[1]) if k.startswith("only") else v)[:a.show]:
            print("     ", *x)


if __name__ == "__main__":
    main()
