"""Hidber II, S. LXXV–LXXXIV: the comparative table Hidber no. = Wartmann no. (Urkundenbuch der Abtei St. Gallen)
= Neugart no. (Codex diplomaticus), compared with the pieces of smr.pieces.

The table is config/hidber_konkordanz.tsv, one row per printed row, read by the wave-1 OCR and checked against all ten
page images (the model drops empty cells on three pages, so the columns were set by hand there):
  canvas    page of HIDBER_2
  printed   the Hidber number as printed; `nr` the number meant (they differ only in misprints)
  wartmann  number or `Anh. n` (Anhang); neugart number; both as printed, several joined by `; `
  note      misprints of the table; a number meant is given as a conjecture and never put into the columns

  python -m smr.concordance      # checks the table against the page text and writes out/hidber_konkordanz.md
"""
from __future__ import annotations

import collections
import csv
import json
import re
import sqlite3
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent / "config" / "hidber_konkordanz.tsv"
PIECES = Path("out/pieces/hidber.jsonl")
REPORT = Path("out/hidber_konkordanz.md")
LAST = 2814                                 # smr.pieces ends here; the table also covers the Nachträge 2815 ff.

# the citations as printed and as misread («Neng.», «Nengart», «Neu- gart», «St, Gallen»)
NEUGART = re.compile(r"\bNe[un]- ?g(?:art)?\b|\bNe[un]g(?:art)?\b")
EPISCOPATUS = re.compile(r"^[.,]?\s*Episcop")               # Neugart's other work, not in the table
NEUGART_PAGE = re.compile(r"\bNe[un](?:- ?)?g(?:art)?[.,]?\s+1, ?(\d+)")
# Urkdbch., Urkbch., Urdbch. d. Abtei …; the regests name the abbey too, hence the volume or «Anhang» after it
WARTMANN = re.compile(r"\bd(?:er|\.)? ?A(?:bt[a-z]*)?\.? ?(?:St[.,]? )?Gallen[.,]? ?(?=[12]\b|Anhang|Archiv f)")
WARTMANN_PAGE = re.compile(WARTMANN.pattern + r"1, ?(\d+)")


