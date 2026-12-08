#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINUX_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${LINUX_DIR}/.." && pwd)"

PKG_NAME="seal-linux"
VERSION="1.1.0"
RPM_TOP="${REPO_ROOT}/build/rpm"
DIST_DIR="${REPO_ROOT}/dist"

if ! command -v rpmbuild >/dev/null 2>&1; then
  echo "Error: rpmbuild is not installed (install rpm on Debian/Ubuntu or rpm-build on Fedora)." >&2
  exit 1
fi

rm -rf "${RPM_TOP}"
mkdir -p "${RPM_TOP}"/{BUILD,RPMS,SOURCES,SPECS,SRPMS} "${DIST_DIR}"

STAGE_DIR="${RPM_TOP}/SOURCES/${PKG_NAME}-${VERSION}"
mkdir -p "${STAGE_DIR}/linux"
cp -a "${LINUX_DIR}/seal_linux" "${STAGE_DIR}/linux/"
cp -a "${LINUX_DIR}/assets" "${STAGE_DIR}/linux/"
cp -a "${LINUX_DIR}/packaging" "${STAGE_DIR}/linux/"
cp -a "${REPO_ROOT}/LICENSE" "${STAGE_DIR}/"
find "${STAGE_DIR}" -name "__pycache__" -type d -exec rm -rf {} +

tar -C "${RPM_TOP}/SOURCES" -czf "${RPM_TOP}/SOURCES/${PKG_NAME}-${VERSION}.tar.gz" "${PKG_NAME}-${VERSION}"
rm -rf "${STAGE_DIR}"

cp "${SCRIPT_DIR}/seal-linux.spec" "${RPM_TOP}/SPECS/seal-linux.spec"
rpmbuild --define "_topdir ${RPM_TOP}" --undefine dist -ba "${RPM_TOP}/SPECS/seal-linux.spec"

cp "${RPM_TOP}"/RPMS/noarch/${PKG_NAME}-${VERSION}-*.noarch.rpm "${DIST_DIR}/"
echo "Built RPM in ${DIST_DIR}/"
