import json

from openapi_redactor.cli import main


def test_the_example_report_matches_the_committed_output(examples, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(examples.parent)
    out = tmp_path / "out.json"
    assert main(["examples/orders.json", str(out)]) == 0
    assert capsys.readouterr().out == (examples / "expected-report.txt").read_text(encoding="utf-8")
    text = out.read_text(encoding="utf-8")
    assert "correct-horse-battery" not in text and "sk_live_abc123" not in text


def test_a_non_openapi_file_exits_two(tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text(json.dumps({"hello": 1}), encoding="utf-8")
    assert main([str(bad), str(tmp_path / "out.json")]) == 2
    assert "paths object" in capsys.readouterr().err


def test_free_text_credentials_example_matches_the_committed_report(examples, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(examples.parent)
    out = tmp_path / "out.json"
    assert main(["examples/support-api.json", str(out)]) == 0
    assert capsys.readouterr().out == (examples / "expected-support-report.txt").read_text(encoding="utf-8")
    text = out.read_text(encoding="utf-8")
    for secret in ("7f3c9a1e5b2d4f6a8c0e2b4d", "Winter2026!", "ak_51Hx9q2", "AKIAIOSFODNN7EXAMPLE"):
        assert secret not in text
    assert "The password field is never returned." in text
    json.loads(text)


def test_paths_must_be_an_object(tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text(json.dumps({"openapi": "3.0.3", "paths": "nope"}), encoding="utf-8")
    assert main([str(bad), str(tmp_path / "out.json")]) == 2
    assert "paths object" in capsys.readouterr().err
    assert not (tmp_path / "out.json").exists()


def test_an_unwritable_output_is_a_one_line_error(examples, tmp_path, capsys):
    out = tmp_path / "missing-dir" / "out.json"
    assert main([str(examples / "orders.json"), str(out)]) == 2
    captured = capsys.readouterr()
    assert captured.err.startswith("openapi-redact: cannot write ") and "Traceback" not in captured.err
    assert captured.out == ""


def test_the_output_cannot_overwrite_the_input(examples, tmp_path, monkeypatch, capsys):
    source = tmp_path / "spec.json"
    original = (examples / "orders.json").read_text(encoding="utf-8")
    source.write_text(original, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["spec.json", str(source)]) == 2
    assert "different file" in capsys.readouterr().err
    assert source.read_text(encoding="utf-8") == original
