#!/usr/bin/env bash
set -euo pipefail
file="${1:?Usage: validate-agent.sh agents/file.md}"
[[ -f "$file" ]] || { echo "missing $file"; exit 1; }
head -1 "$file" | grep -qx -- '---'
grep -q '^name:' "$file"
grep -q '^description:' "$file"
grep -q '^model:' "$file"
grep -q '^color:' "$file"
grep -q '^---$' < <(tail -n +2 "$file")
name=$(grep '^name:' "$file" | head -1 | cut -d: -f2- | xargs)
[[ "$name" =~ ^[a-z0-9][a-z0-9-]{1,48}[a-z0-9]$ ]] || { echo "invalid agent name: $name"; exit 1; }
body=$(awk 'BEGIN{n=0} /^---$/{n++; next} n>=2{print}' "$file")
[[ ${#body} -ge 20 ]] || { echo "system prompt too short: $file"; exit 1; }
grep -Eiq 'You are|You will|Your ' <<< "$body" || { echo "system prompt is not second person: $file"; exit 1; }
echo "PASS $file"
