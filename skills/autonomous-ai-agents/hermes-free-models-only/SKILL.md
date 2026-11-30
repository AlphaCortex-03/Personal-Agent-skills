---
name: hermes-free-models-only
description: "Use when user wants Hermes to list only free models."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [hermes, configuration, openrouter, free-models, model-picker]
---

# Hermes: free-models-only model picker

## When to Use
Use when the user asks to import/list only free models, drop paid models from the
model picker, or repeats a previous "import free model" request.

## Trigger
User says "import free models", "remove paid models from my list", "only show free
models" (Chinese equivalents: 导入免费模型 / 去掉付费模型). Hermes has **no config
toggle** for this — it requires patching the local catalog, so do the full procedure
every time; do not promise a settings-only fix.

## Fast path (default)
Run the bundled script and verify:

```bash
python "%LOCALAPPDATA%\hermes\patches\free_models_only.py"
```

If that file is missing, copy `scripts/free_models_only.py` from this skill to
`%LOCALAPPDATA%\hermes\patches\` first. On Linux/macOS use `~/.hermes/patches/`.

Then verify with the REAL picker function (not `list_authenticated_providers`, which
still returns the unfiltered cached list):

```bash
cd "$LOCALAPPDATA/hermes/hermes-agent" && HERMES_HOME="$LOCALAPPDATA/hermes" python - <<'EOF'
import os, sys
sys.path.insert(0, os.getcwd())
from hermes_cli.model_switch_providers import list_picker_providers
for p in list_picker_providers():
    if str(p.get("slug","")).lower() == "openrouter":
        print(p.get("total_models"), [m for m in p.get("models", [])])
EOF
```

Success = only `:free` ids, `total_models` equal to OpenRouter's live free count.

## How it works (3 moving parts)
1. `hermes_cli/models_catalog_static.py`: `OPENROUTER_MODELS` is rebuilt from a new
   `_OPENROUTER_FREE_IDS` tuple; the original full id list is kept as
   `_OPENROUTER_ALL_IDS` because the `"nous"` entry in `_PROVIDER_MODELS` derives from it.
2. `hermes config set model_catalog.enabled false` — otherwise the remote manifest
   (`model_catalog.json`) re-injects paid models on the 20-min refresh.
3. `~/.hermes/cache/openrouter_curated_catalog.json` rewritten to the free-only list.

The picker path is `list_picker_providers()` -> `fetch_openrouter_models()`, which reads
memory -> disk cache -> patched static list, then filters against the live
`/api/v1/models` (must exist + advertise `tools`).

## Pitfalls
- **`hermes update` overwrites the patch** (install is not a git checkout). Re-run the
  script after every update; it is idempotent and prints `already patched` when fine.
- **Only 10 free models exist** on OpenRouter at a time; retired free SKUs
  (`glm-5.2:free`, `minimax-m3:free`, `inkling:free`) never come back even if listed.
  The script re-reads the live catalog so new free SKUs appear.
- **Restart the session/gateway** after patching: the running process keeps the old list
  in memory (`_openrouter_catalog_cache`).
- **429 free-models-per-day** is account quota, not a listing problem. Add $10 credit or
  wait for the UTC daily reset; listing free models does not bypass it.
- Verify free entries support tools (`supported_parameters` contains `tools`) or the
  curated filter drops them silently.
- Backups land in `%LOCALAPPDATA%\hermes\backups\free-models-only-<ts>`; undo by restoring
  the three files and running `hermes config set model_catalog.enabled true`.
- Windows/MSYS quirk: native tools (git, python, search_files globs) reject
  `/cygdrive/...` paths, and on some hosts the read_file/write_file tools fail with a
  cwd error — use `python - <<'EOF'` heredocs via `terminal` instead of file tools.
