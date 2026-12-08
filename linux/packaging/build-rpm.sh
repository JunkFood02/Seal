#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LINUX_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
REPO_ROOT="$(cd "${LINUX_DIR}/.." && pwd)"

PKG_NAME="seal-linux"
VERSION="${PACKAGE_VERSION:-}"
if [[ -z "${VERSION}" ]]; then
  TAG_VERSION="$(git -C "${REPO_ROOT}" describe --tags --exact-match HEAD 2>/dev/null || true)"
  if [[ "${TAG_VERSION}" == v* ]]; then
    VERSION="${TAG_VERSION#v}"
  else
    VERSION="$(sed -n 's/.*<release version="\([^"]*\)".*/\1/p' "${SCRIPT_DIR}/io.github.iamggd.SealLinux.metainfo.xml" | head -n 1)"
  fi
fi
if [[ ! "${VERSION}" =~ ^[0-9]+([.][0-9A-Za-z]+)*([+~_-][0-9A-Za-z.+~_-]+)?$ ]]; then
  echo "Error: invalid package version '${VERSION}'. Set PACKAGE_VERSION or build from a v* tag." >&2
  exit 1
fi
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
sed -i -E "s/(<release version=\")[^\"]+/\\1${VERSION}/" \
  "${STAGE_DIR}/linux/packaging/io.github.iamggd.SealLinux.metainfo.xml"
cp -a "${REPO_ROOT}/LICENSE" "${STAGE_DIR}/"
find "${STAGE_DIR}" -name "__pycache__" -type d -exec rm -rf {} +

tar -C "${RPM_TOP}/SOURCES" -czf "${RPM_TOP}/SOURCES/${PKG_NAME}-${VERSION}.tar.gz" "${PKG_NAME}-${VERSION}"
rm -rf "${STAGE_DIR}"

cp "${SCRIPT_DIR}/seal-linux.spec" "${RPM_TOP}/SPECS/seal-linux.spec"
sed -i "s/^Version:.*/Version:        ${VERSION}/" "${RPM_TOP}/SPECS/seal-linux.spec"
rpmbuild --define "_topdir ${RPM_TOP}" --undefine dist -ba "${RPM_TOP}/SPECS/seal-linux.spec"

cp "${RPM_TOP}"/RPMS/noarch/${PKG_NAME}-${VERSION}-*.noarch.rpm "${DIST_DIR}/"
echo "Built RPM in ${DIST_DIR}/"
