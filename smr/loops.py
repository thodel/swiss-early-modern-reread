"""OCR loops: pages on which the model went on writing what it had already written. Copied from ssrq_print/loops.py (rules and
thresholds measured there on 81 868 pages); only the check, without the audit commands. See ssrq_print#60."""
from __future__ import annotations

import re
import unicodedata

LINENO = re.compile(r"⟦\d+⟧")
LABEL = re.compile(r"^\[[A-Z]+\]$")
INDEX = re.compile(r"^\[INDEX\]\s*$", re.MULTILINE)
# a leading counter or note mark: '12.', '[12.]', 'a)', 'ab', '^{a}', '^3', '–'
LEAD = re.compile(r"^\s*(?:\^\{?\w{1,3}\}?|[a-z]{1,2}\)?(?=\s)|\[?\d+[a-z]?\]?[.)]?|[–—-])(?:\s+|$)")
WS = re.compile(r"\s+")
COUNT = re.compile(r"^\s*\(?(\d{1,4})[.)]?\s*$")
LEADERS = re.compile(r"(?:\.[ \t]*){150,}")
ELLIPSES = re.compile(r"(?:…[ \t]*){10,}")
_DOTS = re.compile(r"(?:\.\s*){5,}")
_WORD = re.compile(r"[^\W\d_]{3,}")
ECHO = ("one entry per line", "running head and page number", "the editor's summary of a document",
        "Transcribe EXACTLY", "text-critical notes keyed", "If unsure between SOURCE")
_REPEAT = re.compile(r"(.{1,12}?)(?:\s*\1){25,}", re.DOTALL)

BLOCK_MINLEN = 30   # a 'long' line, after normalising
BLOCK_HITS = 4      # equal long lines in the run
BLOCK_SHARE = 0.75  # of the long lines in the run
BLOCK_TWICE = 8     # a block this long counts when read twice
BLOCK_GAP = 1       # differing lines tolerated in a row inside a run
SHORT_HITS = 20
SHORT_MAX_K = 6
SHORT_MINLEN = 4
COUNT_RUN = 200
BARE_RUN = 400
BARE_MAXLEN = 10
CAP_LINES = 2.5
CAP_CHARS = 1.4
CAP_MIN_PAGES = 50  # below that a volume has no capacity of its own


def norm(line: str) -> str:
    line = LINENO.sub(" ", line).strip()
    line = LEAD.sub("", line)
    return WS.sub(" ", unicodedata.normalize("NFC", line).lower()).strip()


def body_lines(text: str | None) -> list[str]:
    return [ln for ln in (text or "").splitlines() if ln.strip() and not LABEL.match(ln.strip())]