def load() -> list[dict]:
    with TABLE.open(newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def by_nr(rows: list[dict]) -> dict[str, dict]:
    return {r["nr"]: r for r in rows}


def numbers(row: dict | None) -> dict:
    """The fields a piece gets: the numbers as printed, and the note where the table errs."""
    if not row:
        return {}
    out = {k: row[k].split("; ") for k in ("wartmann", "neugart") if row[k]}
    return {**out, **({"note": row["note"]} if row["note"] else {})}


def cited(piece: dict) -> str:
    return " ".join(piece.get(k) or "" for k in ("archive", "prints", "regest"))


def cites_neugart(text: str) -> bool:
    return any(not EPISCOPATUS.match(text[m.end():]) for m in NEUGART.finditer(text))


def outliers(pairs: list[tuple[int, int, str]], slack: int = 3) -> list[tuple[int, int, str]]:
    """(number, page, nr) whose page does not lie between the pages of its two neighbours on either side; the numbers
    of an edition rise with its pages, so either the number or the page is wrong."""
    s = sorted(pairs)
    out = []
    for i in range(2, len(s) - 2):
        near = sorted(p for _, p, _ in s[i - 2:i] + s[i + 1:i + 3])
        if not near[1] - slack <= s[i][1] <= near[2] + slack:
            out.append(s[i])
    return out


def compare(rows: list[dict], pieces: list[dict]) -> dict:
    t = by_nr(rows)
    res: dict = {}
    for col, cites, page in (("wartmann", lambda x: bool(WARTMANN.search(x)), WARTMANN_PAGE),
                             ("neugart", cites_neugart, NEUGART_PAGE)):
        c = collections.defaultdict(list)
        pairs = []
        for p in pieces:
            text, row = cited(p), t.get(p["nr"], {})
            val = row.get(col) or ""
            c[("both" if val else "only_piece") if cites(text) else ("only_table" if val else "neither")].append(p["nr"])
            if val.isdigit() and (m := page.search(text)):
                pairs.append((int(val), int(m[1]), p["nr"]))
        nums = collections.defaultdict(list)
        for r in rows:
            for v in filter(None, r[col].split("; ")):
                nums[v].append(r["nr"])
        ints = {int(v) for v in nums if v.isdigit()}
        res[col] = {**c, "pages": len(pairs), "outliers": outliers(pairs),
                    "double": {v: n for v, n in nums.items() if len(n) > 1},
                    "unused": [n for n in range(1, max(ints) + 1) if n not in ints]}
    known = {p["nr"] for p in pieces}
    res["no_piece"] = [r["nr"] for r in rows if r["nr"] not in known]
    res["empty"] = [r["nr"] for r in rows if not r["wartmann"] and not r["neugart"]]
    return res


def check_text(rows: list[dict], texts: dict[int, str]) -> list[str]:
    """Numbers of the table that the page text lacks, or has more or fewer times than the table (per page)."""
    bad = []
    for page, text in texts.items():
        body = re.sub(r"^\[HEADER\].*?(?=^\[)", "", text, flags=re.DOTALL | re.MULTILINE)
        have = collections.Counter(re.findall(r"\d+", body))
        want = collections.Counter(n for r in rows if int(r["canvas"]) == page
                                   for k in ("printed", "wartmann", "neugart") for n in re.findall(r"\d+", r[k]))
        bad += [f"{page}: {n} (Text {have[n]}, Tabelle {want[n]})" for n in sorted({*have, *want}) if have[n] != want[n]]
    return bad


def report(res: dict, rows: list[dict]) -> str:
    out = ["# Hidber: Abgleich mit der Vergleichenden Uebersicht (Bd. II, S. LXXV–LXXXIV)", ""]
    for col in ("wartmann", "neugart"):
        r = res[col]
        out += [f"## {col.capitalize()}", ""]
        for key, label in (("both", "in Stück und Tabelle"), ("only_table", "nur in der Tabelle"),
                           ("only_piece", "nur im Stück zitiert")):
            nrs = r.get(key, [])
            out.append(f"- {label}: {len(nrs)}" + (f" ({', '.join(nrs)})" if key != "both" else ""))
        out.append(f"- Seitenprobe: {r['pages']} geprüft, auffällig {len(r['outliers'])}: "
                   + "; ".join(f"Hidber {h} (Nr. {n}, S. {p})" for n, p, h in r["outliers"]))
        out.append("- doppelt vergeben: " + "; ".join(f"{v} = Hidber {' und '.join(n)}" for v, n in r["double"].items()))
        out += ["- in der Tabelle nicht vergeben: " + ", ".join(map(str, r["unused"])), ""]
    out += ["## Tabelle", "", "- Zeilen ohne Stück: " + ", ".join(res["no_piece"]),
            "- Zeilen ohne Nummern: " + ", ".join(res["empty"])]
    out += [f"- Hidber {r['nr']}: {r['note']}" for r in rows if r["note"]]
    return "\n".join(out) + "\n"


def main() -> None:
    rows = load()
    db = sqlite3.connect("file:data/pages.db?mode=ro", uri=True)
    texts = dict(db.execute("SELECT page, text FROM pages WHERE volume='HIDBER_2' AND page BETWEEN 80 AND 89"))
    print(f"rows {len(rows)}; page text and table differ: {check_text(rows, texts) or 'nowhere'}")
    res = compare(rows, [json.loads(x) for x in PIECES.open()])
    for col in ("wartmann", "neugart"):
        r = res[col]
        print(col, {k: len(r.get(k, [])) for k in ("both", "only_table", "only_piece", "neither", "outliers", "double", "unused")},
              f"pages {r['pages']}")
    REPORT.write_text(report(res, rows))
    print("written", REPORT)


if __name__ == "__main__":
    main()
