"""P4 (draft) — pieces (Stücke) of the regest works: anchors, spans and fields, after frb_print.structure/segment.

Draft for Hidber (Schweizerisches Urkundenregister, profile `regesten`); the FRB stages are the template once their
50-piece hand check is signed off (PLAN.md §2a). The page text (stage 1) of a Hidber entry looks like

  [HEADING] 726.
  [DATE]    877. März 18. Cham. — Aebtissin Bertha schenkt den Klosterfrauen
  [TEXT]    des Fraumünsters zu Zürich den … Besitz …
  [ARCHIVE] Zürich, Staatsarch. (Copie aus dem 12. Jh.). — Grandidier, Hist. … Neugart 1, 410.

Anchors: a HEADING whose first line is a number (`726.`) is a candidate; the numbering runs without gaps over both
volumes, so `track` (from frb_print.structure) keeps the candidates that continue it, which drops the year in the
running head (`877.`, also read as HEADING). A candidate counts only if a DATE block follows it on the page: a
year in the running head is followed by text or the next number. The model labels the date line now and then as TEXT; a TEXT
block that starts with a year counts as the date line too.

Spans: from the anchor to the block before the next one, across pages; HEADER blocks and rejected candidates are left
out; register and front pages (config/page_map.tsv) are not read.

Fields per piece (out/pieces/<work>.jsonl):
  id (`hidber-726`), nr, volume, page_from/to (canvas), printed_from/to
  place_nr   Hidber's Nachträge (2815 ff.): the place in the main series, `2816 oder 7a` -> `7a`
  date     smr.dates.parse of the date part of the DATE line (before ` — `, without brackets), plus `place`
  regest   the rest of the DATE line and the TEXT blocks, joined, line-end hyphens removed
  archive  the part of the ARCHIVE blocks before ` — ` (where the document is kept); `prints` the part after it
  notes    NOTES/REMARK blocks
  at       [canvas, block of the page] where the piece begins (qsg_print/scripts/smr_db.py cuts there, too)
  concordance   Hidber only: numbers in Wartmann and Neugart after the table in vol. II (smr.concordance)

  python -m smr.pieces build --work hidber      # writes out/pieces/hidber.jsonl and prints the checks
"""
from __future__ import annotations

import argparse
import collections
import csv
import itertools
import json
import re
import sqlite3
from pathlib import Path
from typing import NamedTuple

from . import concordance, config, dates, pagemap
from .ocr import inventory

BLOCK = re.compile(r"^\[([A-Z]+)\]\s*$", re.MULTILINE)
NR_FIRST = re.compile(r"^(\d{1,4})([a-z]?)\.(?:\s|$)")
NR_LINE = re.compile(r"^(\d{1,4})([a-z]?)[.:,]?$")        # the number alone on its line; the period is often lost
YEAR_START = re.compile(r"^\(?(?:(?:Um|Vor|Nach|Zwischen|C\.|Ca\.)\s+)?\d{3,4}\b", re.IGNORECASE)   # also `(811. Sept. 19.)`
YEARS = re.compile(r"\(?\d{3,4}\??\.?(?:\s*[—–-]\s*\d{2,4}\??\.?)?\)?")
WINDOW = 5
RESTART = 3         # this many rejected candidates in a row that count up by one re-anchor the numbering
OUT = Path("out/pieces")


class Block(NamedTuple):
    page: int
    pos: int
    label: str
    body: str


class Cand(NamedTuple):
    page: int
    pos: int
    n: int
    suffix: str
    raw: str
    volume: str = ""


def blocks(text: str) -> list[tuple[str, str]]:
    parts = BLOCK.split(text)
    return [(parts[i], parts[i + 1].strip("\n")) for i in range(1, len(parts) - 1, 2)]


def printed_page(text: str) -> int | None:
    for label, body in blocks(text):
        if label == "HEADER":
            nums = [int(t) for t in re.findall(r"\b\d{1,4}\b", body) if 0 < int(t) < 1000]
            return nums[0] if nums else None
    return None


