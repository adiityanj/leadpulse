"""Offline regression checks for the local policy and sandbox evaluation."""

import hashlib
import json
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


def test_challenge_labels_are_frozen_and_distinct_from_v1():
    data = evaluate.cases("challenge")
    raw = json.dumps(data, sort_keys=True).encode()
    assert hashlib.sha256(raw).hexdigest() == (
        "60fd72b34f68f6f2a72fea231b4f2c412c5ce6fdee22bc5a1c1a5bbe7ff828a0"
    )
    combined = evaluate.cases("cases") + data
    assert len({row["id"] for row in combined}) == len(combined)
    assert len({" ".join(row["text"].casefold().split()) for row in combined}) == len(combined)


def test_challenge_does_not_trade_one_miss_for_another():
    # Keep the observed mistakes separate from the answer key. A change in
    # either direction warrants reviewing the specific question and evidence.
    misses = {
        "C03": None,
        "C04": "KB-02",
        "C06": "KB-03",
        "C08": "KB-01",
        "C10": "KB-02",
        "C11": None,
        "C12": "KB-03",
    }
    stats, rows = evaluate.measure(evaluate.cases("challenge"), baseline=False)
    assert {r["id"]: r["citation"] for r in rows if not r["correct"]} == misses
    assert stats["false_abstain"] == 2 and stats["valid"] == 6
    for row in rows:
        assert row["actual"] == row["intent"], row["id"]
        if row["citation"]:
            assert row["citation"] in row["sources"], row["id"]
            assert row["quote"] == evaluate.FAQ[row["citation"]][1], row["id"]
        else:
            assert not row["quote"], row["id"]
