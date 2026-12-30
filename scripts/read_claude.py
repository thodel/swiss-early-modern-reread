"""Claude reads page images through Claude Code (plan quota, no tools, image in the message). Copied from qsg_print/scripts/read_sonnet.py.

    python scripts/read_claude.py --images DIR --prompt prompts/chronik_v1.md --title "…" --out FILE.jsonl [--model claude-opus-5-6] [--pages 6-20,366] [-j 6]

One record per page {"page", "text", "size", "usd", "s", "stop", …}; resumable. A record is written only when the answer came
from the model asked for. Stops after 6 failures in a row (usage limit).
"""
import argparse
import base64
import io
import json
import re
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

MODEL = "claude-sonnet-5-6"
ROOT = Path(__file__).resolve().parents[1]


def crop(im):
    """Cut the black surroundings of the photograph: the bright part of the picture is the paper."""
    a = np.asarray(im.convert("L"), dtype=float)
    cols, rows = np.where((a > 130).mean(0) > .5)[0], np.where((a > 130).mean(1) > .5)[0]
    if len(cols) < im.width * .5 or len(rows) < im.height * .5:
        return im
    return im.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))


def ask(img: bytes, system: str, effort: str, model: str = MODEL):
    msg = {"type": "user", "message": {"role": "user", "content": [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(img).decode()}},
        {"type": "text", "text": "Transcribe this page."}]}}
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run(["claude", "-p", "--model", model, "--effort", effort, "--tools", "", "--strict-mcp-config",
                            "--disable-slash-commands", "--setting-sources", "", "--no-session-persistence", "--system-prompt", system,
                            "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"],
                           input=json.dumps(msg) + "\n", capture_output=True, text=True, cwd=tmp, timeout=900, check=False)
    d = next((x for x in map(json.loads, filter(None, r.stdout.splitlines())) if x.get("type") == "result"), None)
    if not d or d.get("is_error") or model not in d.get("modelUsage", {}):
        raise RuntimeError(f"{list((d or {}).get('modelUsage', {}))} {str((d or {}).get('result') or r.stderr)[:300]}")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--prompt", type=Path, required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--pages")
    ap.add_argument("--effort", default="low")
    ap.add_argument("-j", type=int, default=6)
    a = ap.parse_args()
    files = {int(re.match(r"\d+", p.name)[0]): p for p in a.images.glob("*.jpg")}
    want = sorted(files) if not a.pages else [i for s in a.pages.split(",") for i in range(int(s.split("-")[0]), int(s.split("-")[-1]) + 1)]
    done = {json.loads(x)["page"] for x in a.out.open(encoding="utf-8")} if a.out.exists() else set()
    todo = [p for p in want if p in files and p not in done]
    system, lock, st, t0 = a.prompt.read_text(encoding="utf-8").replace("{titel}", a.title), threading.Lock(), {"n": 0, "row": 0, "usd": 0.0}, time.time()
    print(f"{len(todo)} pages, {a.j} readers, {a.model}, effort {a.effort}", flush=True)

    def one(p):
        if st["row"] >= 6:
            return
        im = crop(Image.open(files[p]))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=92)
        t = time.time()
        try:
            d = ask(buf.getvalue(), system, a.effort, a.model)
        except Exception as e:  # noqa: BLE001
            with lock:
                st["row"] += 1
            print("  FAILED", p, repr(e)[:300], flush=True)
            return
        rec = {"page": p, "text": d["result"].strip(), "size": im.size, "model": a.model, "prompt": a.prompt.stem, "effort": a.effort,
               "stop": d.get("stop_reason"), "usage": {k: v for k, v in d["usage"].items() if k.endswith("_tokens")},
               "usd": d.get("total_cost_usd"), "s": round(time.time() - t, 1)}
        with lock, a.out.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            st["n"] += 1
            st["row"] = 0
            st["usd"] += rec["usd"] or 0
            if st["n"] % 25 == 0 or st["n"] == len(todo):
                print(f"{time.strftime('%H:%M:%S')} {st['n']}/{len(todo)}  {st['usd']:.2f} USD  {st['n'] / (time.time() - t0) * 3600:.0f} p/h", flush=True)

    with ThreadPoolExecutor(a.j) as ex:
        list(ex.map(one, todo))
    raise SystemExit(3 if st["row"] >= 6 else 0)


if __name__ == "__main__":
    main()
