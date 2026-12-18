# Rule 04 — Zero Secret Leakage

Never read, print, commit, or relay `.secret` files, bearer tokens, API keys, cookies, or private credentials into prompts, chat receipts, traces, or Git history. Credentials stay strictly in runtime secret mounts (`/run/arca-secrets/*`) or `0400` host files outside the repo.
