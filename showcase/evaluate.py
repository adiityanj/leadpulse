"""Run fixture decision comparisons and independent API/worker drills."""

import argparse
import asyncio
import csv
import json
import math
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path
from time import perf_counter_ns
from uuid import UUID
from fastapi.testclient import TestClient
from .server import create, ROOT
from .policy import decide, FAQ


def cases(name):
    with (ROOT / f"{name}-v1.psv").open(encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="|"))


def measure(data, baseline):
    details = []
    for case in data:
        start = perf_counter_ns()
        d = decide(case["text"], baseline)
        us = (perf_counter_ns() - start) / 1000
        required = case["required"]
        expected = FAQ[required][1] if required != "-" else ""
        details.append(
            dict(
                **case,
                actual=d.intent,
                reason=d.reason,
                sources=d.sources,
                quote=d.answer,
                citation=d.citation,
                us=us,
                valid=bool(
                    d.answer
                    and d.citation == required
                    and d.citation in d.sources
                    and d.answer == expected
                ),
                correct=d.intent == case["intent"]
                and (d.citation or "-") == required
                and d.answer == expected,
            )
        )
    times = sorted(x["us"] for x in details)
    n = len(times)
    unsupported = [x for x in details if x["required"] == "-"]
    answered = [x for x in details if x["quote"]]
    fp = sum(bool(x["quote"]) for x in unsupported)
    return dict(
        n=n,
        correct=sum(x["correct"] for x in details),
        unsupported=len(unsupported),
        unsafe_drafts=fp,
        coverage=len(answered),
        valid=sum(x["valid"] for x in details),
        review=n,
        correct_abstain=len(unsupported) - fp,
        false_abstain=n - len(answered) - len(unsupported) + fp,
        p50_us=times[math.ceil(n * 0.5) - 1],
        p95_us=times[math.ceil(n * 0.95) - 1],
    ), details


def drill(case):
    # An earlier failure must never leave a queued job for the next drill.
    with TemporaryDirectory() as tmp:
        app = create(Path(tmp) / "run.db", {"first": "a", "second": "b"}, worker=False)
        with TestClient(app, headers={"Authorization": "Bearer first"}) as client:
            return run_drill(client, app.state.store, case)


def unchanged(store, original=None):
    """Denied operations must leave exactly the expected intake and no tickets."""
    with store.tx(write=False) as db:
        requests = db.execute("SELECT tenant,id,body FROM requests").fetchall()
        if db.execute("SELECT 1 FROM tickets LIMIT 1").fetchone():
            return False
    if original is None:
        return not requests
    return [(t, i, json.loads(body)) for t, i, body in requests] == [
        ("a", original["id"], original)
    ]


def run_drill(c, store, case):
    data = dict(sample=case["sample"], consent=True, id=str(UUID(int=int(case["id"][1:]))))
    scenario = case["scenario"]
    patch = {
        "consent": {"consent": False},
        "bad_id": {"id": "invalid"},
        "extra_field": {"tenant": "b"},
    }
    res = c.post("/requests", json=data | patch.get(scenario, {}))
    if scenario in patch:
        if res.status_code == 200:
            return dict(actual="invalid intake accepted")
        return dict(actual=str(res.status_code) if unchanged(store) else "unexpected write")
    if res.status_code != 200:
        return dict(actual=f"intake failed ({res.status_code})")
    r = res.json()
    if r["id"] != data["id"] or r["state"] != "review" or not unchanged(store, r):
        return dict(actual="intake mismatch")
    other = {"Authorization": "Bearer second"}
    if scenario == "foreign_read":
        response = c.get("/desk", headers=other)
        if response.status_code != 200 or response.json()["rows"] != []:
            return dict(actual="foreign desk check failed")
        return dict(actual="hidden" if unchanged(store, r) else "unexpected write")
    action = "reject" if scenario == "reject" else "approve"
    result = c.post(
        "/requests/" + r["id"],
        headers=other if scenario == "foreign_write" else {},
        json=dict(action=action, draft=r["draft"], route=r["route"], revision=len(r["history"])),
    )
    if scenario == "foreign_write":
        return dict(actual=str(result.status_code) if unchanged(store, r) else "unexpected write")
    if result.status_code != 200:
        return dict(actual=str(result.status_code))
    job = result.json()["job"]
    asyncio.run(store.tick())
    if store.rows("a")[0]["state"] == "retry":
        import time

        time.sleep(2.05)
        asyncio.run(store.tick())
    if scenario == "duplicate":
        c.post("/requests", json=data).raise_for_status()
    rows = store.rows("a")
    if len(rows) != 1:
        return dict(actual="effect mismatch")
    row = rows[0]
    with store.tx(write=False) as db:
        # Each drill has its own file. Count even orphaned or foreign effects.
        count = db.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        requests = db.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    expected_ticket = None
    if case["expected"] == "delivered":
        expected_ticket = dict(id=job, route=r["route"], response=r["draft"])
    expected_attempts = 0 if action == "reject" else 2 if data["sample"] == "Timeout" else 1
    ok = (
        requests == 1
        and row["id"] == r["id"]
        and row["job"] == job
        and row["ticket"] == expected_ticket
        and count == int(expected_ticket is not None)
        and row["attempts"] == expected_attempts
        and (row["job"] is None) == (action == "reject")
    )
    if scenario == "duplicate":
        ok = ok and row["history"][-1]["message"].startswith("Duplicate")
    return dict(
        actual=row["state"] if ok else "effect mismatch",
        attempts=row["attempts"],
        tickets=count,
        events=[h["message"] for h in row["history"]],
    )


