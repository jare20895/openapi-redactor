# Backlog

- [ ] Allowlist of paths that are never redacted.
- [x] Scan `description` fields for obvious credentials and report them (also `summary` and `title`; the match is replaced).
- [ ] Read YAML documents.
- [x] Keep list-form `examples` a list (replace each item) so OpenAPI 3.1 schemas stay valid.
- [x] Inspect keys inside whole example payloads (media-type `example`/`examples[*].value`).
- [x] Scan `servers[].url` (and the other URL fields) for `user:password@` credentials.
- [x] Check that `paths` is an object.
- [ ] Check the `openapi` version (3.0/3.1) and accept 3.1 documents without `paths`.
- [ ] Planned in the spec but not built: remove or rewrite internal hosts/servers, strip private tags, drop explicitly hidden endpoints (for example `x-internal: true`), a policy file for removable tags and fields, and a validity check of the redacted output.
- [ ] Publish and tag `v0.1.0` (deferred until the repository is published).
