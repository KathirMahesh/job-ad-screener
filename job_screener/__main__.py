"""Command line: python -m job_screener path/to/ad.txt [--offline] [--json]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .offline import screen_offline
from .profile import DEFAULT_PROFILE, Profile

LABELS = {"apply": "APPLY", "apply_with_gaps": "APPLY (with gaps)", "skip": "SKIP"}


def print_report(result: dict) -> None:
    v = result["verdict"]
    print(f"\nDecision: {LABELS[v['decision']]}   [{result['mode']}]")
    print(f"{v['summary']}\n")
    for f in result["eligibility"]["findings"]:
        print(f"  {f['severity'].upper():8} {f['message']}")
        print(f"           \"{f['evidence']}\"")
    if v["matched_skills"]:
        print(f"\n  Have:    {', '.join(v['matched_skills'])}")
    if v["missing_skills"]:
        print(f"  Missing: {', '.join(v['missing_skills'])}")
    if v["reasons"]:
        print("\nReasons:")
        for r in v["reasons"]:
            print(f"  - {r}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="job_screener", description="Screen a job ad against your profile.")
    p.add_argument("ad", nargs="?", help="Path to a text file with the job ad, or - for stdin")
    p.add_argument("--chat", action="store_true", help="Chat mode: paste ads one after another (offline)")
    p.add_argument("--offline", action="store_true", help="Rules + keyword matching only, no API call")
    p.add_argument("--profile", default=str(DEFAULT_PROFILE), help="Path to a profile JSON")
    p.add_argument("--json", action="store_true", help="Print the result as JSON")
    args = p.parse_args(argv)

    if args.chat:
        from .chat import run
        run(Profile.load(args.profile), sys.stdin,
            prompt=lambda: print("\n> ", end="", flush=True))
        return 0
    if not args.ad:
        p.error("give a job ad file, or use --chat")

    ad_text = sys.stdin.read() if args.ad == "-" else Path(args.ad).read_text(encoding="utf-8")
    profile = Profile.load(args.profile)

    if args.offline:
        result = screen_offline(ad_text, profile)
    else:
        from .agent import screen_with_claude  # imports anthropic only when needed
        result = screen_with_claude(ad_text, profile)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print_report(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
