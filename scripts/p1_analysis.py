"""P1: summary of the trial readings per work (status, time, tokens, labels) and a text dump for reading by eye.

  python scripts/p1_analysis.py [--variant w1600] [--dump out/p1_w1600.md]
"""
from __future__ import annotations

import argparse
import collections
import re
import sqlite3
from pathlib import Path

from smr import config

ap = argparse.ArgumentParser()
ap.add_argument("--variant", default="w1600")
ap.add_argument("--dump", type=Path)
a = ap.parse_args()
con = sqlite3.connect(config.DB_PATH)
rows = con.execute("SELECT t.volume, t.page, t.status, t.seconds, t.completion_tokens, t.text, t.img_w, p.work "
                   "FROM trials t JOIN pages p USING(volume, page) WHERE t.variant=? ORDER BY p.work, t.volume, t.page",
                   (a.variant,)).fetchall()
by = collections.defaultdict(list)
for r in rows:
    by[r[7]].append(r)
print(f"{'work':10} n  ok  s/page tok/page  labels")
for w, rs in by.items():
    labels = collections.Counter(lab for r in rs for lab in re.findall(r"(?m)^\[([A-Z]+)\]$", r[5] or ""))
    ok = sum(r[2] == "ok" for r in rs)
    s = sum(r[3] or 0 for r in rs) / len(rs)
    tok = sum(r[4] or 0 for r in rs) / len(rs)
    print(f"{w:10} {len(rs)}  {ok}  {s:5.1f}  {tok:6.0f}   " + " ".join(f"{k}:{v}" for k, v in labels.most_common()))
tot = len(rows)
print(f"all: {tot} pages, ok {sum(r[2] == 'ok' for r in rows)}, "
      f"{sum(r[3] or 0 for r in rows) / max(tot, 1):.1f} s/page, {sum(r[4] or 0 for r in rows) / max(tot, 1):.0f} tok/page")
if a.dump:
    a.dump.parent.mkdir(parents=True, exist_ok=True)
    with a.dump.open("w") as fh:
        for r in rows:
            fh.write(f"\n\n## {r[7]} · {r[0]} p. {r[1]} · {r[2]} · {r[3]} s · {r[6]} px\n\n```\n{r[5]}\n```\n")
