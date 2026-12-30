"""Oechsli's Quellenbuch zur Schweizergeschichte (Kleine Ausgabe, 1918) as a reader: docs/lesebuch/.

A schoolbook, not an edition: Oechsli translated the foreign texts and modernised most of the German ones. It therefore stands
apart from the works of the collection (own section on the home page, own search, no entries in the joint register), and every
piece says what kind of text it is and where the source is printed, with a link where that print is online.

texts/oechsli_1918.jsonl   the reading (Claude Sonnet 5.6), one page per line, as the model wrote it
config/lesebuch_fix.tsv    corrections to the reading, checked on the page image
config/lesebuch_form.tsv   the kind of text, per piece and section
config/lesebuch_links.tsv  the prints that are online, per piece and section

    python -m smr.lesebuch            builds docs/lesebuch/ and puts the card on docs/index.html; run it again after qsg_print.site
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
READING = ROOT / "texts" / "oechsli_1918.jsonl"
CONFIG = ROOT / "config"
SITE = "https://thodel.github.io/swiss-early-modern-reread/"
SCAN = "https://archive.org/details/quellenbuchzursc00oech/page/n{}/mode/1up"
FIRST, LAST, OFFSET = 12, 661, 11                                   # images n12–n661 are the printed pages 1–650
MISNUMBERED = range(81, 100)                                        # printed a second time; the table of contents corrects them by 5
PARTS = {"A": "Vorgeschichte", "B": "Die Bildung der schweizerischen Eidgenossenschaft", "C": "Die Zeit der Glaubensspaltung",
         "D": "Die Schweiz seit der helvetischen Umwälzung"}
FORMS = {"ue": ("Übersetzung", "Aus einer fremden Sprache übersetzt."),
         "mod": ("modernisiert", "Deutsche Quelle, von Oechsli sprachlich modernisiert. Nicht der Wortlaut der Quelle."),
         "alt": ("alter Wortlaut", "In alter Sprache und Schreibung gedruckt, wie in Oechslis Vorlage."),
         "zeit": ("deutsche Fassung der Zeit", "Deutscher Text aus der Zeit der Quelle selbst."),
         "zwei": ("Original und Übersetzung", "Der Wortlaut der Quelle, mit Übersetzung.")}
# pages with songs, inscriptions and lists, where the printed lines count
LINES = {*range(22, 28), 53, 54, 62, 63, 124, 125, *range(130, 133), *range(177, 183), 184, 185, 202, 203, 204, 237, 238, 273, 415, 519, 583, 584, 585, 623}
LONG = {22: 66, 130: 58, 131: 58, 132: 58, 237: 58, 238: 58}          # long verses: mean letters a line at most
PB = re.compile("\x01(\\d+)\x02")


@dataclass
class Block:
    kind: str                                                       # head, source, intro, text, verse
    lines: list[tuple[int, str]]                                    # (page image, printed line)


@dataclass
class Piece:
    no: int
    printed_no: int
    marks: list[str]                                                # note signs in the heading
    part: str
    title: str
    date: str
    first: int
    last: int = 0
    blocks: list[Block] = field(default_factory=list)
    notes: list[tuple[int, str, str]] = field(default_factory=list)  # (page image, mark, text)


def rows(name: str) -> list[dict]:
    with (CONFIG / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


# ------------------------------------------------------------------ the reading
def balance(line: str) -> str:
    """‹Uri‹ → ‹Uri›: the reader sometimes closed the letter-spaced words with the opening sign."""
    out, on = [], False
    for c in line:
        if c in "‹›":
            if c == "›" and not on:
                continue
            c, on = ("›", False) if on else ("‹", True)
        out.append(c)
    return "".join(out) + ("›" if on else "")


def load(path: Path = READING) -> dict[int, str]:
    pages = {}
    for row in path.read_text(encoding="utf-8").splitlines():
        d = json.loads(row)
        pages[d["page"]] = d["text"]
    for r in rows("lesebuch_fix.tsv"):
        p, t = int(r["image"]), pages[int(r["image"])]
        wrong, right = r["read"].replace("\\n", "\n"), r["print"].replace("\\n", "\n")
        if t.count(wrong) != 1:
            raise SystemExit(f"lesebuch_fix.tsv, n{p}: «{r['read']}» stands {t.count(wrong)} times on the page")
        pages[p] = t.replace(wrong, right)
    return {p: "\n".join(balance(x) for x in tidy(t.replace("ſ", "s").replace("⸗", "-")).split("\n")) for p, t in pages.items()}


def tidy(s: str) -> str:
    """Fraktur has one letter for I and J: «Jm Namen» → «Im Namen»; rows of dots and dashes as one sign."""
    s = re.sub(r"\bJ(?=[bcdfghklmnpqstvwxz]|r(?!\.))", "I", s).replace("J.-Rh.", "I.-Rh.")
    s = re.sub(r"\^\{(\d+)\}/(?:_\{(\d+)\}|(\d+))", lambda m: "½" if (m[1], m[2] or m[3]) == ("1", "2") else f" {m[1]}/{m[2] or m[3]}", s)
    s = re.sub(r"\.(?: ?\.){2,}", "…", s)
    return re.sub(r"—(?: ?—)+", "— —", s)


def page_blocks(text: str) -> list[tuple[str, list[str]]]:
    out, label = [], ""
    for b in re.split(r"\n[ \t]*\n", text.strip()):
        if m := re.match(r"\[([A-Z]+)\][ \t]*\n?", b):
            label, b = m[1], b[m.end():]
        if ls := [x.strip() for x in b.split("\n") if x.strip()]:
            out.append((label, ls))
    return out


def bare(s: str) -> str:
    return re.sub(r"\^\{[^}]*\}|[‹›¶]", "", s).strip()


def by_line(page: int, ls: list[str]) -> bool:
    if page not in LINES or len(ls) < 2:
        return False
    n = [len(bare(x)) for x in ls]
    return sum(n) / len(n) < LONG.get(page, 46)


# ------------------------------------------------------------------ pieces
def heading(lines: list[str]) -> tuple[str, str]:
    """title and date: «Der Luzerner Bund. Luzern, 7. Nov. 1332.»"""
    s = re.sub(r"\^\{[^}]*\}", "", joined(lines)).replace("‹", "").replace("›", "").strip()
    for m in re.finditer(r"(?:(?<=\d{4})|(?<!\d)(?<!St)(?<! v))\. (?=\S)", s):
        rest = s[m.end():]
        if re.search(r"\d{3,4}|\bUm\b|\d v\. Chr", rest) and len(rest) < 75 and not re.match(r"[a-z]", rest):
            return s[:m.start()].strip(), re.sub(r"(?<!Chr)\.$", "", rest.strip())
    return s.rstrip(". "), ""


def joined(lines: list[str]) -> str:
    return running([(0, x) for x in lines])


def pieces(pages: dict[int, str]) -> list[Piece]:
    out: list[Piece] = []
    part = ""
    for p in range(FIRST, LAST + 1):
        blocks, refs, notes = page_blocks(pages.get(p, "")), {}, []
        if [b[0] for b in blocks] in ([], ["BLANK"]):
            continue
        for label, ls in blocks:
            if label == "CHAPTER":
                if m := re.match(r"([A-D])\. ", ls[0]):
                    part = m[1]
                continue
            if label in {"HEADER", "BLANK", "INDEX"}:
                continue
            if label == "NOTES":
                notes += ls
                continue
            m = re.match(r"(\d+)\. ", bare(ls[0])) if label == "HEADING" else None
            due = out[-1].no + 1 if out else 1
            if m and int(m[1]) in {due, due - 5 if due - 5 in MISNUMBERED and due > 85 else due}:
                rest = [re.sub(r"^([‹¶ ]*)\d+\. ", r"\1", ls[0]), *ls[1:]]
                extra = next((i for i, x in enumerate(rest) if i and re.match(r"[‹ ]*(?:a[.)]|I\.) ", x)), None)      # «a. …» of the first section
                title, date = heading(rest[:extra])
                marks = re.findall(r"\^\{([^}]*)\}", " ".join(rest[:extra]))
                out.append(Piece(due, int(m[1]), marks, part, title, date, p))
                x = out[-1]
                for mark in marks:
                    refs.setdefault(mark, x)
                if extra:
                    x.blocks.append(Block("head", [(p, y) for y in rest[extra:]]))
                x.last = p
                continue
            x = out[-1]
            x.last = p
            for mark in re.findall(r"\^\{([^}]*)\}", "\n".join(ls)):
                refs.setdefault(mark, x)
            kind = {"HEADING": "head", "SOURCE": "source", "INTRO": "intro"}.get(label, "text")
            if kind == "text" and by_line(p, ls):
                kind = "verse"
            x.blocks.append(Block(kind, [(p, y) for y in ls]))
        attach_notes(p, notes, refs, out)
    return out


NOTE = re.compile(r"(?:^|\s*—\s*|\s+)\^\{([^}]*)\}\s*")


def attach_notes(p: int, lines: list[str], refs: dict[str, Piece], out: list[Piece]) -> None:
    """The footnotes of a page go to the piece that refers to them; what stands before the first mark goes on from the page before."""
    if not lines:
        return
    s = joined(lines)
    at, marks = [], set()
    for m in NOTE.finditer(s):
        if m[1] in marks or not (m[1].isdigit() or m[1] == "*") or at and s[m.end():m.end() + 1] == "/":
            continue
        marks.add(m[1])
        at.append(m)
    before = s[:at[0].start()] if at else s
    if before.strip():
        prev = next(x for x in reversed(out) if x.notes)
        q, mark, t = prev.notes[-1]
        prev.notes[-1] = (q, mark, (t[:-1] if re.search(r"\w-$", t) and before[0].islower() else t + " ") + before.strip())
    for i, m in enumerate(at):
        end = at[i + 1].start() if i + 1 < len(at) else len(s)
        x = refs.get(m[1], out[-1])
        x.notes.append((p, m[1], s[m.end():end].strip(" —")))


# ------------------------------------------------------------------ lines → running text
def running(lines: list[tuple[int, str]], breaks: bool = False) -> str:
    """Printed lines as one text; words broken at the line end are joined, a new page is \\x01image\\x02."""
    out, page = "", lines[0][0] if lines else 0
    for i, (p, x) in enumerate(lines):
        x = x.lstrip("¶ ").strip()
        mark = f"\x01{p}\x02" if breaks and p != page else ""
        page = p
        if not i:
            out = x
            continue
        if breaks and (x.startswith("„ ") or lines[i - 1][1].startswith("„ ") or re.search(r"\d,\d{3}$", x) and i + 1 < len(lines) and lines[i + 1][1].startswith("„ ")):
            out += f"\x03{mark}{x}"                                # lists with ditto signs stay line by line
            continue
        if out.endswith("›") and x.startswith("‹"):                    # letter-spacing that goes on in the next line
            out, x = out[:-1], x[1:]
        tail = out[-1:] == "›"
        core = out[:-1] if tail else out
        if re.search(r"\w-$", core) and re.match(r"‹?[a-zäöüßàé]", x) and not re.match(r"‹?(?:und|oder|bis|resp|als)\b", x):
            out = core[:-1] + ("›" if tail else "")
            word = re.match(r"\S*", x)[0]
            out += word + (f" {mark}" if mark else "") + x[len(word):]
        elif re.search(r"\w[-=]$", core) and re.match(r"‹?[A-ZÄÖÜ]", x):      # «Nieder-Österreich»
            out += x if not mark else f"{mark}{x}"
        else:
            out += (f" {mark}" if mark else " ") + x
    return re.sub(r"[ \t]+", " ", out).strip()


def paragraphs(bs: list[Block]) -> list[tuple[str, list[list[tuple[int, str]]]]]:
    """[(kind, paragraphs)]: blocks of one kind put together, over the page where the text goes on."""
    out: list[tuple[str, list[list[tuple[int, str]]]]] = []
    for b in bs:
        starts = []
        for i, (p, x) in enumerate(b.lines):
            fresh = x.startswith("¶") or b.kind == "verse" and i and re.match(r"\d+\. ", x)
            if not i and not fresh and out and out[-1][0] == b.kind and b.kind != "head":
                last_p, last = out[-1][1][-1][-1]
                fresh = b.kind != "verse" and last_p == p or not goes_on(b.kind, last, x, out[-1][1][-1])
            elif not i:
                fresh = True
            starts.append(fresh)
        for (p, x), fresh in zip(b.lines, starts, strict=True):
            if fresh and (not out or out[-1][0] != b.kind or b.kind == "head"):
                if b.kind == "head" and out and out[-1][0] == "head" and p == b.lines[0][0] and (p, x) != b.lines[0]:
                    out[-1][1].append([(p, x)])
                    continue
                out.append((b.kind, [[(p, x)]]))
            elif fresh:
                out[-1][1].append([(p, x)])
            else:
                out[-1][1][-1].append((p, x))
    return out


def goes_on(kind: str, last: str, first: str, para: list[tuple[int, str]]) -> bool:
    """Does the text at the head of a page go on with the paragraph before?"""
    last, first = bare(last), bare(first)
    if kind == "verse":
        return not re.match(r"\d+\. ", first)
    if not re.search(r"[.!?:“”»…—]$", last):
        return True
    if re.match(r"[a-zäöü]", first):
        return True
    if re.match(r"(?:Art\. |§ ?)?\d+[.)] ", first):
        return False
    width = max((len(bare(x)) for _, x in para[:-1]), default=70)
    return len(last) > .88 * width


# ------------------------------------------------------------------ what kind of text, and where the source is printed
def sections(x: Piece) -> list[tuple[str, list[tuple[str, list]]]]:
    """The parts «a.», «b.» … of a piece; "" is the part before the first."""
    out: list[tuple[str, list]] = [("", [])]
    for kind, ps in paragraphs(x.blocks):
        m = re.match(r"([a-h])[.)] ", bare(ps[0][0][1])) if kind in {"head", "source"} else None
        if m and m[1] != out[-1][0]:
            out.append((m[1], []))
        out[-1][1].append((kind, ps))
    return [x for x in out if x[1]]


def form_of(x: Piece, name: str, body: list, given: dict[tuple[int, str], str]) -> str:
    """Translations are set in roman type (dass, gross), German sources in Fraktur (daß, groß); the rest is in lesebuch_form.tsv."""
    if f := given.get((x.no, name)) or given.get((x.no, "")):
        return f
    t = " ".join(running(p) for kind, ps in body if kind in {"text", "verse"} for p in ps)
    if not t:
        return ""
    ss = len(re.findall(r"\bdass|muss|gross|liess|weiss|trasse|heiss|usser\b|chloss\b|schliess|besass|Fuss|füss", t))
    sz = t.count("ß")
    if ss == sz:
        raise SystemExit(f"Nr. {x.no} {name}: the typeface is not clear; add the piece to lesebuch_form.tsv")
    return "ue" if ss > sz else "zeit" if x.part == "D" else "mod"


def describe(ps: list[Piece]) -> dict[int, list[dict]]:
    given = {(int(r["piece"]), r["section"]): r["form"] for r in rows("lesebuch_form.tsv")}
    links: dict[tuple[int, str], list] = {}
    for r in rows("lesebuch_links.tsv"):
        links.setdefault((int(r["piece"]), r["section"]), []).append((r["url"], r["label"]))
    out = {x.no: [{"name": n, "body": b, "form": form_of(x, n, b, given), "links": links.pop((x.no, n), [])} for n, b in sections(x)] for x in ps}
    for (no, name), ls in list(links.items()):                      # a link of the whole piece whose parts are «a.», «b.»
        if name == "":
            out[no][0]["links"] += ls
            del links[no, name]
    if links:
        raise SystemExit(f"lesebuch_links.tsv: no such section {sorted(links)}")
    return out


# ------------------------------------------------------------------ html
def e(s: str) -> str:
    return html.escape(str(s), quote=True)


class Html:
    def __init__(self, x: Piece, pages: dict[int, int]):
        self.notes = {(p, m): f"n{p - OFFSET}-{'s' if m == '*' else m}" for p, m, _ in x.notes}
        self.no, self.pages = x.no, pages

    def inline(self, para: list[tuple[int, str]]) -> str:
        return self.text(running(para, True), para[0][0])

    def text(self, s: str, page: int) -> str:
        out, at = [], 0
        for m in PB.finditer(s):
            out.append(self.marked(s[at:m.start()], page))
            page, at = int(m[1]), m.end()
            out.append(f'<a class="pb" id="s{page - OFFSET}" href="{SCAN.format(page)}" target="_blank" rel="noopener" title="Seitenbild">[S. {page - OFFSET}]</a> ')
        out.append(self.marked(s[at:], page))
        return "".join(out).replace("\x03", "<br>").replace("‹", '<em class="sp">').replace("›", "</em>")

    def marked(self, s: str, page: int) -> str:
        def sup(m):
            t = self.notes.get((page, m[1]))
            return f'<sup><a class="fn" href="#{t}">{e(m[1])}</a></sup>' if t else f"<sup>{e(m[1])}</sup>"
        s = re.sub(r"\^\{([^}]*)\}", sup, e(s))
        return re.sub(r"((?:[Ss]iehe|[Vv]gl\.|s\.)?,? ?(?:oben|unten) )(S\. (\d{1,3}))(?!\d)", self.seite, s)

    def seite(self, m) -> str:
        no = self.pages.get(int(m[3]))
        return f'{m[1]}<a href="{no}.html">{m[2]}</a>' if no and no != self.no else m[0]


def body_html(x: Piece, secs: list[dict], h: Html) -> str:
    out = []
    many = len({s["form"] for s in secs if s["form"]}) > 1
    page = x.first
    for s in secs:
        told = not (many and s["form"])
        for kind, ps in s["body"]:
            p0 = ps[0][0][0]
            brk = f'<p class="brk"><a class="pb" id="s{p0 - OFFSET}" href="{SCAN.format(p0)}" target="_blank" rel="noopener" title="Seitenbild">[S. {p0 - OFFSET}]</a></p>' if p0 != page else ""
            page = ps[-1][-1][0]
            if kind == "head":
                out.append(brk + "<h2 class=\"sub\">" + "<br>".join(h.inline(p) for p in ps) + "</h2>")
                continue
            if kind in {"text", "verse"} and not told:
                out.append(f'<p class="meta">{chip(s["form"])}</p>')
                told = True
            if kind == "verse":
                out.append(brk + "".join('<p class="verse">' + "<br>".join(h.text(y.lstrip("¶ "), p) for p, y in q) + "</p>" for q in ps))
                continue
            more = ""
            if kind == "source" and s["links"]:
                more = " " + " ".join(f'<a class="orig" href="{e(u)}">{e(t)}</a>' for u, t in s["links"])
                s["links"] = []
            inner, prev = [], ps[0][0][0]
            for q in ps:
                b = f'<a class="pb" id="s{q[0][0] - OFFSET}" href="{SCAN.format(q[0][0])}" target="_blank" rel="noopener" title="Seitenbild">[S. {q[0][0] - OFFSET}]</a> ' if q[0][0] != prev else ""
                prev = q[-1][0]
                t = bare(running(q))
                art = kind == "text" and re.fullmatch(r"Art\. \d+(?: \([\d, ]+\))?\.", t)
                inner.append(f'<p{" class=art" if art else ""}>{b}{h.inline(q)}</p>')
            out.append(brk + f'<div class="{kind}">{"".join(inner)}{more}</div>')
    return "\n".join(out)


def chip(form: str) -> str:
    return f'<span class="form {form}" title="{e(FORMS[form][1])}">{e(FORMS[form][0])}</span>' if form else ""


def notes_html(x: Piece, h: Html) -> str:
    if not x.notes:
        return ""
    out, page = [], None
    for p, m, t in x.notes:
        if p != page:
            out.append(f'<li class="np">S. {p - OFFSET}</li>')
            page = p
        out.append(f'<li id="{h.notes[p, m]}"><sup>{e(m)}</sup> {h.text(t, p)}</li>')
    return f'<section class="notes"><h2>Anmerkungen Oechslis</h2><ul class="fnl">{"".join(out)}</ul></section>'


def forms(secs: list[dict]) -> list[str]:
    return list(dict.fromkeys(s["form"] for s in secs if s["form"]))


def frame(title: str, body: str, version: str, depth: int, path: str, crumb: str = "") -> str:
    up = "../" * depth
    nav = [("index.html", "Werke"), ("lesebuch/index.html", "Lesebuch"), ("s/suche.html", "Suche in den Werken"), ("rechte.html", "Rechte")]
    crumbs = f'<a href="{up}index.html">Werke</a> › ' + (f'<a href="index.html">Lesebuch</a> › {e(crumb)}' if crumb else "Lesebuch")
    return f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)} · Lesebuch</title>
<link rel="stylesheet" href="{up}assets/vs-base.css{version}"><link rel="stylesheet" href="{up}assets/style.css{version}">
<link rel="stylesheet" href="{up}assets/qsg.css{version}"><link rel="stylesheet" href="{up}lesebuch/lesebuch.css"><link rel="canonical" href="{SITE}{path}"></head>
<body>
<header class="top"><div class="wrap row">
<a class="brand" href="{up}index.html">Medieval and Early Modern Swiss Materials <span class="accent">reread</span></a>
<span class="tagline">Lesebuch</span>
<span class="badge-alpha">Demonstrator</span></div>
<div class="band"><nav class="wrap">{"".join(f'<a href="{up}{h}">{t}</a>' for h, t in nav)}</nav></div></header>
<main class="wrap lesebuch"><p class="crumbs">{crumbs}</p>
{body}</main>
<footer class="foot"><div class="wrap"><p>Wilhelm Oechsli, <i>Quellenbuch zur Schweizergeschichte. Kleine Ausgabe</i>, 2. Auflage, Zürich 1918. Maschinell gelesen, nicht durchgehend korrigiert.
Ein Schulbuch, keine Quellenedition: zum Zitieren die Vorlage beiziehen. <a href="{up}rechte.html">Rechte</a> · <a href="{up}LICENSE">MIT-Lizenz</a> für Code und Gestaltung.</p></div></footer>
<script src="{up}lesebuch/lesebuch.js"></script></body></html>
"""


