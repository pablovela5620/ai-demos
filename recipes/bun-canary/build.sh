#!/bin/bash
set -euxo pipefail

# bin/bun-canary only: a bin/bun would clobber conda-forge bun in the same environment.
install -D -m 755 "${SRC_DIR}/bin/bun" "${PREFIX}/bin/bun-canary"
