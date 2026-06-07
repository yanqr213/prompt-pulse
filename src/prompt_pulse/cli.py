from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .core import PulseInputError, load_suite, report_to_junit_xml, run_suite


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="prompt-pulse",
        description="Run regression checks for prompt templates and variables.",
    )
    parser.add_argument("case_file", help="Path to a JSON case file. YAML works when PyYAML is installed.")
    parser.add_argument("-o", "--output", help="Write JSON report to this path instead of stdout.")
    parser.add_argument("--junit", help="Write a JUnit XML report to this path.")
    parser.add_argument(
        "--case",
        dest="case_filters",
        action="append",
        default=[],
        metavar="GLOB",
        help="Only run cases whose name matches this glob. May be used more than once.",
    )
    parser.add_argument(
        "--tag",
        dest="tag_filters",
        action="append",
        default=[],
        metavar="TAG",
        help="Only run cases with this tag. May be used more than once.",
    )
    parser.add_argument(
        "--exclude-tag",
        dest="exclude_tag_filters",
        action="append",
        default=[],
        metavar="TAG",
        help="Skip cases with this tag. May be used more than once.",
    )
    parser.add_argument(
        "--strict-variables",
        action="store_true",
        help="Fail when a variable set includes keys that are not used by the template.",
    )
    parser.add_argument("--pretty", action="store_true", help="Pretty-print JSON output.")
    parser.add_argument("--no-rendered", action="store_true", help="Do not include rendered prompt text in the report.")
    parser.add_argument("--no-fail", action="store_true", help="Exit with 0 even when checks fail.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        suite = load_suite(args.case_file)
        report = run_suite(
            suite,
            include_rendered=not args.no_rendered,
            case_filters=args.case_filters,
            tag_filters=args.tag_filters,
            exclude_tag_filters=args.exclude_tag_filters,
            strict_variables=True if args.strict_variables else None,
        )
    except PulseInputError as exc:
        print(f"prompt-pulse: {exc}", file=sys.stderr)
        return 2

    indent = 2 if args.pretty else None
    output = json.dumps(report, ensure_ascii=False, indent=indent)
    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
    else:
        print(output)
    if args.junit:
        Path(args.junit).write_text(report_to_junit_xml(report), encoding="utf-8")

    has_problem = report["summary"]["failed"] or report["summary"]["errored"]
    if has_problem and not args.no_fail:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
