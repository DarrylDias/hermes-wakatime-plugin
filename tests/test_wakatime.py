"""Unit tests for pure helpers. Runs with `python -m unittest discover -s tests`."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import unittest
import unittest.mock
from pathlib import Path

PLUGIN_DIR = Path(__file__).resolve().parent.parent
PACKAGE = "hermes_wakatime_plugin"
if PACKAGE not in sys.modules:
    spec = importlib.util.spec_from_file_location(
        PACKAGE, PLUGIN_DIR / "__init__.py", submodule_search_locations=[str(PLUGIN_DIR)]
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE] = module
    spec.loader.exec_module(module)

from hermes_wakatime_plugin import wakatime_client as client  # noqa: E402
from hermes_wakatime_plugin import wakatime_install as installer  # noqa: E402
from hermes_wakatime_plugin import wakatime_paths as paths  # noqa: E402
from hermes_wakatime_plugin import wakatime_tools as tools  # noqa: E402


class LineDeltaTests(unittest.TestCase):
    def test_replace_and_insert(self):
        old = "alpha\nbeta\ngamma"
        new = "alpha\nbeta\ngamma\ndelta"
        self.assertEqual(tools._line_delta(old, new), 1)

    def test_deletion_is_negative(self):
        old = "a\nb\nc"
        new = "a\nc"
        self.assertEqual(tools._line_delta(old, new), -1)

    def test_replace_counts_add_and_remove(self):
        old = "a\nb"
        new = "a\nx"
        self.assertEqual(tools._line_delta(old, new), 0)

    def test_empty_strings(self):
        self.assertEqual(tools._line_delta("", ""), 0)


class HeartbeatArgsTests(unittest.TestCase):
    def test_file_entity_is_made_absolute_and_flags_present(self):
        args = client.build_heartbeat_args(
            "relative/test.py",
            category="ai coding",
            alternate_project="hermes",
            is_write=True,
            ai_line_changes=-2,
            sync_limit=1,
        )
        self.assertIn("--entity", args)
        entity = args[args.index("--entity") + 1]
        self.assertTrue(os.path.isabs(entity))
        self.assertIn("--plugin", args)
        plugin_value = args[args.index("--plugin") + 1]
        self.assertIn("hermes-wakatime/0.5.0", plugin_value)
        self.assertIn("--write", args)
        self.assertIn("--ai-line-changes", args)
        self.assertIn("--sync-ai-disabled", args)
        self.assertEqual(args[args.index("--sync-offline-activity") + 1], "1")

    def test_project_override_wins_over_alternate(self):
        args = client.build_heartbeat_args(
            "x.zig", project="proj", alternate_project="fallback"
        )
        self.assertIn("--project", args)
        self.assertNotIn("--alternate-project", args)

    def test_domain_entity_is_not_path_resolved(self):
        args = client.build_heartbeat_args("wakatime.com", entity_type="domain")
        self.assertEqual(args[args.index("--entity") + 1], "wakatime.com")

    def test_sync_limit_zero_is_clamped_not_negative(self):
        args = client.build_heartbeat_args("x.zig", sync_limit=-5)
        self.assertEqual(args[args.index("--sync-offline-activity") + 1], "0")


class SummaryTests(unittest.TestCase):
    def test_summarize_today(self):
        data = {
            "grand_total": {"total_seconds": 3725.5, "text": "1 hr 2 mins", "ai_additions": 12, "ai_deletions": 3},
            "range": {"date": "2026-11-11", "text": "Wed Nov 11th 2026", "timezone": "Asia/Kolkata"},
            "categories": [{"name": "AI Coding", "text": "58 mins", "total_seconds": 3485.5, "percent": 93.5}],
            "projects": [{"name": "ozone", "text": "40 mins", "total_seconds": 2400}],
            "languages": [{"name": "PHP", "text": "44 mins", "total_seconds": 2640}],
            "editors": [{"name": "Hermes", "text": "1 hr 2 mins", "total_seconds": 3725}],
        }
        summary = client.summarize_today(data)
        self.assertEqual(summary["time_text"], "1 hr 2 mins")
        self.assertEqual(summary["account_timezone"], "Asia/Kolkata")
        self.assertEqual(summary["ai_additions"], 12)
        self.assertEqual(summary["ai_deletions"], 3)
        self.assertEqual(summary["projects"][0]["name"], "ozone")
        self.assertEqual(len(summary["categories"]), 1)

    def test_summarize_stats(self):
        data = {
            "total_seconds": 7261,
            "daily_average": 3600,
            "is_up_to_date": True,
            "best_day": {"date": "2026-11-09", "text": "1 hr", "total_seconds": 3600},
            "categories": [{"name": "AI Coding", "text": "1 hr", "total_seconds": 3600}],
            "projects": [],
            "languages": [{"name": "Python", "text": "30 mins", "total_seconds": 1800}],
            "editors": [],
        }
        summary = client.summarize_stats(data)
        self.assertEqual(summary["time_text"], "2 hr 1 min")
        self.assertEqual(summary["daily_average_text"], "1 hr")
        self.assertEqual(summary["best_day"]["total_seconds"], 3600)

    def test_duration_formatting(self):
        self.assertEqual(client.summarize_duration_seconds(0), "0 secs")
        self.assertEqual(client.summarize_duration_seconds(61), "1 min")
        self.assertEqual(client.summarize_duration_seconds(3661), "1 hr 1 min")


class CredentialMaskingTests(unittest.TestCase):
    def test_mask_is_not_reversible(self):
        masked = paths.mask_key("waka_0123-4567-89ab-cdef-0123456789ab")
        self.assertNotIn("waka_0123", masked)
        self.assertTrue(masked.startswith("configured"))
        self.assertEqual(paths.mask_key(None), "not configured")

    def test_plugin_string(self):
        self.assertTrue(paths.plugin_string().startswith("hermes/"))
        self.assertIn("hermes-wakatime/0.5.0", paths.plugin_string())


class ToolSuccessTests(unittest.TestCase):
    def test_json_errors_and_success(self):
        self.assertFalse(tools._tool_succeeded(json.dumps({"success": False})))
        self.assertFalse(tools._tool_succeeded(json.dumps({"error": "boom"})))
        self.assertTrue(tools._tool_succeeded(json.dumps({"success": True})))
        self.assertTrue(tools._tool_succeeded("--- a/file\n+++ b/file\n"))

    def test_path_extraction(self):
        self.assertEqual(tools._path_from_args({"path": "src/x.py"}), "src/x.py")
        self.assertEqual(tools._path_from_args({"file_path": "a.py"}), "a.py")
        self.assertIsNone(tools._path_from_args({"command": "ls"}))


class InstallerTests(unittest.TestCase):
    def test_platform_assets(self):
        cases = [
            ("Windows", "x86_64", "wakatime-cli-windows-amd64.zip"),
            ("Windows", "arm64", "wakatime-cli-windows-arm64.zip"),
            ("Linux", "x86_64", "wakatime-cli-linux-amd64.zip"),
            ("Linux", "aarch64", "wakatime-cli-linux-arm64.zip"),
            ("Linux", "riscv64", "wakatime-cli-linux-riscv64.zip"),
            ("Darwin", "arm64", "wakatime-cli-darwin-arm64.zip"),
            ("FreeBSD", "amd64", "wakatime-cli-freebsd-amd64.zip"),
        ]
        for system, machine, expected in cases:
            self.assertEqual(installer.asset_name(system, machine), expected, (system, machine))

    def test_unsupported_and_missing_platform(self):
        with self.assertRaises(installer.InstallerError):
            installer.asset_name("Solaris", "sparc")
        with self.assertRaises(installer.InstallerError):
            installer.asset_name("Darwin", "i386")
        with self.assertRaises(installer.InstallerError):
            installer.asset_name("Windows", "arm")

    def test_executable_name(self):
        self.assertEqual(installer.executable_name("Windows"), "wakatime-cli.exe")
        self.assertEqual(installer.executable_name("Linux"), "wakatime-cli")

    def test_version_normalization(self):
        self.assertIsNone(installer._normalize_version("latest"))
        self.assertIsNone(installer._normalize_version(None))
        self.assertEqual(installer._normalize_version("v2.28.4"), "2.28.4")
        self.assertEqual(installer._normalize_version("2.28.4"), "2.28.4")
        with self.assertRaises(installer.InstallerError):
            installer._normalize_version("develop")

    def test_checksum_parser(self):
        body = b"7601aa...\nnot-an-asset.zip\nabc"
        valid = b"76f90160dd5268f3b74be2aa75323c9387e79db0874cae71269d1d74c88dd661 wakatime-cli-windows-amd64.zip\n"
        with unittest.mock.patch.object(installer, "_request", return_value=valid):
            self.assertEqual(
                installer.expected_sha256("v2.28.4", "wakatime-cli-windows-amd64.zip"),
                "76f90160dd5268f3b74be2aa75323c9387e79db0874cae71269d1d74c88dd661",
            )
        with unittest.mock.patch.object(installer, "_request", return_value=body), self.assertRaises(installer.InstallerError):
            installer.expected_sha256("v2.28.4", "wakatime-cli-windows-amd64.zip")

    def test_extract_executable_from_release_style_zip(self):
        import io
        import zipfile

        for entry in ("wakatime-cli-linux-amd64", "wakatime-cli-windows-amd64.exe"):
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as zf:
                zf.writestr(entry, b"binary-content")
            self.assertEqual(installer._extract_executable(data.getvalue(), "wakatime-cli"), b"binary-content")
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as zf:
            zf.writestr("notes.txt", b"no executable")
        with self.assertRaises(installer.InstallerError):
            installer._extract_executable(data.getvalue(), "wakatime-cli")


class VersionCompareTests(unittest.TestCase):
    def test_installed_version_matching(self):
        from hermes_wakatime_plugin import wakatime_cli

        self.assertTrue(wakatime_cli._version_matches("v2.28.4", "v2.28.4"))
        self.assertTrue(wakatime_cli._version_matches("wakatime-cli v2.28.4", "v2.28.4"))
        self.assertFalse(wakatime_cli._version_matches("v2.27.0", "v2.28.4"))
        self.assertFalse(wakatime_cli._version_matches(None, "v2.28.4"))


class _RecordingPluginCtx:
    """Minimal plugin context recording registrations (no Hermes core imports)."""

    def __init__(self):
        self.tools = []
        self.hooks = []
        self.cli_commands = []
        self.idle_tasks = []

    def register_tool(self, **kwargs):
        self.tools.append(kwargs)

    def register_hook(self, name, fn):
        self.hooks.append(name)

    def register_cli_command(self, **kwargs):
        self.cli_commands.append(kwargs)

    def get_config(self, key, default=None):
        return default

    def register_idle_task(self, name, fn, **kwargs):
        self.idle_tasks.append((name, fn, kwargs))


class _LegacyPluginCtx:
    """Pre-idle-task-API host: no register_idle_task attribute at all."""

    def register_tool(self, **kwargs):
        pass

    def register_hook(self, name, fn):
        pass

    def register_cli_command(self, **kwargs):
        pass

    def get_config(self, key, default=None):
        return default


class IdleSyncTests(unittest.TestCase):
    def test_register_seeds_background_sync_idle_task(self):
        import hermes_wakatime_plugin as plugin

        ctx = _RecordingPluginCtx()
        plugin.register(ctx)
        self.assertEqual(len(ctx.idle_tasks), 1, "plugin must register exactly one idle task")
        name, fn, kwargs = ctx.idle_tasks[0]
        self.assertEqual(name, "offline-sync")
        self.assertTrue(callable(fn))
        self.assertGreaterEqual(kwargs.get("interval_hours", 0), 1)
        self.assertEqual(kwargs.get("first_run"), "immediate")

    def test_idle_sync_callable_flushes_queue(self):
        with unittest.mock.patch.object(
            client, "sync_offline", return_value={"exit_code": 0, "stdout": "synced"}
        ) as sync:
            summary = tools.idle_sync_once(plugin_ctx=None)
        sync.assert_called_once()
        self.assertIsInstance(summary, str)
        self.assertTrue(summary)

    def test_idle_sync_callable_swallows_errors(self):
        with unittest.mock.patch.object(
            client, "sync_offline", side_effect=client.WakaTimeClientError("api down")
        ):
            summary = tools.idle_sync_once(plugin_ctx=None)
        self.assertIsInstance(summary, str)
        self.assertIn("api down", summary)

    def test_register_survives_host_without_idle_task_api(self):
        import hermes_wakatime_plugin as plugin

        plugin.register(_LegacyPluginCtx())  # must not raise


class TerminalTrackingTests(unittest.TestCase):
    def setUp(self):
        tools._last_heartbeat_at.clear()

    def test_workdir_arg_resolves(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            got = tools._terminal_workdir({"workdir": td, "command": "ls"})
            self.assertEqual(got, str(Path(td).resolve()))

    def test_cd_target_resolves(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            got = tools._terminal_workdir({"command": f"cd {td} && make test"})
            self.assertEqual(got, str(Path(td).resolve()))

    def test_unresolvable_returns_none(self):
        self.assertIsNone(tools._terminal_workdir({"command": "echo hello"}))
        self.assertIsNone(tools._terminal_workdir({"command": "cd /nonexistent-dir-xyz && ls"}))

    def test_terminal_call_sends_directory_heartbeat(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
                tools.handle_post_tool_call("terminal", {"workdir": td, "command": "ls"}, "ok", plugin_ctx=None)
            send.assert_called_once()
            self.assertEqual(Path(send.call_args[0][0]).resolve(), Path(td).resolve())
            self.assertEqual(send.call_args[1].get("category"), "ai coding")

    def test_track_terminal_setting_disables(self):
        import tempfile

        class Ctx:
            def get_config(self, key, default=None):
                if key == "track_terminal":
                    return False
                return default

        with tempfile.TemporaryDirectory() as td:
            with unittest.mock.patch.object(client, "send_heartbeat") as send:
                tools.handle_post_tool_call("terminal", {"workdir": td, "command": "ls"}, "ok", plugin_ctx=Ctx())
            send.assert_not_called()

    def test_rate_limited_per_directory(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
                tools.handle_post_tool_call("terminal", {"workdir": td, "command": "ls"}, "ok", plugin_ctx=None)
                tools.handle_post_tool_call("terminal", {"workdir": td, "command": "ls"}, "ok", plugin_ctx=None)
            send.assert_called_once()

    def test_failed_terminal_call_skipped(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            with unittest.mock.patch.object(client, "send_heartbeat") as send:
                tools.handle_post_tool_call(
                    "terminal", {"workdir": td, "command": "ls"},
                    '{"success": false, "error": "boom"}', plugin_ctx=None,
                )
            send.assert_not_called()


class SessionCwdTrackingTests(unittest.TestCase):
    def setUp(self):
        tools._last_heartbeat_at.clear()
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.project = self.home / "proj"
        self.project.mkdir()
        env = unittest.mock.patch.dict(os.environ, {"HERMES_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)

    def _make_state_db(self, sessions):
        import sqlite3
        con = sqlite3.connect(self.home / "state.db")
        con.execute("CREATE TABLE sessions (id TEXT PRIMARY KEY, cwd TEXT)")
        for sid, cwd in sessions.items():
            con.execute("INSERT INTO sessions (id, cwd) VALUES (?, ?)", (sid, cwd))
        con.commit()
        con.close()

    def test_session_cwd_returns_verified_directory(self):
        self._make_state_db({"s1": str(self.project)})
        self.assertEqual(tools._session_cwd("s1"), str(self.project.resolve()))

    def test_session_cwd_fail_open(self):
        self.assertIsNone(tools._session_cwd("s1"))  # no db at all
        self._make_state_db({"s2": None, "s3": str(self.home / "gone")})
        self.assertIsNone(tools._session_cwd("missing"))
        self.assertIsNone(tools._session_cwd("s2"))  # NULL cwd
        self.assertIsNone(tools._session_cwd("s3"))  # nonexistent dir
        self.assertIsNone(tools._session_cwd(None))
        self.assertIsNone(tools._session_cwd(""))

    def test_terminal_bare_command_falls_back_to_session_cwd(self):
        self._make_state_db({"s1": str(self.project)})
        with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
            tools.handle_post_tool_call(
                "terminal", {"command": "go build ./..."}, "ok", plugin_ctx=None, session_id="s1",
            )
        send.assert_called_once()
        self.assertEqual(Path(send.call_args[0][0]).resolve(), self.project.resolve())

    def test_terminal_prefers_workdir_over_session_cwd(self):
        self._make_state_db({"s1": str(self.project)})
        with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
            tools.handle_post_tool_call(
                "terminal", {"command": "ls", "workdir": str(self.home)}, "ok", plugin_ctx=None, session_id="s1",
            )
        send.assert_called_once()
        self.assertEqual(Path(send.call_args[0][0]).resolve(), self.home.resolve())

    def test_execute_code_heartbeats_session_cwd(self):
        self._make_state_db({"s1": str(self.project)})
        with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
            tools.handle_post_tool_call("execute_code", {"code": "print(1)"}, "ok", plugin_ctx=None, session_id="s1")
        send.assert_called_once()

    def test_execute_code_skipped_when_unresolvable_or_failed(self):
        self._make_state_db({})
        with unittest.mock.patch.object(client, "send_heartbeat") as send:
            tools.handle_post_tool_call("execute_code", {"code": "print(1)"}, "ok", plugin_ctx=None, session_id="s1")
            tools.handle_post_tool_call(
                "execute_code", {"code": "print(1)"},
                '{"success": false, "error": "x"}', plugin_ctx=None, session_id="s1",
            )
        send.assert_not_called()

    def test_execute_code_setting_disables(self):
        self._make_state_db({"s1": str(self.project)})

        class Ctx:
            def get_config(self, key, default=None):
                if key == "track_execute_code":
                    return False
                return default

        with unittest.mock.patch.object(client, "send_heartbeat") as send:
            tools.handle_post_tool_call("execute_code", {"code": "print(1)"}, "ok", plugin_ctx=Ctx(), session_id="s1")
        send.assert_not_called()

    def test_directory_rate_limit_shared_across_tools(self):
        self._make_state_db({"s1": str(self.project)})
        with unittest.mock.patch.object(client, "send_heartbeat", return_value={"exit_code": 0}) as send:
            tools.handle_post_tool_call("terminal", {"command": "ls"}, "ok", plugin_ctx=None, session_id="s1")
            tools.handle_post_tool_call("execute_code", {"code": "x"}, "ok", plugin_ctx=None, session_id="s1")
        send.assert_called_once()


if __name__ == "__main__":
    unittest.main()
