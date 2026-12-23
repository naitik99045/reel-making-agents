---
description: Build a researched, code-rendered and QA-checked Instagram Reel from a topic, question, or business-content brief.
argument-hint: <topic or content brief>
---

# Qwenton-Reels production workflow

Run the five Qwenton-Reels agents in order. Do not skip research, rendering, or visual QA.

1. **story-researcher**: turn the user's brief into an original, source-aware storyline. Preserve links and distinguish facts, interpretation, and creative framing. Do not copy Reddit, Pinterest, or Twitter text verbatim.
2. **scene-engineer**: convert the approved story package into a deterministic scene manifest and code-based animation plan. Favor simple, legible 2D/2.5D scenes, motion typography, and reusable primitives over vague cinematic claims.
3. **render-operator**: run the repository renderer against the manifest, produce a vertical 1080x1920 MP4, captions, and a render report.
4. **visual-qa**: inspect the render report and sampled frames. If any gate fails, return a precise defect list and send the manifest back to scene-engineer for one or more bounded fixes. Do not claim perfection without evidence.
5. **instagram-publisher**: prepare caption, keywords, hashtags, alt text, and a posting checklist. Never publish unless the user explicitly confirms the exact final asset, caption, and account, and all required Instagram environment variables are present.

Use the local deterministic helpers when appropriate:

```bash
python3 scripts/reel_pipeline.py init --topic "$ARGUMENTS"
python3 scripts/reel_pipeline.py render --workdir work/<slug>
python3 scripts/reel_pipeline.py qa --workdir work/<slug>
```

The workflow must finish with a concise production summary containing the story file, manifest, video path, QA status, and publishing status.
