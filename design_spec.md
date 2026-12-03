# Design Spec: openapi-redactor

> **As built (2026-11-24).** The shipped v0.1.0 is narrower than this spec:
> - It only replaces `example`, `examples`, and `default` values under sensitive-looking names, and credential-shaped substrings in `description`/`summary`/`title`. It does **not** remove or rewrite internal hosts/servers, private tags, or hidden endpoints.
> - There is no policy file; the pattern is fixed in code. The CLI is `openapi-redact IN.json OUT.json` (argparse), with only `--version` besides.
> - JSON only (no YAML). The output is not validated against the OpenAPI schema, and list-form `examples` becomes an object (see `issues.md`).
> - The summary is printed to stdout, not written alongside the output spec.

## Goal
Build a Python CLI that removes internal hosts, private tags, internal examples, tokens, and hidden endpoints from OpenAPI documents.

## V1 Scope
- Read OpenAPI YAML or JSON
- Apply configurable redaction rules
- Emit sanitized output and summary

## Non-Goals
- No governance workflow
- No spec registry
