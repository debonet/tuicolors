"""Load module suites through unittest's test*.py discovery."""

from pathlib import Path
import unittest


MODULE_TESTS = (
    "cli-and-integrations",
    "configuration-and-color-rules",
    "ghostty-support",
    "session-state",
    "terminal-monitor",
)


def load_tests(loader, tests, pattern):
    root = Path(__file__).resolve().parents[1]
    for name in MODULE_TESTS:
        directory = str(root / "modules" / name / "test")
        module_loader = unittest.TestLoader()
        module_loader.testNamePatterns = loader.testNamePatterns
        tests.addTests(module_loader.discover(directory, pattern or "test*.py"))
    return tests
