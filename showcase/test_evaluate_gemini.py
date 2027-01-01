"""Offline checks. No API key, application worker or network."""

import json
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage

from . import evaluate_gemini as run


class Stub:
    verdict = staticmethod(run.Gemini.verdict)

    async def check_quote(self, text, quote):
        assert quote in {pair[1] for pair in run.FAQ.values()}
        return AIMessage(content=[{"type": "text", "text": "YES\n"}])


async def test_complete(tmp_path):
    path = tmp_path / "stub.json"
    assert await run.evaluate(Stub(), run.inputs(), path, lambda: True, interval=0) == 0
    report = json.loads(path.read_text())
    assert report["attempted"] == 17 and len(report["rows"]) == 44
    assert report["status"] == "complete"
    for split in report["summary"].values():
        assert split["hybrid"] == split["fixture"]
    assert report["total_tokens"] is None


async def test_one_check(tmp_path):
    path = tmp_path / "stub.json"
    assert await run.evaluate(Stub(), run.inputs(), path, lambda: False, interval=0) == 0
    report = json.loads(path.read_text())
    assert report["status"] == "partial" and report["attempted"] == 1
    assert "summary" not in report


async def test_failure(tmp_path, capsys):
    async def unavailable(*args):
        raise TimeoutError("sensitive marker")

    path = tmp_path / "stub.json"
    assert (
        await run.evaluate(
            SimpleNamespace(check_quote=unavailable), run.inputs(), path, lambda: True, interval=0
        )
        == 1
    )
    report = json.loads(path.read_text())
    assert report["error"] == "timeout" and "summary" not in report
    assert "sensitive marker" not in path.read_text() + capsys.readouterr().out


def test_invalid_input(monkeypatch):
    monkeypatch.setattr(run, "cases", lambda _: [{"text": "unexpected"}])
    with pytest.raises(SystemExit, match="changed"):
        run.inputs()


def test_veto():
    assert Stub.verdict(AIMessage(content="NO")) == "NO"
    assert Stub.verdict(AIMessage(content="YES but ...")) == "unconfirmed"


def test_single_prompt(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(run.sys, "argv", ["evaluate_gemini", "--single"])
    monkeypatch.setattr(run.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(run.sys.stderr, "isatty", lambda: True)
    monkeypatch.setattr(run, "isolate", lambda: None)
    monkeypatch.setattr(run, "OUT", tmp_path)
    choices = iter(["TEST"])
    monkeypatch.setattr("builtins.input", lambda _: next(choices))
    keys = iter(["synthetic-key" * 2, "synthetic-key"])
    monkeypatch.setattr(run.getpass, "getpass", lambda _: next(keys))

    def client(key, model):
        assert key == "synthetic-key"
        return Stub()

    monkeypatch.setattr(run, "Gemini", client)
    assert run.main() == 0
    contents = next(tmp_path.glob("*.json")).read_text()
    assert "synthetic-key" not in contents + capsys.readouterr().out
    report = json.loads(contents)
    assert report["attempted"] == 1 and "summary" not in report
    assert [r["id"] for r in report["rows"]] == ["Q1"]
