"""The reading by Claude goes into pages.db; the one it replaces is kept."""
import sqlite3

import pytest

from smr import adopt


@pytest.fixture
def con():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE pages (volume, page, model, prompt, variant, status, text, finish, error, updated)")
    c.executemany("INSERT INTO pages VALUES ('V',?,'qwen','p','v','ok',?,NULL,NULL,'x')", [(1, "alt"), (2, "alt 2"), (3, "alt 3")])
    return c


def row(page, text, stop="end_turn"):
    return {"page": page, "text": text, "model": "sonnet", "prompt": "h1", "stop": stop}


def test_labels_and_blank_pages():
    assert adopt.clean("[TEXT] Do man zalt  \n\n\n\n[NOTES]\n1. T.") == ("[TEXT]\nDo man zalt\n\n[NOTES]\n1. T.", "ok")
    assert adopt.clean("[OTHER]\n[BLANK]") == ("[BLANK]", "blank") == adopt.clean("")


def test_the_old_reading_is_kept_once(con):
    assert adopt.adopt(con, "V", [row(1, "neu"), row(2, "[BLANK]")]) == {"ok": 1, "blank": 1, "truncated": 0}
    adopt.adopt(con, "V", [row(1, "neuer")])
    assert con.execute("SELECT page, text FROM replaced ORDER BY page").fetchall() == [(1, "alt"), (2, "alt 2")]
    assert con.execute("SELECT text, model, status FROM pages WHERE page=1").fetchone() == ("neuer", "sonnet", "ok")


def test_a_cut_off_page_is_marked(con):
    adopt.adopt(con, "V", [row(3, "halb", stop="max_tokens")])
    assert con.execute("SELECT status FROM pages WHERE page=3").fetchone() == ("truncated",)


def test_an_unknown_page_stops_the_run(con):
    with pytest.raises(SystemExit):
        adopt.adopt(con, "V", [row(9, "x")])
