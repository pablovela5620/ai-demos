#!/usr/bin/env bash
# examples-monorepo recipes/gradio-rerun-src/build.sh on the source archive (it builds the canonical web viewer, the
# gradio-rerun frontend around it and the wheel, checks that the bundle carries that wasm, and installs the wheel), then
# the release check: no compiler-cache path in the web viewer. The npm module of the same web build goes to
# $PREFIX/share/rerun-web-viewer-canonical/npm; recipe.yaml splits the prefix into the two packages.
set -euxo pipefail
# No git configuration of the build machine: a host or runner git config can require the LFS filter for Rerun's test
# snapshots, and git-lfs is not in the build environment. (The monorepo script sets its own CARGO_HOME.)
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null
# The monorepo's web profile (fat LTO, one codegen unit) peaks at 29 GB in a single rustc; thin LTO fits the 16 GB
# hosted runners.
export CARGO_PROFILE_WEB_LTO=thin CARGO_PROFILE_WEB_CODEGEN_UNITS=16
# rattler-build sets no SP_DIR for a staging build; the monorepo script removes a stale gradio_rerun there.
SP_DIR="$("$PREFIX/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
export SP_DIR
for patch_file in monorepo/recipes/gradio-rerun-src/patches/*.patch; do patch -p1 -d gradio-rerun-viewer < "$patch_file"; done
# The script's layout: the web build reaches gsplat and depth-video-viewer as ../../<package> of canonical-viewer/rust.
for package in canonical-viewer gsplat-rust-renderer depth-video-viewer; do
  ln -sfn "$SRC_DIR/monorepo/packages/$package" "$SRC_DIR/$package"
done
bash monorepo/recipes/gradio-rerun-src/build.sh
# kache maps the home directory to /kache and crate roots to /proc/self/cwd; the build script checked that the bundle
# inlines exactly this wasm.
if grep -aqE '/kache/|/proc/self/cwd/src/' "$SRC_DIR/web-out/npm/re_viewer_bg.wasm"; then
  echo "the canonical web viewer carries compiler-cache paths" >&2
  exit 1
fi
install -d "$PREFIX/share/rerun-web-viewer-canonical"
cp -r "$SRC_DIR/web-out/npm" "$PREFIX/share/rerun-web-viewer-canonical/npm"
