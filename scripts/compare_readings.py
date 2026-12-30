"""How the new reading of a volume differs from the one it replaced (pages.db: `replaced` against `pages`): words changed, and lines one of them left out.

    python scripts/compare_readings.py JUSTINGER [--min 6]
"""
import argparse
import difflib
import re
import sqlite3
import unicodedata

from smr import config


def words(text: str) -> list[str]:
    text = re.sub(r"^\[[A-Z]+\]\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"⟦[^⟧]*⟧|¶|\^\{[^}]*\}", " ", text)
    text = re.sub(r"-\s*\n\s*(?=[a-zäöüß])", "", text)
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("volume")
    ap.add_argument("--min", type=int, default=6, help="a gap is a run of so many words that only one reading has")
    ap.add_argument("--show", type=int, default=12)
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{config.DB_PATH}?mode=ro", uri=True)
    n = changed = 0
    lost, extra = [], []
    for page, old, new in con.execute("SELECT p.page, r.text, p.text FROM pages p JOIN replaced r USING (volume, page) WHERE volume=? ORDER BY page", (a.volume,)):
        x, y = words(old or ""), words(new or "")
        n += len(y)
        for op, i, j, k, m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            if (m - k) - (j - i) >= a.min:
                lost.append((page, m - k - (j - i), " ".join(y[k:m])[:90]))
            elif (j - i) - (m - k) >= a.min:
                extra.append((page, j - i - (m - k), " ".join(x[i:j])[:90]))
            else:
                changed += max(j - i, m - k)
    print(f"{a.volume}: {n} words; {changed} read differently ({changed / max(n, 1):.1%})")
    for name, g in (("only in the new reading", lost), ("only in the old reading", extra)):
        print(f"  {name}: {len(g)} gaps on {len({x[0] for x in g})} pages, {sum(x[1] for x in g)} words")
        for x in sorted(g, key=lambda x: -x[1])[:a.show]:
            print("   ", *x)


if __name__ == "__main__":
    main()
