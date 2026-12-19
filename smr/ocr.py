"""Stage 1 — page OCR with a vision model on GPUStack, into SQLite (data/pages.db). Port of frb_print.ocr.

One prompt per *profile* (config/works.tsv: urkunden | regesten | chronik | akten), filled with the work's title,
typeface and languages. Same block labels as frb_print, so frb_print's structure and segmentation stages carry over.

  python -m smr.ocr init                      # register all pages of config/inventory.tsv (covers: skip)
  python -m smr.ocr sample --per-work 3       # write config/p1_sample.tsv (pages spread over the body of each volume)
  python -m smr.ocr trial --variant w1600     # P1: read the sample pages into `trials`
  python -m smr.ocr run [--work hidber] [--limit N] [--workers 2]
  python -m smr.ocr status

GPU rules as in ea_print/frb_print: GPUStack has no priorities; SSRQ, phone books and Vernetzte Schweiz come first.
Full runs only through the yield control, never as evaluation load on the production gateway.
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import os
import re
import sqlite3
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import httpx

from . import config, iiif, loops

PROMPT_VERSION = "smr-v1"
COVER = re.compile(r"(?i)einband|deckel|cover|spine|rücken|front ?board|back ?board|vorsatz")

LAYOUT = {
    "urkunden": """It is a charter edition: numbered documents, each with a heading or regest, a date line, the text of
the charter (mostly Latin or Middle High German), the place where the original is kept, and footnotes.""",
    "regesten": """It is a calendar of charters (Regesten): numbered entries, each with a date, a short summary of a
document in the editor's language, and a reference to the archive or a printed edition.""",
    "chronik": """It is an edition of a chronicle: running narrative text with chapter headings, the editor's notes and
sometimes marginal dates or page numbers of the manuscript.""",
    "akten": """It is a collection of records (Akten): numbered documents with a date, a heading, the text of letters,
decrees or minutes, and the editor's notes.""",
}
TYPE = {"antiqua": "It is set in roman (Antiqua) type.",
        "fraktur": "It is set in blackletter (Fraktur) type; Latin passages may be in roman type."}
LANG = {"de": "German", "la": "Latin", "fr": "French", "it": "Italian"}

PROMPT = """You are transcribing one printed page of "{titel}". {layout}
{typeface} The languages on the page may be {langs}.

The picture shows one page, sometimes with a strip of the neighbouring page or the binding: transcribe ONLY the page
that fills the picture.

Transcribe EXACTLY what is printed. Do not modernise, normalise, translate, correct, expand abbreviations or complete anything.
- Keep the printed line breaks: one printed line = one output line. Write a line-end hyphen as "-".
- Keep every diacritic and special letter as printed (u with ring, o with circumflex, ä ö ü, é è ê, ç, ß); write long s as s.
- Line numbers in the margin: at the start of their line as ⟦5⟧, ⟦10⟧ …; marginal dates or folio numbers as ⟦m:…⟧.
- Footnote signs and superscripts: ^{{1}}, ^{{*}}, ^{{a}}.
- Bold, italic and letter-spaced text: plain text.
- Dot leaders: one single " … ".
- A page without any printed text: output exactly [BLANK].

Split the page into blocks separated by one empty line. Start every block with exactly one label line:
[HEADER]   running head: page number, year or section title
[HEADING]  number and heading of a document or entry, or a chapter heading
[DATE]     the date line of a document or entry; if a document number stands in it, put it first as ⟦nr:185⟧
[ARCHIVE]  where the document is preserved or printed ("Original im Staatsarchiv …", "Abschrift …", "Gedruckt bei …")
[TEXT]     the text of the document, the regest, or the chronicle text
[REMARK]   short editor's remarks between text and notes (seals, endorsements)
[NOTES]    footnotes at the foot of the page
[INDEX]    register entries: one entry per line, sub-entries indented by two spaces per level, references as printed
[OTHER]    title pages, prefaces, tables of contents, anything else
Two-column pages: transcribe the whole left column first, then the whole right column.

Transcribe every printed line exactly once, top to bottom. Never repeat a block, never add text that is not printed.
Output only the labelled transcription."""