def steady(printed: dict[int, int | None], reach: int = 3) -> dict[int, int | None]:
    """The printed page runs with the canvas: where a number read does not fit the pages around it (`184` shining
    through for 483) or is missing, the number the neighbours agree on is taken."""
    out = {}
    for p, n in printed.items():
        off = collections.Counter(printed[q] - q for q in range(p - reach, p + reach + 1)
                                  if q != p and printed.get(q) is not None)
        best = off.most_common(1)
        out[p] = p + best[0][0] if best and best[0][1] >= 3 and n != p + best[0][0] else n
    return out


def load(volume: str) -> list[tuple[int, str]]:
    roles = pagemap.load()
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True, timeout=30)
    try:
        rows = con.execute("SELECT page, text FROM pages WHERE volume=? AND status='ok' ORDER BY page",
                           (volume,)).fetchall()
    finally:
        con.close()
    return [(p, t) for p, t in rows if t and roles.get((volume, p)) not in ("register", "front", "title", "contents")]


# Hidber's Nachträge carry two numbers, `Nr. 2815 oder Nr. 2^a.`: the running one, and the place in the main series
# (the raised a is also read as `*`). The first of them has `Jahr 708.` above it.
NR_DOUBLE = re.compile(r"^(?:Jahr \d+\.\s*\n)?(?:[·•] ?)?(?:Nr\. ?)?(\d{4}) oder (?:Nr\. ?)?(\d{1,4}) ?(?:\^?\{?([a-c])\}?|\*)\.?[ \t]*$", re.MULTILINE)


def stream(volume: str) -> list[Block]:
    return [Block(p, i, lab, NR_DOUBLE.sub(r"\1.", body)) for p, t in load(volume) for i, (lab, body) in enumerate(blocks(t))]


def places(volume: str) -> dict[str, str]:
    """Running number -> place in the main series (`2816` -> `7a`) of the Nachträge."""
    return {m[1]: m[2] + (m[3] or "a") for _, t in load(volume) for m in NR_DOUBLE.finditer(t)}


def _lines(body: str) -> list[str]:
    return [x.strip() for x in body.split("\n") if x.strip()]


def is_date_block(b: Block | None) -> bool:
    if b is None:
        return False
    ls = _lines(b.body)
    if ls and NR_LINE.match(ls[0]) and len(ls) > 1:          # `262.` then the date line, in one block
        ls = ls[1:]
    first = NR_AS_YEAR.sub(r"\1. ", ls[0]) if ls else ""
    return b.label == "DATE" or (b.label == "TEXT" and bool(YEAR_START.match(first)))


def candidates(bl: list[Block], volume: str) -> list[tuple[int, Cand]]:
    """(index in the stream, candidate): HEADING blocks starting with a number and followed by a date line."""
    out = []
    for i, b in enumerate(bl):
        ls = _lines(b.body)
        if not ls:
            continue
        if b.label == "HEADER" and len(ls) > 1 and NR_LINE.match(ls[-1]):
            # a piece at the top of a page: its number read into the running head (`114` / `859.` / `576.`)
            nxt = bl[i + 1] if i + 1 < len(bl) else None
            m = NR_LINE.match(ls[-1])
            if nxt is not None and nxt.page == b.page and is_date_block(nxt):
                out.append((i, Cand(b.page, b.pos, int(m.group(1)), m.group(2), ls[-1], volume)))
        elif b.label == "HEADING" or (b.label in ("DATE", "TEXT") and len(ls) == 1 and NR_LINE.match(ls[0])):
            # the number alone (also read as DATE: `1160.`), or the running-head year above it (`802.` / `203.`)
            m = NR_LINE.match(ls[-1]) or (len(ls) == 1 and NR_FIRST.match(ls[0]))
            nxt = bl[i + 1] if i + 1 < len(bl) else None
            if m and nxt is not None and nxt.page == b.page and is_date_block(nxt):
                out.append((i, Cand(b.page, b.pos, int(m.group(1)), m.group(2), ls[-1][:40], volume)))
        elif b.label in ("DATE", "TEXT") and len(ls) > 1 and (m := NR_LINE.match(ls[0])) and is_date_block(b):
            out.append((i, Cand(b.page, b.pos, int(m.group(1)), m.group(2), ls[0], volume)))   # `262.` + date line
    return out


