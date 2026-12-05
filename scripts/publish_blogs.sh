#!/usr/bin/env bash
# Render every company-blog reel in examples/blogs/<company>/*.json and upload it to the app.
# Default is DRAFT (stored in Supabase, hidden from the feed) until permission from each company is settled.
#   scripts/publish_blogs.sh            # drafts
#   scripts/publish_blogs.sh --public   # visible in the app feed
#   scripts/publish_blogs.sh --public examples/blogs/google/*.json   # just some
set -euo pipefail
cd "$(dirname "$0")/.."
. .venv/bin/activate

mode="--draft"
if [[ "${1:-}" == "--public" ]]; then mode=""; shift; fi
files=("$@")
[[ ${#files[@]} -eq 0 ]] && files=(examples/blogs/*/*.json)

for f in "${files[@]}"; do
  company=$(basename "$(dirname "$f")")
  topic="$(tr '[:lower:]' '[:upper:]' <<<"${company:0:1}")${company:1}"
  src="out/sources/${company}-$(basename "$f" .json).md"
  echo "=== $f"
  if [[ -f "$src" ]]; then kb render "$f" --source "$src"; else kb render "$f"; fi
  job=$(ls -td out/2*/ | head -1)
  [[ -f "$src" ]] && cp "$src" "$job/source.md"   # lets publish-app show "N of N quotes verified"
  kb publish-app "$job" --topic "$topic" $mode
done