# smr-v2 (P1, 19.12.2026): blackletter letter forms, old spelling, marginalia, runs of dots; column pictures.
FRAKTUR_V2 = """Blackletter (Fraktur) needs care. Tell apart the letters that look alike: long s (ſ) and f (f has a
crossbar through the stem), k and f, R and K, M and W, B and V, h and b, n and u, r and x, c and e. Capital I and J are
one letter in Fraktur: write J where the print has it ("Jr", "Jren", "Jnen"). A small e above a vowel is the umlaut:
write ä, ö, ü. Abbreviation ꝛc. stays "ꝛc."."""
OLD_SPELLING_V2 = """The spelling is old and inconsistent; keep it letter by letter: "Jren" is not "Ihren", "Jr" is not
"Ihr", "gabend" is not "gaben", "si" is not "sie", "ouch", "uff", "wurdent", "Statt" stay as printed."""
# Only for chronicles: on register pages (Mohr CD I, p. 361) this rule drove the model into a loop of numbers.
MARGIN_V2 = """- Marginal notes and marginal years (for example "ANNO DOMINI 1443" beside the text): one ⟦m:…⟧ at the start
  of the text line they stand beside, the note's words joined by spaces; never as [HEADER] or [HEADING].
"""
RULES_V2 = """- Runs of dots or spaced points of any length (leaders, gaps in a seal legend, omissions): one single " … ".
  Never write more than three dots in a row."""
