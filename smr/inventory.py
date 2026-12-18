"""Stage 0 — inventory: fetch every volume's manifest once and record pages and native image size.

Reads config/sources.tsv (volume, work, band, year, provider, id, rights, note) and writes config/inventory.tsv
(volume, work, provider, id, pages, img_w, img_h, title). Manifests are cached under data/manifests/<provider>/.
Only metadata is fetched here, no page images.

  python -m smr.inventory [--work rec] [--refresh]
"""
from __future__ import annotations

import argparse
import csv
import statistics
import sys

from . import config, iiif

COLS = ["volume", "work", "provider", "id", "pages", "img_w", "img_h", "title"]


def sources(work: str | None = None) -> list[dict]:
    with config.SOURCES_TSV.open(newline="") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t") if r["provider"] and r["id"]]
    return [r for r in rows if not work or r["work"] == work]


def describe(row: dict, refresh: bool = False) -> dict:
    man = iiif.manifest(row["provider"], row["id"], refresh)
    ps = iiif.pages(man)
    w = int(statistics.median(p.width for p in ps)) if ps else 0
    h = int(statistics.median(p.height for p in ps)) if ps else 0
    return {"volume": row["volume"], "work": row["work"], "provider": row["provider"], "id": row["id"],
            "pages": len(ps), "img_w": w, "img_h": h, "title": iiif.title(man)[:120]}


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--work")
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    old = {}
    if config.INVENTORY_TSV.exists():
        with config.INVENTORY_TSV.open(newline="") as fh:
            old = {r["volume"]: r for r in csv.DictReader(fh, delimiter="\t")}
    for row in sources(a.work):
        try:
            old[row["volume"]] = describe(row, a.refresh)
            r = old[row["volume"]]
            print(f"{r['volume']:14} {r['pages']:5} pages {r['img_w']}x{r['img_h']}  {r['title'][:60]}", flush=True)
        except Exception as e:  # noqa: BLE001 — one bad manifest must not stop the inventory
            print(f"{row['volume']:14} FEHLER {type(e).__name__}: {e}", file=sys.stderr, flush=True)
    with config.INVENTORY_TSV.open("w", newline="") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(old[k] for k in sorted(old))


if __name__ == "__main__":
    main()
