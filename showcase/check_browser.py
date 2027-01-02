"""Require the five desk scenarios to pass in a freshly generated pytest JUnit report."""

import sys
from collections import Counter
from xml.etree import ElementTree

MODULE = "showcase.test_desk_browser"
REQUIRED = {
    "test_rejection_survives_replay_and_reload[Unsafe]",
    "test_rejection_survives_replay_and_reload[Supported]",
    "test_approved_job_shows_id[Supported-delivered-1]",
    "test_approved_job_shows_id[Permanent-exception-0]",
    "test_saved_benchmark_is_local_and_separates_measurements",
}


def verify(report):
    counts = Counter()
    for case in ElementTree.parse(report).iter("testcase"):
        if case.get("classname") != MODULE:
            continue
        name = case.attrib["name"]
        if any(case.find(tag) is not None for tag in ("skipped", "failure", "error")):
            raise SystemExit(f"Browser case did not pass: {name}")
        counts[name] += 1
    missing = sorted(name for name in REQUIRED if counts[name] != 1)
    if missing:
        raise SystemExit("Expected exactly one pass for each of: " + ", ".join(missing))
    print(f"Verified {len(REQUIRED)} required Chromium cases.")


if __name__ == "__main__":
    verify(sys.argv[1])
