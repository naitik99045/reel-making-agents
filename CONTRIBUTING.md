# Contributing to Qwenton-Reels

Keep agent prompts under 10,000 characters, define an explicit output format, and update the README when adding an agent or command. Renderer changes must remain deterministic, preserve 1080x1920 output, and add or update a smoke test. Never commit access tokens, cookies, private source material, generated media, or personal Instagram data.

Run the local checks:

```bash
bash scripts/test_pipeline.sh
```
