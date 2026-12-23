# Claude Desktop bundle (not yet tried in Claude Desktop)

This folder builds `sparse-computing.mcpb`, a one-file install of the read-only Sparse Computing MCP server for Claude Desktop.

What is checked: the manifest passes Anthropic's own `mcpb validate` (mcpb 2.1.2), the bundle packs (2 kB), the command in `mcp_config` (`uv run --project <folder> python src/server.py`) was run by hand from the unpacked bundle on one Mac and answered the handshake with the installed 0.36.0 package, and the server it starts answers the MCP handshake and lists its eight tools (tests in `tests/test_mcpb.py`).

What is not checked: installing the bundle in Claude Desktop. The `uv` server type needs manifest version 0.4, which the specification marks as newer than the 0.3 types, and nobody on the project has tried it in the app yet. If it does not install, the fallback is the one-line command shown on the `sparse home` page: `claude mcp add sparse -- sparse mcp`, or the JSON snippet for Claude Desktop's configuration file.

Build: `npx @anthropic-ai/mcpb validate packaging/mcpb` then `npx @anthropic-ai/mcpb pack packaging/mcpb sparse-computing.mcpb`.
Keep the version in `manifest.json` and `pyproject.toml` equal to the package version (a test checks it).
