# Validation

The first run (below) was from the project folder on Linux with Python 3.12, pytest 8, and ruff 0.5 (in a virtualenv); the latest run is in "Fixes Before Release". A fresh virtualenv ran the non-editable `pip install .` check of the installed `openapi-redact` command against the golden report.

## Commands Run

```bash
pytest -q
ruff check src tests
openapi-redact examples/orders.json <scratch>/orders-public.json   # report saved to examples/expected-report.txt
```

## Output Produced

- `pytest -q`: `7 passed`. (This was the count at the time; the suite is now 33 tests, see "Fixes Before Release" below.) Covers a sensitive property's example redacted while the email example is kept; a sensitive parameter default redacted through its name; the `examples` map replaced by a placeholder; the input not modified; the conservative rule (a path containing `token` is redacted); the example report and the absence of the secret strings in the output file; and a non-OpenAPI file exiting 2.
- `ruff check src tests`: `All checks passed!`
- The report: `redacted: $.paths./login.post....properties.password.example`, `redacted: $.paths./orders.get.parameters[0].schema.default`, then `2 values redacted`.
- The installed `openapi-redact` command matched the golden report (after the entry-point name fix above).

## Bugs found during validation

- **The console script had the wrong name.** `pp.sh` named the script `openapi-redactor` from the directory, but the documentation says `openapi-redact`. The first installed check failed with "No such file", and the earlier note that the installed command matched was not true at that point. The entry point is now `openapi-redact`, and the installed command was run again and matched the golden report.
- **A sensitive parameter's default was missed.** The first version used only the nearest key as the context. The `api_key` header parameter's default lives under its `schema`, so the nearest key was `schema` and the default was kept. Found by checking the output for the secret string. The rule now carries the sensitive context down through the whole subtree, and the parameter's `name` counts.
- **A test asserted a no-op replacement.** The CLI test had a leftover `.replace` on the expected output that changed nothing. It was removed.

## Why the output is correct

- `password` is a property whose schema has an `example`. The context is sensitive, so the example is replaced. The `email` sibling is not sensitive, so its example is kept.
- The `api_key` header parameter is sensitive by name, so its schema's `default` is replaced.
- The output file contains neither `correct-horse-battery` nor `sk_live_abc123`.

## Free-Text Credential Scan (2026-11-24)

Run in a project virtualenv (`python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`, Python 3.13).

```text
$ pytest -q
25 passed in 0.03s
$ ruff check src tests
All checks passed!
$ ruff format --check src tests
7 files already formatted
$ openapi-redact examples/orders.json <scratch>/o.json | diff - examples/expected-report.txt
(no differences)
$ openapi-redact examples/support-api.json <scratch>/support-public.json
credential in free text: $.info.description (bearer-token)
credential in free text: $.servers[0].description (url-credentials)
credential in free text: $.paths./tickets.get.description (assigned-secret)
credential in free text: $.paths./exports.post.description (aws-access-key)
0 values redacted
4 credential-like strings replaced in free text; check the source spec
```

In the written file the four descriptions read `... Authorization: Bearer REDACTED.`, `Staging mirror at https://REDACTED@staging.example.com`, `Pass api_key=REDACTED in the query ... The password field is never returned.`, and `Uploads to the bucket with key REDACTED (rotate before launch).` The `Token fields are opaque strings.` response description was not changed. The first run ate the full stop after the bearer token; the pattern now cannot end with `.`, and the test fixture checks it.

New tests: 10 credential shapes found with the exact span, 6 prose sentences not matched, a document-level test (only the match replaced, a schema property named `description` left alone, input not modified), and a CLI golden test for `examples/support-api.json`.

## Docs Review (2026-11-24)

A docs review checked the README against the code and reproduced these behaviours (Python 3.13, project `.venv`). They were recorded in `issues.md` at the time; all but the version check and YAML were fixed on 2026-12-03 (see the next section). The output below is the behaviour before those fixes.

```text
$ openapi-redact list-examples.json out.json      # 3.1 schema property password with "examples": ["hunter2"]
redacted: $.components.schemas.Login.properties.password.examples
1 value redacted
# out.json: "examples": {"redacted": {"value": "REDACTED"}}   (list became an object)
$ openapi-redact payload.json out.json            # media-type example with a password, response example with a JWT, servers[0].url with user:password@
0 values redacted
# grep finds all three secrets in out.json
$ openapi-redact swagger2.json out.json           # {"swagger": "2.0", "paths": {}}
0 values redacted                                 # exit 0
$ openapi-redact openapi.yaml out.json
openapi-redact: cannot read openapi.yaml: Expecting value: line 1 column 1 (char 0)   # exit 2
$ openapi-redact examples/orders.json missing-dir/x.json
Traceback ... FileNotFoundError ...               # exit 1
```