def track(cands: list[tuple[int, Cand]], start: int = 0) -> tuple[list[tuple[int, Cand]], list[tuple[int, Cand]]]:
    """Keep the candidates that continue the numbering (next number at most WINDOW ahead); (accepted, rejected).
    After frb_print.structure.track, one series: RESTART rejected candidates in a row that count up by one are taken
    and re-anchor the walk (a stretch of numbers the model missed or misread)."""
    acc, rej, streak, last = [], [], [], start
    for i, c in cands:
        if last < c.n <= last + WINDOW or (acc and c.n == last and c.suffix > acc[-1][1].suffix):
            acc.append((i, c))
            last, streak = c.n, []
        else:
            rej.append((i, c))
            streak.append((i, c))
            tail = streak[-RESTART:]
            if len(tail) == RESTART and all(b[1].n == a[1].n + 1 for a, b in itertools.pairwise(tail)) \
                    and tail[0][1].n > last:
                acc += tail
                rej = [r for r in rej if r not in tail]
                last, streak = tail[-1][1].n, []
    acc.sort(key=lambda x: x[0])
    return misread(acc, rej)


def misread(acc: list[tuple[int, Cand]], rej: list[tuple[int, Cand]]) -> tuple[list, list]:
    """An anchor read too high (`1324.` for 1321) swallows the run after it (1322, 1323, rejected as going back):
    when the rejected candidates right after an anchor count up by one from above the anchor before it, they are
    taken and the misread anchor gets the number before the run (`raw` keeps what was read)."""
    acc = list(acc)
    for k in range(1, len(acc)):
        p, (i, x) = acc[k - 1][1], acc[k]
        nxt = acc[k + 1][0] if k + 1 < len(acc) else float("inf")
        run = [(j, c) for j, c in rej if i < j < nxt]
        if len(run) < 2 or not all(b[1].n == a[1].n + 1 for a, b in itertools.pairwise(run)):
            continue
        lo, hi = run[0][1].n, run[-1][1].n
        if p.n < lo - 1 < x.n and hi < (acc[k + 1][1].n if k + 1 < len(acc) else hi + 1):
            acc[k] = (i, Cand(x.page, x.pos, lo - 1, "", f"misread:{x.raw}", x.volume))
            acc += run
            rej = [r for r in rej if r not in run]
    acc.sort(key=lambda x: x[0])
    return acc, rej


def implied(bl: list[Block], acc: list[tuple[int, Cand]], rejected: set[int]) -> list[tuple[int, Cand]]:
    """Anchors for numbers the model left out: between two accepted anchors with a gap of k numbers, a date line
    that follows an ARCHIVE block (without a number in between) starts a piece; if there are exactly k of them they get
    the missing numbers in order (`raw` = "implied")."""
    out = list(acc)
    for (i, a), (j, b) in itertools.pairwise(acc):
        k = b.n - a.n - 1
        if k < 1:
            continue
        # a rejected candidate (a misread number: `1599.` for 1499), a date line right after the archive line, or one
        # right under the running head of a page (`316` / `1180-1181.` / `1180? - Peter …`, the number lost)
        starts = [m for m in range(i + 1, j) if m in rejected or (m > i + 1 and m - 1 not in rejected
                  and is_date_block(bl[m]) and (bl[m - 1].label in ("ARCHIVE", "NOTES", "REMARK")
                  or (bl[m - 1].label == "HEADING" and m > 1 and bl[m - 2].label == "HEADER"
                      and bl[m - 2].page == bl[m].page)))]
        if len(starts) == k:
            out += [(m, Cand(bl[m].page, bl[m].pos, a.n + q, "", "implied", a.volume)) for q, m in enumerate(starts, 1)]
            rejected -= set(starts)
    return sorted(out, key=lambda x: x[0])


