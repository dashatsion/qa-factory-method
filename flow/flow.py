#!/usr/bin/env python3
"""Step engine for the nine-step QA session.

The engine, not the AI agent, decides when a step is finished:
- a step closes only when its output exists in files (see CHECKS);
- steps 1, 3 and 9 can never be skipped;
- approvals at steps 3 and 6 are stored with the person's exact words;
- a draft with an unverifiable step is held and cannot be approved until a person releases it by name;
- anything outside the open step is parked;
- every state change takes an exclusive file lock, so parallel sessions keep their own state.

Exit codes: 0 ok, 2 refused (reason on stderr).
"""
from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import sys
import tempfile
from pathlib import Path

STEPS = {
    1: "Triage", 2: "Coverage plan", 3: "Approve lists", 4: "Drafts", 5: "Environment check",
    6: "Approve wording", 7: "Push", 8: "Plan sync", 9: "Publish the plan",
}
NEVER_SKIP = {1, 3, 9}
APPROVALS = {3, 6}
HELD_MARK, FAIL_MARK, PUSHED_MARK = "[unverifiable]", "[fail]", "<!-- pushed"


class Refused(Exception):
    pass


def today() -> str:
    return os.environ.get("FLOW_TODAY") or dt.date.today().isoformat()


def state_path(root: Path) -> Path:
    return root / ".flow" / "run.json"


class Locked:
    """Exclusive lock around read-modify-write of the state file."""

    def __init__(self, root: Path):
        self.root = root
        (root / ".flow").mkdir(parents=True, exist_ok=True)
        self.lock = open(root / ".flow" / "run.json.lock", "w")

    def __enter__(self) -> dict:
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        path = state_path(self.root)
        self.state = json.loads(path.read_text()) if path.exists() else {"runs": {}}
        return self.state

    def __exit__(self, exc_type, *_):
        if exc_type is None:
            fd, tmp = tempfile.mkstemp(dir=self.root / ".flow")
            with os.fdopen(fd, "w") as fh:
                json.dump(self.state, fh, indent=1, ensure_ascii=False)
            os.replace(tmp, state_path(self.root))
        fcntl.flock(self.lock, fcntl.LOCK_UN)
        self.lock.close()


def drafts(root: Path, scope: str) -> list[Path]:
    return sorted((root / "coverage" / scope / "drafts").glob(f"{today()}-*.md"))


def held(root: Path, scope: str) -> list[str]:
    return [p.name for p in drafts(root, scope) if HELD_MARK in p.read_text()]


# What each step must have produced before it may close.
def check(step: int, root: Path, scope: str, run: dict) -> str | None:
    plan = root / "coverage" / scope / "coverage-plan.md"
    if step == 2:
        if not plan.exists() or f"Last verified: {today()}" not in plan.read_text():
            return "the plan's 'Last verified' is not today's date"
    if step == 3 and "3" not in run["approvals"]:
        return "the person's approval of the lists is not recorded (use: approve 3)"
    if step == 4 and not drafts(root, scope):
        return "no draft for today in coverage/<scope>/drafts/"
    if step == 5:
        bad = [p.name for p in drafts(root, scope) if FAIL_MARK in p.read_text()]
        if bad:
            return f"drafts still have a failed step: {', '.join(bad)}"
    if step == 6:
        ok = run["approvals"].get("6", {}).get("files", [])
        if not ok:
            return "the person's approval of the wording is not recorded (use: approve 6 --files)"
    if step == 7:
        files = run["approvals"].get("6", {}).get("files", [])
        missing = [f for f in files if PUSHED_MARK not in (root / "coverage" / scope / "drafts" / f).read_text()]
        if missing:
            return f"approved drafts are not marked as pushed: {', '.join(missing)}"
    return None


def get_run(state: dict, scope: str) -> dict:
    run = state["runs"].get(scope)
    if not run or run["day"] != today():
        raise Refused(f"no open run for '{scope}' today (use: start)")
    return run


