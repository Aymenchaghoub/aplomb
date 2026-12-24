from __future__ import annotations

import pytest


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
