import pytest

from openapi_redactor.redact import PLACEHOLDER, find_credentials, redact, redact_free_text


def test_a_sensitive_property_sample_is_redacted_and_others_are_kept():
    doc = {
        "components": {
            "schemas": {
                "Login": {
                    "properties": {
                        "password": {"type": "string", "example": "hunter2"},
                        "email": {"type": "string", "example": "a@example.com"},
                    }
                }
            }
        }
    }
    out, changed = redact(doc)
    props = out["components"]["schemas"]["Login"]["properties"]
    assert props["password"] == {"type": "string", "example": PLACEHOLDER}
    assert props["email"]["example"] == "a@example.com"
    assert changed == ["$.components.schemas.Login.properties.password.example"]


def test_a_sensitive_parameter_default_is_redacted_by_its_name():
    doc = {
        "parameters": [{"name": "Authorization", "in": "header", "schema": {"type": "string", "default": "Bearer x"}}]
    }
    out, changed = redact(doc)
    assert out["parameters"][0]["schema"]["default"] == PLACEHOLDER
    assert changed == ["$.parameters[0].schema.default"]


def test_examples_maps_are_replaced_with_a_placeholder_value():
    doc = {"token": {"examples": {"one": {"value": "abc"}}}}
    out, _ = redact(doc)
    assert out["token"]["examples"] == {"redacted": {"value": PLACEHOLDER}}


def test_the_input_is_not_modified():
    doc = {"password": {"example": "x"}}
    redact(doc)
    assert doc == {"password": {"example": "x"}}


def test_the_rule_is_conservative_and_says_so():
    # a sample under a path that contains a sensitive word is redacted too
    out, changed = redact({"/tokens": {"get": {"responses": {"200": {"example": "ok"}}}}})
    assert out["/tokens"]["get"]["responses"]["200"]["example"] == PLACEHOLDER
    assert changed


# Free-text credential scanning


@pytest.mark.parametrize(
    "text, kind, secret",
    [
        ("Call with Authorization: Bearer 7f3c9a1e5b2d4f6a8c0e2b4d.", "bearer-token", "7f3c9a1e5b2d4f6a8c0e2b4d"),
        ("Mirror at https://svc-user:Winter2026!@staging.example.com", "url-credentials", "svc-user:Winter2026!"),
        ("Pass api_key=ak_51Hx9q2 in the query", "assigned-secret", "ak_51Hx9q2"),
        ('Set password: "hunter22" for the demo', "assigned-secret", '"hunter22"'),
        ("Bucket key AKIAIOSFODNN7EXAMPLE here", "aws-access-key", "AKIAIOSFODNN7EXAMPLE"),
        ("Use sk_live_abc123 in staging", "stripe-key", "sk_live_abc123"),
        ("Token ghp_abcdefghijklmnopqrstuvwxyz0123 works", "github-token", "ghp_abcdefghijklmnopqrstuvwxyz0123"),
        ("Hook xoxb-1234567890-abcdef", "slack-token", "xoxb-1234567890-abcdef"),
        (
            "Sample eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz end",
            "jwt",
            "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz",
        ),
        ("-----BEGIN RSA PRIVATE KEY-----\nMIIB\n-----END RSA PRIVATE KEY-----", "private-key-block", None),
    ],
)
def test_credential_shapes_are_found(text, kind, secret):
    [(found_kind, start, end)] = find_credentials(text)
    assert found_kind == kind
    if secret is not None:
        assert text[start:end] == secret


@pytest.mark.parametrize(
    "text",
    [
        "The password field is never returned.",
        "token: string",
        "password: the user's password",
        "The token=abcdef is fine",
        "Token fields are opaque strings.",
        "See https://docs.example.com/auth for details",
    ],
)
def test_prose_about_credentials_is_left_alone(text):
    assert find_credentials(text) == []