def cmd_start(a, root, state):
    if state["runs"].get(a.scope, {}).get("day") == today() and not a.new:
        raise Refused(f"today's run for '{a.scope}' is already open")
    state["runs"][a.scope] = {"day": today(), "open": 1, "done": {}, "skipped": {}, "approvals": {},
                              "parked": [], "released": []}
    return f"Step 1/9 · {STEPS[1]}"


def cmd_done(a, root, state):
    run = get_run(state, a.scope)
    if a.step != run["open"]:
        raise Refused(f"step {a.step} is not open (open: {run['open']})")
    problem = check(a.step, root, a.scope, run)
    if problem:
        raise Refused(f"step {a.step} cannot close: {problem}")
    run["done"][str(a.step)] = a.result
    run["open"] = a.step + 1
    return "9/9 done" if a.step == 9 else f"Step {a.step + 1}/9 · {STEPS[a.step + 1]}"


def cmd_skip(a, root, state):
    run = get_run(state, a.scope)
    if a.step in NEVER_SKIP:
        raise Refused(f"step {a.step} ({STEPS[a.step]}) can never be skipped")
    if a.step != run["open"]:
        raise Refused(f"step {a.step} is not open (open: {run['open']})")
    run["skipped"][str(a.step)] = a.reason
    run["open"] = a.step + 1
    return f"Step {a.step + 1}/9 · {STEPS[a.step + 1]}"


def cmd_approve(a, root, state):
    run = get_run(state, a.scope)
    if a.step not in APPROVALS or a.step != run["open"]:
        raise Refused(f"approval is only for the open step 3 or 6 (open: {run['open']})")
    if not a.quote.strip():
        raise Refused("an approval needs the person's exact words (--quote)")
    entry = {"quote": a.quote, "at": dt.datetime.now().isoformat(timespec="seconds")}
    if a.step == 6:
        if not a.files:
            raise Refused("step 6 approves named files (--files)")
        blocked = [f for f in a.files if f in held(root, a.scope) and f not in run["released"]]
        if blocked:
            raise Refused(f"held drafts cannot be approved: {', '.join(blocked)}")
        entry["files"] = a.files
    run["approvals"][str(a.step)] = entry
    return f"Approved: \"{a.quote}\""


def cmd_release(a, root, state):
    run = get_run(state, a.scope)
    if run["open"] != 6 or a.file not in held(root, a.scope):
        raise Refused("release works only at step 6 and only for a held draft")
    run["released"].append(a.file)
    return f"Released: {a.file} — \"{a.quote}\""


def cmd_park(a, root, state):
    run = get_run(state, a.scope)
    run["parked"].append(a.text)
    return f"Parked: {a.text} (back to it after step 9)"


def cmd_status(a, root, state):
    run = get_run(state, a.scope)
    strip = " ".join(("✓" if str(n) in run["done"] else "–" if str(n) in run["skipped"] else
                      "▶" if n == run["open"] else "·") + str(n) for n in STEPS)
    return f"{strip}\nparked: {len(run['parked'])} · held: {len(held(root, a.scope))}"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", default=".", help="repository that holds coverage/<scope>/")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, extra in (("start", [("--new", dict(action="store_true"))]),
                        ("done", [("step", dict(type=int)), ("--result", dict(required=True))]),
                        ("skip", [("step", dict(type=int)), ("--reason", dict(required=True))]),
                        ("approve", [("step", dict(type=int)), ("--quote", dict(required=True)),
                                     ("--files", dict(nargs="*", default=[]))]),
                        ("release", [("--file", dict(required=True)), ("--quote", dict(required=True))]),
                        ("park", [("text", {})]), ("status", [])):
        s = sub.add_parser(name)
        s.add_argument("--scope", required=True)
        for flag, kw in extra:
            s.add_argument(flag, **kw)
    a = p.parse_args(argv)
    root = Path(a.root)
    try:
        with Locked(root) as state:
            print(globals()[f"cmd_{a.cmd}"](a, root, state))
        return 0
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
