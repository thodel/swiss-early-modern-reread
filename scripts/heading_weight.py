"""Bold or letter-spaced? The reading does not say how a heading is set. Measured at the image: stroke width of its lines against the text lines of the page.

    python scripts/heading_weight.py ANSHELM_1 … --out out/heading_weight.tsv      (volume, page, k-th heading of the page, stroke width against the text, lines found, text, y)

The printed lines are found by the ink per row and matched with the lines of the reading by length and indent. Weight 0: not found."""
import argparse
import re
import sqlite3
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

from smr import config

sys.path.insert(0, str(Path(__file__).parent))
from check_reading import blocks
from read_claude import crop


def rows(a):
    """Bands of ink (top, bottom) of the printed lines."""
    h, w = a.shape
    ink = a[:, int(w * .14):int(w * .86)].mean(1)
    on, out, start = ink > .012, [], None
    for y in range(h):
        if on[y] and start is None:
            start = y
        elif not on[y] and start is not None:
            if y - start >= 9:
                out.append([start, y])
            start = None
    return out


def measure(job):
    vol, page, text, path = job
    im = crop(Image.open(path)).convert("L")
    g = np.asarray(im, dtype=float)
    best = None
    for deg in (0, -.4, .4, -.8, .8):                                  # the turn at which the rows are sharpest
        x = np.asarray(im.rotate(deg, fillcolor=int(np.median(g))), dtype=float) if deg else g
        a = x < np.median(x) - 70
        s = float(np.var(a[:, a.shape[1] // 5:a.shape[1] * 4 // 5].mean(1)))
        if best is None or s > best[0]:
            best = (s, a)
    a = best[1]
    w = a.shape[1]
    a[:, :int(w * .03)] = a[:, int(w * .97):] = False
    want = [(name, k, ln) for k, (name, b) in enumerate(blocks(text)) for ln in b.splitlines() if ln.strip()]
    bands = rows(a)
    ext = [extent(a[y:z]) for y, z in bands]
    heads = sorted({k for name, k, _ in want if name == "HEADING"})
    at = align(want, ext)
    body = [stem(a[slice(*bands[at[i]])]) for i, x in enumerate(want) if x[0] == "TEXT" and i in at]
    text_w = float(np.median(body)) if body else 0
    out = []
    for n, k in enumerate(heads):
        idx = [i for i, x in enumerate(want) if x[1] == k]
        got = [stem(a[slice(*bands[at[i]])]) / text_w for i in idx if i in at] if text_w else []
        out.append((vol, page, n, round(float(np.mean(got)), 3) if got else 0, f"{len(got)}/{len(idx)}", " ".join(want[i][2] for i in idx), bands[at[idx[0]]][0] if idx[0] in at else -1))
    return out


def extent(s):
    cols = np.where(s.sum(0) > 0)[0]
    if not len(cols):
        return 0, 0
    parts = np.split(cols, np.where(np.diff(cols) > s.shape[1] * .035)[0] + 1)      # line numbers and other marginal matter stand apart
    m = max(parts, key=len)
    near = [x for x in parts if len(x) > s.shape[1] * .03 or x is m]
    return int(near[0][0]), int(near[-1][-1])


def stem(s):
    """Mean horizontal run of ink: the width of the stems."""
    d = np.diff(np.pad(s.astype(int), ((0, 0), (1, 1))), axis=1)
    runs = np.concatenate([np.where(r == -1)[0] - np.where(r == 1)[0] for r in d]) if len(d) else np.array([])
    runs = runs[(runs > 1) & (runs < 14)]
    return float(runs.mean()) if len(runs) else 0


def align(want, ext):
    """{line of the reading: band}: both in order, matched by where a line begins and ends."""
    n, m = len(want), len(ext)
    if not n or not m:
        return {}
    left, right = float(np.percentile([x for x, _ in ext], 30)), float(np.percentile([y for _, y in ext], 70))
    chars = [len(re.sub(r"⟦[^⟧]*⟧|\^\{[^}]*\}|\u0364|¶", "", x[2]).strip()) for x in want]
    full = float(np.percentile([c for c, x in zip(chars, want, strict=True) if x[0] == "TEXT"] or chars, 70)) or 60
    px = (right - left) / full

    def cost(i, j):
        name, _, ln = want[i]
        x, y = ext[j]
        w = chars[i] * px * (.86 if name == "NOTES" else 1)
        if name == "HEADING":                                         # centred, bold or spaced
            return abs((x + y) / 2 - (left + right) / 2) / 60 + max(0, abs(y - x - w * 1.15) - w * .25) / 120
        if name == "HEADER":
            return .5
        return min(3, abs(y - x - w) / 120) + (min(1.5, abs(x - left) / 60) if not ln.lstrip().startswith("¶") and (i and want[i - 1][1] == want[i][1]) else 0)
    skip = 1.6
    d = np.full((n + 1, m + 1), 1e9)
    d[0] = np.arange(m + 1) * .8
    d[:, 0] = np.arange(n + 1) * skip
    back = {}
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            opts = ((d[i - 1, j - 1] + cost(i - 1, j - 1), "m"), (d[i - 1, j] + skip, "w"), (d[i, j - 1] + skip * .8, "b"))
            d[i, j], back[i, j] = min(opts)
    i, j, at = n, int(np.argmin(d[n])), {}
    while i and j:
        s = back[i, j]
        if s == "m":
            at[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif s == "w":
            i -= 1
        else:
            j -= 1
    return at


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("volumes", nargs="+")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    jobs = [(v, p, t, config.DATA_DIR / "images" / v / f"{p:04d}_w1600.jpg") for v in a.volumes
            for p, t in con.execute("SELECT page, text FROM pages WHERE volume=? AND text LIKE '%[HEADING]%' ORDER BY page", (v,))]
    with ProcessPoolExecutor(6) as ex:
        got = [r for rs in ex.map(measure, jobs, chunksize=8) for r in rs]
    a.out.write_text("volume\tpage\tk\tweight\tlines\ttext\ty\n" + "".join("\t".join(map(str, r)) + "\n" for r in got), encoding="utf-8")
    print(len(jobs), "pages", len(got), "headings", sum(r[3] == 0 for r in got), "not measured")


if __name__ == "__main__":
    main()
