# Downloadable app (build recipe)

`launcher.py` is the entry point. Run with no argument it opens `sparse home` (the local page about this machine); with arguments it is the `sparse` command.

Build with PyInstaller (folder mode, not one file: a one-file build unpacks itself on every start and is slow to open). `sparse.spec` ships the package's `.py` files as plain files because numba compiles kernels from their source text; without them every accelerated calculation fails with "could not get source code" (found in the first build).

    pip install . pyinstaller
    pyinstaller --noconfirm packaging/app/sparse.spec

The result is `dist/sparse/`. The GitHub workflow `.github/workflows/app.yml` builds it for Apple-silicon macOS and Windows (no Intel-Mac runner: build that one by hand with the recipe above), runs a smoke test on each build (`sparse --version`, the MCP handshake, `sparse cool`) and attaches the zipped folders to a draft release only when the tests pass.

Not signed: macOS will say the developer cannot be verified and Windows SmartScreen will warn. Signing needs an Apple Developer account and a Windows code-signing certificate, which belong to the project owner. Not tried on Windows or on Apple silicon by the authors; built and smoke-tested on one Intel Mac only.
