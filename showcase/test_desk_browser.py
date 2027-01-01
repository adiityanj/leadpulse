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
            with browser.new_context() as context:
                page = context.new_page()
                page.goto(f"http://127.0.0.1:{sock.getsockname()[1]}/")

                def login():
                    page.fill("#key", key)
                    page.click("#login button")
                    page.wait_for_selector("main")

                login()
                yield page, login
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
