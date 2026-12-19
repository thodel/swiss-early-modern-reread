"""P1: compare two trial variants page by page (status, time, tokens, similarity, differing words).

  python scripts/p1_compare.py w1600 w4000 [--diff out/p1_compare.md]
"""
from __future__ import annotations

import argparse
import difflib
import re
import sqlite3
from pathlib import Path

from smr import config

ap = argparse.ArgumentParser()
ap.add_argument("a")
ap.add_argument("b")
ap.add_argument("--diff", type=Path)
a = ap.parse_args()
con = sqlite3.connect(config.DB_PATH)
q = ("SELECT x.volume, x.page, x.status, y.status, x.seconds, y.seconds, x.completion_tokens, y.completion_tokens, "
     "x.text, y.text, y.img_w FROM trials x JOIN trials y USING(volume, page) WHERE x.variant=? AND y.variant=? "
     "ORDER BY x.volume, x.page")
rows = con.execute(q, (a.a, a.b)).fetchall()
words = lambda t: re.findall(r"\S+", re.sub(r"(?m)^\[[A-Z]+\]", " ", t or ""))
out = []
print(f"{'page':16} status a/b        s a/b     tok a/b    px   sim   diffwords")
for v, p, sa, sb, ta, tb, ka, kb, xa, xb, w in rows:
    wa, wb = words(xa), words(xb)
    sm = difflib.SequenceMatcher(None, wa, wb, autojunk=False)
    ops = [(o, " ".join(wa[i1:i2]), " ".join(wb[j1:j2])) for o, i1, i2, j1, j2 in sm.get_opcodes() if o != "equal"]
    print(f"{v + ' ' + str(p):16} {sa:9}/{sb:9} {ta or 0:4.0f}/{tb or 0:4.0f} {ka or 0:5}/{kb or 0:5} {w:5} "
          f"{sm.ratio():.3f} {sum(max(len(x.split()), len(y.split())) for _, x, y in ops)}")
    out.append(f"\n## {v} p. {p} · sim {sm.ratio():.3f} · {w} px\n\n| {a.a} | {a.b} |\n|---|---|\n"
               + "".join(f"| {x[:120]} | {y[:120]} |\n" for _, x, y in ops[:40]))
if a.diff:
    a.diff.parent.mkdir(parents=True, exist_ok=True)
    a.diff.write_text("".join(out).replace("\\", "\\\\"))
