from smr.pieces import (
    NR_DOUBLE,
    Block,
    candidates,
    date_part,
    implied,
    piece,
    split_archive,
    split_tail_archive,
    steady,
    track,
    year_tag,
)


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


def test_double_numbers_of_the_supplements():
    assert NR_DOUBLE.sub(r"\1.", "Jahr 708.\nNr. 2815 oder Nr. 2^a.") == "2815."
    assert NR_DOUBLE.sub(r"\1.", "724-800.\n2816 oder 7*.") == "724-800.\n2816."
    m = NR_DOUBLE.search("2836 oder 990^{b}.")
    assert (m[1], m[2], m[3]) == ("2836", "990", "b")
    assert not NR_DOUBLE.search("Adelbero im Jahr 1113 (Urkreg. Nr. 2861 oder 1577^{a})")


def test_year_tag():
    assert year_tag("⟦nr:726⟧ Apr. 2. Pavia.") == "726. Apr. 2. Pavia."
    assert year_tag("⟦nr:1193⟧ 1193. An einem Dienstag") == "1193. An einem Dienstag"
    assert year_tag("⟦nr:924⟧-931. (Zürich.)") == "924-931. (Zürich.)"
    assert year_tag("⟦nr:817⟧? — Kaiser") == "817? — Kaiser"
    assert year_tag("941. Aug. 8 bis ⟦nr:942⟧ Aug. 8.") == "941. Aug. 8 bis 942. Aug. 8."


def test_date_part_brackets_and_ranges():
    assert date_part("887. (Febr. — Mai 30.). Villa Weiblingen. — Kaiser Karl stellt")[1] == "Kaiser Karl stellt"
    assert date_part("1152. März 9. — Juni 1. - König Friedrich (I) und") == ("1152. März 9. — Juni 1.", "König Friedrich (I) und")
    assert date_part("845. April 20. Steinach. (sub Udalricho comite.)")[0].endswith("comite.)")


def test_split_archive():
    assert split_archive("St. Gallen, Stiftsarch. (II, 149). - Cod. Tradd. 197.") == ("St. Gallen, Stiftsarch. (II, 149).", "Cod. Tradd. 197.")
    assert split_archive("— Cod. Tradd. 2. Neug. 1, 9.") == ("", "Cod. Tradd. 2. Neug. 1, 9.")
    assert split_archive("—. Herrgott, Geneal. 2, 157.") == ("", "Herrgott, Geneal. 2, 157.")
    assert split_archive("Lausanne, Staatsarch. —") == ("Lausanne, Staatsarch.", "")
    assert split_archive("Lucern, Staatsarch. (aus dem 12. — 13. Jahrh.). — Gfrd. 1, 5.")[1] == "Gfrd. 1, 5."


def test_dating_formula_over_two_blocks():
    span = _page([("HEADING", "2848."), ("DATE", "980 (979). März 1. (Datauit die sabbati kal. Marciis. Anno XLI"),
                  ("TEXT", "regnante dumno nostro Chunrado rege.) — Baldulf vertauscht und\ngibt ein Feld."),
                  ("ARCHIVE", "Lausanne, Staatsarch. —")])
    r = piece("hidber", "2848", span, {}, "V")
    assert r["regest"] == "Baldulf vertauscht und gibt ein Feld." and r["archive"] == "Lausanne, Staatsarch."


def test_steady_page_numbers():
    read = {718: 479, 719: 480, 720: 481, 721: 482, 722: 184, 723: 484, 724: None, 725: 486}
    assert steady(read) == {p: p - 239 for p in read}
    assert steady({1: 5, 2: 9}) == {1: 5, 2: 9}
