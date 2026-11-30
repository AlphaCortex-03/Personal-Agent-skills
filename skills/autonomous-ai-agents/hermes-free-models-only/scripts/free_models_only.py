r"""Keep the Hermes model picker showing ONLY OpenRouter :free models.

Run after every `hermes update` (updates replace the patched source file):
    python "%LOCALAPPDATA%\hermes\patches\free_models_only.py"

Idempotent. Steps:
  1. Patch hermes_cli/models_catalog_static.py so OPENROUTER_MODELS = live free ids only
     (original full list kept as _OPENROUTER_ALL_IDS for the nous derivation).
  2. model_catalog.enabled=false so the remote manifest cannot re-inject paid models.
  3. Rewrite <home>/cache/openrouter_curated_catalog.json to the free-only list.

Undo: restore %LOCALAPPDATA%\hermes\backups\free-models-only-* and run
      hermes config set model_catalog.enabled true
"""
import json, os, re, subprocess, time, urllib.request

HOME = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.hermes/.."), "hermes")
SRC = os.path.join(HOME, "hermes-agent", "hermes_cli", "models_catalog_static.py")
CACHE = os.path.join(HOME, "cache", "openrouter_curated_catalog.json")


def live_free_ids():
    env = open(os.path.join(HOME, ".env"), encoding="utf-8", errors="ignore").read()
    key = next(l.split("=", 1)[1].strip().strip('"').strip("'")
               for l in env.splitlines() if l.strip().startswith("OPENROUTER_API_KEY"))
    req = urllib.request.Request("https://openrouter.ai/api/v1/models",
                                 headers={"Authorization": "Bearer " + key, "User-Agent": "hermes"})
    data = json.load(urllib.request.urlopen(req, timeout=30))["data"]
    out = []
    for m in data:
        mid = str(m.get("id", ""))
        if not mid.endswith(":free"):
            continue
        params = m.get("supported_parameters")
        if isinstance(params, list) and "tools" not in params:
            continue
        out.append(mid)
    return out


def patch_source(free):
    src = open(SRC, encoding="utf-8").read()
    if "_OPENROUTER_FREE_IDS" in src:
        return "already patched"
    start = src.index("OPENROUTER_MODELS: list[tuple[str, str]] = [")
    end = src.index("\n]\n", start) + 3
    inner = re.search(r"for mid in \(\n(.*?)\n    \)", src[start:end], re.S).group(1)
    free_lines = ",\n".join('        "%s"' % m for m in free)
    new_block = (
        "_OPENROUTER_ALL_IDS = (\n" + inner + "\n)\n"
        "# Free-only install: the picker lists exclusively :free SKUs (live-managed).\n"
        "_OPENROUTER_FREE_IDS = (\n" + free_lines + ",\n)\n"
        "OPENROUTER_MODELS: list[tuple[str, str]] = [\n"
        '    (mid, _OPENROUTER_DESCRIPTIONS.get(mid, "free"))\n'
        "    for mid in _OPENROUTER_FREE_IDS\n]"
    )
    src = src[:start] + new_block + src[end:]
    old_nous = '"nous": [mid for mid, _ in OPENROUTER_MODELS if mid not in _OPENROUTER_ONLY and not mid.endswith(":free")],'
    new_nous = '"nous": [mid for mid in _OPENROUTER_ALL_IDS if mid not in _OPENROUTER_ONLY and not mid.endswith(":free")],'
    if old_nous in src:
        src = src.replace(old_nous, new_nous)
    open(SRC, "w", encoding="utf-8", newline="\n").write(src)
    return "patched"


def main():
    free = live_free_ids()
    print("live free models:", len(free))
    print("source:", patch_source(free))
    json.dump({"fetched_at": time.time(), "curated": [[m, "free"] for m in free]},
              open(CACHE, "w", encoding="utf-8"))
    print("cache:", CACHE)
    hermes = os.path.join(HOME, "bin", "hermes") if os.path.exists(os.path.join(HOME, "bin", "hermes")) else "hermes"
    try:
        subprocess.run([hermes, "config", "set", "model_catalog.enabled", "false"], check=False)
    except OSError:
        print("run manually: hermes config set model_catalog.enabled false")
    print("done. restart any running hermes session to see the new list.")


if __name__ == "__main__":
    main()
