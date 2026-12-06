Repackage the official prebuilt Linux release. Keep cua-driver and
my-skill-forge's agent-skill-cua-driver on the same release; update both fleet
pins together. Stable tags match cua-driver-rs-vX.Y.Z even when GitHub marks
them prerelease. Do not run the upstream installer or self-updater from the
build or install hooks.

Only linux-64 is built, because only it is validated on a desktop. Add
linux-aarch64 (the `linux-arm64` asset) after a desktop test on that
architecture. macOS needs the signed app deployed outside the prefix, which
the fleet no longer does.

The launcher in bin/ is the fleet policy: telemetry and update checks off,
HTTP listeners unset, display variables imported from the user's systemd
manager. tests/test_cua_driver_wrapper.py pins that behavior. The recipe test
lists the MCP tools with the session hidden, so it never opens a display.
