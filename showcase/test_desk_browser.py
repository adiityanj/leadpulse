"""Exercise the real desk in an isolated browser. See docs/RELIABILITY_SHOWCASE.md."""

import re
import secrets
import socket
import threading
import time

import pytest
import uvicorn

from .server import create

browser_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with browser_api.sync_playwright() as playwright:
        with playwright.chromium.launch() as chrome:
            yield chrome


@pytest.fixture
def desk(browser, tmp_path):
    key = secrets.token_urlsafe()
    app = create(tmp_path / "browser.db", {key: "demo"})
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error", ws="none"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline
                time.sleep(0.01)
            origin = f"http://127.0.0.1:{sock.getsockname()[1]}/"
            blocked = []

            def local_only(route):
                if route.request.url.startswith(origin):
                    return route.continue_()
                # Never log a URL that could contain staff data.
                blocked.append(route.request.resource_type)
                route.abort()

            with browser.new_context(service_workers="block") as context:
                context.route("**/*", local_only)
                page = context.new_page()
                page.goto(origin)

                def login():
                    page.fill("#key", key)
                    page.click("#login button")
                    page.wait_for_selector("main")

                login()
                yield page, login
                assert not blocked, f"Unexpected external requests: {blocked}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)


def submit(page, sample):
    page.locator("#choices").get_by_text(sample, exact=True).click()
    page.check("#consent")
    page.click("#submit")
    page.wait_for_selector("#review .review")
    assert "Awaiting approval" in page.inner_text("#trace code")


@pytest.mark.parametrize("sample", ["Unsafe", "Supported"])
def test_rejection_survives_replay_and_reload(desk, sample):
    page, login = desk
    submit(page, sample)
    page.click("#reject")

    def check_closed():
        page.wait_for_selector("#review .rejected")
        assert "Rejected · no job created" in page.inner_text("#trace code")
        assert "Awaiting approval" not in page.inner_text("#trace")
        assert "0 attempts · 0 tickets" in page.inner_text(".ticket")
        assert "Staff rejected · no write" in page.inner_text("#trace")
        assert "Route to a specialist" not in page.inner_text("#review")
        assert "manual review required" not in (page.get_attribute("#draft", "placeholder") or "")
        assert not page.locator("#approve, #save, #reject").count()

    check_closed()
    page.click("#replay")
    page.get_by_text(re.compile("Duplicate ignored")).wait_for()
    check_closed()
    page.reload()
    login()
    check_closed()
    page.select_option("#filter", "review")
    assert "No matching requests" in page.inner_text("#items")
    assert not page.is_visible("#trace")
    assert not page.is_visible("#draft")


@pytest.mark.parametrize(
    "sample,status,tickets", [("Supported", "delivered", 1), ("Permanent", "exception", 0)]
)
def test_approved_job_shows_id(desk, sample, status, tickets):
    page, _ = desk
    submit(page, sample)
    page.click("#approve")
    page.wait_for_selector("#review ." + status)
    assert re.search(r"Job\s+[0-9a-f-]{36}", page.inner_text("#trace code"))
    assert f"1 attempt · {tickets} ticket" in page.inner_text(".ticket")


def test_saved_benchmark_is_local_and_separates_measurements(desk):
    page, _ = desk
    requests = []
    page.on("request", lambda req: requests.append(req.method))
    page.click("#bench")
    dialog = page.get_by_role("dialog", name="Evidence checks")
    dialog.wait_for()
    assert dialog.locator("thead th").all_text_contents() == [
        "Measure",
        "FixtureFirst hit",
        "FixtureRules",
        "HybridRules + Gemini",
    ]
    assert dialog.locator("tbody td").all_text_contents() == [
        "14/34",
        "28/34",
        "30/34",
        "19/19",
        "2/19",
        "0/19",
        "34/34",
        "14/34",
        "12/34",
        "14/34",
        "12/14",
        "12/12",
    ]
    text = dialog.inner_text()
    assert "GEMINI 3.5 FLASH-LITE" in text
    assert "14 held-out calls" in text and "962 ms" in text and "3,092.2 ms" in text
    assert "pending" not in text.lower()
    page.set_viewport_size({"width": 390, "height": 844})
    dialog.locator("summary").click()
    assert dialog.evaluate("(el) => el.scrollWidth <= el.clientWidth")
    assert "727 tokens" in dialog.inner_text()
    assert "17 drafts" in dialog.inner_text()
    assert "10/10 passed" in dialog.inner_text()
    assert "µs" in dialog.inner_text()
    page.keyboard.press("Escape")
    assert not dialog.is_visible()
    assert requests == []
