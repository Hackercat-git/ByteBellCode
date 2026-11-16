#!/bin/sh
# Builds dist/bytebell-code_<version>_all.deb (Debian, Ubuntu, Mint). Needs: dpkg-deb (package dpkg). Run from anywhere: sh packaging/linux/build-deb.sh
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$root/bytebellcode/__init__.py")
work=$(mktemp -d)
pkg="$work/bytebell-code_${version}_all"
mkdir -p "$pkg/DEBIAN" "$pkg/usr/lib/bytebell-code" "$pkg/usr/bin" "$pkg/usr/share/applications" "$pkg/usr/share/icons/hicolor/256x256/apps"
cp -r "$root/bytebellcode" "$pkg/usr/lib/bytebell-code/"
find "$pkg" -name '__pycache__' -type d -prune -exec rm -rf {} +
printf '#!/bin/sh\nPYTHONPATH=/usr/lib/bytebell-code exec python3 -m bytebellcode "$@"\n' > "$pkg/usr/bin/bytebell-code"
chmod 755 "$pkg/usr/bin/bytebell-code"
cp "$root/packaging/linux/bytebell-code.desktop" "$pkg/usr/share/applications/bytebell-code.desktop"
cp "$root/bytebellcode/assets/icon.png" "$pkg/usr/share/icons/hicolor/256x256/apps/bytebell-code.png"
size=$(du -sk "$pkg/usr" | cut -f1)
cat > "$pkg/DEBIAN/control" <<CONTROL
Package: bytebell-code
Version: $version
Section: editors
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-pyqt6
Recommends: git, gcc, nodejs
Suggests: python3-pylsp, clangd, gdb, binutils, openssh-client, python3-debugpy
Installed-Size: $size
Maintainer: ByteBellSoftware <info@bytebellsoftware.nl>
Homepage: https://bytebellsoftware.nl
Description: A simple, friendly code editor with a Learn mode for beginners
 ByteBell Code is a small code editor: Learn mode explains the code you look at, exercises and lessons check your answers,
 and there is help for security and CTF work (ELF info, hex editor, decoder). Local first: no account, no server.
CONTROL
mkdir -p "$root/dist"
dpkg-deb --build --root-owner-group "$pkg" "$root/dist/bytebell-code_${version}_all.deb"
rm -rf "$work"
echo "==> dist/bytebell-code_${version}_all.deb"
