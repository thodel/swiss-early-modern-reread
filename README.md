# Medieval and Early Modern Swiss Materials (reread)

Repository: `thodel/swiss-early-modern-reread` (private).

This project re-reads the printed charter editions, regest works, record collections and chronicle editions of the
18th to early 20th century. These are the works most often cited in SSRQ, EA, QW, QSG and FRB. The pages are read
from free IIIF scans (e-rara, MDZ, archive.org) with qwen3.8-27b on GPUStack, then turned into TEI per volume and
shown on one website with a shared register. The code is derived from
[fontes-rerum-bernensium-print](https://github.com/thodel/fontes-rerum-bernensium-print).

Plan, selection and phases: [PLAN.md](PLAN.md). Status 18.12.2026: P0 is done: 24 works, 68 volumes and 42,948 pages
are inventoried; no page has been read yet.

| Module | What it does |
|---|---|
| `iiif` | manifests and page images from e-rara, MDZ and archive.org (IIIF Presentation 2 and 3), cached |
| `inventory` | builds `config/inventory.tsv` (pages, image size) from `config/sources.tsv` |
| `ocr` | page OCR into SQLite with one prompt per profile (urkunden, regesten, chronik, akten); `sample`, `trial`, `run` |
| `loops` | detects loops and dot rows in the readings (taken from ssrq_print) |

Code: MIT. The generated data covers only public-domain volumes and is released under CC0. The scans are not
redistributed.
