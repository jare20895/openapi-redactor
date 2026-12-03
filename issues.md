# Issues

- [ ] Over-redaction: names that contain a sensitive word anywhere in an enclosing key are redacted, which can hide ordinary samples.
- [ ] Free-text scanning finds known shapes only; a password written as an ordinary word, or a vendor token format not in the list, is missed.
- [ ] `examples` replaced with a single entry changes the document's example names.
- [ ] YAML documents are not read.
- [ ] Inside example payloads only key names are checked. A credential under a non-sensitive key (`"jwt": "eyJ..."`, or a plain list of strings) is kept; the free-text shapes are not applied to sample values.
- [ ] The OpenAPI version is not checked. A Swagger 2.0 file with a `paths` object is processed and exits 0, and its `x-example` values are not recognised. An OpenAPI 3.1 document without `paths` (webhooks only) is rejected with exit 2.
- [ ] The sensitive pattern matches inside words. A parameter named `classname` matches `ssn`, so `openapi-redact` reports `redacted: $.paths./a.get.parameters[0].schema.default` for `{"name": "classname", "in": "query", "schema": {"default": "x"}}` (2026-11-24). This is the conservative rule working as designed (it over-redacts, never under-redacts); a word-boundary match would miss names such as `userPassword` and `accessToken`. Also, the `name` check applies to any object with a `name` field, not only parameters.