def running_year(bl: list[Block], k: int) -> bool:
    """`745 — 748.` right under the running head, read as a heading of its own."""
    b = bl[k]
    return (b.label == "HEADING" and k > 0 and bl[k - 1].label == "HEADER" and bl[k - 1].page == b.page
            and all(YEARS.fullmatch(x) for x in _lines(b.body)))


def _join(lines: list[str]) -> str:
    t = "\n".join(x.strip() for x in lines if x.strip())
    t = re.sub(r"-\n(?=[a-zäöüß])", "", t)          # line-end hyphen inside a word
    return re.sub(r"\s*\n\s*", " ", t).strip()


# not inside a year range: `996—1017.`, `720 — 737.`
DASH = re.compile(r"\s+[—–-]\s+(?!\d{3,4}[.?\s(])|(?<!\d)—(?!\s*\d{3,4}[.?\s(])|—(?!\d)(?!\s*\d{3,4}[.?\s(])")
NR_AS_YEAR = re.compile(r"^⟦nr:(\d{3,4}(?:[-–—]\d{3,4})?\??)⟧\s*")   # prompt smr-v1 asks for `⟦nr:…⟧` first in a date line; Hidber's is the year


def year_tag(line: str) -> str:
    """`⟦nr:726⟧ Apr. 2.` -> `726. Apr. 2.`; the year is not doubled when the line has it too (`⟦nr:1193⟧ 1193. An …`)."""
    if m := NR_AS_YEAR.match(line):
        rest = line[m.end():]
        if re.match(re.escape(m[1]) + r"(?!\d)", rest):
            line = rest
        else:                                   # `⟦nr:924⟧-931.`, `⟦nr:817⟧? — …`: the year goes on after the tag
            line = m[1] + ("" if re.match(r"\s?[-–—]\s?(?:\d|⟦)|[?.]", rest) else ". ") + rest
    return re.sub(r"⟦nr:(\d{3,4}\??)⟧\.?(?=(.?))", lambda k: k[1] + ("." if k[2] in ("", " ") else ""), line)


NO_DASH = re.compile(r"^(\(?\d{3,4}\??\.?)\s+(?!(?:Jan(?:uar)?|Jänner|Febr?(?:uar)?|März|Apr(?:il)?|Mai|Juni|Juli|Aug(?:ust)?|"
                     r"Sept?(?:ember)?|O[ck]t(?:ober)?|Nov(?:ember)?|De[cz](?:ember)?|Um|Vor|Nach|"
                     r"An|Im|In|Bei|Zwischen|Ende|Anfang|Mitte)\b)([A-ZÄÖÜ][a-zäöüß]+[ ,].{20,})$")


DAY = re.compile(r"(?:Jan|Jän|Febr?|März|Apr|Mai|Jun|Jul|Aug|Sept?|O[ck]t|Nov|De[cz])[a-zä]*\.? ?\d{1,2}\b")


def first_dash(line: str) -> tuple[int, int] | None:
    """The first dash outside brackets (`887. (Febr. — Mai 30.) … — Kaiser Karl`), else the first one at all."""
    cuts = [m for m in DASH.finditer(line) if not DAY.match(line[m.end():])]       # `März 9. — Juni 1.` is a range
    for m in cuts:
        if m.start() < 600 and line.count("(", 0, m.start()) <= line.count(")", 0, m.start()):
            return m.span()
    return cuts[0].span() if cuts else None


def date_part(line: str) -> tuple[str, str]:
    """`877. März 18. Cham. — Aebtissin …` -> (`877. März 18. Cham.`, `Aebtissin …`). The dash is read as —, – or -."""
    line = year_tag(line)
    cut = first_dash(line)
    parts = [line] if cut is None else [line[:cut[0]], line[cut[1]:]]
    if len(parts) == 1 and (m := NO_DASH.match(line.strip())):     # `1093? Witbert, seine Brüder …`: the dash left out
        return m.group(1), m.group(2)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


