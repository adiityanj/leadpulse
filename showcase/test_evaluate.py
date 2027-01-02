"""Offline regression checks for the local policy and sandbox evaluation."""

import sys

from . import evaluate


def test_challenge_cli_preserves_saved_benchmark(tmp_path, monkeypatch, capsys):
    saved = {}
    for name in ("challenge-v1.psv", "results.json", "REPORT.md"):
        path = tmp_path / name
        saved[path] = (evaluate.ROOT / name).read_bytes()
        path.write_bytes(saved[path])
    monkeypatch.setattr(evaluate, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["evaluate", "--challenge"])
    evaluate.main()
    output = capsys.readouterr().out
    assert "First hit 8/20 correct, 12/12 unsupported drafts" in output
    assert "Rules 13/20 correct, 5/12 unsupported drafts" in output
    assert {path: path.read_bytes() for path in tmp_path.iterdir()} == saved
