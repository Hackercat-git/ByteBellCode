# Fedora / RHEL / openSUSE package. Build:  rpmbuild -bb packaging/linux/bytebell-code.spec --define "_topdir $PWD/build/rpm" --define "srcroot $PWD"
# (srcroot = the repo folder). The result lands in build/rpm/RPMS/noarch/.
%global debug_package %{nil}
Name:           bytebell-code
Version:        0.9.0
Release:        1%{?dist}
Summary:        A simple, friendly code editor with a Learn mode for beginners
License:        GPL-3.0-or-later
URL:            https://bytebellsoftware.nl
BuildArch:      noarch
Requires:       python3 >= 3.10
Requires:       python3-pyqt6
Recommends:     git
Suggests:       python3-lsp-server, clang-tools-extra, gdb, binutils, openssh-clients, python3-debugpy

%description
ByteBell Code is a small code editor: Learn mode explains the code you look at, exercises and lessons check your answers, and there is
help for security and CTF work (ELF info, hex editor, decoder). Local first: no account, no server.

%install
mkdir -p %{buildroot}/usr/lib/bytebell-code %{buildroot}/usr/bin %{buildroot}/usr/share/applications %{buildroot}/usr/share/icons/hicolor/256x256/apps
cp -r %{srcroot}/bytebellcode %{buildroot}/usr/lib/bytebell-code/
find %{buildroot} -name '__pycache__' -type d -prune -exec rm -rf {} +
printf '#!/bin/sh\nPYTHONPATH=/usr/lib/bytebell-code exec python3 -m bytebellcode "$@"\n' > %{buildroot}/usr/bin/bytebell-code
chmod 755 %{buildroot}/usr/bin/bytebell-code
cp %{srcroot}/packaging/linux/bytebell-code.desktop %{buildroot}/usr/share/applications/
cp %{srcroot}/bytebellcode/assets/icon.png %{buildroot}/usr/share/icons/hicolor/256x256/apps/bytebell-code.png

%files
/usr/lib/bytebell-code
/usr/bin/bytebell-code
/usr/share/applications/bytebell-code.desktop
/usr/share/icons/hicolor/256x256/apps/bytebell-code.png
