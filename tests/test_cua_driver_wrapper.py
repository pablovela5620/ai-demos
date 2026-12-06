"""Behavior tests for the cua-driver launcher that the package installs as bin/cua-driver."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT: Path = Path(__file__).parent.parent
WRAPPER: Path = ROOT / "recipes/cua-driver/cua-driver"
MANAGER_ENVIRONMENT: str = "\n".join(
    [
        "DISPLAY=:1",
        "XAUTHORITY=/run/user/1000/gdm/Xauthority",
        "XDG_RUNTIME_DIR=/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
        "XDG_SESSION_TYPE=x11",
        "LD_PRELOAD=/tmp/evil.so",
        "SSH_AUTH_SOCK=/run/user/1000/keyring/ssh",
    ]
)


def write_executable(path: Path, text: str) -> None:
    """Write an executable script, creating its parent directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


class CuaDriverWrapperTest(unittest.TestCase):
    """The launcher reaches the user's desktop session and keeps the driver local and quiet."""

    def setUp(self) -> None:
        self.root: Path = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        prefix: Path = self.root / "prefix"
        (prefix / "bin").mkdir(parents=True)
        # build.sh installs the launcher with mode 755.
        write_executable(prefix / "bin/cua-driver", WRAPPER.read_text())
        # The fake driver reports the environment and arguments it received.
        write_executable(prefix / "libexec/cua-driver/cua-driver", '#!/bin/sh\nenv\necho "ARGS=$*"\n')
        self.launcher: Path = prefix / "bin/cua-driver"
        write_executable(self.root / "stub/systemctl", f"#!/bin/sh\ncat <<'EOF'\n{MANAGER_ENVIRONMENT}\nEOF\n")

    def run_launcher(self, **caller: str) -> dict[str, str]:
        """Run the launcher with a minimal caller environment and parse what the driver saw."""
        environment: dict[str, str] = {"PATH": f"{self.root / 'stub'}:/usr/bin:/bin", "HOME": str(self.root), **caller}
        completed: subprocess.CompletedProcess[str] = subprocess.run(
            [str(self.launcher), "mcp"], env=environment, capture_output=True, text=True, check=True, timeout=30
        )
        lines: list[str] = completed.stdout.splitlines()
        return dict(line.split("=", 1) for line in lines if "=" in line)

    def test_daemon_without_display_reaches_the_desktop_session(self) -> None:
        """A caller started before the GNOME login gets the session's display and bus, by path."""
        seen: dict[str, str] = self.run_launcher()

        self.assertEqual(seen["DISPLAY"], ":1")
        self.assertEqual(seen["XAUTHORITY"], "/run/user/1000/gdm/Xauthority")
        self.assertEqual(seen["XDG_RUNTIME_DIR"], "/run/user/1000")
        self.assertEqual(seen["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/run/user/1000/bus")
        self.assertEqual(seen["ARGS"], "mcp")

    def test_only_display_and_bus_variables_are_imported(self) -> None:
        """Other manager variables, such as a preload library or agent socket, stay out."""
        seen: dict[str, str] = self.run_launcher()

        self.assertNotIn("LD_PRELOAD", seen)
        self.assertNotIn("SSH_AUTH_SOCK", seen)

    def test_caller_display_wins_over_the_manager(self) -> None:
        """A caller that already names a display keeps it."""
        seen: dict[str, str] = self.run_launcher(DISPLAY=":5", XAUTHORITY="/home/me/.Xauthority")

        self.assertEqual(seen["DISPLAY"], ":5")
        self.assertEqual(seen["XAUTHORITY"], "/home/me/.Xauthority")

    def test_telemetry_and_self_update_are_off(self) -> None:
        """The driver gets every opt-out, even when the caller asks for telemetry."""
        seen: dict[str, str] = self.run_launcher(CUA_DRIVER_RS_TELEMETRY_ENABLED="true")

        self.assertEqual(seen["CUA_DRIVER_RS_TELEMETRY_ENABLED"], "false")
        self.assertEqual(seen["DO_NOT_TRACK"], "1")
        self.assertEqual(seen["CUA_DRIVER_RS_UPDATE_CHECK"], "false")

    def test_http_listeners_stay_off(self) -> None:
        """The driver serves MCP over stdio only: the HTTP listener settings never reach it."""
        seen: dict[str, str] = self.run_launcher(
            CUA_DRIVER_RS_MCP_HTTP_PORT="8765", CUA_DRIVER_RS_MCP_HTTP_TOKEN="t", CUA_DRIVER_ENVELOPE_HTTP_PORT="8766"
        )

        for name in ("CUA_DRIVER_RS_MCP_HTTP_PORT", "CUA_DRIVER_RS_MCP_HTTP_TOKEN", "CUA_DRIVER_ENVELOPE_HTTP_PORT"):
            self.assertNotIn(name, seen)


if __name__ == "__main__":
    unittest.main()
