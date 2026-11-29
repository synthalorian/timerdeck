from __future__ import annotations

import argparse
import json
import sys

from timerdeck import __version__

from .systemd import Systemd, SystemdError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="timerdeck")
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--user", action="store_true", help="list user-scope timers (default)")
    scope.add_argument("--system", action="store_true", help="list system-scope timers")
    scope.add_argument("--all", action="store_true", help="list user and system scope timers")
    parser.add_argument("--json", action="store_true", help="print timers as JSON and exit")
    parser.add_argument("--version", action="version", version=f"timerdeck {__version__}")
    return parser


def scopes_from_args(args: argparse.Namespace) -> list[str]:
    if args.all:
        return ["user", "system"]
    if args.system:
        return ["system"]
    return ["user"]


def main(argv: list[str] | None = None, systemd: Systemd | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if systemd is None:
        systemd = Systemd()
    scopes = scopes_from_args(args)
    try:
        if args.json:
            rows = systemd.collect(scopes)
            print(json.dumps([r.to_dict() for r in rows], indent=2))
            return 0
        from timerdeck.app import run_app

        return run_app(scopes, systemd)
    except SystemdError as exc:
        print(f"timerdeck: {exc}", file=sys.stderr)
        return 1
