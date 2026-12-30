import re
from collections import Counter
from xml.dom import minidom

import pytest

from smr import lesebuch as lb


@pytest.fixture(scope="module")
def pages():
    return lb.load()


@pytest.fixture(scope="module")
def ps(pages):
    return lb.pieces(pages)


def test_all_pieces_in_order_and_the_misprinted_numbers(ps):
    assert [x.no for x in ps] == list(range(1, 242))
    assert {x.no: x.printed_no for x in ps if x.no != x.printed_no} == {n + 5: n for n in lb.MISNUMBERED}
    assert Counter(x.part for x in ps) == {"A": 13, "B": 85, "C": 43, "D": 100}


def test_no_letter_is_lost(pages, ps):
    letters = lambda s: re.findall(r"\w", lb.bare(s))
    read, kept = Counter(), Counter()
    for p in range(lb.FIRST, lb.LAST + 1):
        for label, ls in lb.page_blocks(pages[p]):
            if label in {"TEXT", "INTRO", "SOURCE", "NOTES"}:
                read.update(letters(" ".join(ls)))
    for x in ps:
        for kind, qs in lb.paragraphs(x.blocks):
            if kind != "head":
                for q in qs:
                    kept.update(letters(lb.running(q)))
        for _, _, t in x.notes:
            kept.update(letters(t))
    assert read == kept


def test_every_note_has_its_sign(ps):
    for x in ps:
        signs = {(p, m) for b in x.blocks for p, y in b.lines for m in re.findall(r"\^\{([^}]*)\}", y)} | {(x.first, m) for m in x.marks}
        assert {(p, m) for p, m, _ in x.notes} <= signs, x.no
        assert len({(p, m) for p, m, _ in x.notes}) == len(x.notes), x.no


def test_lines_are_joined():
    assert lb.joined(["die Schutz-", "wehr der Kram- ", "und Jahrmärkte ‹Frau-›", "‹münster› in Nieder-", "Österreich"]) == \
        "die Schutzwehr der Kram- und Jahrmärkte ‹Fraumünster› in Nieder-Österreich"
    assert lb.running([(5, "für Uri 80,000"), (5, "„ ‹Tessin› 200,000"), (5, "Dies gilt")], breaks=True) == "für Uri 80,000\x03„ ‹Tessin› 200,000\x03Dies gilt"
    assert lb.running([(5, "eid-"), (6, "genössisch ist")], breaks=True) == "eidgenössisch \x016\x02 ist"


def test_signs():
    assert lb.balance("zu ‹Uri‹ und ‹Schwiz›") == "zu ‹Uri› und ‹Schwiz›"
    assert lb.tidy("um ^{1}/_{2} neun, 14^{1}/2") == "um ½ neun, 14½"
    assert lb.tidy("Jm Namen, Jch, Jahr, Jr. Gn. . . . und") == "Im Namen, Ich, Jahr, Jr. Gn… und"


def test_kinds_of_text(ps):
    info = lb.describe(ps)
    kinds = {n: [(s["name"], s["form"]) for s in info[n] if s["form"]] for n in (1, 21, 42, 131, 198)}
    assert kinds == {1: [("", "ue")], 21: [("", "mod")], 42: [("a", "mod"), ("b", "mod"), ("c", "mod"), ("d", "alt")], 131: [("", "alt")], 198: [("", "zeit")]}
    assert all(lb.forms(info[x.no]) for x in ps)


def test_site(tmp_path):
    for f in ("index.html", "rechte.html"):
        (tmp_path / f).write_text("<main>Werke</main>")
    (tmp_path / "sitemap.xml").write_text("<urlset></urlset>")
    lb.build(tmp_path)
    once = {f: (tmp_path / f).read_text() for f in ("index.html", "rechte.html", "sitemap.xml")}
    lb.build(tmp_path)
    assert once == {f: (tmp_path / f).read_text() for f in once}
    out = tmp_path / "lesebuch"
    minidom.parse(str(out / "oechsli_1918.xml"))
    links = {r["url"] for r in lb.rows("lesebuch_links.tsv")}
    shown = set()
    for n in range(1, 242):
        s = (out / f"{n}.html").read_text()
        s = s[s.index("<article>"):s.index("</article>")]
        ids = re.findall(r' id="([^"]+)"', s)
        assert len(ids) == len(set(ids)), n
        assert set(re.findall(r'href="#([^"]+)"', s)) <= set(ids), n
        assert not re.search(r"[\x01-\x03‹›¶^{]", s), n
        shown |= set(re.findall(r'class="orig" href="([^"]+)"', s))
    assert shown == links
