from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from aplomb.config import Settings
from tests.support.app import App, running
from tests.support.fake_arxiv import FakeArxiv, Paper
from tests.support.tiny_encoder import FakeHub


def _not_checked(reporter: pytest.TerminalReporter) -> list[pytest.TestReport]:
    return [*reporter.stats.get("skipped", []), *reporter.stats.get("xfailed", [])]


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session) -> None:
    """Fail the run on a skip or an expected failure, so that no check disappears silently."""
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter and _not_checked(reporter) and session.exitstatus == pytest.ExitCode.OK:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter: pytest.TerminalReporter) -> None:
    for report in _not_checked(terminalreporter):
        reason = getattr(report, "wasxfail", "") or report.longrepr
        terminalreporter.write_line(f"NOT CHECKED, not allowed: {report.nodeid} {reason}", red=True)


@pytest.fixture
def arxiv() -> FakeArxiv:
    return FakeArxiv(Paper())


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", web_dir=tmp_path / "web", arxiv_delay=0)


@pytest.fixture
def hub() -> FakeHub:
    return FakeHub()


@pytest.fixture
def app(settings: Settings, arxiv: FakeArxiv, hub: FakeHub) -> Iterator[App]:
    with running(settings, arxiv, hub) as app:
        yield app