## Fixes Before Release (2026-12-03)

Run in a scratch copy of the project on Linux with Python 3.13.18, pytest 9.2.0, and ruff 0.17.6, using the release test command (`python3 -m venv .venv && . .venv/bin/activate && pip install -q -e ".[dev]" && pytest -q && ruff check src tests`), then a non-editable `pip install .` in a second virtualenv for the installed-command checks.

Defects fixed, each with a regression test that fails on the previous code:

- **List-form `examples` became an object.** Under a sensitive name, `"examples": ["hunter2"]` now becomes `["REDACTED"]` (one placeholder per item), so an OpenAPI 3.1 schema stays valid. Maps are still replaced by `{"redacted": {"value": "REDACTED"}}`.
- **Whole example payloads leaked.** A sample that is not in a sensitive context is now walked, and every value under a key that matches the pattern is replaced and reported by its own path. The `password` in a request-body example and the `access_token` JWT in a response example are now redacted; the `email` next to them is kept.
- **The `default` response and properties named `default` were destroyed.** In a sensitive context (for example under `/auth/token` or in a `CardToken` schema), `responses.default` and a property called `default` were replaced by the string `REDACTED`, which removed a whole response object or property schema. Keys of name maps (`properties`, `responses`, `content`, `headers`, `schemas`, and similar) are now treated as names, not sample keywords.
- **Credentials in `servers[].url` were not caught.** URL fields (`url`, `authorizationUrl`, `tokenUrl`, `refreshUrl`, `openIdConnectUrl`, `externalValue`) are now scanned with the free-text shapes, so `https://svc:Winter2026!@internal.example.com` becomes `https://REDACTED@internal.example.com`.
- **`paths` of any type was accepted.** `{"paths": "nope"}` now exits 2, matching the error message and the documented "paths object" check.
- **An unwritable output crashed** with a `FileNotFoundError` traceback and exit 1. It is now one line on stderr and exit 2.
- **The output could overwrite the input.** `openapi-redact spec.json spec.json` replaced the source spec with the redacted copy. It now exits 2 and leaves the source as it was.

Left as documented limits: YAML input, the OpenAPI version check, matching inside words (`classname` contains `ssn`; deliberate over-redaction), the single `redacted` entry for `examples` maps, and credentials under non-sensitive keys inside payloads.

```text
$ pytest -q
.................................                                        [100%]
33 passed in 0.05s
$ ruff check src tests
All checks passed!
$ ruff format --check src tests
7 files already formatted
$ openapi-redact examples/orders.json <scratch>/o.json | diff - examples/expected-report.txt && echo same
same
$ openapi-redact examples/support-api.json <scratch>/s.json | diff - examples/expected-support-report.txt && echo same
same
$ openapi-redact list-examples.json out.json      # 3.1 schema property password with "examples": ["hunter2"]
redacted: $.components.schemas.Login.properties.password.examples
1 value redacted
# out.json: "examples": ["REDACTED"]
$ openapi-redact payload.json out.json            # media-type example with a password, response example with a JWT, servers[0].url with user:password@
redacted: $.paths./login.post.requestBody.content.application/json.example.password
redacted: $.paths./login.post.responses.200.content.application/json.examples.ok.value.access_token
credential in free text: $.servers[0].url (url-credentials)
2 values redacted
1 credential-like string replaced in free text; check the source spec
# grep finds none of the three secrets in out.json
$ openapi-redact default-response.json out.json   # /auth/token default response, CardToken schema with a "default" property
redacted: $.components.schemas.CardToken.properties.last4.example
1 value redacted
$ openapi-redact paths-string.json out.json       # {"paths": "nope"}
openapi-redact: expected an OpenAPI document with a paths object      # exit 2
$ openapi-redact examples/orders.json missing-dir/x.json
openapi-redact: cannot write missing-dir/x.json: No such file or directory   # exit 2
$ openapi-redact spec.json spec.json
openapi-redact: the output must be a different file from the input   # exit 2
```

Both committed example reports are unchanged by these fixes. New tests (8): list-form examples kept a list, keys inside whole payloads, the `default` response and a `default` property kept, a non-sensitive sample left unchanged, a credential in `servers[].url`, `paths` that is not an object, an unwritable output, and the output naming the input.

## Not Verified

- Real third-party specifications with free-text credentials; only the synthetic `examples/support-api.json` was run.