def piece_page(x: Piece, secs: list[dict], ps: list[Piece], pages: dict[int, int], version: str) -> str:
    h = Html(x, pages)
    near = [f'<a href="{x.no - 1}.html">← voriges</a>' if x.no > 1 else "", f"<b>Nr. {x.no}</b>", f'<a href="{x.no + 1}.html">nächstes →</a>' if x.no < len(ps) else ""]
    span = f"S. {x.first - OFFSET}" + (f"–{x.last - OFFSET}" if x.last > x.first else "")
    fs = forms(secs)
    sup = "".join(h.marked(f"^{{{m}}}", x.first) for m in x.marks)
    told = " ".join(chip(f) for f in fs) + (f' {e(FORMS[fs[0]][1])}' if len(fs) == 1 else " Je Abschnitt verschieden.")
    wrong = f' · im Druck irrtümlich Nr. {x.printed_no}' if x.printed_no != x.no else ""
    body = body_html(x, secs, h)
    return frame(x.title, f'<div class="pnav">{" ".join(near)}</div><article><h1>{e(x.title)}{sup}</h1>' + (f'<p class="when">{e(x.date)}</p>' if x.date else "") +
                 f'<p class="meta">{told}</p><p class="meta">{x.part}. {e(PARTS[x.part])} · {span}{wrong} · <a href="{SCAN.format(x.first)}" target="_blank" rel="noopener">Seitenbild ↗</a></p>'
                 f'{body}{notes_html(x, h)}</article>', version, 1, f"lesebuch/{x.no}.html", f"Nr. {x.no}")


