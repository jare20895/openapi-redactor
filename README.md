# openapi-redactor

`openapi-redact` removes sample values from an OpenAPI 3 document before the document is published. It replaces the `example`, `examples`, and `default` values under any property, parameter, or path whose name looks sensitive (password, token, secret, API key, authorization, card number, and similar). Inside every other sample it replaces the values of sensitive-looking keys, so a whole request-body example keeps its `email` but loses its `password`. The schema, the names, and the other samples are kept, so the published spec still reads well.

## Safe Public Boundary

Reads one local OpenAPI JSON file and writes a redacted copy. It sends nothing. The report lists the paths it changed, never the values.

## Install

```bash
pip install .
# or, for development
pip install -e ".[dev]"
```

Requires Python 3.11 or later (tested on 3.12 and 3.13). No runtime dependencies. The document must be JSON.

## Usage

```bash
openapi-redact openapi.json openapi-public.json
openapi-redact --version
```

The command takes exactly two positional arguments, the input and the output file; there are no other options and no policy file. The redacted document is written to the output path (overwritten if it exists, as 2-space-indented JSON) and the report goes to stdout. The output's parent directory must already exist, and the output must be a different file from the input. `python -m openapi_redactor IN.json OUT.json` works too.

Demo, from the project folder (the output file goes to a scratch location):

```bash
openapi-redact examples/orders.json /path/to/scratch/orders-public.json   # examples/expected-report.txt
```

## What is redacted

- A value in a sensitive context is replaced with `REDACTED`. A context is sensitive when any enclosing key matches the pattern, or the `name` field of any enclosing object (normally a parameter) does.
- `examples` in a sensitive context is replaced with `{"redacted": {"value": "REDACTED"}}`, so the names of the examples are not kept either. The list form (OpenAPI 3.1 / JSON Schema `examples: [...]`) stays a list: each item becomes `REDACTED`, so the schema stays valid.
- The pattern: `password`, `passwd`, `secret`, `token`, `api_key`, `api-key` or `apikey`, `authorization`, `card_number` (also `card-number`, `cardnumber`), `cvv`, `ssn`, `private_key` (also `private-key`, `privatekey`), case-insensitive, matched anywhere inside the key or name.
- Inside a sample that is not in a sensitive context (for example a whole request-body `example`, or a response `examples` entry's `value`), every value under a key that matches the pattern is replaced with `REDACTED` and reported by its own path, for example `...application/json.example.password`. The shape of the sample and its other values are kept. A value under a key that does not match (`"jwt": "eyJ..."`) is kept.
- Keys that are names chosen by the spec author are not mistaken for sample fields: the `default` response under `responses`, or a schema property called `default` or `example`, is kept.

## Free text and URLs

`description`, `summary`, and `title` string values anywhere in the document (including `x-` extensions) are scanned for credential-shaped substrings, and so are the URL fields `url` (as in `servers[].url`), `authorizationUrl`, `tokenUrl`, `refreshUrl`, `openIdConnectUrl`, and `externalValue`. Only the matched part is replaced with `REDACTED`; the rest of the sentence or URL is kept, so `https://svc:pass@host` becomes `https://REDACTED@host`. Each one is reported as `credential in free text: PATH (KIND)`, and a count line is added when any are found.

| Kind | Shape |
| --- | --- |
| `bearer-token` | the token after `Bearer `, 16 characters or more |
| `url-credentials` | `user:password` in `scheme://user:password@host` |
| `assigned-secret` | the value in `password=`, `secret:`, `api_key=`, `token =` and similar, when it is 6+ characters and holds a digit or symbol |
| `aws-access-key` | `AKIA` or `ASIA` and 16 upper-case letters or digits |
| `stripe-key` | `sk_`, `pk_`, or `rk_` then `live_` or `test_` |
| `github-token` | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_`, then 20+ characters |
| `slack-token` | `xoxb-`, `xoxp-`, and similar |
| `jwt` | three base64url parts starting `eyJ` |
| `private-key-block` | a `-----BEGIN ... PRIVATE KEY-----` block |

Prose that talks about credentials ("The password field is never returned.", "token: string") is not matched. A password written as an ordinary word is not found either. Demo:

```bash
openapi-redact examples/support-api.json /path/to/scratch/support-public.json   # examples/expected-support-report.txt
```

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The redacted document was written; the report lists the changes. |
| 2 | The input cannot be read, is not JSON (YAML included), or is not a JSON object with a `paths` object; or the output is the input file, or cannot be written (for example its directory does not exist). Nothing is written and the reason is printed on one line. |

The `openapi`/`swagger` version is not checked, so a Swagger 2.0 file with a `paths` object is processed and exits 0 (Swagger 2.0 `x-example` values are not recognised). An OpenAPI 3.1 document without `paths` (webhooks only) exits 2.

## Limits

- The rule is conservative on purpose. A sample under a path such as `/tokens`, or a property named `tokenized_by`, is redacted too. Review the changes.
- Free text is scanned only for the shapes listed above, and only in `description`, `summary`, `title`, and the URL fields. Other fields are not changed. Check them by hand.
- Only JSON documents are read.
- Inside example payloads only the key names are checked: a token under a key such as `jwt` or `value`, or in an array of plain strings, is kept. Check request and response examples by hand.
- `examples` maps under a sensitive name are replaced by a single `redacted` entry, so the example names change.
- The pattern matches inside words: `ssn` matches `classname`, `token` matches `tokenized_by`.
- The tool does not remove servers/hosts, tags, `x-internal`/hidden operations, or whole endpoints, and it does not validate the output against the OpenAPI schema.
- Redaction is for sample values. A real secret in a spec should be removed from the source, not only from the published copy.

## Non-goals

- Scanning the whole spec for secrets. Use a secret scanner for that.
- Editing the source spec.

## Development

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests
```

See [validation.md](validation.md) for the executed evidence, [issues.md](issues.md) for known defects, and [backlog.md](backlog.md) for planned work.
