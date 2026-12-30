"""Anshelm, Berner Chronik: 100 pages for the comparison of the readers, spread evenly over the text of the six volumes (seed 1), at full size.

    python scripts/anshelm_sample.py --out DIR      # writes DIR/<volume><page>.jpg and config/anshelm_sample.tsv
"""
import argparse
import csv
import random
import time
from pathlib import Path

from smr import config, iiif, pagemap

IDS = {1: "31067038", 2: "31067039", 3: "31067040", 4: "31067041", 5: "31067042", 6: "31067043"}
N = {1: 17, 2: 16, 3: 18, 4: 20, 5: 15, 6: 14}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    roles, rnd, rows = pagemap.load(), random.Random(1), []
    for v, ident in IDS.items():
        ps = iiif.pages(iiif.manifest("erara", ident))
        body = [i for i, p in enumerate(ps) if (f"ANSHELM_{v}", i) not in roles and p.label.isdigit()]
        step = len(body) / N[v]
        for k in range(N[v]):
            i = body[int((k + rnd.random()) * step)]
            rows.append({"key": f"{v}{i:03d}", "volume": f"ANSHELM_{v}", "page": i, "printed": ps[i].label})
            f = a.out / f"{v}{i:03d}.jpg"
            if not f.exists():
                f.write_bytes(iiif.get(iiif.image_url(ps[i], None)))
                time.sleep(0.3)
    with (config.CONFIG_DIR / "anshelm_sample.tsv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(len(rows), "pages")


if __name__ == "__main__":
    main()
