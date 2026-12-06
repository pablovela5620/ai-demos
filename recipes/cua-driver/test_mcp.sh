#!/usr/bin/env bash
# List the MCP tools over stdio with no display: a stub systemctl hides the
# desktop session, so the test never opens one.
set -euo pipefail
stub="$(mktemp -d)"
trap 'rm -rf "$stub"' EXIT
printf '#!/bin/sh\nexit 0\n' > "$stub/systemctl"
chmod +x "$stub/systemctl"
requests='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"recipe-test","version":"0"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
reply="$(printf '%s\n' "$requests" \
    | env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY -u DBUS_SESSION_BUS_ADDRESS \
        HOME="$stub" PATH="$stub:$PATH" timeout 60 cua-driver mcp 2>/dev/null \
    | grep '"id":2')"
for tool in get_window_state click type_text verify_state list_windows; do
    grep -q "\"name\":\"$tool\"" <<<"$reply" || { echo "missing MCP tool: $tool" >&2; exit 1; }
done
echo "MCP tools/list: $(grep -o "\"inputSchema\"" <<<"$reply" | wc -l) tools, no display"
