"""Windows has no `resource` module: importing the monitor must not need it (the first Windows build crashed on exactly this)."""
import importlib
import sys


def test_monitor_imports_and_measures_peak_memory_without_the_resource_module(monkeypatch):
    monkeypatch.setitem(sys.modules, "resource", None)         # makes `import resource` raise ImportError
    from sparse_computing.compute import monitor
    try:
        monitor = importlib.reload(monitor)
        assert monitor.resource is None
        assert monitor._peak_rss() > 0
    finally:
        monkeypatch.undo()
        importlib.reload(monitor)                               # leave the real module in place for the other tests
