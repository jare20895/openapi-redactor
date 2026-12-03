"""Replace example and default values under sensitive-looking names with a placeholder.

A value is in a sensitive context when any enclosing key, or the `name` of an enclosing parameter, matches the pattern.
Only sample values are changed: `example`, `examples`, and `default`. Schema types and names are kept, so the document
stays useful. This is deliberately conservative: a sample under a path such as /tokens is redacted too.
Inside a sample that is not in a sensitive context, the value under any key that matches the pattern is replaced, so a
whole request body example such as {"email": ..., "password": ...} loses its password but keeps the email.
The report lists each path that was changed, never the value.
"""

from __future__ import annotations

import re
from typing import Any

SENSITIVE = re.compile(
    r"(password|passwd|secret|token|api[_-]?key|authorization|card[_-]?number|cvv|ssn|private[_-]?key)", re.IGNORECASE
)
PLACEHOLDER = "REDACTED"
VALUE_KEYS = ("example", "examples", "default")
# Objects whose keys are names chosen by the spec author (property names, response codes, media types, component
# names), not OpenAPI keywords. A property called `default` or the `default` response is not a sample value.
NAME_MAPS = frozenset(
    {
        "properties",
        "patternProperties",
        "dependentSchemas",
        "$defs",
        "definitions",
        "responses",
        "content",
        "headers",
        "encoding",
        "variables",
        "schemas",
        "parameters",
        "requestBodies",
        "securitySchemes",
        "links",
        "callbacks",
        "pathItems",
        "webhooks",
        "paths",
    }
)


def redact(document: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Return a redacted copy and the paths changed. The input is not modified."""
    changed: list[str] = []
    out = _walk(document, "$", False, changed)
    return out, changed


def _is_sensitive(name: object) -> bool:
    return isinstance(name, str) and SENSITIVE.search(name) is not None


def _walk(node: Any, path: str, sensitive: bool, changed: list[str], names: bool = False) -> Any:
    """Walk the document. `names` is true for a map whose keys are author-chosen names (see NAME_MAPS)."""
    if isinstance(node, dict):
        result: dict[str, Any] = {}
        if names:
            for key, value in node.items():
                result[key] = _walk(value, f"{path}.{key}", sensitive or _is_sensitive(key), changed)
            return result
        here = sensitive or _is_sensitive(node.get("name"))
        for key, value in node.items():
            child_path = f"{path}.{key}"
            if key in VALUE_KEYS and here:
                changed.append(child_path)
                result[key] = _placeholder_for(key, value)
            elif key in VALUE_KEYS:
                result[key] = _walk_sample(value, child_path, False, changed)
            else:
                result[key] = _walk(value, child_path, here or _is_sensitive(key), changed, key in NAME_MAPS)
        return result
    if isinstance(node, list):
        return [_walk(item, f"{path}[{i}]", sensitive, changed) for i, item in enumerate(node)]
    return node


def _placeholder_for(key: str, value: Any) -> Any:
    if key != "examples":
        return PLACEHOLDER
    if isinstance(value, list):
        # OpenAPI 3.1 / JSON Schema `examples` is a list: keep it a list so the schema stays valid.
        return [PLACEHOLDER for _ in value]
    return {"redacted": {"value": PLACEHOLDER}}


def _walk_sample(node: Any, path: str, sensitive: bool, changed: list[str]) -> Any:
    """Walk a sample value: every scalar under a key that matches the pattern is replaced. The shape is kept."""
    if isinstance(node, dict):
        return {
            key: _walk_sample(value, f"{path}.{key}", sensitive or _is_sensitive(key), changed)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_walk_sample(item, f"{path}[{i}]", sensitive, changed) for i, item in enumerate(node)]
    if sensitive and node is not None:
        changed.append(path)
        return PLACEHOLDER
    return node


# Free text: `description`, `summary`, and `title` strings, and URL fields such as `servers[].url`, are scanned for
# credential-shaped substrings. Only the matched part is replaced, so the rest of the sentence or URL is kept. The
# patterns are for obvious, well-known shapes; a password written as plain prose is not found.
TEXT_KEYS = (
    "description",
    "summary",
    "title",
    "url",
    "authorizationUrl",
    "tokenUrl",
    "refreshUrl",
    "openIdConnectUrl",
    "externalValue",
)
CREDENTIAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private-key-block",
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)", re.DOTALL),
    ),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("stripe-key", re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[0-9A-Za-z]{6,}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[0-9A-Za-z]{20,}\b")),
    ("slack-token", re.compile(r"\bxox[abprs]-[0-9A-Za-z-]{10,}\b")),
    ("jwt", re.compile(r"\beyJ[0-9A-Za-z_-]{8,}\.[0-9A-Za-z_-]{8,}\.[0-9A-Za-z_-]{8,}")),
    ("bearer-token", re.compile(r"(?<=\bBearer )[0-9A-Za-z._~+/=-]{15,}[0-9A-Za-z_~+/=-]")),
    ("url-credentials", re.compile(r"(?<=://)[^\s/:@]+:[^\s/@]+(?=@)")),
    # `password=hunter2`, `api_key: "abc123xyz"`: the value must hold a digit or symbol, so prose such as
    # "token: string" is left alone.
    (
        "assigned-secret",
        re.compile(
            r"(?i)\b(?:password|passwd|secret|api[_-]?key|token)\s?[:=]\s?"
            r"(?P<v>[\"']?(?=[^\s\"',;]*[0-9!#$%&*+/=?@^_~-])[^\s\"',;]{6,}[\"']?)"
        ),
    ),
)


def find_credentials(text: str) -> list[tuple[str, int, int]]:
    """Credential-shaped spans in `text` as (kind, start, end), earliest first, without overlaps.

    Patterns are tried in order, so a more specific shape (a Stripe key) wins over a generic one at the same place.
    """
    spans: list[tuple[str, int, int]] = []
    for kind, pattern in CREDENTIAL_PATTERNS:
        for match in pattern.finditer(text):
            # A pattern with a `v` group marks only the value as the credential, not the key before it.
            begin, finish = match.span("v") if "v" in pattern.groupindex else match.span()
            if not any(begin < end and start < finish for _, start, end in spans):
                spans.append((kind, begin, finish))
    return sorted(spans, key=lambda span: span[1])


def redact_free_text(document: Any) -> tuple[Any, list[tuple[str, str]]]:
    """Return a copy with credential-shaped substrings in free text replaced, and (path, kind) for each one."""
    found: list[tuple[str, str]] = []
    return _walk_text(document, "$", found), found


def _walk_text(node: Any, path: str, found: list[tuple[str, str]]) -> Any:
    if isinstance(node, dict):
        result: dict[str, Any] = {}
        for key, value in node.items():
            child_path = f"{path}.{key}"
            if key in TEXT_KEYS and isinstance(value, str):
                spans = find_credentials(value)
                for kind, start, end in reversed(spans):
                    value = value[:start] + PLACEHOLDER + value[end:]
                found.extend((child_path, kind) for kind, _, _ in spans)
                result[key] = value
            else:
                result[key] = _walk_text(value, child_path, found)
        return result
    if isinstance(node, list):
        return [_walk_text(item, f"{path}[{i}]", found) for i, item in enumerate(node)]
    return node
