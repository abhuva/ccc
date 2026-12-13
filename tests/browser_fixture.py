"""WebEngine assertions shared by native Monitor tests."""

from time import monotonic

from PyQt6.QtTest import QTest


def capture_errors(case):
    from unittest.mock import patch
    from voice_harness.workspace_window import WorkspacePage

    errors = []

    def console(page, level, message, line, source):
        if level == page.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            errors.append((source.split("?")[0].split("/")[-1], line, message[:160]))

    case.enterContext(patch.object(WorkspacePage, "javaScriptConsoleMessage", console))
    case.addCleanup(lambda: case.assertEqual(errors, [], "Unexpected browser console errors"))


def run_javascript(page, source, timeout=2):
    results = []
    page.runJavaScript(source, results.append)
    deadline = monotonic() + timeout
    while not results and monotonic() < deadline:
        QTest.qWait(10)
    if not results:
        raise AssertionError(f"No JavaScript callback for {source[:250]}")
    return results[0]


def browser(page, timeout=6):
    # Some cases close and reopen the same workspace during the test.
    def javascript(source):
        return run_javascript(page(), source)

    def wait_for(source):
        deadline = monotonic() + timeout
        # Renderer startup can consume part of the wait. Keep a single deadline.
        while not run_javascript(page(), source, deadline - monotonic()):
            if monotonic() >= deadline:
                details = javascript("""({
                    rows: document.querySelectorAll('.bases tbody tr').length,
                    status: [...document.querySelectorAll('[role=status]')].map(e => e.textContent.slice(0, 100)).slice(-5)
                })""")
                raise AssertionError(f"Monitor did not reach {source}. Last state {details}")
            QTest.qWait(20)
    return javascript, wait_for