ABBR = re.compile(r"^(?:[A-ZÄÖÜ]|St|Ste|Jan|Febr?|Apr|Aug|Sept?|Oct|Okt|Nov|Dec|Dez|Abt|Bisch|Gr|Hl|hl|d|v|u|s|n|p|ca|vgl)\.$")


def split_run_on(line: str, min_words: int = 7) -> tuple[str, str]:
    """`835. Febr. 14. Erzbischof Engelbert … setzt …` (date and regest without the dash): cut at the first sentence
    end outside brackets after which the next sentence has at least min_words words; (line, "") if there is none."""
    toks, depth, ends = line.split(), 0, []
    for k, t in enumerate(toks):
        depth += t.count("(") - t.count(")")
        if depth <= 0 and re.search(r"[.?)]$", t) and not ABBR.match(t):
            ends.append(k + 1)
    for e in ends:
        rest = toks[e:]
        if not rest or rest[0].startswith("("):
            continue
        n, d = 0, 0
        for t in rest:
            d += t.count("(") - t.count(")")
            n += 1
            if d <= 0 and t.endswith((".", "?")) and not ABBR.match(t):
                break
        if n >= min_words:
            return " ".join(toks[:e]), " ".join(rest)
    return line, ""


# the archive line when the model labelled it TEXT: `… gegen Zins. St. Gallen, Stiftsarch. — Cod. Tradd. 106 …`
ARCH_WORD = r"(?:[Aa]rc[hb]|[Aa]rh|[Bb]ibl|Copie|Abschrift|Cartul|Jahrzeitb|Nekrolog|Urbar|Vidimus)"
# `St. Gallen, Stiftsarch. — …`; with a comma the place may be followed by abbreviations: `Strassburg, bischöfl. Arch. — …`
TAIL_ARCHIVE = re.compile(r"(?:(?<=[.)?!]\s)|^)([A-ZÄÖÜ][^.—]{0,60}?" + ARCH_WORD + r"[^—]{0,80}?"
                          r"|[A-ZÄÖÜ][^.,—]{1,30},[^—]{0,80}?" + ARCH_WORD + r"[^—]{0,60}?)\s*(?:[—–]|\s-)\s*(.*)$")
# Hidber names no archive, only prints: `… um 15 Solidi. —. Cod. Tradd. 239.` or `… werde. - Cod. Tradd. 276.`
TAIL_PRINTS = re.compile(r"(?<=[.)?!])\s*(?:—\.|[—–-](?=\s))\s*((?:(?:\^\{\d+\})?[A-ZÄÖÜ][^—]{0,40}?\d+(?:,\s*\d+)?\.?\s*)+)$")


def split_tail_archive(regest: str) -> tuple[str, str, str]:
    """(regest, archive, prints) if the regest ends with an archive line, else (regest, "", "")."""
    m = TAIL_ARCHIVE.search(regest)
    if not m or m.start() < 20:
        if (q := TAIL_PRINTS.search(regest)) and q.start() >= 20:
            return regest[:q.start()].strip(), "", q.group(1).strip()
        return regest, "", ""
    start = m.start()
    if ab := re.search(r"(?:^|\s)((?:St|Ste|S)\.)\s$", regest[:start]):   # `St. Gallen`, not a sentence end
        start = ab.start(1)
    return regest[:start].strip(), (regest[start:m.start()] + m.group(1)).strip(), m.group(2).strip()


ARCHIVE_DASH = re.compile(r"(?:^|\s+|(?<=[.)?]))[—–](?:[.,]\s*|\s+|$)|(?:^|\s+)-(?:[.,]\s*|\s+|$)")


