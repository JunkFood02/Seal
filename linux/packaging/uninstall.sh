#!/usr/bin/env bash
set -euo pipefail

USER_MODE=0
PREFIX="/usr/local"

for arg in "$@"; do
  case "${arg}" in
    --user)
      USER_MODE=1
      PREFIX="${HOME}/.local"
      ;;
    --system)
      USER_MODE=0
      PREFIX="/usr/local"
      ;;
    -h|--help)
      cat <<EOF
Usage: $0 [--user | --system]
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 1
      ;;
  esac
done

if [[ "${USER_MODE}" -eq 0 && "${EUID}" -ne 0 ]]; then
  echo "System-wide uninstall from ${PREFIX} requires root. Re-run with sudo or pass --user." >&2
  exit 1
fi

rm -rf "${PREFIX}/lib/seal-linux"
rm -f "${PREFIX}/bin/seal-linux"
rm -f "${PREFIX}/share/applications/seal-linux.desktop"
rm -f "${PREFIX}/share/metainfo/io.github.iamggd.SealLinux.metainfo.xml"
rm -f "${PREFIX}/share/man/man1/seal-linux.1.gz"
rm -f "${PREFIX}/share/icons/hicolor/512x512/apps/seal-linux.png"
rm -f "${PREFIX}/share/icons/hicolor/scalable/apps/seal-linux.svg"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database -q "${PREFIX}/share/applications" || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -q -t -f "${PREFIX}/share/icons/hicolor" || true
fi

echo "Seal Linux uninstalled from ${PREFIX}."
