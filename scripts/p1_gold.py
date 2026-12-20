"""P1: character error rate of trial readings against the hand transcriptions in config/gold/.

A gold file covers part of a page (one column, so many lines); it is found inside the reading by semi-global
alignment (free start and end in the reading), so text outside the gold passage does not count.

  python scripts/p1_gold.py                 # every variant that has the page
"""
from __future__ import annotations

import re
import sqlite3

import numpy as np

from smr import config

GOLD = config.CONFIG_DIR / "gold"


def norm(t: str) -> str:
    t = re.sub(r"(?m)^\[[A-Z]+\].*$", " ", t)            # block labels (and text on the label line is rare)
    t = re.sub(r"⟦[^⟧]*⟧", " ", t)
    t = t.replace("ſ", "s").replace("ꝛ", "r")
    t = re.sub(r"\b(?:rc|xc|zc|ec|etc)\.", "etc.", t)
    t = re.sub(r"[-=⸗¬]\s*\n\s*", "", t)                  # line-end hyphens
    t = re.sub(r"\s*/\s*", "/", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def cer(ref: str, hyp: str) -> float:
    """Edit distance of ref against its best-matching substring of hyp, divided by len(ref)."""
    r = np.frombuffer(ref.encode("utf-32-le"), dtype=np.uint32)
    h = np.frombuffer(hyp.encode("utf-32-le"), dtype=np.uint32)
    j = np.arange(len(h) + 1)
    prev = np.zeros(len(h) + 1, dtype=np.int64)          # free start anywhere in hyp
    for c in r:
        x = np.empty_like(prev)
        x[0] = prev[0] + 1
        x[1:] = np.minimum(prev[1:] + 1, prev[:-1] + (h != c))
        prev = np.minimum.accumulate(x - j) + j            # insertions along hyp
    return float(prev.min()) / max(len(r), 1)             # free end


con = sqlite3.connect(config.DB_PATH)
for g in sorted(GOLD.glob("*.txt")):
    vol, page, _ = re.fullmatch(r"(.+)_(\d+)_([a-z]+)", g.stem).groups()
    page = int(page)
    ref = norm(g.read_text())
    print(f"\n{g.stem} ({len(ref)} chars)")
    for variant, prompt, status, text in con.execute(
            "SELECT variant, prompt, status, text FROM trials WHERE volume=? AND page=? ORDER BY variant", (vol, page)):
        print(f"  {variant:12} {prompt or '':8} {status:10} CER {cer(ref, norm(text or '')):.3f}")
