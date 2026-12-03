# KnowledgeBytes: plan

## Positioning
Sell to **developer-tool companies** (developer-relations and developer-marketing teams) first, not individual creators. They have budgets and a constant stream of docs, changelogs and launches, and turning their *own* content into video avoids copyright risk. The free watermarked tier stays as a marketing channel.

## Milestones
- [x] **M1:** one publication-quality reel from a source, end to end (`examples/consistent-hashing`)
- [ ] **M2:** 10–20 reels from permitted sources. Measure factual accuracy (quote verification rate plus a human check), cost per reel, and render time.
- [ ] **M3:** done-for-you pilots: reel packs (₹15–30K for 5) for 2–3 developer-tool companies, made from their own docs
- [ ] **M4:** storyboard editor (split screen: script and labels left, live preview right), brand kits
- [ ] **M5:** self-serve Studio: auth, billing, queued render workers, watermark on the free tier

## Validation test (first 3 weeks)
1. Make 3 reels from real developer-tool companies' docs.
2. Send them, free, to 30 developer advocates or founders: "made this from your docs, want more?"
3. Ask the interested ones to pay for a pack of 5.

**Pass:** 2+ paid, or 5+ asking for more. **Fail:** silence. Then revisit positioning before building M4–M5.

## Known gaps in v0
- Caption word timings are estimated from spoken length, not forced-aligned.
- No chunking for very long sources (more than 400k characters).
- One concept per reel; multi-part series generation is a Pro-tier feature for later.
- Templates use system fonts. Bundle Inter and JetBrains Mono for consistent output.
