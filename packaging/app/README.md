# Downloadable app (build recipe)

`launcher.py` is the entry point. Run with no argument it opens `sparse home` (the local page about this machine); with arguments it is the `sparse` command.

Build with PyInstaller (folder mode, not one file: a one-file build unpacks itself on every start and is slow to open). `sparse.spec` ships the package's `.py` files as plain files because numba compiles kernels from their source text; without them every accelerated calculation fails with "could not get source code" (found in the first build).

    pip install . pyinstaller
    pyinstaller --noconfirm packaging/app/sparse.spec

The result is `dist/sparse/`. The GitHub workflow `.github/workflows/app.yml` builds it for Apple-silicon macOS and Windows (no Intel-Mac runner: build that one by hand with the recipe above), runs a smoke test on each build (`sparse --version`, the MCP handshake, `sparse cool`) and attaches the zipped folders to a draft release only when the tests pass.

Not signed: macOS will say the developer cannot be verified and Windows SmartScreen will warn. Signing needs an Apple Developer account and a Windows code-signing certificate, which belong to the project owner. Not tried on Windows or on Apple silicon by the authors; built and smoke-tested on one Intel Mac only.


## Icons

`icon-mac.png` is drawn by `make_icon.py` (Pillow): the logo on a paper-coloured rounded square on a 1024 px canvas with transparent corners and a soft shadow, as Apple's icon template asks. `icon.icns` is made from it with `sips` and `iconutil`. macOS does not round a square icon for you; a flat square shows square corners. `icon.png` stays a flat square: the workflow turns it into the Windows `.ico`.

## Installers

The workflow builds a `.dmg` (macOS) and a `Setup.exe` (Windows, Inno Setup, `sparse.iss`). The `.dmg` also carries `FIRST-OPEN-macOS.txt`, because the app is not signed and macOS says the developer cannot be verified. `site/install-macos.sh` is a Terminal installer that checks the SHA-256 and copies the app; a file fetched by curl carries no quarantine mark, so macOS does not block it. Removing that message needs an Apple Developer ID and notarization, which belong to the project owner.
