"""Command-line entry point: `openapi-redact IN.json OUT.json` writes the redacted document and lists the changed paths."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .redact import redact, redact_free_text

EXIT_OK = 0
EXIT_INVALID = 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="openapi-redact", description="Redact sample values of sensitive fields in an OpenAPI document."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        document = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"openapi-redact: cannot read {args.input}: {exc}", file=sys.stderr)
        return EXIT_INVALID
    if not isinstance(document, dict) or not isinstance(document.get("paths"), dict):
        print("openapi-redact: expected an OpenAPI document with a paths object", file=sys.stderr)
        return EXIT_INVALID
    if _same_file(args.input, args.output):
        print("openapi-redact: the output must be a different file from the input", file=sys.stderr)
        return EXIT_INVALID
    redacted, changed = redact(document)
    redacted, credentials = redact_free_text(redacted)
    try:
        args.output.write_text(json.dumps(redacted, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        print(f"openapi-redact: cannot write {args.output}: {exc.strerror or exc}", file=sys.stderr)
        return EXIT_INVALID
    for path in changed:
        print(f"redacted: {path}")
    for path, kind in credentials:
        print(f"credential in free text: {path} ({kind})")
    print(f"{len(changed)} value{'s' if len(changed) != 1 else ''} redacted")
    if credentials:
        count = len(credentials)
        print(f"{count} credential-like string{'s' if count != 1 else ''} replaced in free text; check the source spec")
    return EXIT_OK


def _same_file(first: Path, second: Path) -> bool:
    try:
        return first.resolve() == second.resolve() or (second.exists() and first.samefile(second))
    except OSError:
        return False
