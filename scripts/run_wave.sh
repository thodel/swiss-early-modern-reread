#!/bin/bash
# Full OCR run of one wave (P3): resumable (only pending pages), then retry passes for error/truncated/empty
# pages (temperature 0.3, up to 3 attempts). The Yield gate in smr/ocr.py sets the number of workers.
#   nohup caffeinate -i scripts/run_wave.sh 1 > data/wave1.log 2>&1 &
cd "$(dirname "$0")/.." || exit 1
set -a; . ~/.gpustack.env; set +a
WAVE="${1:?wave}"
PY=.venv/bin/python
echo "start wave $WAVE $(date '+%d.%m.%Y %H:%M %Z')"
$PY -m smr.ocr run --wave "$WAVE"
echo "== retry $(date '+%H:%M')"
$PY -m smr.ocr run --wave "$WAVE"
$PY -m smr.ocr run --wave "$WAVE"
$PY -m smr.ocr status
echo "WAVE-DONE $WAVE $(date '+%d.%m.%Y %H:%M %Z')"
