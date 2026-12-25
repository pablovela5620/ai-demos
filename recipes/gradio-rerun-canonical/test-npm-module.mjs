// The installed npm module is @rerun-io/web-viewer at the recipe's version, carries a viewer that is not cut short, and
// that viewer is the canonical one. Usage: node test-npm-module.mjs NPM_DIR VERSION
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const [npmDir, version] = [resolve(process.argv[2]), process.argv[3]];
const manifest = JSON.parse(readFileSync(join(npmDir, "package.json"), "utf8"));
assert.equal(manifest.name, "@rerun-io/web-viewer");
assert.equal(manifest.version, version);

// WebAssembly.Module parses the whole file; every function the glue code imports or exports must match it.
const wasm = readFileSync(join(npmDir, "re_viewer_bg.wasm"));
const module = await WebAssembly.compile(wasm);
const exported = new Set(WebAssembly.Module.exports(module).map(({ name }) => name));
assert.ok(exported.has("webhandle_new"), "re_viewer_bg.wasm does not export WebHandle");
// Only the canonical build has the gsplat extension.
assert.ok(wasm.includes("gsplat"), "re_viewer_bg.wasm is not the canonical viewer: no gsplat extension");

const { default: createViewer } = await import(pathToFileURL(join(npmDir, "re_viewer.js")));
const glue = createViewer();
assert.equal(typeof glue.WebHandle, "function");
assert.equal(typeof glue.deinit, "function");
console.log(`${manifest.name} ${manifest.version}: canonical viewer, ${(wasm.length / 1e6).toFixed(1)} MB wasm`);
