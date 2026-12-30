"""Two readings of the same Anshelm pages: how many words differ, split into signs above vowels, spelling, and words only one of them has.

    python scripts/anshelm_compare.py A.jsonl B.jsonl [--list FILE.tsv]
"""
import argparse
import collections
import difflib
import json
import re
import unicodedata


def load(f):
    return {r["page"]: r for r in map(json.loads, open(f, encoding="utf-8"))}


def words(text: str) -> list[tuple[str, int]]:
    """(word, printed line it begins in); labels, line numbers, margins and note signs left out, broken words joined."""
    out, carry = [], None
    for n, ln in enumerate(x for x in text.splitlines() if x.strip() and not re.fullmatch(r"\[[A-Z]+\]", x.strip())):
        ln = re.sub(r"⟦[^⟧]*⟧|¶|\^\{[^}]*\}", " ", unicodedata.normalize("NFC", re.sub(r"^\[[A-Z]+\]\s*", "", ln))).strip()
        w = re.findall(r"[\w\u0300-\u036f]+|-$", ln)
        if carry and w and w[0][:1].islower():
            out[-1] = (out[-1][0] + w.pop(0), out[-1][1])
        carry = bool(w) and w[-1] == "-"
        out += [(x, n) for x in w if x != "-"]
    return out


def bare(w: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", w) if not unicodedata.combining(c))


def compare(a: dict, b: dict):
    n, kinds, rows = 0, collections.Counter(), []
    for p in sorted(set(a) & set(b)):
        x, y = words(a[p]["text"]), words(b[p]["text"])
        n += len(x)
        for op, i, j, k, m in difflib.SequenceMatcher(None, [bare(w) for w, _ in x], [bare(w) for w, _ in y], autojunk=False).get_opcodes():
            if op == "equal":
                for (u, ln), (v, _) in zip(x[i:j], y[k:m], strict=True):
                    if u != v:
                        kinds["sign"] += 1
                        rows.append((p, ln, "sign", u, v))
            else:
                u, v = " ".join(w for w, _ in x[i:j]), " ".join(w for w, _ in y[k:m])
                kind = "spacing" if u.replace(" ", "") == v.replace(" ", "") else "missing" if abs((j - i) - (m - k)) > 2 else "letters"
                kinds[kind] += max(j - i, m - k)
                rows.append((p, x[min(i, len(x) - 1)][1] if x else 0, kind, u, v))
    return n, kinds, rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--list")
    ap.add_argument("--show", type=int, default=25)
    o = ap.parse_args()
    a, b = load(o.a), load(o.b)
    n, kinds, rows = compare(a, b)
    print(f"{len(set(a) & set(b))} pages, {n} words, differing: " + ", ".join(f"{k} {v} ({v / n:.2%})" for k, v in kinds.most_common()))
    for name, d in ((o.a, a), (o.b, b)):
        t = "".join(unicodedata.normalize("NFC", r["text"]) for r in d.values())
        print(f"  {name.rsplit('/', 1)[-1]}: {sum(r['usd'] for r in d.values()) / len(d):.4f} USD/page, output {sum(r['usage']['output_tokens'] for r in d.values()) / len(d):.0f} tokens, "
              f"{sum(r['s'] for r in d.values()) / len(d):.0f} s, " + " ".join(f"{s} {t.count(s)}" for s in ("ů", "uͤ", "ü", "aͤ", "å", "ä", "oͤ", "ö", "ô")))
    for r in [r for r in rows if r[2] != "sign"][:o.show]:
        print("   ", *r, sep=" | ")
    if o.list:
        with open(o.list, "w", encoding="utf-8") as f:
            f.writelines("\t".join(map(str, r)) + "\n" for r in rows)


if __name__ == "__main__":
    main()
