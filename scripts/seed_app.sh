#!/usr/bin/env bash
# Render the example reels and publish them to the KnowledgeBytes app (Supabase).
# Needs SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env. Takes ~2-3 minutes per reel.
set -euo pipefail
cd "$(dirname "$0")/.."

publish() {  # $1 example folder, $2 reel id, $3 topic, $4 source URL
  echo "== $2"
  kb render "examples/$1/storyboard.json"
  local job
  job=$(ls -td out/*/ | head -1)
  kb publish-app "$job" --id "$2" --topic "$3" --source "$4"
}

publish raft               raft-leader-election "Distributed systems" "https://en.wikipedia.org/wiki/Raft_(algorithm)"
publish bloom-filter       bloom-filters        "Data structures"     "https://en.wikipedia.org/wiki/Bloom_filter"
publish consistent-hashing consistent-hashing   "System design"       "https://en.wikipedia.org/wiki/Consistent_hashing"
echo "Done. Pull to refresh the Reels tab."