COLUMN_V2 = """The picture shows the {which} column of a two-column page (with a strip of the margin or the other
column): transcribe ONLY that column, top to bottom; marginal notes beside it belong to it."""

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
  volume TEXT NOT NULL, page INTEGER NOT NULL, work TEXT,
  status TEXT NOT NULL DEFAULT 'pending',               -- pending | ok | blank | truncated | empty | error | skip | hold
  text TEXT, model TEXT, prompt TEXT, variant TEXT, finish TEXT,
  prompt_tokens INTEGER, completion_tokens INTEGER, seconds REAL,
  error TEXT, attempts INTEGER NOT NULL DEFAULT 0, updated TEXT,
  PRIMARY KEY (volume, page)
);
CREATE INDEX IF NOT EXISTS pages_status ON pages(status);
CREATE TABLE IF NOT EXISTS trials (
  volume TEXT NOT NULL, page INTEGER NOT NULL, variant TEXT NOT NULL, model TEXT NOT NULL,
  status TEXT, text TEXT, prompt TEXT, finish TEXT, img_w INTEGER, img_h INTEGER,
  prompt_tokens INTEGER, completion_tokens INTEGER, seconds REAL, error TEXT, updated TEXT,
  PRIMARY KEY (volume, page, variant, model)
);
"""

_lock = threading.Lock()
_pages: dict[str, list[iiif.Page]] = {}


def _tsv(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def works() -> dict[str, dict]:
    return {w["work"]: w for w in _tsv(config.WORKS_TSV)}


def inventory() -> list[dict]:
    return _tsv(config.INVENTORY_TSV)


def prompt_for(work: str, version: str = PROMPT_VERSION, column: str | None = None) -> tuple[str, str]:
    w = works()[work]
    langs = ", ".join(LANG.get(x, x) for x in w["sprachen"].split(","))
    text = PROMPT.format(titel=w["titel"], layout=" ".join(LAYOUT[w["profil"]].split()),
                         typeface=TYPE[w["schrift"]], langs=langs)
    if version == "smr-v1":
        return version, text
    if version != "smr-v2":
        raise ValueError(version)
    if w["schrift"] == "fraktur":
        text = text.replace(TYPE["fraktur"], TYPE["fraktur"] + " " + FRAKTUR_V2)
        text = text.replace("expand abbreviations or complete anything.",
                            "expand abbreviations or complete anything. " + OLD_SPELLING_V2)
    text = text.replace('- Dot leaders: one single " … ".\n',
                        (MARGIN_V2 if w["profil"] == "chronik" else "") + RULES_V2 + "\n")
    if column:
        text = text.replace(
            "The picture shows one page, sometimes with a strip of the neighbouring page or the binding: transcribe "
            "ONLY the page\nthat fills the picture.", COLUMN_V2.format(which=column))
        text = text.replace("Two-column pages: transcribe the whole left column first, then the whole right column.\n", "")
    return version, text


def split_columns(img: bytes) -> list[bytes]:
    """Cut a two-column page at its gutter, searched in the middle 16 % of the width; [left, right].
    The gutter is where the ink density (over ~20 px) is lowest; the cut is made only if that density is below half
    the median there, else (single-column pages, prefaces) [img] unchanged. P1: separates Tschudi's two-column pages
    (0.18, 0.40) from its preface (0.74)."""
    import numpy as np
    from PIL import Image
    im = Image.open(io.BytesIO(img))
    a = np.asarray(im, dtype=np.float32)
    h, w = a.shape
    band = a[int(h * .15):int(h * .9)]
    ink = (band < np.percentile(band, 5) + 40).mean(axis=0)
    k = max(5, w // 150)
    dens = np.convolve(ink, np.ones(k) / k, "same")
    lo, hi = int(w * .42), int(w * .58)
    x = lo + int(dens[lo:hi].argmin())
    if dens[x] >= .5 * np.median(dens[lo:hi]):
        return [img]
    pad = int(w * .01)
    out = []
    for box in ((0, 0, min(w, x + pad), h), (max(0, x - pad), 0, w, h)):
        buf = io.BytesIO()
        im.crop(box).save(buf, "JPEG", quality=92)
        out.append(buf.getvalue())
    return out


def pages_of(volume: str) -> list[iiif.Page]:
    with _lock:
        if volume not in _pages:
            row = next(r for r in inventory() if r["volume"] == volume)
            _pages[volume] = iiif.pages(iiif.manifest(row["provider"], row["id"]))
        return _pages[volume]


def page_image(volume: str, page: int, variant: str = "w1600") -> tuple[bytes, str, int, int]:
    """Greyscale JPEG of the page; variant w<N> = N px wide (never wider than the scan)."""
    from PIL import Image
    p = pages_of(volume)[page]
    width = min(int(variant.lstrip("w")), p.width or 10_000)
    im = Image.open(io.BytesIO(iiif.page_jpeg(volume, page, p, width))).convert("L")
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    return buf.getvalue(), "image/jpeg", im.width, im.height


_LEADERS = re.compile(r"(?:\.\s*){5,}")
_REPEAT = re.compile(r"(.{1,12}?)(?:\s*\1){25,}", re.DOTALL)
ECHO = ("Transcribe EXACTLY", "transcribe ONLY the page", "running head: page number")


def classify(text: str, finish: str | None) -> tuple[str, str]:
    text = text.strip()
    if text.endswith("[BLANK]") and not re.search(r"(?m)^\[[A-Z]+\]$", text[:-7]):
        return "", "ok"
    if not text:
        return text, "empty"
    looped = bool(_REPEAT.search(_LEADERS.sub(" … ", text)[-2000:]))
    if finish == "length" or looped or loops.reasons(text) or any(x in text for x in ECHO):
        return text, "truncated"
    return text, "ok"


OUTAGE = (401, 403)
_gate = threading.Lock()


def wait_for_gateway(cl: httpx.Client, poll: float = 60.0, limit: float = 12 * 3600) -> None:
    t0 = time.time()
    with _gate:
        while time.time() - t0 < limit:
            try:
                if cl.get("/models", timeout=20).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            print(f"[{time.strftime('%H:%M:%S')}] gateway unavailable, waiting", flush=True)
            time.sleep(poll)
    raise RuntimeError("gateway unavailable for 12 h")


def ocr_image(cl: httpx.Client, img: bytes, mime: str, prompt: str, model: str = config.OCR_MODEL,
              attempt: int = 0) -> dict:
    body = {"model": model,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(img).decode()}"}},
                {"type": "text", "text": prompt}]}],
            "max_tokens": config.OCR_MAX_TOKENS, "temperature": 0.3 if attempt else 0,
            "chat_template_kwargs": {"enable_thinking": False}}
    t0, tries = time.time(), 0
    while True:
        try:
            r = cl.post("/chat/completions", json=body)
            if r.status_code in OUTAGE:
                wait_for_gateway(cl)
                continue
            if r.status_code < 500:
                break
        except httpx.TransportError:
            if tries == 3:
                raise
        tries += 1
        if tries == 4:
            break
        time.sleep(10 * tries)
    r.raise_for_status()
    d = r.json()
    ch = d["choices"][0]
    msg = ch["message"]
    answer = msg.get("content") or ""
    if not answer.strip() and (msg.get("reasoning") or "").lstrip().startswith("["):
        answer = msg["reasoning"]
    text, status = classify(answer, ch.get("finish_reason"))
    u = d.get("usage") or {}
    return {"status": status, "text": text, "finish": ch.get("finish_reason"), "seconds": round(time.time() - t0, 1),
            "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens")}


def client() -> httpx.Client:
    if not config.GPUSTACK_API_KEY:
        sys.exit("GPUSTACK_API_KEY not set")
    return httpx.Client(base_url=config.GPUSTACK_BASE_URL, timeout=config.HTTP_TIMEOUT,
                        headers={"Authorization": f"Bearer {config.GPUSTACK_API_KEY}"})


def connect(path: Path = config.DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False, timeout=60)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


def cmd_init(con: sqlite3.Connection) -> None:
    n = s = 0
    for v in inventory():
        ps = pages_of(v["volume"])
        rows = [(v["volume"], i, v["work"], "skip" if COVER.search(p.label) else "pending") for i, p in enumerate(ps)]
        con.executemany("INSERT OR IGNORE INTO pages(volume, page, work, status) VALUES (?,?,?,?)", rows)
        n += len(rows)
        s += sum(r[3] == "skip" for r in rows)
    con.commit()
    print(f"registered {n} pages, {s} covers skipped")


def cmd_sample(per_work: int, out: Path) -> None:
    """Pages spread over the middle 80 % of the first volume of each work (title pages and registers excluded)."""
    rows, seen = [], set()
    for v in inventory():
        if v["work"] in seen:
            continue
        seen.add(v["work"])
        n = int(v["pages"])
        for k in range(per_work):
            rows.append({"volume": v["volume"], "page": int(n * (0.1 + 0.8 * (k + 0.5) / per_work)), "why": "body"})
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, ["volume", "page", "why"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} pages -> {out}")


def _work_of(volume: str) -> str:
    return next(r["work"] for r in inventory() if r["volume"] == volume)


def _column_images(v: str, p: int, width: int) -> list[tuple[bytes, int, int]]:
    from PIL import Image
    img, _, _, _ = page_image(v, p, "w10000")
    out = []
    for part in split_columns(img):
        im = Image.open(io.BytesIO(part))
        if im.width > width:
            im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92)
        out.append((buf.getvalue(), im.width, im.height))
    return out


class Yield:
    """SSRQ, the phone books and Vernetzte Schweiz have priority on GPUStack, which has no priorities of its own,
    so this run gives way (as ea_print, 20.11.2026):
      a priority job runs on tei (config/priority.tsv, pgrep -f)  -> SMR_WORKERS_YIELD (1)
      none, 23–7 h                                                -> SMR_WORKERS_NIGHT (4)
      none, by day                                                -> SMR_WORKERS_DAY (2)
    and halves that when its own median latency rises above 1.5× the baseline (the first 20 pages).
    The limit is re-read every 60 s, so it follows the other jobs without a restart."""

    def __init__(self, cap: int):
        self.cap = cap
        self.cond = threading.Condition()
        self.active = 0
        self.lat: list[float] = []
        self.base: float | None = None
        self._limit, self._at, self.reason = 1, 0.0, ""
        pf = config.CONFIG_DIR / "priority.tsv"
        self.patterns = [r for r in csv.DictReader(pf.open(), delimiter="\t")] if pf.exists() else []

    def busy(self) -> list[str]:
        import subprocess
        hits = []
        for r in self.patterns:
            out = subprocess.run(["pgrep", "-f", r["pattern"]], check=False, capture_output=True, text=True).stdout.split()
            if [x for x in out if int(x) != os.getpid()]:
                hits.append(r["project"])
        return sorted(set(hits))

    def limit(self) -> int:
        if time.time() - self._at < 60:
            return self._limit
        busy = self.busy()
        h = time.localtime().tm_hour
        if busy:
            n, why = int(os.environ.get("SMR_WORKERS_YIELD", "1")), "Vorrang: " + ", ".join(busy)
        elif h >= 23 or h < 7:
            n, why = int(os.environ.get("SMR_WORKERS_NIGHT", "4")), "Nacht"
        else:
            n, why = int(os.environ.get("SMR_WORKERS_DAY", "2")), "Tag"
        if self.base and len(self.lat) >= 10:
            med = sorted(self.lat[-20:])[len(self.lat[-20:]) // 2]
            if med > 1.5 * self.base:
                n, why = max(1, n // 2), why + f", Latenz {med:.0f}s > 1.5×{self.base:.0f}s"
        n = min(n, self.cap)
        if (n, why) != (self._limit, self.reason):
            print(f"[{time.strftime('%H:%M:%S')}] Arbeiter {n} ({why})", flush=True)
        self._limit, self._at, self.reason = n, time.time(), why
        return n

    def __enter__(self):
        with self.cond:
            while self.active >= self.limit():
                self.cond.wait(timeout=30)
            self.active += 1

    def __exit__(self, *exc):
        with self.cond:
            self.active -= 1
            self.cond.notify_all()

    def seen(self, seconds: float | None):
        if seconds:
            self.lat.append(seconds)
            if self.base is None and len(self.lat) >= 20:
                self.base = sorted(self.lat)[10]



# P1 decision (PLAN.md §3): Tschudi in columns with smr-v2; every other work whole pages with smr-v1.
RUN_SETTINGS = {"tschudi": ("c1600", "smr-v2")}
BLANK_INK = 0.002   # P2: below this share of edge pixels a page is blank (blank pages <= 0.0007, text >= 0.04)


def ink_score(img: bytes) -> float:
    """Share of strong horizontal edges in the page (200 px wide, margins cut): ~0 blank, >= 0.04 printed text."""
    import numpy as np
    from PIL import Image
    im = Image.open(io.BytesIO(img)).convert("L")
    im = im.resize((200, max(1, round(im.height * 200 / im.width))))
    a = np.asarray(im, dtype=np.float32)
    h, w = a.shape
    a = a[int(h * .06):int(h * .94), int(w * .08):int(w * .92)]
    return float((np.abs(np.diff(a, axis=1)) > 25).mean())


def read_page(cl, v: str, p: int, work: str, variant: str, version: str, model: str = config.OCR_MODEL,
              attempt: int = 0, skip_blank: bool = False) -> dict:
    """Read one page. variant w<N>: whole page N px wide; c<N>: the two columns separately, each <= N px.
    skip_blank: a page without ink (ink_score < BLANK_INK) is returned as status 'blank' without a model call."""
    if variant.startswith("c"):
        cols = _column_images(v, p, int(variant[1:]))
        names = ("left", "right") if len(cols) == 2 else (None,)
        parts = [(img, "image/jpeg", w, h, col) for (img, w, h), col in zip(cols, names)]
    else:
        img, mime, w, h = page_image(v, p, variant)
        parts = [(img, mime, w, h, None)]
    base = {"version": version, "img_w": parts[0][2], "img_h": parts[0][3]}
    if skip_blank:
        ink = max(ink_score(x[0]) for x in parts)
        if ink < BLANK_INK:
            return {**base, "status": "blank", "text": "[BLANK]", "finish": f"ink={ink:.4f}", "prompt_tokens": 0,
                    "completion_tokens": 0, "seconds": 0.0}
    rs = []
    for img, mime, _, _, col in parts:
        _, prompt = prompt_for(work, version, col)
        rs.append(ocr_image(cl, img, mime, prompt, model, attempt=attempt))
    bad = [r["status"] for r in rs if r["status"] != "ok"]
    return {**base, "status": bad[0] if bad else "ok", "text": "\n\n".join(r["text"] or "" for r in rs),
            "finish": ",".join(str(r["finish"]) for r in rs),
            **{k: sum(r[k] or 0 for r in rs) for k in ("prompt_tokens", "completion_tokens", "seconds")}}


def cmd_trial(con, sample: Path, variant: str, model: str, workers: int, version: str = PROMPT_VERSION) -> None:
    """Read the sample pages into `trials`; the row's variant is '<variant>' for smr-v1, else '<variant>+<version>'."""
    key = variant if version == "smr-v1" else f"{variant}+{version}"
    done = {(v, p) for v, p in con.execute("SELECT volume, page FROM trials WHERE variant=? AND status='ok'", (key,))}
    jobs = [(r["volume"], int(r["page"])) for r in _tsv(sample) if (r["volume"], int(r["page"])) not in done]
    print(f"{len(jobs)} pages to read ({len(done)} already ok), {key}", flush=True)
    cl = client()

    def one(v, p):
        try:
            res = read_page(cl, v, p, _work_of(v), variant, version, model)
        except Exception as e:  # noqa: BLE001 - one unreachable image must not stop the sample
            return v, p, f"error: {type(e).__name__}", None
        with _lock:
            con.execute("INSERT OR REPLACE INTO trials VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                        (v, p, key, model, res["status"], res["text"], res["version"], res["finish"], res["img_w"],
                         res["img_h"], res["prompt_tokens"], res["completion_tokens"], round(res["seconds"], 1),
                         None))
            con.commit()
        return v, p, res["status"], round(res["seconds"], 1)

    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(one, v, p) for v, p in jobs]):
            print(*f.result(), flush=True)


