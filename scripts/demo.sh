#!/usr/bin/env bash
# Submits both example skills to the n8n workflow and prints the decision for each.
# Usage: scripts/demo.sh [webhook-url]   (default: http://localhost:15678/webhook/skill-gate)
set -euo pipefail
cd "$(dirname "$0")/.."
URL="${1:-http://localhost:${N8N_HOST_PORT:-15678}/webhook/skill-gate}"

for skill in text_stats pdf_compressor; do
  echo "=== ${skill}"
  python3 scripts/show_result.py --payload "$skill" "skills/${skill}/skill.py" \
    | curl -sS -k -X POST "$URL" -H 'Content-Type: application/json' --data-binary @- \
    | python3 scripts/show_result.py
done
