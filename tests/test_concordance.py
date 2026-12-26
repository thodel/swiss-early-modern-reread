from smr import concordance as c


def test_table_is_consistent():
    rows = c.load()
    nrs = [r["nr"] for r in rows]
    assert len(nrs) == len(set(nrs))
    assert [r["printed"] for r in rows if r["printed"] != r["nr"]] == ["233"]
    keys = [(int(n.rstrip("a")), n) for n in nrs]
    assert len(rows) > 900 and min(keys)[0] == 1 and max(keys)[0] == 2850
    t = c.by_nr(rows)
    assert (t["39"]["wartmann"], t["39"]["neugart"]) == ("25; Anh. 1", "25")
    assert (t["75"]["wartmann"], t["75"]["neugart"]) == ("", "50")
    assert t["1136"]["neugart"] == "780; 782"


def test_citations_as_printed_and_misread():
    assert c.cites_neugart("Cod. Tradd. 123. Neng. 1, 150.") and c.cites_neugart("Herrgott, Gen. 2, 90. Neu- gart, 1, 637.")
    assert not c.cites_neugart("Neugart, Episcop. Constant. I, 2. p. 602.")
    assert c.WARTMANN_PAGE.search("Urkdbch. d. A. St. Gallen 1, 60.")[1] == "60"
    assert c.WARTMANN_PAGE.search("Urkdbch. der Abtei St, Gallen 1, 113.")[1] == "113"
    assert c.WARTMANN_PAGE.search("Urkbch. d. Abt. St. Gallen 1, 224.")[1] == "224"
    assert c.WARTMANN.search("Urkdbch. d. Abtei St. Gallen 2.")
    assert c.WARTMANN_PAGE.search("Urkdbch. d. Abtei St. Gallen. 1, 49.")[1] == "49"
    assert c.WARTMANN.search("Urkdbch. d. Abtei St. Gallen, Anhang.")
    assert not c.WARTMANN.search("verleiht der Abt. St. Gallen, Stiftsarch.")
    assert not c.WARTMANN.search("Wirtbg. Urkdbch. 1, 152.")


def test_outliers_and_compare():
    pairs = [(n, 10 * n, str(n)) for n in range(1, 8)]
    assert c.outliers(pairs) == []
    pairs[3] = (4, 99, "4")
    assert (4, 99, "4") in c.outliers(pairs)
    rows = [{"nr": "1", "wartmann": "1", "neugart": "", "note": ""}, {"nr": "9", "wartmann": "", "neugart": "3", "note": ""}]
    res = c.compare(rows, [{"nr": "1", "prints": "Neugart 1, 5."}])
    assert res["neugart"]["only_piece"] == ["1"] and res["wartmann"]["only_table"] == ["1"] and res["no_piece"] == ["9"]


def test_check_text_counts_numbers():
    rows = [{"canvas": "81", "printed": "90", "wartmann": "68", "neugart": "51"}]
    assert c.check_text(rows, {81: "[HEADER]\nLXXVI\n\n[INDEX]\n90 | 68 | 51"}) == []
    assert c.check_text(rows, {81: "[INDEX]\n90 | 68 | 57"}) != []


def test_numbers_for_a_piece():
    t = c.by_nr(c.load())
    assert c.numbers(t["39"]) == {"wartmann": ["25", "Anh. 1"], "neugart": ["25"]}
    assert c.numbers(t["831"])["wartmann"] == ["667"] and "668" in c.numbers(t["831"])["note"]
    assert c.numbers(t["2756"]) == {} and c.numbers(None) == {}
