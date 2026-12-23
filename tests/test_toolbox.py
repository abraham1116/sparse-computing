"""The toolbox must list every command the command line has, and only ever run fixed read-only commands."""
import argparse

from sparse_computing import cli, toolbox


def _subcommands() -> set[str]:
    holder = {}
    real = argparse.ArgumentParser.parse_known_args

    def spy(self, *a, **k):
        holder.setdefault("p", self)
        raise SystemExit(0)
    argparse.ArgumentParser.parse_known_args = spy
    try:
        cli.main([])
    except SystemExit:
        pass
    finally:
        argparse.ArgumentParser.parse_known_args = real
    sub = next(a for a in holder["p"]._actions if isinstance(a, argparse._SubParsersAction))
    return set(sub.choices)


def test_every_command_of_the_command_line_is_in_the_toolbox():
    listed = {c for t in toolbox.TOOLS for c in t["cmds"]}
    assert _subcommands() - listed == set(), "add the missing command to sparse_computing/toolbox.py"
    assert listed - _subcommands() == set(), "a toolbox entry names a command that does not exist"


def test_each_entry_is_complete_and_runnable_ones_are_fixed_read_only_commands():
    ids = [t["id"] for t in toolbox.TOOLS]
    assert len(ids) == len(set(ids))
    for t in toolbox.TOOLS:
        assert t["how"].startswith("sparse ") and t["does"] and len(t["fr"]) == 2 and all(t["fr"]) and t["cmds"]
        assert t["how"].split()[1] in _subcommands()
    runnable = {t["id"]: t["run"] for t in toolbox.TOOLS if t["run"]}
    assert set(runnable) == {"cool", "audit", "status", "devices", "algos"}
    for argv in runnable.values():
        assert argv[0] in {"cool", "audit", "status", "devices", "algos"} and all(isinstance(x, str) for x in argv)
    assert "error" in toolbox.run_tool("optimize") and "error" in toolbox.run_tool("")
