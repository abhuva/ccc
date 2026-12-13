"""Run one isolated selection. Invoked by test.ps1 from the checkout root."""

import os
from pathlib import Path
import sys
import unittest


def cases(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from cases(item)
        else:
            yield item


def main():
    pattern, assets, models, shard, count, browser, optional = sys.argv[1:]
    sys.path[:0] = ["src", "tests"]
    # Preserve the selected interpreter's Qt packages ahead of shared dependencies.
    sys.path.extend(str(Path(assets) / folder) for folder in (
        "webrtc-audio-0.2.0", "phone-runtime", "bases-runtime", "voice/runtime/Lib/site-packages"))
    # The headless Monitor fixture starts a new interpreter outside this process.
    bases = Path(assets) / "bases-runtime"
    if bases.is_dir():
        os.environ["PYTHONPATH"] = os.pathsep.join(filter(None, (os.environ.get("PYTHONPATH"), str(bases))))
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    os.environ["VOICE_HARNESS_MODEL_FIXTURE"] = assets if models == "True" else ""
    if browser == "True":
        os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu")
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from voice_harness.workspace_window import WorkspaceWindow
        if not QWebEngineView or not WorkspaceWindow:
            raise RuntimeError("Monitor window unavailable")
    discovered = list(cases(unittest.defaultTestLoader.discover("tests", pattern=pattern)))
    names = [case.id() for case in discovered]
    if len(set(names)) != len(names):
        raise SystemExit("Duplicate case IDs in test selection")
    if unittest.defaultTestLoader.errors:
        raise SystemExit("\n".join(unittest.defaultTestLoader.errors))
    selected = discovered[int(shard) - 1::int(count)]
    if not selected:
        raise SystemExit(f"No tests matched {pattern} in group {shard}/{count}")
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(selected))
    if browser == "True" and any(any(label in reason for label in ("WebEngine", "Monitor runtime", "Supernote renderer"))
                                 for _, reason in result.skipped):
        raise SystemExit("A required browser fixture was skipped")
    skipped_cases = {id(test) for test, _ in result.skipped}
    if all(id(test) in skipped_cases for test in selected) and optional != "True":
        raise SystemExit("Every selected test skipped")
    return int(not result.wasSuccessful() or result.testsRun != len(selected))


if __name__ == "__main__":
    sys.exit(main())
