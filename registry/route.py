#!/usr/bin/env python3
"""Route changed files to feature scopes through the registry.

Nothing disappears silently: a change that reaches no scope is returned with the reason.
"""
from __future__ import annotations

import fnmatch
import json
import sys
from pathlib import Path


def matches(path: str, globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, g) for g in globs)


def route(files: list[str], registry: dict) -> dict:
    """{'scopes': {scope: [files]}, 'unrouted': [{'file', 'reason'}]}"""
    scopes: dict[str, list[str]] = {}
    unrouted = []
    for f in files:
        if matches(f, registry.get("ignore_globs", [])):
            unrouted.append({"file": f, "reason": "no product code"})
            continue
        owners = [name for name, s in registry["scopes"].items() if matches(f, s.get("owns_globs", []))]
        hits = owners or [name for name, s in registry["scopes"].items() if matches(f, s.get("code_globs", []))]
        shared = [h for h in hits if registry["scopes"][h].get("shared")]
        real = [h for h in hits if h not in shared]
        if real:
            for h in real:
                scopes.setdefault(h, []).append(f)
        else:
            unrouted.append({"file": f, "reason": "shared code only" if shared else "outside the registry"})
    return {"scopes": scopes, "unrouted": unrouted}


if __name__ == "__main__":
    registry = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps(route([line.strip() for line in sys.stdin if line.strip()], registry), indent=1))
