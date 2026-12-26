import io

from PIL import Image, ImageDraw

from smr import iiif
from smr.ocr import BLANK_INK, ink_score
from smr.pagemap import role_of, structure_roles


def test_role_of():
    assert role_of("Vorderdeckel") == "cover" and role_of("Rückdeckel") == "cover"
    assert role_of("Titelblatt") == "title"
    assert role_of("Register") == "register" and role_of("Orts- und Personenregister.") == "register"
    assert role_of("Inhaltsverzeichnis") == "contents" and role_of("Table of Contents") == "contents"
    assert role_of("Vorwort des Bearbeiters.") == "front" and role_of("[Avant-propos]") == "front"
    assert role_of("Nachträge zum ersten und zweiten Bande des schweizerischen Urkundenregisters.") is None
    assert role_of("Nachträge und Berichtigungen") == "front"
    assert role_of("1521.") is None and role_of("Erster Theil, von Anno M bis A. MCCCCXV.") is None


def test_structure_roles_smallest_range_wins():
    pages = [iiif.Page(str(i), 10, 10, "s", f"c{i}") for i in range(6)]
    man = {"structures": [
        {"label": "Table of Contents", "viewingHint": "top", "ranges": ["a", "b"]},
        {"label": "Erster Theil", "canvases": [f"c{i}" for i in range(6)]},
        {"label": "Vorderdeckel", "canvases": ["c0", "c1"]},
        {"label": "Register", "canvases": ["c5"]},
    ]}
    r = structure_roles(man, pages)
    assert r == {0: ("cover", "Vorderdeckel"), 1: ("cover", "Vorderdeckel"), 5: ("register", "Register")}


def _jpeg(im):
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    return buf.getvalue()


def test_ink_score_blank_and_text():
    blank = Image.new("L", (800, 1200), 235)
    text = blank.copy()
    d = ImageDraw.Draw(text)
    for y in range(120, 1080, 28):
        for x in range(100, 700, 22):
            d.rectangle((x, y, x + 12, y + 14), fill=20)
    assert ink_score(_jpeg(blank)) < BLANK_INK < ink_score(_jpeg(text))
