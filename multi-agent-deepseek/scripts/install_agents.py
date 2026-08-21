"""Check or install the bundled default agent profiles into $CODEX_HOME/agents.

The skill ships default role profiles under agents/*.toml (default, Executor,
Explorer, Reviewer, Vision).

Usage:
  python install_agents.py --check   # report missing profiles only; no writes
  python install_agents.py           # install profiles that are missing
  python install_agents.py --force   # overwrite existing profiles too

Existing profiles are preserved by default so user customizations are not lost.
--check exits 0 when all bundled profiles are present, 1 when any are missing.
"""

import argparse
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent                  # .../scripts
SKILL_ROOT = HERE.parent                                # .../multi-agent-deepseek
PROFILES_DIR = SKILL_ROOT / "agents"                    # bundled *.toml profiles


def codex_home():
    return Path(os.environ.get("CODEX_HOME") or (Path.home() / ".codex"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="overwrite existing profiles")
    ap.add_argument("--check", action="store_true", help="only report missing profiles; no writes")
    args = ap.parse_args()

    agents_dir = codex_home() / "agents"
    profiles = sorted(PROFILES_DIR.glob("*.toml"))
    if not profiles:
        print("no bundled profiles found in", PROFILES_DIR)
        return 1

    if args.check:
        missing = [src.name for src in profiles if not (agents_dir / src.name).exists()]
        if missing:
            print("missing default agent profiles:", ", ".join(missing))
            return 1
        print("all default agent profiles present:", ", ".join(p.name for p in profiles))
        return 0

    agents_dir.mkdir(parents=True, exist_ok=True)

    installed, skipped = [], []
    for src in profiles:
        dst = agents_dir / src.name
        if dst.exists() and not args.force:
            skipped.append(src.name)
            continue
        shutil.copy2(src, dst)
        installed.append(src.name)

    for name in installed:
        print("installed", name)
    for name in skipped:
        print("skipped (already exists)", name)
    print("agents dir:", agents_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
