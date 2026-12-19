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

SCHEMA = """
CREATE TABLE IF NOT EXISTS pages (
  volume TEXT NOT NULL, page INTEGER NOT NULL, work TEXT,
  status TEXT NOT NULL DEFAULT 'pending',               -- pending | ok | truncated | empty | error | skip | hold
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


def prompt_for(work: str) -> tuple[str, str]:
    w = works()[work]
    langs = ", ".join(LANG.get(x, x) for x in w["sprachen"].split(","))
    return PROMPT_VERSION, PROMPT.format(titel=w["titel"], layout=" ".join(LAYOUT[w["profil"]].split()),
                                         typeface=TYPE[w["schrift"]], langs=langs)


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


def cmd_trial(con, sample: Path, variant: str, model: str, workers: int) -> None:
    done = {(v, p) for v, p in con.execute("SELECT volume, page FROM trials WHERE variant=? AND status='ok'", (variant,))}
    jobs = [(r["volume"], int(r["page"])) for r in _tsv(sample) if (r["volume"], int(r["page"])) not in done]
    print(f"{len(jobs)} pages to read ({len(done)} already ok)", flush=True)
    cl = client()

    def one(v, p):
        version, prompt = prompt_for(_work_of(v))
        try:
            img, mime, w, h = page_image(v, p, variant)
        except Exception as e:  # noqa: BLE001 - one unreachable image must not stop the sample
            return v, p, f"error: {type(e).__name__}", None
        res = ocr_image(cl, img, mime, prompt, model)
        with _lock:
            con.execute("INSERT OR REPLACE INTO trials VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,datetime('now'))",
                        (v, p, variant, model, res["status"], res["text"], version, res["finish"], w, h,
                         res["prompt_tokens"], res["completion_tokens"], res["seconds"], None))
            con.commit()
        return v, p, res["status"], res["seconds"]

    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(one, v, p) for v, p in jobs]):
            print(*f.result(), flush=True)


def cmd_run(con, work: str | None, limit: int | None, workers: int, variant: str, max_attempts: int = 3) -> None:
    q = "SELECT volume, page, work, attempts FROM pages WHERE status IN ('pending','error','truncated') AND attempts<?"
    args: list = [max_attempts]
    if work:
        q += " AND work=?"
        args.append(work)
    todo = con.execute(q + " ORDER BY volume, page" + (f" LIMIT {int(limit)}" if limit else ""), args).fetchall()
    print(f"{len(todo)} pages, {workers} workers, {config.OCR_MODEL}, {variant}", flush=True)
    cl = client()

    def one(v, p, wk, att):
        version, prompt = prompt_for(wk)
        try:
            img, mime, _, _ = page_image(v, p, variant)
            res = ocr_image(cl, img, mime, prompt, attempt=att)
            err = None
        except Exception as e:  # noqa: BLE001
            res, err = {"status": "error", "text": None, "finish": None, "seconds": None,
                        "prompt_tokens": None, "completion_tokens": None}, f"{type(e).__name__}: {e}"[:500]
        with _lock:
            con.execute("""UPDATE pages SET status=?, text=?, model=?, prompt=?, variant=?, finish=?, prompt_tokens=?,
                           completion_tokens=?, seconds=?, error=?, attempts=attempts+1, updated=datetime('now')
                           WHERE volume=? AND page=?""",
                        (res["status"], res["text"], config.OCR_MODEL, version, variant, res["finish"],
                         res["prompt_tokens"], res["completion_tokens"], res["seconds"], err, v, p))
            con.commit()
        return v, p, res["status"]

    with ThreadPoolExecutor(workers) as ex:
        for f in as_completed([ex.submit(one, *t) for t in todo]):
            print(*f.result(), flush=True)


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
    r = sub.add_parser("run")
    r.add_argument("--work")
    r.add_argument("--limit", type=int)
    r.add_argument("--workers", type=int, default=config.WORKERS)
    r.add_argument("--variant", default="w1600")
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "sample":
        return cmd_sample(a.per_work, a.out)
    con = connect()
    {"init": lambda: cmd_init(con), "status": lambda: cmd_status(con),
     "trial": lambda: cmd_trial(con, a.sample, a.variant, a.model, a.workers),
     "run": lambda: cmd_run(con, a.work, a.limit, a.workers, a.variant)}[a.cmd]()


if __name__ == "__main__":
    main()