def test_free_text_redaction_replaces_only_the_match_and_reports_the_path():
    doc = {
        "info": {"title": "T", "description": "Use Bearer abcdefghijklmnop1234 to call."},
        "paths": {"/a": {"get": {"summary": "key AKIAIOSFODNN7EXAMPLE", "description": "Plain text"}}},
        "components": {"schemas": {"S": {"properties": {"description": {"type": "string", "example": "x"}}}}},
    }
    out, found = redact_free_text(doc)
    assert out["info"]["description"] == f"Use Bearer {PLACEHOLDER} to call."
    assert out["paths"]["/a"]["get"]["summary"] == f"key {PLACEHOLDER}"
    assert out["paths"]["/a"]["get"]["description"] == "Plain text"
    # A property called `description` is a schema, not free text, and is left as it was.
    assert out["components"] == doc["components"]
    assert found == [("$.info.description", "bearer-token"), ("$.paths./a.get.summary", "aws-access-key")]
    assert doc["info"]["description"].endswith("1234 to call.")  # the input is not modified


# Regression tests for defects fixed before the first release


def test_list_form_examples_under_a_sensitive_name_stay_a_list():
    doc = {"properties": {"password": {"type": "string", "examples": ["hunter2", "s3cret!"]}}}
    out, changed = redact(doc)
    assert out["properties"]["password"]["examples"] == [PLACEHOLDER, PLACEHOLDER]
    assert changed == ["$.properties.password.examples"]


def test_sensitive_keys_inside_a_whole_example_payload_are_redacted():
    body = {"example": {"email": "a@example.com", "password": "correct-horse-battery", "profile": {"api_key": 7}}}
    jwt = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz"
    doc = {
        "paths": {
            "/login": {
                "post": {
                    "requestBody": {"content": {"application/json": body}},
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {
                                    "examples": {"ok": {"summary": "Signed in", "value": {"access_token": jwt}}}
                                }
                            }
                        }
                    },
                }
            }
        }
    }
    out, changed = redact(doc)
    op = out["paths"]["/login"]["post"]
    assert op["requestBody"]["content"]["application/json"]["example"] == {
        "email": "a@example.com",
        "password": PLACEHOLDER,
        "profile": {"api_key": PLACEHOLDER},
    }
    ok = op["responses"]["200"]["content"]["application/json"]["examples"]["ok"]
    assert ok == {"summary": "Signed in", "value": {"access_token": PLACEHOLDER}}
    assert changed == [
        "$.paths./login.post.requestBody.content.application/json.example.password",
        "$.paths./login.post.requestBody.content.application/json.example.profile.api_key",
        "$.paths./login.post.responses.200.content.application/json.examples.ok.value.access_token",
    ]


def test_a_default_response_and_a_property_named_default_are_not_treated_as_samples():
    doc = {
        "paths": {"/auth/token": {"post": {"responses": {"default": {"description": "Error"}}}}},
        "components": {
            "schemas": {
                "CardToken": {
                    "properties": {"default": {"type": "boolean"}, "last4": {"type": "string", "example": "4242"}}
                }
            }
        },
    }
    out, changed = redact(doc)
    assert out["paths"]["/auth/token"]["post"]["responses"]["default"] == {"description": "Error"}
    assert out["components"]["schemas"]["CardToken"]["properties"]["default"] == {"type": "boolean"}
    assert changed == ["$.components.schemas.CardToken.properties.last4.example"]


def test_a_non_sensitive_sample_is_kept_unchanged():
    doc = {"properties": {"page": {"type": "integer", "default": 1, "examples": [{"page": 2, "token": None}]}}}
    out, changed = redact(doc)
    assert out == doc and changed == []


def test_credentials_in_server_urls_are_replaced():
    doc = {"servers": [{"url": "https://svc:Winter2026!@internal.example.com/v1"}], "paths": {}}
    out, found = redact_free_text(doc)
    assert out["servers"][0]["url"] == f"https://{PLACEHOLDER}@internal.example.com/v1"
    assert found == [("$.servers[0].url", "url-credentials")]
