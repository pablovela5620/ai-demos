#!/usr/bin/env bash
# The steps of examples-monorepo packages/canonical-viewer/recipe/recipe.yaml, on the source archive, plus the release
# checks: no compiler-cache path and no build prefix in the binary, and (Linux) no glibc symbol above the 2.28 floor.
set -euxo pipefail
# Hermetic: no Cargo cache or git configuration of the build machine. A host or runner git config can require the LFS
# filter for Rerun's test snapshots, and git-lfs is not in the build environment.
export CARGO_HOME="$SRC_DIR/.cargo" GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null

# Brush as the monorepo's recipes/brush-src builds it, where the gsplat Cargo workspace looks for it.
for patch_file in monorepo/recipes/brush-src/patches/*.patch; do patch -p1 --fuzz=0 -d brush-src < "$patch_file"; done
mkdir -p monorepo/packages/gsplat-rust-renderer/target
ln -sfn "$SRC_DIR/brush-src" monorepo/packages/gsplat-rust-renderer/target/brush-src

cd monorepo/packages/canonical-viewer
# prepare_rerun downloads the Rerun tag, wgpu and re_rav1d into target/patch/ and applies patches/.
PYTHONPATH="$PWD" python tools/prepare_rerun.py
# re_build_tools treats CONDA_BUILD as Rerun's own packaging and runs `cargo metadata` on the patched crate, which fails
# outside Rerun's workspace.
unset CONDA_BUILD
# A rustc wrapper from a ~/.cargo/config.toml above the build directory (kache) remaps crate roots in file!(); the
# release build stays hermetic without it.
export RUSTC_WRAPPER=""
# pkg-config sees libudev alone: x11-dl's build script stores the libdir of every X11 library it finds in the binary,
# and the install-time prefix replacement then shifts the library names packed after it, so winit cannot load xlib.
# The unwrapped pkg-config.bin, because conda's pkg-config wrapper always adds $PREFIX/lib/pkgconfig.
if [[ "$target_platform" == linux-* ]]; then
  mkdir -p "$SRC_DIR/pkgconfig"
  ln -sfn "$PREFIX/lib/pkgconfig/libudev.pc" "$SRC_DIR/pkgconfig/libudev.pc"
  unset PKG_CONFIG_PATH
  export PKG_CONFIG="$BUILD_PREFIX/bin/pkg-config.bin" PKG_CONFIG_LIBDIR="$SRC_DIR/pkgconfig"
fi
cargo build --release --locked --manifest-path rust/Cargo.toml --target-dir target --bin rerun-canonical

binary=target/release/rerun-canonical
# kache maps the home directory to /kache and crate roots to /proc/self/cwd (the shader patch's own "/proc/self/cwd"
# literal is not followed by a crate's src/).
if grep -aqE '/kache/|/proc/self/cwd/src/' "$binary"; then
  echo "rerun-canonical carries compiler-cache paths" >&2
  exit 1
fi
scan=0
grep -aqF -e "$PREFIX" -e host_env_placehold "$binary" || scan=$?
case $scan in
  0) echo "rerun-canonical carries the build prefix" >&2; exit 1 ;;
  1) ;;
  *) echo "prefix scan of $binary failed (grep exit $scan)" >&2; exit 1 ;;
esac
if [[ "$target_platform" == linux-* ]]; then
  python - "$binary" <<'PY'
import re, sys
needed = max((int(major), int(minor)) for major, minor in re.findall(rb"GLIBC_(\d+)\.(\d+)", open(sys.argv[1], "rb").read()))
assert needed <= (2, 28), f"rerun-canonical needs GLIBC_{needed[0]}.{needed[1]} > 2.28"
print(f"glibc floor: needs GLIBC_{needed[0]}.{needed[1]}")
PY
fi
install -d "$PREFIX/bin"
install -m 755 "$binary" "$PREFIX/bin/rerun-canonical"
