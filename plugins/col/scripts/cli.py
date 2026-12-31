#!/usr/bin/env python3
"""COL's entry point: the Claude Code hooks, and the report."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from col import __version__, common, hooks, record, refute, report  # noqa: E402


def evidence(a: argparse.Namespace) -> int:
    path = common.resolve("", a.session)
    if not path:
        common.say("no record of this session was found")
        return 1
    left = record.share_left()
    if left == 0:
        common.say(record.SPENT)
        return 0
    try:
        if a.act == "search":
            n, hits = refute.search(path, a.before, a.what, a.megabytes)
            listed = lambda: "\n".join([f"{n} matches, the newest {len(hits)}:", *hits])
            while left is not None and len(hits) > 1 and len(listed()) > left:
                del hits[0]  # the share ends here: the newest are kept, and the count says how many
            text = listed()
        elif int(a.what) < a.before:
            text = refute.read_row(path, int(a.what))[:refute.LONG]
        else:
            record.share_take(1)
            common.say("that row comes after the answer")
            return 1
    except (ValueError, OSError, refute.re.error) as e:
        record.share_take(1)  # a command that failed was a command
        common.say(f"{type(e).__name__}: {e}")
        return 1
    text = text[:left]  # all of it when there is no limit
    record.share_take(len(text))
    common.say(text)
    return 0


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(prog="col", description="COL: claims against evidence, a prediction ledger, a key "
                                                         "scan before commits and pushes")
    ap.add_argument("--version", action="version", version=f"col {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hook", help="entry point of the Claude Code hooks; reads the event on stdin")
    r = sub.add_parser("report", help="what COL checked, blocked and compared")
    r.add_argument("--days", type=float, default=30, help="how far back to look (default 30)")
    sub.add_parser("refute-hook", help="entry point of the background Stop hook (COL_REFUTE=on)")
    f = sub.add_parser("refute", help="the brief for an independent reader of the session's last answer")
    f.add_argument("session")
    e = sub.add_parser("evidence", help="what the session's record says before an answer; read only")
    e.add_argument("session")
    e.add_argument("before", type=int, help="the byte the answer begins at; nothing from there on is shown")
    e.add_argument("act", choices=("search", "read"))
    e.add_argument("what", help="a regular expression, or the byte of a row")
    e.add_argument("megabytes", type=float, nargs="?", default=40)
    a = ap.parse_args(argv)
    if a.cmd == "hook":
        return hooks.run()
    if a.cmd == "refute-hook":
        return refute.hook()
    if a.cmd == "refute":
        common.say(refute.brief(a.session))
        return 0
    if a.cmd == "evidence":
        return evidence(a)
    common.say(report.report(a.days))
    return 0


if __name__ == "__main__":
    sys.exit(main())
