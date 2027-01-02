"""Exercise the CI gate without needing a browser or a live server."""

from io import StringIO

import pytest

from .check_browser import MODULE, REQUIRED, verify


def report(names, outcome="", module=MODULE):
    cases = "".join(
        f'<testcase classname="{module}" name="{name}">{outcome}</testcase>' for name in names
    )
    return StringIO(f"<testsuite>{cases}</testsuite>")


def test_complete_report_allows_more_passing_cases():
    verify(report([*REQUIRED, "test_future_case"]))


@pytest.mark.parametrize("outcome", ["skipped", "error", "failure"])
def test_incomplete_execution_fails(outcome):
    with pytest.raises(SystemExit, match="did not pass"):
        verify(report(REQUIRED, f"<{outcome}/>"))


def test_case_identity_matters_even_when_total_is_five():
    names = sorted(REQUIRED)
    assert len(names) == 5
    for xml in (
        report([]),
        report(names[1:] + [names[1]]),
        report(names + [names[0]]),
        report(names, module="some_other_module"),
    ):
        with pytest.raises(SystemExit, match="exactly one pass"):
            verify(xml)
