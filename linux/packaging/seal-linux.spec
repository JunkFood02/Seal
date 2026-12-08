Name:           seal-linux
Version:        1.1.0
Release:        1%{?dist}
Summary:        Native GTK 4 video and audio downloader powered by yt-dlp
License:        GPL-3.0-or-later
URL:            https://github.com/iamggd/Seal-linux
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch

Requires:       python3 >= 3.10
Requires:       python3-gobject
Requires:       gtk4
Requires:       yt-dlp
Recommends:     ffmpeg
Recommends:     aria2

%description
Seal Linux is a desktop video and audio downloader powered by yt-dlp,
featuring metadata previews, playlist selection, 10 trending themes,
concurrent downloads, clip trimming, SponsorBlock, and download history.

%prep
%setup -q

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/usr/bin
mkdir -p %{buildroot}/usr/lib/seal-linux
mkdir -p %{buildroot}/usr/share/applications
mkdir -p %{buildroot}/usr/share/metainfo
mkdir -p %{buildroot}/usr/share/man/man1
mkdir -p %{buildroot}/usr/share/icons/hicolor/512x512/apps
mkdir -p %{buildroot}/usr/share/icons/hicolor/scalable/apps

cp -a linux/seal_linux %{buildroot}/usr/lib/seal-linux/
find %{buildroot}/usr/lib/seal-linux -name "__pycache__" -type d -exec rm -rf {} +

cat > %{buildroot}/usr/bin/seal-linux <<'EOF'
#!/usr/bin/python3
import sys

sys.path.insert(0, "/usr/lib/seal-linux")

from seal_linux.app import main

raise SystemExit(main(sys.argv))
EOF
chmod 0755 %{buildroot}/usr/bin/seal-linux

install -m 0644 linux/packaging/seal-linux.desktop %{buildroot}/usr/share/applications/seal-linux.desktop
install -m 0644 linux/packaging/io.github.iamggd.SealLinux.metainfo.xml %{buildroot}/usr/share/metainfo/io.github.iamggd.SealLinux.metainfo.xml
install -m 0644 linux/assets/seal-linux.png %{buildroot}/usr/share/icons/hicolor/512x512/apps/seal-linux.png
install -m 0644 linux/assets/seal-linux.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/seal-linux.svg
gzip -9n -c linux/packaging/seal-linux.1 > %{buildroot}/usr/share/man/man1/seal-linux.1.gz
chmod 0644 %{buildroot}/usr/share/man/man1/seal-linux.1.gz

%files
%license LICENSE
/usr/bin/seal-linux
/usr/lib/seal-linux/
/usr/share/applications/seal-linux.desktop
/usr/share/metainfo/io.github.iamggd.SealLinux.metainfo.xml
/usr/share/icons/hicolor/512x512/apps/seal-linux.png
/usr/share/icons/hicolor/scalable/apps/seal-linux.svg
/usr/share/man/man1/seal-linux.1.gz
