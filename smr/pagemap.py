"""P2 — page map: the role of every page that is not plain body text (cover, title, front matter, register).

Source 1, e-rara: the manifest's `structures` (sc:Range with labels like "Vorderdeckel", "Titelblatt", "Register").
Each canvas gets the label of the smallest range that contains it. MDZ and archive.org manifests have no structures
and only running numbers as page labels; their pages stay "body" here (see PLAN.md, P2).

  python -m smr.pagemap build      # write config/page_map.tsv (only pages with a role other than body)
  python -m smr.pagemap apply      # pages.db: covers -> status 'skip' (only pages still 'pending')
  python -m smr.pagemap stats
"""
from __future__ import annotations

import argparse
import collections
import csv
import re
import sqlite3

from . import config, iiif
from .ocr import SCHEMA, inventory, pages_of

PAGE_MAP = config.CONFIG_DIR / "page_map.tsv"
ROLES = [  # first match wins
    ("cover", re.compile(r"(?i)deckel|einband|spiegel|vorsatz|cover|binding|reliure|rücken")),
    ("title", re.compile(r"(?i)^\W*(titel(blatt|seite)?|title( page)?|frontispi|page de titre)\b")),
    ("register", re.compile(r"(?i)register|^\W*index|indices|verzeichnis der (namen|orte|personen)|namen-?verzeichnis|"
                            r"orts-?verzeichnis|personen-?verzeichnis|glossar|table (alphabétique|des noms)")),
    ("contents", re.compile(r"(?i)inhalt|table of contents|table des matières|sommaire|übersicht")),
    ("front", re.compile(r"(?i)vorwort|vorrede|einleitung|avant-propos|introduction|préface|geneigter leser|"
                         r"widmung|dedica|zueignung|nachträge|berichtigung|druckfehler|errata|corrigenda")),
]


# supplements that hold pieces, although the title names a register: Hidber II, Nr. 2815–2874
PIECES = re.compile(r"(?i)^\W*nachträge zum .*urkundenregister")


def role_of(label: str) -> str | None:
    if PIECES.search(label):
        return None
    for role, rx in ROLES:
        if rx.search(label):
            return role
    return None


def structure_roles(man: dict, pages: list[iiif.Page]) -> dict[int, tuple[str, str]]:
    """page index -> (role, range label), from the smallest labelled range holding the canvas."""
    index = {p.canvas: i for i, p in enumerate(pages) if p.canvas}
    best: dict[int, tuple[int, str]] = {}
    for r in man.get("structures") or []:
        if r.get("viewingHint") == "top":
            continue
        label = iiif._label(r.get("label"))
        cv = [index[c] for c in r.get("canvases", []) if c in index]
        for i in cv:
            if i not in best or len(cv) < best[i][0]:
                best[i] = (len(cv), label)
    out = {}
    for i, (_, label) in best.items():
        role = role_of(label)
        if role:
            out[i] = (role, label)
    return out


def build() -> None:
    rows = []
    for v in inventory():
        if v["provider"] != "erara":
            continue
        man = iiif.manifest(v["provider"], v["id"])
        for i, (role, label) in sorted(structure_roles(man, pages_of(v["volume"])).items()):
            rows.append({"volume": v["volume"], "page": i, "role": role, "label": label, "source": "structures"})
    with PAGE_MAP.open("w", newline="") as fh:
        w = csv.DictWriter(fh, ["volume", "page", "role", "label", "source"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{PAGE_MAP.name}: {len(rows)} pages with a role", dict(collections.Counter(r["role"] for r in rows)))


def load() -> dict[tuple[str, int], str]:
    if not PAGE_MAP.exists():
        return {}
    with PAGE_MAP.open(newline="") as fh:
        return {(r["volume"], int(r["page"])): r["role"] for r in csv.DictReader(fh, delimiter="\t")}


def apply(con: sqlite3.Connection) -> None:
    covers = [(v, p) for (v, p), role in load().items() if role == "cover"]
    n = con.executemany("UPDATE pages SET status='skip', error='page_map: cover' WHERE volume=? AND page=? "
                        "AND status='pending'", covers).rowcount
    con.commit()
    print(f"{n} cover pages set to skip")


def stats() -> None:
    m = load()
    by = collections.defaultdict(collections.Counter)
    for (v, _), role in m.items():
        by[v][role] += 1
    for v in inventory():
        c = by.get(v["volume"], {})
        print(f"{v['volume']:14} {v['provider']:8} {v['pages']:>5}  " + " ".join(f"{k}:{n}" for k, n in sorted(c.items())))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build", "apply", "stats"])
    a = ap.parse_args()
    if a.cmd == "build":
        build()
    elif a.cmd == "apply":
        con = sqlite3.connect(config.DB_PATH)
        con.executescript(SCHEMA)
        apply(con)
    else:
        stats()