def split_archive(line: str) -> tuple[str, str]:
    """(archive, prints): the dash is read as —, – or -; it stands first when Hidber names no archive (`—. Cod. Tradd.
    239.`) and last when the document is not printed (`Lausanne, Staatsarch. —`)."""
    line = line.strip()
    for m in ARCHIVE_DASH.finditer(line):
        if line.count("(", 0, m.start()) <= line.count(")", 0, m.start()):
            return line[:m.start()].strip(), line[m.end():].strip()
    return line, ""


def piece(work: str, nr: str, span: list[Block], printed: dict[int, int | None], volume: str) -> dict:
    date_line, regest, archive, prints, notes, other = "", [], [], [], [], []
    if span and len(ls0 := _lines(span[0].body)) == 1 and NR_LINE.match(ls0[0]):
        span = span[1:]                       # the anchor itself: the number alone, whatever the model labelled it
    for b in span:
        if not date_line and not regest and is_date_block(b):
            ls = _lines(b.body)
            if NR_LINE.match(ls[0]) and len(ls) > 1:
                ls = ls[1:]
            date_line = _join(ls)
        elif b.label in ("TEXT", "DATE"):
            regest.append(b.body)
        elif b.label == "ARCHIVE":
            a, p = split_archive(b.body.replace("\n", " "))
            archive.append(a)
            prints.append(p)
        elif b.label in ("NOTES", "REMARK"):
            notes.append(_join(b.body.split("\n")))
        elif b.label != "HEADING":
            other.append(f"[{b.label}] {b.body[:80]}")
    date_line = re.sub(r"(\s[—–-])\s[—–-](?=\s)", r"\1", year_tag(date_line))       # `März 9. - - Dec. 31.`
    if regest and (date_line.count("(") > date_line.count(")") or DAY.match(regest[0].lstrip("—–- "))):
        # the dating formula runs on into the next block: `949. An einem Montage. (… rege` / `Ottonis …). Gossau. — Engilhart`
        full = _join([date_line, *regest[0].split("\n")])
        cut = first_dash(full)
        if cut and cut[0] > len(date_line) and full.count("(", 0, cut[0]) <= full.count(")", 0, cut[0]):
            date_line, regest = full, regest[1:]
    date_line = re.sub(rf"^{re.escape(nr)}\.\s+(?=\(?\d{{3,4}})", "", date_line)   # `386. 830. Febr. 27.`: number and date on one line
    head, first = date_part(date_line)
    if not first and not regest and len(head) > 60:
        head, first = split_run_on(head)
    # Hidber puts a date he infers in brackets: `(811. Sept. 19.)`; elsewhere brackets hold the dating formula
    bare = head[1:].rstrip(".").rstrip(")") if head.startswith("(") else head
    while (flat := re.sub(r"\([^()]*\)", " ", bare)) != bare:                       # innermost first: `(Die martis (!) qui est …)`
        bare = flat
    d = dates.parse(re.sub(r"\([^)]*\)?", " ", bare))
    pages = [b.page for b in span]
    reg = re.sub(r"^[—–-]+\s*", "", _join(([first] if first else []) + "\n".join(regest).split("\n")))   # `— Aloin schenkt`: the dash on its own line
    if not archive and notes and re.search(r"^[—-]\s*[.,]?\s|^—\.|" + ARCH_WORD + r"[^—]{0,80}[—-]\s", notes[0]):
        line = notes.pop(0)                             # the archive line labelled NOTES
        if pm := re.match(r"^[—-]\s*[.,]?\s*", line):    # `—. Muratori …`, `— . Tatti …`: no archive, prints only
            archive, prints = [""], [line[pm.end():].strip()]
        else:
            a, pr = (re.split(r"\s[—-]\s", line, maxsplit=1) + [""])[:2]
            archive, prints = [a.strip()], [pr.strip()]
    if not archive:
        reg, a, pr = split_tail_archive(reg)
        archive, prints = [a], [pr]
    return {"id": f"{work}-{nr}", "nr": nr, "volume": volume, "page_from": min(pages), "page_to": max(pages),
            "printed_from": printed.get(min(pages)), "printed_to": printed.get(max(pages)),
            "date": {**d, "line": head}, "regest": reg,
            "archive": " ".join(x for x in archive if x), "prints": " ".join(x for x in prints if x),
            "notes": notes, "other": other}


