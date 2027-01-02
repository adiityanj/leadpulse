"""Offline regression checks for the local policy and sandbox evaluation."""

import hashlib
import json
import sys

import pytest

from . import evaluate
from .store import Store


def operation(scenario):
    return next(row for row in evaluate.cases("operations") if row["scenario"] == scenario)


@pytest.mark.parametrize("fault", ["route", "response", "extra_ticket"])
def test_delivery_requires_the_exact_approved_effect(monkeypatch, fault):
    sandbox = Store.sandbox

    async def corrupted(store, tenant, claimed):
        if fault == "extra_ticket":
            await sandbox(store, "b", claimed)
        if fault == "route":
            claimed = dict(claimed, route="Specialist")
        if fault == "response":
            claimed = dict(claimed, draft="Unapproved response")
        return await sandbox(store, tenant, claimed)

    monkeypatch.setattr(Store, "sandbox", corrupted)
    assert evaluate.drill(operation("duplicate"))["actual"] == "effect mismatch"


def test_invalid_intake_cannot_pass_on_a_later_review_error(monkeypatch):
    post = evaluate.TestClient.post

    def skip_consent(client, path, **kwargs):
        if path == "/requests":
            kwargs["json"]["consent"] = True
        return post(client, path, **kwargs)

    # Unknown has no draft. Its approval would also produce HTTP 422.
    monkeypatch.setattr(evaluate.TestClient, "post", skip_consent)
    assert evaluate.drill(operation("consent"))["actual"] == "invalid intake accepted"


def test_denied_review_cannot_hide_a_write(monkeypatch):
    post = evaluate.TestClient.post

    def write_before_denial(client, path, **kwargs):
        if path.startswith("/requests/"):
            post(client, path, json=kwargs["json"]).raise_for_status()
        return post(client, path, **kwargs)

    monkeypatch.setattr(evaluate.TestClient, "post", write_before_denial)
    assert evaluate.drill(operation("foreign_write"))["actual"] == "unexpected write"


def test_rerun_reproduces_all_ten_sandbox_traces_in_temporary_files(tmp_path, monkeypatch):
    published = json.loads((evaluate.ROOT / "results.json").read_bytes())
    for name in ("cases-v1.psv", "operations-v1.psv"):
        (tmp_path / name).write_bytes((evaluate.ROOT / name).read_bytes())
    monkeypatch.setattr(evaluate, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["evaluate"])
    evaluate.main()
    actual = json.loads((tmp_path / "results.json").read_bytes())
    assert actual["summary"]["operations"] == [10, 10]
    assert actual["operations"] == published["operations"]
    assert "O10|extra_field|422" in (tmp_path / "REPORT.md").read_text(encoding="utf8")


@pytest.mark.parametrize("split", ["dev", "held"])
@pytest.mark.parametrize("method", ["baseline", "guarded"])
def test_fixture_matches_published_decisions_and_counts(split, method):
    published = json.loads((evaluate.ROOT / "results.json").read_bytes())
    key = f"{split}_{method}"
    cases = [row for row in evaluate.cases("cases") if row["split"] == split]
    stats, rows = evaluate.measure(cases, baseline=method == "baseline")
    saved = published["rows"][key]
    assert len(rows) == len(saved) == (10 if split == "dev" else 34)
    # Timings vary by machine. Compare all decision fields, including retrieved
    # IDs and quote text, so compensating changes cannot hide behind averages.
    for actual, expected in zip(rows, saved, strict=True):
        assert actual == {**expected, "us": actual["us"]}, actual["id"]
    assert stats == {
        **published["summary"][key],
        "p50_us": stats["p50_us"],
        "p95_us": stats["p95_us"],
    }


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