def index_page(ps: list[Piece], info: dict[int, list[dict]], version: str) -> str:
    count = {f: sum(f in forms(info[x.no]) for x in ps) for f in FORMS}
    linked = sum(any(s["had"] for s in info[x.no]) for x in ps)
    body = ('<section class="hero"><h1>Quellen zur Schweizer Geschichte, ein Lesebuch</h1>'
            f'<p>{len(ps)} Quellenstücke von Cäsar bis 1917, meist übersetzt oder in modernisiertem Deutsch, aus Wilhelm Oechslis <i>Quellenbuch zur Schweizergeschichte</i> (Kleine Ausgabe, 2. Auflage, 1918).</p></section>'
            '<div class="panel"><p><b>Ein Schulbuch, keine Edition.</b> Oechsli hat fremdsprachige Texte übersetzt und die meisten älteren deutschen Texte der Sprache seiner Zeit angepasst. '
            'Bei jedem Stück steht deshalb, was für ein Text es ist und wo Oechsli ihn gefunden hat. '
            f'Bei {linked} Stücken führt ein Link zum Wortlaut in den neu gelesenen Eidgenössischen Abschieden oder den Quellen zur Schweizer Geschichte. '
            'Auswahl, Einleitungen und Anmerkungen geben den Blick von 1918 wieder.</p>'
            f'<ul class="legend">{"".join(f"<li>{chip(f)} {e(FORMS[f][1])}</li>" for f in FORMS)}</ul></div>'
            '<form class="frm" id="f"><input id="q" type="search" placeholder="Suche in Titeln und Texten …" aria-label="Suche in Titeln und Texten"> '
            '<select id="k" aria-label="Art des Textes"><option value="">alle Texte</option>' + "".join(f'<option value="{f}">{e(FORMS[f][0])} ({count[f]})</option>' for f in FORMS) +
            '</select> <label><input type="checkbox" id="o"> nur mit Link zum Wortlaut</label></form><p class="meta" id="n" role="status"></p>')
    for part, name in PARTS.items():
        trs = "".join(f'<tr data-no="{x.no}" data-f="{" ".join(forms(info[x.no]))}"{" data-o" if any(s["had"] for s in info[x.no]) else ""}><td class="no">{x.no}</td>'
                      f'<td><a href="{x.no}.html">{e(x.title)}</a><span class="rg"></span></td><td class="dt">{e(x.date)}</td><td class="fo">{" ".join(chip(f) for f in forms(info[x.no]))}</td></tr>'
                      for x in ps if x.part == part)
        body += f'<section class="part"><h2>{part}. {e(name)}</h2><table class="pieces lb"><thead><tr><th class="no">Nr.</th><th>Stück</th><th class="dt">Datum</th><th class="fo">Text</th></tr></thead><tbody>{trs}</tbody></table></section>'
    body += ('<h2>Zu dieser Ausgabe</h2><p>Die 650 Seiten hat Claude Sonnet 5.6 (Anthropic) am Bild gelesen, Fraktur und Antiqua. 31 Seiten hat Claude Opus 5.6 unabhängig noch einmal gelesen; '
             'die Unterschiede sind am Bild geprüft. Druckfehler stehen wie im Buch, ausser falsch gezählten Anmerkungen. Fraktur kennt nur ein Zeichen für I und J; hier steht I, wo ein Mitlaut folgt. Gesperrtes und Kursives ist gesperrt gesetzt. '
             'Oechslis zweite Nummern 81–99 sind nach seinem Inhaltsverzeichnis zu 86–104 berichtigt.</p>'
             '<p>Zum Mitnehmen: <a href="oechsli_1918.xml" download>der ganze Text als TEI-XML</a>. Vorlage: <a href="https://archive.org/details/quellenbuchzursc00oech">archive.org</a>.</p>')
    return frame("Quellen zur Schweizer Geschichte, ein Lesebuch", body, version, 1, "lesebuch/index.html")