def cmd_run(con, work: str | None, limit: int | None, workers: int, variant: str | None = None,
            max_attempts: int = 3, wave: int | None = None) -> None:
    """Read pending pages. Variant and prompt per work from RUN_SETTINGS (default w1600, smr-v1), unless --variant.
    Blank pages are recognised from the image and get status 'blank' without a model call."""
    q = "SELECT volume, page, work, attempts FROM pages WHERE status IN ('pending','error','truncated') AND attempts<?"
    args: list = [max_attempts]
    if work:
        q += " AND work=?"
        args.append(work)
    if wave:
        ws = [k for k, w in works().items() if w["welle"] == str(wave)]
        q += f" AND work IN ({','.join('?' * len(ws))})"
        args += ws
    todo = con.execute(q + " ORDER BY volume, page" + (f" LIMIT {int(limit)}" if limit else ""), args).fetchall()
    print(f"{len(todo)} pages, at most {workers} workers (Yield gate), {config.OCR_MODEL}", flush=True)
    cl = client()
    gate = Yield(workers)
    done, t0 = [0], time.time()

    def one(v, p, wk, att):
        var, version = RUN_SETTINGS.get(wk, ("w1600", "smr-v1"))
        var = variant or var
        try:
            with gate:
                res = read_page(cl, v, p, wk, var, version, attempt=att, skip_blank=True)
            if res["status"] != "blank":
                gate.seen(res["seconds"])
            err = None
        except Exception as e:  # noqa: BLE001
            res, err = {"status": "error", "text": None, "finish": None, "seconds": None, "version": version,
                        "prompt_tokens": None, "completion_tokens": None}, f"{type(e).__name__}: {e}"[:500]
        with _lock:
            con.execute("""UPDATE pages SET status=?, text=?, model=?, prompt=?, variant=?, finish=?, prompt_tokens=?,
                           completion_tokens=?, seconds=?, error=?, attempts=attempts+1, updated=datetime('now')
                           WHERE volume=? AND page=?""",
                        (res["status"], res["text"], config.OCR_MODEL, res["version"], var, res["finish"],
                         res["prompt_tokens"], res["completion_tokens"], res["seconds"], err, v, p))
            con.commit()
            done[0] += 1
            n = done[0]
        if res["status"] not in ("ok", "blank") or n % 25 == 0 or n == len(todo):
            rate = n / max(time.time() - t0, 1) * 3600
            print(f"[{time.strftime('%H:%M:%S')}] {n}/{len(todo)} {rate:.0f} p/h  {v} {p} {res['status']}"
                  + (f"  {err}" if err else ""), flush=True)

    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(one, *t) for t in todo]):
            f.result()


