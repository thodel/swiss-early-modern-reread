from smr import ocr


def test_prompt_per_work():
    v, p = ocr.prompt_for("tschudi")
    assert v == "smr-v1" and "Fraktur" in p and "Chronicon Helveticum" in p and "German, Latin" in p
    assert "^{1}" in p  # braces survive str.format


def test_classify():
    assert ocr.classify("[BLANK]", "stop") == ("", "ok")
    assert ocr.classify("[TEXT]\nabc", "length")[1] == "truncated"
    assert ocr.classify("[TEXT]\nUrkunde", "stop") == ("[TEXT]\nUrkunde", "ok")


def test_every_work_has_inventory_and_profile():
    ws = ocr.works()
    inv = {r["work"] for r in ocr.inventory()}
    assert inv <= set(ws)
    assert all(w["profil"] in ocr.LAYOUT and w["schrift"] in ocr.TYPE for w in ws.values())


def test_prompt_v2_fraktur_and_columns():
    from smr.ocr import prompt_for
    v1 = prompt_for("tschudi", "smr-v1")[1]
    v, t = prompt_for("tschudi", "smr-v2", "left")
    assert v == "smr-v2" and t != v1
    assert "Capital I and J" in t and '"Jren" is not "Ihren"' in t
    assert "left column" in t and "Two-column pages" not in t
    assert "Never write more than three dots" in t
    anti = prompt_for("hidber", "smr-v2")[1]
    assert "Capital I and J" not in anti and "Never write more than three dots" in anti


def test_split_columns():
    import io

    from PIL import Image, ImageDraw

    from smr.ocr import split_columns
    im = Image.new("L", (1000, 1400), 255)
    d = ImageDraw.Draw(im)
    for y in range(100, 1300, 30):                       # two text columns with a gutter at 480-520
        d.rectangle((60, y, 470, y + 12), fill=0)
        d.rectangle((530, y, 940, y + 12), fill=0)
    buf = io.BytesIO()
    im.save(buf, "JPEG")
    assert len(split_columns(buf.getvalue())) == 2
    one = Image.new("L", (1000, 1400), 255)
    d = ImageDraw.Draw(one)
    for y in range(100, 1300, 30):
        d.rectangle((60, y, 940, y + 12), fill=0)
    buf = io.BytesIO()
    one.save(buf, "JPEG")
    assert len(split_columns(buf.getvalue())) == 1