# ------------------------------------------------------------------ TEI
def tei_inline(s: str, page: int, notes: dict[tuple[int, str], str]) -> str:
    out = escape(s)

    def sup(m):
        nonlocal page
        if m[2]:
            page = int(m[2])
            return f'<pb n="{page - OFFSET}" facs="{SCAN.format(page)}"/>'
        n = notes.pop((page, m[1]), None)
        return f'<note place="foot" n="{escape(m[1])}">{tei_inline(n, page, {})}</note>' if n is not None else f'<hi rend="superscript">{escape(m[1])}</hi>'
    out = re.sub("\\^\\{([^}]*)\\}|\x01(\\d+)\x02", sup, out)
    return out.replace("\x03", "<lb/>").replace("‹", '<hi rend="spaced">').replace("›", "</hi>")


def tei(ps: list[Piece], info: dict[int, list[dict]]) -> str:
    divs, part = [], ""
    for x in ps:
        if x.part != part:
            divs.append(("</div>" if part else "") + f'<div type="part" n="{x.part}"><head>{escape(PARTS[x.part])}</head>')
            part = x.part
        notes = {(p, m): t for p, m, t in x.notes}
        head = "".join(tei_inline(f"^{{{m}}}", x.first, notes) for m in x.marks)
        body = [f'<pb n="{x.first - OFFSET}" facs="{SCAN.format(x.first)}"/><head>{escape(x.title)}{head}</head>' + (f"<dateline>{escape(x.date)}</dateline>" if x.date else "")]
        page = x.first
        for s in info[x.no]:
            out = []
            for kind, qs in s["body"]:
                for q in qs:
                    if q[0][0] != page:
                        out.append(f'<pb n="{q[0][0] - OFFSET}" facs="{SCAN.format(q[0][0])}"/>')
                    page = q[-1][0]
                    if kind == "verse":
                        out.append("<lg>" + "".join(f"<l>{tei_inline(y.lstrip('¶ '), p, notes)}</l>" for p, y in q) + "</lg>")
                    else:
                        tag = {"head": 'label type="sub"', "source": 'p rend="source"', "intro": 'p rend="introduction"'}.get(kind, "p")
                        out.append(f"<{tag}>{tei_inline(running(q, True), q[0][0], notes)}</{tag.split()[0]}>")
            ref = "".join(f'<p rend="print"><ref target="{escape(u)}">{escape(t)}</ref></p>' for u, t in s["had"])
            body.append(f'<div type="section"{f""" n="{s["name"]}" """.rstrip() if s["name"] else ""}{f""" subtype="{s["form"]}" """.rstrip() if s["form"] else ""}>{"".join(out)}{ref}</div>')
        rest = "".join(f'<note place="foot" n="{escape(m)}">{tei_inline(t, p, {})}</note>' for (p, m), t in notes.items())
        divs.append(f'<div type="piece" n="{x.no}" xml:id="nr{x.no}">{"".join(body)}{f"<div type={chr(34)}notes{chr(34)}><p>{rest}</p></div>" if rest else ""}</div>')
    cats = "".join(f'<category xml:id="{f}"><catDesc>{escape(a)}: {escape(b)}</catDesc></category>' for f, (a, b) in FORMS.items())
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader><fileDesc><titleStmt><title>Wilhelm Oechsli: Quellenbuch zur Schweizergeschichte. Kleine Ausgabe (1918)</title><author>Wilhelm Oechsli</author></titleStmt>
<publicationStmt><publisher>Medieval and Early Modern Swiss Materials (reread)</publisher><availability><licence target="https://creativecommons.org/licenses/by/4.0/">Aufbereitung CC BY 4.0; der gedruckte Text ist nach unserer Kenntnis gemeinfrei.</licence></availability></publicationStmt>
<sourceDesc><bibl>Wilhelm Oechsli, Quellenbuch zur Schweizergeschichte. Kleine Ausgabe, 2. Auflage, Zürich 1918. <ref target="https://archive.org/details/quellenbuchzursc00oech">archive.org</ref></bibl></sourceDesc></fileDesc>
<encodingDesc><p>Maschinell gelesen (Claude Sonnet 5.6), nicht durchgehend korrigiert. Schulbuch mit übersetzten und modernisierten Texten: div/@subtype nennt die Art des Textes.</p><classDecl><taxonomy>{cats}</taxonomy></classDecl></encodingDesc></teiHeader>
<text><body>{chr(10).join(divs)}</div></body></text></TEI>
"""


# ------------------------------------------------------------------ the rest of the site
def between(path: Path, name: str, text: str, before: str) -> None:
    """Put text into a page of the site, between marks, so that a second run replaces it."""
    s = path.read_text(encoding="utf-8")
    a, b = f"<!--{name}-->", f"<!--/{name}-->"
    s = re.sub(re.escape(a) + r".*?" + re.escape(b), "", s, flags=re.DOTALL)
    if s.count(before) != 1:
        raise SystemExit(f"{path}: «{before}» stands {s.count(before)} times")
    path.write_text(s.replace(before, a + text + b + before), encoding="utf-8")


def attach(docs: Path, n: int) -> None:
    between(docs / "index.html", "lesebuch", '<h2>Lesebuch</h2><p>Kein Quellenwerk, sondern ein Schulbuch von 1918: Quellen zum Einlesen, übersetzt oder sprachlich modernisiert.</p>'
            f'<div class="cards"><a class="card" href="lesebuch/index.html"><b>Oechsli</b><span>Quellenbuch zur Schweizergeschichte, Kleine Ausgabe</span><span class="meta">{n} Stücke · 58 v. Chr.–1917 · erschienen 1918</span></a></div>', "</main>")
    between(docs / "rechte.html", "lesebuch", '<h2>Lesebuch</h2><p>Wilhelm Oechsli ist 1919 gestorben, sein <a href="lesebuch/index.html">Quellenbuch</a> von 1918 ist gemeinfrei. '
            'Einige Übersetzungen darin stammen von anderen; sie sind bei den Stücken genannt, soweit Oechsli sie nennt. Das Seitenbild liegt bei <a href="https://archive.org/details/quellenbuchzursc00oech">archive.org</a> und wird nur verlinkt. '
            'Wer an einem Text Rechte hat, melde sich; wir nehmen ihn heraus.</p>', "</main>")
    between(docs / "sitemap.xml", "lesebuch", "".join(f"<url><loc>{SITE}lesebuch/{u}</loc></url>\n" for u in ["index.html", *(f"{i}.html" for i in range(1, n + 1))]), "</urlset>")


def build(docs: Path) -> list[Piece]:
    ps = pieces(load())
    info = describe(ps)
    for secs in info.values():
        for s in secs:
            s["had"] = list(s["links"])
    out = docs / "lesebuch"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    version = m[0] if (m := re.search(r"\?v=[0-9a-f]+", (docs / "index.html").read_text(encoding="utf-8"))) else ""
    pages = {n: x.no for x in reversed(ps) for n in range(x.first - OFFSET, x.last - OFFSET + 1)}
    for f in ("lesebuch.css", "lesebuch.js"):
        shutil.copyfile(Path(__file__).with_name(f), out / f)
    (out / "index.html").write_text(index_page(ps, info, version), encoding="utf-8")
    (out / "oechsli_1918.xml").write_text(tei(ps, info), encoding="utf-8")
    plain = lambda s: PB.sub("", bare(s))                          
    texts = {x.no: " ".join(plain(running(q)) for _, qs in paragraphs(x.blocks) for q in qs) + " " + " ".join(plain(t) for _, _, t in x.notes) for x in ps}
    (out / "texte.json").write_text(json.dumps(texts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for x in ps:
        (out / f"{x.no}.html").write_text(piece_page(x, info[x.no], ps, pages, version), encoding="utf-8")
        if left := [s for s in info[x.no] if s["links"]]:
            raise SystemExit(f"Nr. {x.no}: no source line for {left[0]['links']}")
    attach(docs, len(ps))
    return ps


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docs", type=Path, default=ROOT / "docs")
    ps = build(ap.parse_args().docs)
    print(f"{len(ps)} pieces, {sum(len(x.notes) for x in ps)} notes")


if __name__ == "__main__":
    main()
