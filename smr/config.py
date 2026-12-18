"""Paths and settings, overridable from the environment (SMR_* variables).

Same layout as fontes-rerum-bernensium-print: manifests and page images on the research share of tei, the live SQLite
page DB on local disk. Volumes are never stored as PDFs; every page comes from a IIIF image service
(e-rara, MDZ/BSB, archive.org).
"""
from __future__ import annotations

import os
from pathlib import Path


def _p(name: str, default: str) -> Path:
    return Path(os.environ.get(name, default)).expanduser()


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = _p("SMR_DATA_DIR", str(ROOT / "data"))
OUT_DIR = _p("SMR_OUT_DIR", str(ROOT / "out"))
IMAGE_DIR = _p("SMR_IMAGE_DIR", str(ROOT / "data" / "images"))
MANIFEST_DIR = _p("SMR_MANIFEST_DIR", str(ROOT / "data" / "manifests"))
CONFIG_DIR = ROOT / "config"
WORKS_TSV = CONFIG_DIR / "works.tsv"          # one row per work (series, editor, rights, priority)
SOURCES_TSV = CONFIG_DIR / "sources.tsv"      # one row per volume: where the scan is (provider + id)
INVENTORY_TSV = CONFIG_DIR / "inventory.tsv"  # written by `inventory`: pages and image size per volume
SITE_DIR = ROOT / "docs"

USER_AGENT = "swiss-materials-reread research client (University of Bern, Digital Humanities)"

GPUSTACK_BASE_URL = os.environ.get("GPUSTACK_BASE_URL", "https://gpustack.unibe.ch/v1")
GPUSTACK_API_KEY = os.environ.get("GPUSTACK_API_KEY", "")
OCR_MODEL = os.environ.get("SMR_OCR_MODEL", "qwen3.8-27b")
OCR_MAX_TOKENS = int(os.environ.get("SMR_MAX_TOKENS", "8192"))
HTTP_TIMEOUT = float(os.environ.get("SMR_HTTP_TIMEOUT", "300"))
WORKERS = int(os.environ.get("SMR_WORKERS", "2"))
DB_PATH = DATA_DIR / "pages.db"
