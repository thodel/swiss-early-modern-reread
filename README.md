# Medieval and Early Modern Swiss Materials (reread)

Website: https://thodel.github.io/swiss-early-modern-reread/ (served from `docs/`).

This project re-reads the printed charter editions, regest works, record collections and chronicle editions of the
18th to early 20th century. These are the works most often cited in SSRQ, EA, QW, QSG and FRB. The pages are read
from free IIIF scans (e-rara, MDZ, archive.org) with qwen3.8-27b on GPUStack, then turned into TEI per volume and
shown on one website with a shared register. The code is derived from
[fontes-rerum-bernensium-print](https://github.com/thodel/fontes-rerum-bernensium-print).

Plan, selection and phases: [PLAN.md](PLAN.md). Status 31.12.2026: 24 works, 68 volumes and 42,948 pages are inventoried;
the first wave is being read. Online are:

- **R. Steck, G. Tobler, *Aktensammlung zur Geschichte der Berner-Reformation 1521–1532*** (Bern 1918–1923,
  [e-rara](https://doi.org/10.3931/e-rara-62212)): 3,283 pieces with text, printed pages, the three printed registers, full-text search and
  TEI. The pages were read with Claude Sonnet 5.6. Splitting, registers, links, TEI and the website were built with the
  pipeline of `qsg_print` (`QSG_EDITION=reread`), not with the `smr` package below. Machine-read, not corrected throughout.
- **B. Hidber, *Schweizerisches Urkundenregister*** (2 vols., Bern 1863–1877): the register of charters and the *Diplomata helvetica varia*.
- **Conrad Justinger, *Berner-Chronik***, ed. G. Studer (Bern 1871).
- **Valerius Anshelm, *Berner-Chronik***, ed. E. Blösch (6 vols., Bern 1884–1901): 2,196 chapters under the years of the print, notes and the
  register. Read with Claude Opus 5.6, the other works with Claude Sonnet 5.6. The glossary (vol. 6, p. 335–374) is left out, because the year of
  death of one of its two authors is not known. See [ANSHELM.md](ANSHELM.md).

Next to the editions there is a reader, kept apart from them:

- **W. Oechsli, *Quellenbuch zur Schweizergeschichte. Kleine Ausgabe*** (2nd ed., Zürich 1918,
  [archive.org](https://archive.org/details/quellenbuchzursc00oech)): a school book with 241 sources, mostly translated or
  modernised. Every piece says which of the two it is, and 40 link to the wording in the Eidgenössische Abschiede or the
  Quellen zur Schweizer Geschichte. `python -m smr.lesebuch` builds `docs/lesebuch/` and adds the reader to the overview, the
  rights page and the sitemap. Run it again after every build of the site with `qsg_print.site`.

| Module | What it does |
|---|---|
| `iiif` | manifests and page images from e-rara, MDZ and archive.org (IIIF Presentation 2 and 3), cached |
| `inventory` | builds `config/inventory.tsv` (pages, image size) from `config/sources.tsv` |
| `ocr` | page OCR into SQLite with one prompt per profile (urkunden, regesten, chronik, akten); `sample`, `trial`, `run` |
| `loops` | detects loops and dot rows in the readings (taken from ssrq_print) |
| `lesebuch` | the reader: Oechsli 1918 from `texts/` and `config/lesebuch_*.tsv` to HTML and TEI |

Code: MIT. The website covers only public-domain volumes; the processed texts (structure, markup, links, TEI) are
released under CC BY 4.0. Tables under `config/` are CC0. The scans are not
redistributed.
