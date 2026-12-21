"""Dates of the Stücke: from the printed date line to ISO bounds.

Copied from frb_print.dates (commit 2e96172, 18.12.2026); added: abbreviated month names (Hidber: `Febr.`, `Apr.`,
`Aug.`, `Sept.`, `Oct.`, `Dec.`). Changes go back to frb_print until both use one package (PLAN.md §2a).

The editions print dates in the style of the day (`1306, Januar 20. Burgdorf.`, `Zwischen 1272, December 25, und 1273,
December 24.`, `1303, zwischen Mai 26 und Juni 2.`, `Nach Dezember 27.` with the year in a heading above, `1222 oder
1223, Januar 13.`). Old and new style are NOT converted (PLAN.md §2): the date is the printed one, in ISO form only
for sorting and comparing.

parse(text, year=None) -> dict
  text   the date line as printed (margin numbers and footnote marks are ignored)
  year   the year from the context (heading or part title) when the line has none
  from, to   ISO bounds `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; equal for an exact date, different for `zwischen`, `oder`,
             `im Juli` (month: from = to = `YYYY-MM`), `1255.` (year: `YYYY`)
  qual   the qualifier words found (`um`, `nach`, `vor`, `zwischen`, `muthmasslich`, `wohl`, `anfang`, `mitte`, `ende`, `im`)
  part   the date as printed without the place and without footnote marks (`1267, März 26`)
  place  what stands after the date, as printed (`Burgdorf`, `ze Berne`)
  year_inferred   True if the year came from the context
  ok     False if no year or no month was found at all (the caller lists those)
"""
from __future__ import annotations

import itertools
import re

MONTHS = {
    "januar": 1, "jänner": 1, "januarii": 1, "februar": 2, "märz": 3, "merz": 3, "márz": 3, "marz": 3, "april": 4, "mai": 5, "juni": 6, "juli": 7, "julí": 7, "julii": 7, "julius": 7, "junii": 6, "junius": 6,
    "august": 8, "september": 9, "october": 10, "oktober": 10, "november": 11, "december": 12, "dezember": 12,
    # abbreviations (Hidber, Regesten): matched without the trailing dot
    "jan": 1, "febr": 2, "feb": 2, "apr": 4, "aug": 8, "sept": 9, "sep": 9, "oct": 10, "okt": 10, "nov": 11,
    "dec": 12, "dez": 12,
}
QUALS = ("muthmasslich", "mutmasslich", "wohl", "um", "ca", "nach", "vor", "zwischen", "anfang", "mitte", "ende", "im",
         "spätestens", "frühestens", "kurz")
TOKEN = re.compile(r"(?P<year>\b\d{3,4}\b)|(?P<num>\b\d{1,2}\b)|(?P<word>[^\W\d_]+\.?)")
NOISE = re.compile(r"\^\{[^}]*\}|⟦[^⟧]*⟧|\^\w?\)?")


def _iso(y: int | None, m: int | None, d: int | None) -> str | None:
    if y is None:
        return None
    if m is None:
        return f"{y:04d}"
    if d is None:
        return f"{y:04d}-{m:02d}"
    return f"{y:04d}-{m:02d}-{d:02d}"


def parse(text: str, year: int | None = None) -> dict:
    clean = re.sub(r"\s+", " ", NOISE.sub(" ", text.replace("\n", " "))).strip()
    toks = [(m.lastgroup, m.group(), m.start(), m.end()) for m in TOKEN.finditer(clean)]
    quals: list[str] = []
    dates: list[dict] = []          # {"y", "m", "d", "a" (start), "b" (end), "sep": a `und`/`oder`/`bis` stood before it}
    pending_sep = False

    def new(y=None, m=None, d=None, a=0, b=0):
        nonlocal pending_sep
        dates.append({"y": y, "m": m, "d": d, "a": a, "b": b, "sep": pending_sep})
        pending_sep = False
        return dates[-1]

    for kind, val, a, b in toks:
        low = val.lower().rstrip(".")
        cur = dates[-1] if dates else None
        if kind == "year":
            new(y=int(val), a=a, b=b)
        elif kind == "word" and low in MONTHS:
            if cur is None or cur["m"] is not None or (cur["d"] is not None and cur["y"] is None and cur["b"] < a - 1):
                new(m=MONTHS[low], a=a, b=b)
            else:
                cur["m"] = MONTHS[low]
                cur["b"] = b
        elif kind == "num":
            n = int(val)
            day_first = re.match(r"\.\s*(?:" + "|".join(MONTHS) + r")\b", clean[b:], re.IGNORECASE)
            if cur is not None and cur["m"] is not None and cur["d"] is None and 1 <= n <= 31 and a - cur["b"] <= 3:
                cur["d"], cur["b"] = n, b
            elif day_first:                                       # `20. Januar`
                new(d=n, a=a, b=b)
            elif pending_sep and cur is not None and cur["m"] is not None and cur["d"] is not None and 1 <= n <= 31:
                new(y=cur["y"], m=cur["m"], d=n, a=a, b=b)         # `Mai 26 und 28`
        elif kind == "word":
            if low in QUALS and low not in quals and (not dates or low in ("nach", "vor", "zwischen", "im", "um", "wohl")):
                quals.append(low)
            if low in ("und", "oder", "bis") and cur is not None:
                pending_sep = True
                if low == "oder" and "oder" not in quals:
                    quals.append("oder")
    # `20. Januar`: the month token came after the day and made its own date; join them
    joined: list[dict] = []
    for d in dates:
        if joined and joined[-1]["m"] is None and joined[-1]["d"] is not None and d["m"] is not None and d["d"] is None and d["y"] is None:
            joined[-1]["m"], joined[-1]["b"] = d["m"], d["b"]
        else:
            joined.append(d)
    dates = joined
    inferred = False
    for i, d in enumerate(dates):
        if d["y"] is None:
            if i:
                d["y"] = dates[i - 1]["y"]
            elif year is not None:
                d["y"], inferred = year, True
    # a year-only date directly before another one that has month and day (`1355—1401, April 23`, `1222 oder 1223, Januar 13`)
    for a_, b_ in itertools.pairwise(dates):
        gap = clean[a_["b"]: b_["a"]]
        if a_["y"] is not None and a_["m"] is None and b_["m"] is not None and re.fullmatch(r"\s*(oder|und|bis|—|–|-|/)?\s*", gap):
            a_["m"], a_["d"] = b_["m"], b_["d"]
    place = ""
    if dates:
        tail = clean[dates[-1]["b"]:].strip(" .,;()[]")
        tail = re.sub(r"^(und|oder|bis)\b.*$", "", tail).strip(" .,;()[]")
        if tail and not re.fullmatch(r"[\d\s.,;]*", tail):
            place = tail
    known = [d for d in dates if d["y"] is not None]
    isos = [_iso(d["y"], d["m"], d["d"]) for d in known]
    part = clean[: dates[-1]["b"]].strip(" ,;") if dates else ""
    return {"text": text.replace("\n", " ").strip(), "part": part, "from": min(isos) if isos else None,
            "to": max(isos) if isos else None, "qual": quals, "place": place, "year_inferred": inferred, "ok": bool(known)}
