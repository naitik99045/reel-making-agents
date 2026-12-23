# Qwenton-Reels

Qwenton-Reels is a Claude/Antigravity-style plugin that turns a topic or business brief into an original, code-rendered Instagram Reel through a five-agent workflow. It is designed for 2D and 2.5D motion graphics generated from scene data and FFmpeg—not video-generation tokens.

## Agent team

1. **story-researcher** — researches the brief, evaluates source quality, develops a hook and narrative arc, and writes a source-aware story package.
2. **scene-engineer** — translates the story into a deterministic scene manifest with timing, typography, visual primitives, voiceover/caption text, and safe-area constraints.
3. **render-operator** — validates the manifest and renders a vertical MP4, SRT captions, contact sheet, and machine-readable report.
4. **visual-qa** — checks dimensions, duration, scene coverage, text safety, contrast, caption timing, and render evidence; sends precise fixes back to scene-engineer.
5. **instagram-publisher** — prepares metadata and, only after explicit user confirmation, publishes through the official Instagram Graph API.

## Install

Copy this repository into the Antigravity/Claude plugin directory used by your CLI, or load it as a project plugin. Agents are auto-discovered from `agents/` and commands from `commands/`.

The deterministic renderer requires Python 3.10+ and FFmpeg in `PATH`:

```bash
ffmpeg -version
python3 scripts/reel_pipeline.py --help
```

No Python third-party packages are required.

## Quick start

Use the plugin command:

```text
/make-reel How a bootstrapped company found product-market fit without paid ads
```

Or use the helpers directly:

```bash
python3 scripts/reel_pipeline.py init --topic "How a bootstrapped company found product-market fit"
python3 scripts/reel_pipeline.py render --workdir work/how-a-bootstrapped-company-found-product-market-fit
python3 scripts/reel_pipeline.py qa --workdir work/how-a-bootstrapped-company-found-product-market-fit
python3 scripts/reel_pipeline.py publish --workdir work/how-a-bootstrapped-company-found-product-market-fit --dry-run
```

The `init` command creates a project template. The scene engineer should replace `manifest.json` with a researched, fact-checked scene plan before rendering.

## Instagram publishing

Publishing is intentionally disabled by default. For a professional Instagram account connected to a Facebook Page, configure the official Graph API values in a local `.env` or shell environment. Never commit them:

```bash
export INSTAGRAM_ACCESS_TOKEN='...'
export INSTAGRAM_USER_ID='...'
export INSTAGRAM_PUBLISH_ENABLED=false
export REQUIRE_PUBLISH_CONFIRMATION=true
```

The publisher supports a dry-run metadata package and a guarded two-step Reels upload flow. It refuses to publish if QA is not `PASS`, credentials are absent, the feature flag is false, or confirmation is not supplied. Check current Meta API requirements and account eligibility before enabling it.

## Originality and rights

The research agent may use public sources as leads, but it must paraphrase, synthesize, cite, and flag uncertainty. Do not scrape or repost private content, bypass access controls, or copy creator scripts, images, music, or branding. Use assets you own, have licensed, or generate procedurally.

## License

MIT. See [LICENSE](LICENSE).