def block_loop(lines: list[str], similar=None) -> tuple | None:
    """(period, equal long lines, copies, first line) of the strongest repeated block, or None.
    `similar(a, b)` replaces word-for-word equality (the tests switch it off to see the check fail)."""
    eq = similar or str.__eq__
    L = [norm(x) for x in lines]
    long_ = [len(x) >= BLOCK_MINLEN for x in L]
    n = len(L)
    best = None
    for k in range(1, n // 3 + 1):
        s0 = None
        bh = bs = bstart = hits = miss = 0
        for j in range(n - k):
            if eq(L[j], L[j + k]):
                if s0 is None:
                    s0, hits = j, 0
                if long_[j]:
                    hits += 1
                miss, last = 0, j
                if hits > bh:
                    bh, bs, bstart = hits, last - s0 + 1, s0
            elif s0 is not None:
                miss += 1
                if miss > BLOCK_GAP:
                    s0 = None
        if bh >= BLOCK_HITS and (1 + bs / k >= 3 or bh >= BLOCK_TWICE):
            nl = sum(long_[bstart:bstart + bs])
            if nl and bh / nl >= BLOCK_SHARE and (best is None or bh > best[1]):
                best = (k, bh, round(1 + bs / k, 1), bstart)
    return best


def short_loop(lines: list[str]) -> tuple | None:
    """(period, run, first line) of a short pattern repeated in a row, or None. Lines too short after normalising
    (bare numbers, '[f]') neither count nor break the run."""
    L = [norm(x) for x in lines]
    n = len(L)
    best = None
    for k in range(1, SHORT_MAX_K + 1):
        run = start = 0
        for j in range(n - k):
            if L[j] == L[j + k]:
                if len(L[j]) < SHORT_MINLEN:
                    continue
                if run == 0:
                    start = j
                run += 1
                if run >= SHORT_HITS and (best is None or run > best[1]):
                    best = (k, run, start)
            else:
                run = 0
    return best


def counting(lines: list[str]) -> tuple | None:
    """(first, last, line index of first) of a run of bare numbers counting up by one, at least COUNT_RUN long,
    or None."""
    prev = first = None
    run = start = 0
    best = None
    for i, ln in enumerate(lines):
        m = COUNT.match(LINENO.sub("", ln))
        if m and prev is not None and int(m.group(1)) == prev + 1:
            run += 1
            if run >= COUNT_RUN and (best is None or run > best[1] - best[0]):
                best = (first, int(m.group(1)), start)
        elif m:
            run, first, start = 0, int(m.group(1)), i
        else:
            run = 0
        prev = int(m.group(1)) if m else None
    return best


def bare_run(lines: list[str]) -> tuple | None:
    """(run, line index of first) of the longest run of at least BARE_RUN lines without a word, or None."""
    run = start = 0
    best = None
    for i, ln in enumerate(lines):
        x = ln.strip()
        if len(x) <= BARE_MAXLEN and not _WORD.search(x):
            if run == 0:
                start = i
            run += 1
            if run >= BARE_RUN and (best is None or run > best[0]):
                best = (run, start)
        else:
            run = 0
    return best


# what the prompt says after each block label: a line that repeats one is the prompt, not the page
LABEL_TEXT = ("running head and page number", "document number, title, date line of a document",
              "the editor's summary of a document", "the edited historical text itself",
              "text-critical notes keyed by letters", "factual notes keyed by numbers",
              "transmission and description: Original/Abschrift/Druck",
              "Original/Abschrift/Druck/Siegel/Dorsualnotiz/Literatur, archive signatures",
              "register/index/glossary entries", "title pages, tables of contents, introductions, bibliography")


def echo_at(text: str) -> int:
    """Where the prompt begins in the text: the start of the first line holding a piece of it, -1 if none."""
    pos = 0
    for ln in text.splitlines(keepends=True):
        if any(x in ln for x in ECHO) or any(x.lower() in ln.lower() for x in LABEL_TEXT):
            return pos
        pos += len(ln)
    return -1


def char_repeat(text: str) -> bool:
    return bool(_REPEAT.search(_DOTS.sub(" … ", text)[-2000:]))


def reasons(text: str | None, cap: tuple[float, float] | None = None, similar=None) -> list[str]:
    """Every rule the page breaks, as short labels with the evidence; [] for a clean page.
    `cap`: (lines, characters) at the volume's 95th percentile, from volume_caps()."""
    if not text:
        return []
    lines = body_lines(text)
    out = []
    if b := block_loop(lines, similar):
        out.append(f"block k={b[0]} ×{b[2]} from line {b[3] + 1}: {lines[b[3]][:60]}")
    if s := short_loop(lines):
        out.append(f"short k={s[0]} ×{s[1]} from line {s[2] + 1}: {lines[s[2]][:60]}")
    if c := counting(lines):
        out.append(f"counting {c[0]}–{c[1]}")
    if r := bare_run(lines):
        out.append(f"bare ×{r[0]} from line {r[1] + 1}")
    if echo_at(text) >= 0:
        out.append("echo")
    if LEADERS.search(text):
        out.append("leaders")
    if char_repeat(text):
        out.append("repeat")
    if cap and not INDEX.search(text) and len(lines) > CAP_LINES * cap[0] and len(text) > CAP_CHARS * cap[1]:
        out.append(f"capacity {len(lines)} lines / {len(text)} chars (p95 {cap[0]:.0f} / {cap[1]:.0f})")
    return out


# an empty note mark, alone or behind its section label: 'a)', 'Y)', '12)', '[NOTES] 1)'
