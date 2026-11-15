#!/bin/bash
# Builds the macOS version of ByteBell Code: dist/ByteBell Code.app + dist/ByteBellCode-<version>-macos-<arch>.dmg
# Usage (on a Mac, from anywhere):  packaging/macos/build.sh [python3]
# Needs: Python 3.10+ (brew install python). Everything else goes into build/venv-mac.
set -euo pipefail
PYTHON="${1:-python3}"
cd "$(dirname "$0")/../.."
ROOT="$PWD"
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' bytebellcode/__init__.py)
ARCH=$(uname -m)
echo "==> ByteBell Code $VERSION ($ARCH)"

[ -d build/venv-mac ] || "$PYTHON" -m venv build/venv-mac
PY="$ROOT/build/venv-mac/bin/python"
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet PyQt6 pyinstaller

# icon: PNG from make_icon.py, then an .icns with all sizes
"$PY" packaging/make_icon.py
ICONSET=build/icon.iconset
rm -rf "$ICONSET"; mkdir -p "$ICONSET"
for s in 16 32 64 128 256; do
  sips -z $s $s bytebellcode/assets/icon.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s*2)) $((s*2)) bytebellcode/assets/icon.png --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o build/icon.icns

rm -rf "dist/ByteBell Code.app" dist/ByteBellCode
"$PY" -m PyInstaller --noconfirm --windowed --name "ByteBell Code" \
    --icon "$ROOT/build/icon.icns" \
    --osx-bundle-identifier nl.bytebellsoftware.bytebellcode \
    --add-data "$ROOT/bytebellcode/examples:bytebellcode/examples" \
    --add-data "$ROOT/bytebellcode/assets:bytebellcode/assets" \
    --paths . --distpath dist --workpath build/pyi --specpath build \
    "$ROOT/packaging/launch.py"
APP="dist/ByteBell Code.app"
/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString $VERSION" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $VERSION" "$APP/Contents/Info.plist" 2>/dev/null || true
# ad-hoc signature: arm64 Macs refuse to start unsigned code. Not a developer signature: Gatekeeper still asks on first open.
codesign --force --deep --sign - "$APP"

DMG="dist/ByteBellCode-$VERSION-macos-$ARCH.dmg"
rm -f "$DMG"
STAGE=build/dmg; rm -rf "$STAGE"; mkdir -p "$STAGE"
cp -R "$APP" "$STAGE/"; ln -s /Applications "$STAGE/Applications"
hdiutil create -quiet -volname "ByteBell Code" -srcfolder "$STAGE" -ov -format UDZO "$DMG"
echo "==> app: $APP"
echo "==> dmg: $DMG"
