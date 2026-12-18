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
