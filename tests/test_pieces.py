from smr.pieces import Block, candidates, date_part, implied, split_tail_archive, track


def test_date_part_dashes_and_year_tag():
    assert date_part("877. März 18. Cham. — Aebtissin Bertha schenkt") == ("877. März 18. Cham.", "Aebtissin Bertha schenkt")
    assert date_part("800. Egringen. - Wolfpot überträgt") == ("800. Egringen.", "Wolfpot überträgt")
    assert date_part("⟦nr:726⟧ Apr. 2. Pavia.")[0] == "726. Apr. 2. Pavia."


def test_tail_archive_keeps_st_gallen():
    r, a, p = split_tail_archive("Salvianus schenkt an Folquin ein Feld zu Valors. St. Gallen, Stiftsarch. — Cod. Tradd. 148.")
    assert r.endswith("zu Valors.") and a == "St. Gallen, Stiftsarch." and p == "Cod. Tradd. 148."


def _page(blocks, page=1):
    return [Block(page, i, lab, body) for i, (lab, body) in enumerate(blocks)]


def test_candidates_year_heading_and_number_in_date_block():
    bl = _page([("HEADER", "48"), ("HEADING", "877."), ("TEXT", "des Fraumünsters zu Zürich"),
                ("HEADING", "802.\n203."), ("TEXT", "802. Juni 22. Zarten. — Waltger"), ("ARCHIVE", "St. Gallen"),
                ("DATE", "262.\n⟦nr:815⟧ Dec. 14. Aachen. — Kaiser"), ("ARCHIVE", "Strassburg")])
    assert [c.n for _, c in candidates(bl, "V")] == [203, 262]


def test_track_window_and_restart():
    from smr.pieces import Cand
    cs = [(i, Cand(1, i, n, "", str(n))) for i, n in enumerate([1, 2, 877, 3, 40, 41, 42, 43])]
    acc, rej = track(cs)
    assert [c.n for _, c in acc] == [1, 2, 3, 40, 41, 42, 43] and [c.n for _, c in rej] == [877]


def test_implied_fills_a_left_out_number():
    from smr.pieces import Cand
    bl = _page([("HEADING", "10."), ("DATE", "900. Mai 1."), ("ARCHIVE", "A"),
                ("DATE", "900. Mai 2."), ("ARCHIVE", "B"), ("HEADING", "12."), ("DATE", "900. Mai 3.")])
    acc = [(0, Cand(1, 0, 10, "", "10.")), (5, Cand(1, 5, 12, "", "12."))]
    assert [c.n for _, c in implied(bl, acc, set())] == [10, 11, 12]


def test_date_part_year_ranges_and_missing_dash():
    assert date_part("996—1017. Febr. 27. — Erzbischof Burcard")[0] == "996—1017. Febr. 27."
    assert date_part("720 - 737. Jul. 19. Kloster St. Gallen. — Aloin schenkt")[0] == "720 - 737. Jul. 19. Kloster St. Gallen."
    assert date_part("1093? Witbert, seine Brüder Warnerius und A., schenken") == ("1093?", "Witbert, seine Brüder Warnerius und A., schenken")
    assert date_part("1041. Mai 1. Speier.")[1] == ""


def test_candidates_number_in_running_head_and_as_date():
    bl = _page([("HEADER", "114\n859.\n576."), ("TEXT", "859. Apr. 4. Kirchen. — Toto"), ("ARCHIVE", "Bremen"),
                ("DATE", "1160."), ("TEXT", "995. Oct. 13. — Otto"), ("HEADING", "438"), ("DATE", "838. Nov. 21.")])
    assert [c.n for _, c in candidates(bl, "V")] == [576, 1160, 438]


def test_misread_anchor_before_its_run():
    from smr.pieces import Cand
    cs = [(i, Cand(1, i, n, "", str(n))) for i, n in enumerate([1319, 1320, 1324, 1322, 1323, 1325])]
    acc, rej = track(cs, 1318)
    assert [c.n for _, c in acc] == [1319, 1320, 1321, 1322, 1323, 1325] and not rej


def test_split_run_on_date_and_regest_without_dash():
    from smr.pieces import split_run_on
    assert split_run_on("835. Febr. 14. Erzbischof Engelbert von Mailand setzt Gaudentius zum Abte ein.")[0] == "835. Febr. 14."
    h, r = split_run_on("1157. In Grangia de Sessales. (Auf dem Pachtgute von Semsales?). G. (Galcherus) von Blonay "
                        "und sein Bruder wiederholen die Schenkung ihres Vaters.")
    assert h.endswith("Semsales?).") and r.startswith("G. (Galcherus)")
    assert split_run_on("1158. ? Uldrich bestätigt ohne allen Rückhalt den Frieden mit dem Kloster.")[1].startswith("Uldrich")


def test_tail_archive_with_abbreviations_and_prints_only():
    r, a, p = split_tail_archive("Kaiser Ludwig bestätigt dessen Rechte und Immunität. Cur, bischöfl. Arch. — Grandidier 2, 199.")
    assert a == "Cur, bischöfl. Arch." and p == "Grandidier 2, 199."
    r, a, p = split_tail_archive("dass der Besitz nach seinem Tode nie zu Lehen gegeben werde. - Cod. Tradd. 276. Urkdbch. 2.")
    assert a == "" and p == "Cod. Tradd. 276. Urkdbch. 2." and r.endswith("werde.")