HAND = Path("config/pieces_hand.tsv")


def hand(work: str) -> dict[str, dict]:
    """Corrections by hand, checked against the page image: `date` replaces the date head that is parsed (the line
    as read stays in date.line_read); `kind` is druck (an error of the print) or ocr (a misreading)."""
    if not HAND.exists():
        return {}
    with HAND.open(newline="") as fh:
        return {r["nr"]: r for r in csv.DictReader(fh, delimiter="\t") if r["work"] == work}


def apply_hand(r: dict, h: dict) -> dict:
    if h.get("date"):
        d = dates.parse(re.sub(r"\([^)]*\)?", " ", h["date"]))
        r = {**r, "date": {**d, "line": h["date"], "line_read": r["date"]["line"]}}
    return {**r, "hand": {"kind": h["kind"], "note": h["note"]}}


def build(work: str) -> tuple[list[dict], dict]:
    vols = [v["volume"] for v in inventory() if v["work"] == work]
    recs, rejected, last = [], [], 0
    for vol in vols:
        bl = stream(vol)
        printed = steady({p: printed_page(t) for p, t in load(vol)})
        acc, rej = track(candidates(bl, vol), last)
        rejset = {i for i, _ in rej}
        acc = implied(bl, acc, rejset)          # takes the rejected candidates it uses out of rejset
        rej = [(i, c) for i, c in rej if i in rejset]
        rejected += [c for _, c in rej]
        if acc:
            last = acc[-1][1].n
        idx = [i for i, _ in acc] + [len(bl)]
        skip = rejset
        for (i, c), j in zip(acc, idx[1:]):
            span = [b for k, b in enumerate(bl[i:j], start=i) if b.label != "HEADER" and k not in skip and not (k > i and running_year(bl, k))]
            recs.append({**piece(work, f"{c.n}{c.suffix}", span, printed, vol),
                         "via": "implied" if c.raw == "implied" else "heading", "at": [c.page, c.pos]})
        alt = places(vol)
        recs = [{**r, "place_nr": alt[r["nr"]]} if r["volume"] == vol and r["nr"] in alt else r for r in recs]
    fix = hand(work)
    recs = [apply_hand(r, fix[r["nr"]]) if r["nr"] in fix else r for r in recs]
    if work == "hidber":
        table = concordance.by_nr(concordance.load())
        recs = [{**r, "concordance": c} if (c := concordance.numbers(table.get(r["nr"]))) else r for r in recs]
    nums = [int(re.match(r"\d+", r["nr"]).group()) for r in recs]
    missing = [n for a, b in itertools.pairwise(nums) for n in range(a + 1, b)]
    checks = {"pieces": len(recs), "first": nums[0] if nums else None, "last": nums[-1] if nums else None,
              "missing": missing, "rejected": len(rejected),
              "implied": sum(r["via"] == "implied" for r in recs),
              "no_date": [r["id"] for r in recs if not r["date"]["ok"]],
              "no_regest": [r["id"] for r in recs if not r["regest"]],
              "no_archive": [r["id"] for r in recs if not r["archive"] and not r["prints"]],
              "long": [r["id"] for r in recs if r["page_to"] - r["page_from"] > 2],
              "date_order": [r["id"] for a, r in itertools.pairwise(recs)
                             if a["date"]["from"] and r["date"]["from"] and r["date"]["from"][:4] < a["date"]["from"][:4]]}
    return recs, checks


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["build"])
    ap.add_argument("--work", default="hidber")
    a = ap.parse_args()
    recs, checks = build(a.work)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / f"{a.work}.jsonl").open("w") as fh:
        for r in recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    for k, v in checks.items():
        print(f"{k:11} {len(v) if isinstance(v, list) else v}" + (f"  {v[:15]}" if isinstance(v, list) and v else ""))


if __name__ == "__main__":
    main()
