#!/bin/bash
set -euxo pipefail

mkdir -p "${PREFIX}/bin"
if [[ "${target_platform:-}" == linux-* ]]; then
    # Keep the glibc loader check (the same guard as the opencode repack).
    case "${target_platform}" in
        linux-64) file "${SRC_DIR}/antigravity" | grep -Fq 'interpreter /lib64/ld-linux-x86-64.so.2' ;;
        linux-aarch64) file "${SRC_DIR}/antigravity" | grep -Fq 'interpreter /lib/ld-linux-aarch64.so.1' ;;
    esac
fi
install -m 755 "${SRC_DIR}/antigravity" "${PREFIX}/bin/agy"
