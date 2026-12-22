"""`sparse team`: start the team stack on this machine with one command.

It starts the account console with the fleet hub inside the same process, creates the master key
and two scoped credentials on first use, and prints the one line to run on every other machine.

It adds no new server. It only prepares files and options for `sparse platform serve --embedded-hub`
and for `sparse agent`, which already exist and are tested on their own.

Default is this machine only (127.0.0.1). `--lan` opens the hub port to the local network: the hub
protocol is plain TCP without TLS, so use it on a network you trust only. The console always stays
on 127.0.0.1.
"""
from __future__ import annotations

import os
import socket
import time
from dataclasses import dataclass
from pathlib import Path

from .core import auth

NODE_SCOPES = ["fleet:report", "fleet:work"]
READ_SCOPES = ["fleet:read"]


@dataclass
class TeamSetup:
    directory: Path
    master_key: Path
    node_token: Path
    read_token: Path
    db: Path
    hub_host: str            # address the hub listens on
    hub_port: int
    hub_address: str         # address other machines are told to use
    console_port: int
    lan: bool
    created_key: bool
    ttl_days: float

    def platform_argv(self) -> list[str]:
        argv = ["--db", str(self.db), "--master-key-file", str(self.master_key), "--embedded-hub",
                "--hub-listen", f"{self.hub_host}:{self.hub_port}",
                "--host", "127.0.0.1", "--port", str(self.console_port)]
        if self.hub_port:                       # port 0 (tests) means "any free port": the hub then reports the real one itself
            argv += ["--hub-public", self.hub_address]
        if self.lan:
            argv.append("--allow-remote")
        return argv

    def join_line(self) -> str:
        return f"sparse agent --hub {self.hub_address} --token-file {self.node_token.name}"

    def dashboard_line(self) -> str:
        return f"sparse dashboard --hub {self.hub_address} --token-file {self.read_token}"


def lan_address() -> str | None:
    """The address this machine uses on the local network, or None. Sends no packet."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))             # UDP connect only picks a route; nothing is sent
        ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None
    finally:
        s.close()


def _write_secret(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.chmod(path, 0o600)


def prepare(directory=None, *, console_port: int = 8090, hub_port: int = 7700, lan: bool = False,
            ttl_days: float = 30.0, lan_ip: str | None = None) -> TeamSetup:
    """Create the folder, the master key (once) and fresh node and read credentials. Starts nothing."""
    d = Path(directory) if directory else Path.home() / ".sparse" / "team"
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    mk = d / "master.key"
    created = not mk.exists()
    if created:
        auth.init_master_key(mk)
    az = auth.authorizer_from_file(mk, audit_path=d / "audit.jsonl")
    ttl_s = ttl_days * 86400
    node, read = d / "node.token", d / "read.token"
    stamp = int(time.time())
    _write_secret(node, az.issue(f"node-{stamp}", NODE_SCOPES, ttl_s=ttl_s))
    _write_secret(read, az.issue(f"dashboard-{stamp}", READ_SCOPES, ttl_s=ttl_s))
    if lan:
        ip = lan_ip or lan_address()
        if not ip:
            raise RuntimeError("--lan needs a network address and none was found; connect to a network or use the default (this machine only)")
        host, public = "0.0.0.0", f"{ip}:{hub_port}"
    else:
        host, public = "127.0.0.1", f"127.0.0.1:{hub_port}"
    return TeamSetup(d, mk, node, read, d / "platform.db", host, hub_port, public, console_port, lan, created, ttl_days)


def describe(t: TeamSetup) -> str:
    """The text printed before the servers start. Plain, no secrets."""
    lines = [
        f"Team folder: {t.directory}" + ("  (master key created now; keep it private, it can issue any credential)" if t.created_key else ""),
        f"Console: http://127.0.0.1:{t.console_port}/   (this machine only; create the first account there)",
        f"Hub: {t.hub_address}",
        "",
        "On each other machine:",
        f"  1. install:  pip install sparse-computing   (or: uvx --from sparse-computing sparse --help)",
        f"  2. copy {t.node_token} to that machine (for example with scp), keep it private",
        f"  3. run:  {t.join_line()}",
        "",
        f"Credentials expire after {t.ttl_days:g} days; running `sparse team` again issues new ones.",
        f"Dashboard for the whole fleet:  {t.dashboard_line()}",
    ]
    if t.lan:
        lines += ["", "WARNING: --lan opens the hub port to your local network. The hub protocol is plain TCP, not TLS:",
                  "use it only on a network you trust, never on the open internet."]
    else:
        lines += ["", "This machine only for now. Add --lan to let other machines on your network join."]
    return "\n".join(lines)
