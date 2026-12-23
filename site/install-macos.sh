#!/bin/sh
# Installs Sparse Computing on macOS from the project's GitHub release, without the "developer cannot be verified" block.
# macOS only blocks files that a browser marked as downloaded from the internet; a file fetched with curl carries no such mark.
# This is not a way around a security check: the file is verified against its published SHA-256 before it is copied, the script
# asks for no password, and it only copies the app into /Applications (or the folder in SPARSE_INSTALL_DIR).
# Read it before you run it:  curl -fsSL https://sparse-computing.vercel.app/install-macos.sh
set -eu

VERSION="${SPARSE_VERSION:-0.36.2}"
BASE="https://github.com/abraham1116/sparse-computing/releases/download/v$VERSION"
DEST="${SPARSE_INSTALL_DIR:-/Applications}"

if [ "$(uname -s)" != "Darwin" ]; then echo "This installer is for macOS. On other systems: pip install sparse-computing" >&2; exit 1; fi
case "$(uname -m)" in
  arm64)  ARCH=arm64 ;;
  x86_64) ARCH=x64 ;;
  *) echo "Unknown processor: $(uname -m)" >&2; exit 1 ;;
esac
FILE="SparseComputing-$VERSION-macOS-$ARCH.dmg"

WORK="$(mktemp -d)"
MNT="$WORK/mnt"
cleanup() { hdiutil detach -quiet "$MNT" >/dev/null 2>&1 || true; rm -rf "$WORK"; }
trap cleanup EXIT INT TERM

echo "Downloading $FILE ..."
if ! curl -fL --progress-bar -o "$WORK/$FILE" "$BASE/$FILE"; then
  echo "No installer for this Mac ($ARCH) is published yet. You can still run: pip install sparse-computing" >&2
  exit 1
fi
curl -fsSL -o "$WORK/SHA256SUMS.txt" "$BASE/SHA256SUMS.txt"
expected="$(grep " $FILE\$" "$WORK/SHA256SUMS.txt" | awk '{print $1}')"
actual="$(shasum -a 256 "$WORK/$FILE" | awk '{print $1}')"
if [ -z "$expected" ] || [ "$expected" != "$actual" ]; then
  echo "The file does not match its published SHA-256. Nothing was installed." >&2
  exit 1
fi
echo "Checksum ok ($actual)"

mkdir -p "$MNT" "$DEST"
hdiutil attach -nobrowse -readonly -quiet -mountpoint "$MNT" "$WORK/$FILE"
rm -rf "$DEST/Sparse Computing.app"
cp -R "$MNT/Sparse Computing.app" "$DEST/"
echo "Installed: $DEST/Sparse Computing.app"
echo "Open it from Launchpad, or run:  open -a 'Sparse Computing'"
