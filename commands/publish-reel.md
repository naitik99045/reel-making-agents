---
description: Prepare or publish a completed Qwenton-Reels asset to Instagram with explicit confirmation and safe credential handling.
argument-hint: <work directory>
---

Use **instagram-publisher** only after visual QA is PASS.

First prepare a dry-run package:

```bash
python3 scripts/reel_pipeline.py publish --workdir "$ARGUMENTS" --dry-run
```

Publishing rules:

- Never ask the user to paste an access token into chat.
- Read `INSTAGRAM_ACCESS_TOKEN` and `INSTAGRAM_USER_ID` from the environment only.
- Keep `INSTAGRAM_PUBLISH_ENABLED=false` until the user has configured and tested the account.
- Show the exact final video, caption, hashtags, and target account to the user.
- Ask for a fresh, explicit confirmation immediately before a real publish.
- If confirmation is absent, stop after creating the dry-run payload.
