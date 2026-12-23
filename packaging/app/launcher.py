"""Entry point of the downloadable app.

Double-click (or run with no argument): open `sparse home`, the local page about this machine.
With arguments: behave exactly like the `sparse` command, so the same download also gives
`sparse mcp`, `sparse cool` and the rest.
"""
import multiprocessing
import sys


def run() -> int:
    from sparse_computing.cli import main
    argv = sys.argv[1:]
    if not argv:
        argv = ["home", "--open"]
    return main(argv) or 0


if __name__ == "__main__":
    multiprocessing.freeze_support()           # needed by frozen programs that start worker processes
    sys.exit(run())
