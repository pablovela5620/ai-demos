# ai-demos

Conda package forge for AI/robotics demos, built with [rattler-build](https://rattler-build.readthedocs.io/) and published to the [prefix.dev/ai-demos](https://prefix.dev/channels/ai-demos) channel.

## Packages

The [Prefix channel](https://prefix.dev/channels/ai-demos) is the published
package catalog. Source recipes, supported selectors, and pinned upstreams live
in [`recipes/`](recipes/). Recipe metadata is canonical; this README does not
copy the catalog.

## Prerequisites

- [pixi](https://pixi.sh) package manager

## Quick start

```bash
git clone https://github.com/pablovela5620/ai-demos.git
cd ai-demos
pixi install
```

Build only packages whose latest version is not yet on the channel:

```bash
pixi run build-new
```

Rebuild all packages regardless of what already exists:

```bash
pixi run build-all
```

Built `.conda` packages are written to `output/`.

## Updating an existing package

**Version number** — bump when the upstream source changes (new release, new source archive). Reset `build.number` to 0 and update the `sha256` hash(es).

**Build number** — bump (without changing `version`) when only the packaging changes: patching the build script, updating `run` dependencies, or fixing recipe metadata like `description`. The source archive stays the same so the hash doesn't change.

1. Edit `recipes/<pkg>/recipe.yaml` with the appropriate bump.
2. If `version` changed, update the `sha256` hash for each source archive.
3. Push to `main` — CI will build and upload the new version automatically.

**Canonical viewer** — `rerun-canonical`, `gradio-rerun-canonical` and `rerun-web-viewer-canonical` build from source of the public
[examples-monorepo](https://github.com/rerun-io/examples-monorepo) at one commit (its `packages/canonical-viewer`
recipe steps and `recipes/gradio-rerun-src` build script). There are two recipes: `recipes/gradio-rerun-canonical`
compiles the web viewer once and writes both web packages (a rattler-build staging output, so a build by hand needs
`--experimental`). A release is one pull request that changes both recipes
together, and so moves all three packages:

1. Set `commit` to the full monorepo commit and update the archive's `sha256` in both
   (`curl -sL https://github.com/rerun-io/examples-monorepo/archive/<commit>.tar.gz | sha256sum`).
2. Copy any changed pin from the monorepo at that commit: `brush_rev` and its archive hash
   (`recipes/brush-src/recipe.yaml`), `gradio_rerun_rev` and the npm tarball (`recipes/gradio-rerun-src/recipe.yaml`),
   and the build requirements of both monorepo recipes.
3. Raise `build.number` in `rerun-canonical` and `build_number` (of both web packages) in `gradio-rerun-canonical`;
   `version` stays the Rerun tag. The build string is `canonical_<commit[:7]>_<number>`.
4. After the upload, osx-arm64 `rerun-canonical` goes through the macOS staging below. Then the monorepo moves its
   `gradio-rerun-canonical` pins in a normal pull request, and JavaScript apps move their
   `rerun-web-viewer-canonical` pins.

`rerun-web-viewer-canonical` is the canonical web viewer as a plain npm module, for JavaScript apps (Vite, ...): the
stock `@rerun-io/web-viewer` package of the same version (same API and typings) with the canonical `re_viewer.js` and
`re_viewer_bg.wasm`. It installs to `$CONDA_PREFIX/share/rerun-web-viewer-canonical/npm`. An app pins it in `pixi.toml`:

```toml
rerun-web-viewer-canonical = { version = "==0.46.1", build = "canonical_4271516_9", channel = "https://prefix.dev/ai-demos" }
```

and points pnpm at the installed folder in `package.json` (the path is relative to that file):

```json
"dependencies": { "@rerun-io/web-viewer": "link:.pixi/envs/default/share/rerun-web-viewer-canonical/npm" }
```

Vite needs nothing more for a production build. Its dev server refuses files outside the app's folder (403 on the
wasm), so an app in a subfolder beside `.pixi` also allows the module in `vite.config.js`:

```js
server: { fs: { allow: [".", realpathSync("node_modules/@rerun-io/web-viewer")] } }  // realpathSync from "node:fs"
```

**Monorepo packages** — `tsdf-rs` and `depth-png` are Rust pyo3 packages of the public examples-monorepo
(`packages/<name>`), prebuilt here so that installs outside the monorepo (Colab, simplerecon-inference, the fleet)
skip the Rust build. Inside the monorepo they stay path source builds. Each recipe runs the monorepo recipe's
`pip install` in `packages/<name>` of the monorepo archive at `commit`, for Python 3.12 (as the monorepo recipe).

- Prebuild a package only when something outside the monorepo installs it. To add one (asmk-rs, insta360-io, ...),
  copy `recipes/tsdf-rs`, change the name, path, import and summary, copy the `run` requirements of the monorepo
  recipe (insta360-io pins `rerun-sdk`), and add it to the staging allowlist (`build.yml` and the list below). Path
  dependencies on `../kornia-staging` build as they are: the archive holds the whole monorepo.
- A release sets `commit` and the archive's `sha256` (same `curl` as above) and raises `build.number`. The build string
  is `mono_<commit[:7]>_<number>`, so a consumer pins one monorepo commit with
  `tsdf-rs = { version = "0.1.0", build = "mono_928dcd7_*", channel = "https://prefix.dev/ai-demos" }`.
- The push to `main` builds linux-64 and linux-aarch64; osx-arm64 goes through the staging below.

## Adding a new recipe

1. Create `recipes/<name>/recipe.yaml` following the [rattler-build recipe format](https://rattler-build.readthedocs.io/en/latest/reference/recipe_file/).
2. If the package needs a build script, add `recipes/<name>/build.sh`.
3. Test locally:
   ```bash
   pixi run rattler-build build -c https://prefix.dev/ai-demos -c conda-forge \
     --recipe recipes/<name>/ --no-test
   ```
4. Push to `main` — the existing CI workflow picks up any new recipe directory automatically.

**Package size limit:** prefix.dev rejects any single package file over **1 GiB** (`413 Payload Too Large`).
The build job runs `pixi run check-package-size` after the build, so an oversized package fails on its pull
request, not in the upload job after merge (where it would also block every other package in that run).
Split a large package into several outputs instead; `recipes/tensorrt` ships one
`libnvinfer-builder-resource-<arch>` package per GPU architecture for this reason.

## CI/CD

GitHub Actions (`.github/workflows/build.yml`) runs on every push to `main`:

1. **Build** — builds all recipes for `linux-64` and `linux-aarch64`, skipping versions that already exist on the channel.
   Then it checks that no package file is over prefix.dev's 1 GiB limit.
2. **Upload** — authenticates to prefix.dev via OIDC trusted publisher and uploads new `.conda` packages to the `ai-demos` channel.

Pull requests trigger builds without storing package artifacts. Push artifacts are retained for one day, only long enough for the upload job to publish them.

Validate macOS changes on the fleet Mac mini. Hosted macOS runners are excluded
to avoid private-repository usage costs. In a checkout on that machine, run
`pixi run check`, `pixi run test-blender-package`, then
`TARGET_PLATFORM=osx-arm64 pixi run ci-build` and `pixi run test-built-packages`.

Publish packages built and tested on fleet machines (macOS on the Mac mini; Linux too, when a hosted build
takes too long) through the same CI publisher. The
staging job accepts only the packages it allowlists (`paseo`, `claude-code`,
`codex`, `opencode`, `ruler`, `spirula`, `pymobiledevice3`, `rerun-canonical`, `gradio-rerun-canonical`,
`rerun-web-viewer-canonical`, `antigravity-cli`, `tsdf-rs`, and `depth-png`), each at its recipe version. This
does not need a personal Prefix login or a hosted Mac runner. Stage the
packages in a temporary prerelease named `staging-<full recipe commit SHA>`
(`macos-staging-<SHA>` also works; marked as a prerelease, not the latest release). Name each asset
`<subdir>--<package file>` (`linux-64`, `linux-aarch64`, `osx-arm64` or `noarch`); a bare package file is osx-arm64.
Add a `SHA256SUMS` file containing only the staged asset names and hashes.
Dispatch `build.yml` on `main` with `prebuilt_release` set to that release
name and `prebuilt_manifest_sha256` set to the hash of `SHA256SUMS`.
CI checks every hash and each recipe version before using the existing
OIDC publisher. After it succeeds, verify channel availability, remove
the temporary prerelease, then merge the fleet pins and converge.