def cmd_status(con) -> None:
    for row in con.execute("SELECT work, status, COUNT(*) FROM pages GROUP BY work, status ORDER BY work, status"):
        print(*row, sep="\t")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    s = sub.add_parser("sample")
    s.add_argument("--per-work", type=int, default=3)
    s.add_argument("--out", type=Path, default=config.CONFIG_DIR / "p1_sample.tsv")
    t = sub.add_parser("trial")
    t.add_argument("--sample", type=Path, default=config.CONFIG_DIR / "p1_sample.tsv")
    t.add_argument("--variant", default="w1600")
    t.add_argument("--model", default=config.OCR_MODEL)
    t.add_argument("--workers", type=int, default=1)
    t.add_argument("--prompt", default=PROMPT_VERSION, choices=["smr-v1", "smr-v2"])
    r = sub.add_parser("run")
    r.add_argument("--work")
    r.add_argument("--limit", type=int)
    r.add_argument("--workers", type=int, default=4, help="upper bound; the Yield gate sets the actual number")
    r.add_argument("--wave", type=int)
    r.add_argument("--variant", help="override RUN_SETTINGS (default per work)")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "sample":
        return cmd_sample(a.per_work, a.out)
    con = connect()
    {"init": lambda: cmd_init(con), "status": lambda: cmd_status(con),
     "trial": lambda: cmd_trial(con, a.sample, a.variant, a.model, a.workers, a.prompt),
     "run": lambda: cmd_run(con, a.work, a.limit, a.workers, a.variant, wave=a.wave)}[a.cmd]()


if __name__ == "__main__":
    main()