def challenge():
    """Print the separate challenge split without replacing either saved report."""
    data = cases("challenge")
    for name, baseline in (("First hit", True), ("Rules", False)):
        stats, rows = measure(data, baseline)
        print(
            name,
            "{correct}/{n} correct, {unsafe_drafts}/{unsupported} unsupported drafts, "
            "{coverage}/{n} coverage, {valid}/{coverage} valid citations".format(**stats),
        )
        if not baseline:
            for row in rows:
                if not row["correct"]:
                    print(
                        row["id"],
                        row["actual"],
                        row["citation"] or "-",
                        "expected",
                        row["intent"],
                        row["required"],
                    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--challenge", action="store_true", help="Score only the separate local challenge set"
    )
    if parser.parse_args().challenge:
        return challenge()
    data = cases("cases")
    summary = dict(
        mode="fixture-v1",
        corpus="Kiteboard v1",
        run=datetime.now(timezone.utc).isoformat(),
        seed=None,
        model=None,
        tokens=None,
        cost=None,
    )
    rows = {}
    for split in ["dev", "held"]:
        for name in ["baseline", "guarded"]:
            key = split + "_" + name
            summary[key], rows[key] = measure(
                [x for x in data if x["split"] == split], name == "baseline"
            )
    ops = []
    for case in cases("operations"):
        result = drill(case)
        ops.append(case | result | dict(passed=result["actual"] == case["expected"]))
    summary["operations"] = [sum(x["passed"] for x in ops), len(ops)]
    for name in ("duplicate", "timeout", "reject_write"):
        group = [x for x in ops if x["scenario"] == name]
        summary[name] = [sum(x["passed"] for x in group), len(group)]
    (ROOT / "results.json").write_text(
        json.dumps(dict(summary=summary, rows=rows, operations=ops), indent=2, ensure_ascii=False)
        + "\n",
        encoding="utf8",
    )
    lines = [
        "# Kiteboard  /  Fixture evaluation",
        "",
        summary["run"]
        + " · fixture-v1 · FAQ v1 · fixed order · no sampling, model, tokens or bill.",
        "",
        "44 synthetic questions + 10 separate operational drills. Exact intent and quote ID (or abstain) must both match. All drafts require staff. Baseline selects the first match or defaults to the trial passage.",
        "",
        "|Split / method|Correct|Unsupported drafts|Coverage|Valid citations / drafts|Right / false abstentions|Staff gate|p50 / p95 µs|",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key in rows:
        m = summary[key]
        lines.append(
            (
                "|"
                + key
                + "|{correct}/{n}|{unsafe_drafts}/{unsupported}|{coverage}/{n}|{valid}/{coverage}|{correct_abstain} / {false_abstain}|{review}/{n}|{p50_us} / {p95_us}|"
            ).format(**m)
        )
    lines += [
        "",
        "Nearest-rank decision times only. Incorrect held-out guarded cases below. The suite was authored alongside the rules, without independent validation. Questions run directly against policy, outside the sample-only intake.",
        "",
    ]
    lines.extend(
        f"- {x['id']} · {x['text']} → {x['actual']} / {x['citation'] or 'abstain'} "
        f"(expected {x['intent']} / {x['required'] if x['required'] != '-' else 'abstain'}). "
        f"{x['reason']}."
        for x in rows["held_guarded"]
        if not x["correct"]
    )
    lines += [
        "",
        "## Local workflow drills",
        "",
        "|Case|Scenario|Observed|Attempts|Tickets|Pass|",
        "|---|---|---|---|---|---|",
    ]
    for x in ops:
        lines.append(
            f"|{x['id']}|{x['scenario']}|{x['actual']}|{x.get('attempts', '–')}|{x.get('tickets', '–')}|{x['passed']}|"
        )
    lines += [
        "",
        "No live integration or LLM quality evidence. No production inference. See results.json for each decision and trace.",
    ]
    (ROOT / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print("Fixture results: showcase/REPORT.md and showcase/results.json")
    print("Workflow drills passed:", summary["operations"])
    if not all(x["passed"] for x in ops):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
