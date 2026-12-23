#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for file in agents/*.md; do bash skills/validate-agent.sh "$file"; done
rm -rf /tmp/qwenton-reels-smoke
python3 scripts/reel_pipeline.py init --topic "Smoke test story" --workdir /tmp/qwenton-reels-smoke
python3 scripts/reel_pipeline.py render --workdir /tmp/qwenton-reels-smoke
python3 scripts/reel_pipeline.py qa --workdir /tmp/qwenton-reels-smoke
python3 scripts/reel_pipeline.py publish --workdir /tmp/qwenton-reels-smoke --dry-run >/tmp/qwenton-reels-payload.json
python3 - <<'PY'
import json
from pathlib import Path
p = Path('/tmp/qwenton-reels-smoke')
assert json.loads((p/'qa_report.json').read_text())['status'] == 'PASS'
assert json.loads((p/'publish_payload.json').read_text())['status'] == 'READY'
assert (p/'render.mp4').stat().st_size > 1000
print('pipeline smoke test passed')
PY
