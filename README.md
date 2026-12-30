# Medieval and Early Modern Swiss Materials (reread)

Website: https://thodel.github.io/swiss-early-modern-reread/ (served from `docs/`).

This project re-reads the printed charter editions, regest works, record collections and chronicle editions of the
18th to early 20th century. These are the works most often cited in SSRQ, EA, QW, QSG and FRB. The pages are read
from free IIIF scans (e-rara, MDZ, archive.org) with qwen3.8-27b on GPUStack, then turned into TEI per volume and
shown on one website with a shared register. The code is derived from
[fontes-rerum-bernensium-print](https://github.com/thodel/fontes-rerum-bernensium-print).

Plan, selection and phases: [PLAN.md](PLAN.md). Status 30.12.2026: 24 works, 68 volumes and 42,948 pages are inventoried;
the first wave is being read. The first work is online:

- **R. Steck, G. Tobler, *Aktensammlung zur Geschichte der Berner-Reformation 1521–1532*** (Bern 1918–1923,
  [e-rara](https://doi.org/10.3931/e-rara-62212)): 3,283 pieces with text, printed pages, the three printed registers, full-text search and
  TEI. The pages were read with Claude Sonnet 5.6. Splitting, registers, links, TEI and the website were built with the
  pipeline of `qsg_print` (`QSG_EDITION=reread`), not with the `smr` package below. Machine-read, not corrected throughout.

| Module | What it does |
|---|---|
| `iiif` | manifests and page images from e-rara, MDZ and archive.org (IIIF Presentation 2 and 3), cached |
| `inventory` | builds `config/inventory.tsv` (pages, image size) from `config/sources.tsv` |
| `ocr` | page OCR into SQLite with one prompt per profile (urkunden, regesten, chronik, akten); `sample`, `trial`, `run` |
| `loops` | detects loops and dot rows in the readings (taken from ssrq_print) |

Code: MIT. The website covers only public-domain volumes; the processed texts (structure, markup, links, TEI) are
released under CC BY 4.0. Tables under `config/` are CC0. The scans are not
redistributed.
