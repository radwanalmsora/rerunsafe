import argparse
import sys

from . import __version__
from .core import Inconclusive, check


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="rerunsafe",
        description="Is your script safe to run again after a crash?")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    test = sub.add_parser("test", help="crash and rerun a Python script")
    test.add_argument("--root", help="project folder to copy (default: script folder)")
    test.add_argument("--responses", help="JSON file with fake HTTP responses")
    test.add_argument("--timeout", type=float, default=60, help="seconds per run")
    test.add_argument("--max-points", type=int, default=50, help="request limit")
    test.add_argument("script")
    test.add_argument("args", nargs=argparse.REMAINDER, help="passed to the script")
    ns = parser.parse_args(argv)

    try:
        result = check(ns.script, ns.args, ns.root, ns.responses,
                       ns.timeout, ns.max_points)
    except Inconclusive as exc:
        print("INCONCLUSIVE: %s" % exc, file=sys.stderr)
        return 2

    print("Tested %d request(s), %d crash points."
          % (result["requests"], result["requests"] * 2))
    if not result["problems"]:
        print("PASS: no duplicated or lost requests in the tested crash points.")
        return 0

    print("UNSAFE TO RERUN")
    for problem in result["problems"]:
        print("\nCrash %(when)s request #%(request)d:" % problem)
        for method, url, n in problem["duplicated"]:
            print("  DUPLICATED x%d  %s %s" % (n, method, url))
        for method, url, n in problem["lost"]:
            print("  LOST       x%d  %s %s" % (n, method, url))
        if problem["rerun_failed"]:
            print("  The rerun itself failed.")
    print("\nHint: send a stable Idempotency-Key (if your API supports it), and "
          "mark work as done only after it succeeds.")
    return 1
