#!/bin/bash
# Add sky130 slow/fast corner liberty files to a staged sky130 PDK tree.
#
# ORFS flow/platforms/sky130hd and sky130hs carry only typical-corner libs.
# This copies ss/ff corner libs, unchanged and with their open_pdks names,
# into <stage>/sky130hd/lib and <stage>/sky130hs/lib beside the tt files.
# They come from the open_pdks build published by ciel (the sky130A
# libs.ref tree), pinned below by open_pdks commit and tarball sha256.
#
#   add_sky130_corners.sh <stage-dir> [<download-dir>]
#
# <stage-dir> holds sky130hd/ and sky130hs/ (pdk-stage/sky130 in ci.yml).
set -euo pipefail

stage=$1
dl=${2:-$(mktemp -d)}

open_pdks=ff08c23db8359afce3f134c454e7930586d0641c
base=https://github.com/fossi-foundation/ciel-releases/releases/download/sky130-${open_pdks}

# platform  library  tarball-sha256  corners
specs=(
  "sky130hd sky130_fd_sc_hd 69500f75f639989fb2c01b5fa7347aa5972e80238abb4460a7304fa8de405977 ss_n40C_1v60 ss_100C_1v60 ff_n40C_1v95"
  "sky130hs sky130_fd_sc_hs aa1044f32b2dc89c290025f0b6f79d6d49b4059982c8286ba605fa09f6e3bd60 ss_n40C_1v60 ss_100C_1v60 ff_n40C_1v95"
)

mkdir -p "${dl}"
for spec in "${specs[@]}"; do
  read -r plat lib sha corners <<<"${spec}"
  if [ ! -d "${stage}/${plat}/lib" ]; then
    echo "Error: ${stage}/${plat}/lib not found" >&2
    exit 1
  fi
  tarball=${dl}/${lib}.tar.zst
  if [ ! -f "${tarball}" ]; then
    curl -fsSL --retry 3 -o "${tarball}" "${base}/${lib}.tar.zst"
  fi
  echo "${sha}  ${tarball}" | sha256sum -c -
  members=()
  for c in ${corners}; do
    members+=("sky130A/libs.ref/${lib}/lib/${lib}__${c}.lib")
  done
  zstd -dc "${tarball}" | tar -x -C "${dl}" "${members[@]}"
  for m in "${members[@]}"; do
    cp "${dl}/${m}" "${stage}/${plat}/lib/"
    echo "Added: ${plat}/lib/$(basename "${m}")"
  done
done
