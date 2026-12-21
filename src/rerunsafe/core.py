"""Baseline run, then crash and rerun at every mutating request."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from ._runner import CRASH_EXIT

IGNORE = shutil.ignore_patterns(
    ".git", ".venv", "venv", "node_modules", "__pycache__")


class Inconclusive(Exception):
    """rerunsafe cannot honestly say whether the script is safe."""


def _run(root, rel_script, args, ledger, timeout, responses, crash_at=0, when=""):
    env = dict(os.environ)
    env.update(RERUNSAFE_LEDGER=str(ledger), RERUNSAFE_CRASH_AT=str(crash_at),
               RERUNSAFE_CRASH_WHEN=when, PYTHONDONTWRITEBYTECODE="1")
    env.pop("RERUNSAFE_RESPONSES", None)
    if responses:
        env["RERUNSAFE_RESPONSES"] = str(responses)
    try:
        return subprocess.run(
            [sys.executable, "-m", "rerunsafe._runner", rel_script, *args],
            cwd=root, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Inconclusive("the script ran longer than %s seconds" % timeout)


def _read(ledger):
    if not ledger.exists():
        return []
    entries = [json.loads(line) for line in ledger.read_text("utf-8").splitlines()]
    for entry in entries:
        if entry["kind"] == "unsupported":
            raise Inconclusive("unsupported activity: " + entry["what"])
    return entries


def _what(entry):
    return (entry["method"], entry["url"], entry["body"])


def _effects(entries):
    """Count server-side effects. A repeated Idempotency-Key counts once."""
    effects, seen = Counter(), set()
    for entry in entries:
        if entry["key"]:
            token = (_what(entry), entry["key"])
            if token in seen:
                continue
            seen.add(token)
        effects[_what(entry)] += 1
    return effects


def check(script, args=(), root=None, responses=None, timeout=60, max_points=50):
    """Return a result dict. Raise Inconclusive if no verdict is possible."""
    script = Path(script).resolve()
    if not script.is_file():
        raise Inconclusive("script not found: %s" % script)
    root = Path(root).resolve() if root else script.parent
    try:
        rel = str(script.relative_to(root))
    except ValueError:
        raise Inconclusive("the script must be inside --root")
    if responses:
        responses = Path(responses).resolve()

    with tempfile.TemporaryDirectory(prefix="rerunsafe-") as tmp:
        tmp = Path(tmp)

        def fresh(name):
            copy = tmp / name
            shutil.copytree(root, copy, ignore=IGNORE)
            return copy, tmp / (name + ".jsonl")

        def baseline(name):
            copy, ledger = fresh(name)
            done = _run(copy, rel, args, ledger, timeout, responses)
            entries = _read(ledger)
            if done.returncode != 0:
                error = done.stderr.decode(errors="replace").strip()[-1500:]
                raise Inconclusive("the script fails without any crash:\n" + error)
            return entries

        first = baseline("base1")
        if not first:
            raise Inconclusive(
                "no POST/PUT/PATCH/DELETE made with requests or httpx was seen")
        second = baseline("base2")
        if Counter(map(_what, first)) != Counter(map(_what, second)):
            raise Inconclusive(
                "requests differ between two identical runs (timestamps or "
                "random values in the URL or body?)")
        if len(first) > max_points:
            raise Inconclusive(
                "%d requests found, raise --max-points to test them all" % len(first))

        expected = _effects(first)
        problems = []
        for number in range(1, len(first) + 1):
            for when in ("before", "after"):
                name = "%s%d" % (when, number)
                copy, ledger = fresh(name)
                crashed = _run(copy, rel, args, ledger, timeout, responses,
                               number, when)
                _read(ledger)
                if crashed.returncode != CRASH_EXIT:
                    raise Inconclusive("could not reproduce crash point " + name)
                rerun = _run(copy, rel, args, ledger, timeout, responses)
                got = _effects(_read(ledger))
                extra = got - expected
                lost = expected - got
                if extra or lost or rerun.returncode != 0:
                    problems.append({
                        "request": number,
                        "when": when,
                        "duplicated": [(m, u, n) for (m, u, _), n in extra.items()],
                        "lost": [(m, u, n) for (m, u, _), n in lost.items()],
                        "rerun_failed": rerun.returncode != 0,
                    })
        return {"requests": len(first), "problems": problems}
