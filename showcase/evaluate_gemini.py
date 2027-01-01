"""Interactive, synthetic-only Gemini veto evaluation. No application server or outbox."""

import argparse
import asyncio
import getpass
import hashlib
import json
import logging
import math
import os
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

from .evaluate import cases
from .policy import FAQ, Gemini, decide

MODEL = "gemini-3.5-flash-lite"
DATA_SHA = "d2e2e0fdd50a35a45e177e8fdbb1ccc59edefdb639f353fc37e003a969fb1d32"
OUT = Path(__file__).resolve().parents[1] / "docs/eval/results"


def inputs():
    data = cases("cases")
    raw = json.dumps([data, FAQ], sort_keys=True).encode()
    if hashlib.sha256(raw).hexdigest() != DATA_SHA:
        raise SystemExit("Stopped. Synthetic cases or FAQ changed.")
    if sum(bool(decide(c["text"]).citation) for c in data) != 17:
        raise SystemExit("Stopped. Unexpected candidate count.")
    return data


def isolate():
    # Do this only in the command's own process, before importing provider libraries.
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("error", getpass.GetPassWarning)
    for k in list(os.environ):
        if k.upper().startswith(("LANGCHAIN_", "LANGSMITH_", "GEMINI_", "GOOGLE_", "GENAI_")):
            del os.environ[k]
    os.environ.update(
        REDIS_URL="",
        GOOGLE_GENAI_USE_VERTEXAI="false",
        LANGSMITH_TRACING="false",
        LANGCHAIN_TRACING_V2="false",
    )
    if Path(".env").exists():
        raise SystemExit("Stopped. Use an isolated checkout without a .env file.")


def score(rows, field):
    return {
        "n": len(rows),
        "correct": sum(
            r["intent"] == r["expected_intent"] and r[field] == r["required"] for r in rows
        ),
        "drafts": sum(bool(r[field]) for r in rows),
        "unsupported": sum(r["required"] is None for r in rows),
        "unsupported_drafts": sum(bool(r[field]) and r["required"] is None for r in rows),
    }


def summarize(rows):
    result = {}
    for split in ("dev", "held"):
        group = [r for r in rows if r["split"] == split]
        checked = [r for r in group if r["fixture"]]
        times = sorted(r["ms"] for r in checked)
        result[split] = dict(
            fixture=score(group, "fixture"),
            hybrid=score(group, "hybrid"),
            model_checks=len(checked),
            vetoes=sum(r["verdict"] == "NO" for r in checked),
            unconfirmed=sum(r["verdict"] == "unconfirmed" for r in checked),
            p50_ms=times[math.ceil(len(times) * 0.5) - 1],
            p95_ms=times[math.ceil(len(times) * 0.95) - 1],
        )
    return result


def failure(exc):
    if isinstance(exc, TimeoutError):
        return "timeout"
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(code, int) and 400 <= code < 600:
        return f"HTTP {int(code)}"
    return type(exc).__name__


async def evaluate(model, data, output, confirm, interval=13):
    rows = []
    report = dict(
        mode="gemini-veto",
        model=MODEL,
        started=datetime.now(timezone.utc).isoformat(),
        data_sha256=DATA_SHA,
        status="partial",
        rows=rows,
        attempted=0,
        billed_cost=None,
    )

    def save():
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")

    save()
    for case in data:
        d = decide(case["text"])
        row = dict(
            id=case["id"],
            split=case["split"],
            intent=d.intent,
            expected_intent=case["intent"],
            required=None if case["required"] == "-" else case["required"],
            fixture=d.citation,
            hybrid=None,
            verdict="local abstention",
        )
        if d.citation:
            if report["attempted"]:
                await asyncio.sleep(interval)
            report["attempted"] += 1
            print(f"Checking {case['id']} (attempt {report['attempted']})...", flush=True)
            start = time.perf_counter()
            try:
                reply = await model.check_quote(case["text"], d.answer)
                row["ms"] = round((time.perf_counter() - start) * 1000, 1)
                row["verdict"] = model.verdict(reply)
                row["hybrid"] = d.citation if row["verdict"] == "YES" else None
                usage = getattr(reply, "usage_metadata", None) or {}
                row["usage"] = {
                    k: usage[k]
                    for k in ("input_tokens", "output_tokens", "total_tokens")
                    if type(usage.get(k)) is int
                }
            except Exception as exc:
                report.update(status="error", failed_case=case["id"], error=failure(exc))
                save()
                print("Stopped at", case["id"], report["error"], "- no aggregate score.")
                return 1
        rows.append(row)
        save()
        if d.citation:
            print("Verdict:", row["verdict"])
            if report["attempted"] == 1 and not confirm():
                print("Stopped after the first check. No benchmark score.")
                return 0
    checked = [r for r in rows if r["fixture"]]
    totals = [r["usage"].get("total_tokens") for r in checked]
    report.update(
        status="complete",
        summary=summarize(rows),
        total_tokens=sum(totals) if all(t is not None for t in totals) else None,
    )
    save()
    print(json.dumps(report["summary"], indent=2))
    print("Complete. Billed cost is not reported by this evaluator.")
    return 0


def read_key():
    while True:
        key = getpass.getpass("Gemini API key (hidden, paste once): ").strip()
        if not key:
            return ""
        half = len(key) // 2
        if key[:half] == key[half:] or any(c.isspace() for c in key):
            print(
                "Possible duplicate paste or whitespace. Nothing sent. Try again or press Enter to cancel."
            )
            continue
        return key


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Validate inputs offline without a key"
    )
    parser.add_argument("--single", action="store_true", help="Check only synthetic Q1 and stop")
    args = parser.parse_args()
    data = inputs()
    if args.single:
        data = data[:1]
        if data[0]["id"] != "Q1" or not decide(data[0]["text"]).citation:
            raise SystemExit("Stopped. No Q1 candidate.")
    scope = (
        "synthetic Q1 only | one check"
        if args.single
        else "44 synthetic decisions | 17 Gemini checks"
    )
    print(f"{MODEL} | {scope} | no customer delivery")
    if args.check:
        print("Offline input check passed. No API calls.")
        return 0
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise SystemExit("Use a private interactive terminal. Do not redirect input or output.")
    isolate()
    print("Only the synthetic question and candidate FAQ quote go to Google. Charges may apply.")
    if input("Type TEST to authorize one check, or Enter to cancel: ").strip() != "TEST":
        return 0
    key = read_key()
    if not key:
        return 0
    try:
        model = Gemini(key, MODEL)
        OUT.mkdir(parents=True, exist_ok=True)
        path = OUT / datetime.now(timezone.utc).strftime("gemini-%Y%m%dT%H%M%S%fZ.json")
        print("Private local report:", path)
        return asyncio.run(
            evaluate(
                model,
                data,
                path,
                lambda: (
                    not args.single
                    and (
                        input(
                            "Type RUN for the remaining 16 checks (~4 minutes), or Enter to stop: "
                        ).strip()
                        == "RUN"
                    )
                ),
            )
        )
    except Exception as exc:
        print("Stopped safely:", failure(exc))
        return 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        raise SystemExit("Cancelled. No further checks.")
