"""Entry point of the downloadable app.

Double-click (or run with no argument): open `sparse home`, the local page about this machine.
With arguments: behave exactly like the `sparse` command, so the same download also gives
`sparse mcp`, `sparse cool` and the rest.
"""
import multiprocessing
import sys


def _quiet_streams() -> None:
    """A windowed macOS app has no stdout or stderr; give them a log file so nothing crashes on print."""
    if sys.stdout is None or sys.stderr is None:
        import os
        folder = os.path.join(os.path.expanduser("~"), ".sparse")
        os.makedirs(folder, exist_ok=True)
        log = open(os.path.join(folder, "app.log"), "a", buffering=1)
        sys.stdout = sys.stdout or log
        sys.stderr = sys.stderr or log


def run() -> int:
    _quiet_streams()
    from sparse_computing.cli import main
    argv = sys.argv[1:]
    if not argv:
        argv = ["home", "--open"]
    return main(argv) or 0


if __name__ == "__main__":
    multiprocessing.freeze_support()           # needed by frozen programs that start worker processes
    sys.exit(run())
