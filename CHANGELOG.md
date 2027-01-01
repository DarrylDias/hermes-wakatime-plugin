# Changelog

All notable changes to this plugin are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.5.0] - 2027-01-01

### Added

- Session-cwd tracking: terminal calls with no `workdir`/`cd` now fall back to the
  session's persistent working directory (read-only `sessions.cwd` lookup in
  `$HERMES_HOME/state.db`, keyed by the hook's `session_id`, fail-open), and
  `execute_code` calls are tracked the same way behind the new `track_execute_code`
  setting (default `true`). Sessions whose backend cwd is already the project no
  longer disappear from the dashboard. Closes #5.

## [0.4.0] - 2026-12-29

### Added

- Terminal work tracking: `terminal` tool calls send a project-level heartbeat for the
  command's working directory (the `workdir` argument, else the first `cd <dir>` target,
  relative targets resolved against the home directory), so build/test/git time between
  file edits accrues on the dashboard instead of counting as idle gaps. New
  `track_terminal` setting (default `true`); reuses the per-directory rate limit.
  Closes #3.

## [0.3.0] - 2026-12-29

### Fixed

- Queued heartbeats could accumulate indefinitely without reaching WakaTime: delivery
  depended on a manual `hermes wakatime sync` (or the 1-per-event opportunistic flush),
  so the dashboard could stay empty for hours while heartbeats piled up in the offline
  store. The plugin now registers an `offline-sync` idle task that flushes the queue in
  the background (default: at most hourly, after 15 minutes of Hermes inactivity, first
  run immediate). Closes #1.

### Added

- Plugin settings `idle_sync_interval_hours` (default `1`) and `idle_sync_min_idle_minutes`
  (default `15`) controlling the background sync.
- Regression tests for idle-task registration and the background sync callable, including
  graceful degradation on hosts without the idle-task API.

## [0.2.0] - 2026-11-10

### Added

- `hermes wakatime install-cli` bootstrap: resolves the latest official WakaTime CLI release
  (or a pinned tag), maps the current OS/arch to the correct release zip, downloads it from GitHub,
  verifies the release's `checksums_sha256.txt` SHA-256 digest, installs atomically into
  `~/.wakatime`, and verifies the binary with `--version`.
- Explicit consent before downloading the CLI binary: interactive confirmation by default;
  non-interactive use requires `--yes`. `--force`, `--version`, `--destination` and `--json` are
  supported.
- Install hints in `wakatime_status` and `hermes wakatime status` when the CLI is missing.
- Unit tests for platform/asset mapping, checksum parsing, executable extraction from release
  archives, version normalization and installed-version matching.

## [0.1.0] - 2026-11-10

### Added

- Hermes native plugin manifest (`plugin.yaml`) with six tools, a `post_tool_call` hook and a
  `hermes wakatime` CLI command tree.
- `wakatime-cli` integration: discovery (`WAKATIME_CLI`, `~/.wakatime`, `PATH`), version check,
  today's dashboard, offline queue inspection, offline sync, and manual heartbeats.
- Automatic, rate-limited `ai coding` heartbeats for Hermes `write_file`, `patch` and
  `read_file` tool activity, with AI line-change counts from patch text.
- WakaTime REST stats support outside `today` through a personal OAuth token (plugin API keys are
  write-only), plus a clear error when no token is configured.
- API backoff detection from `wakatime-internal.cfg` and an explicit, backed-up
  `reset-backoff` recovery command.
- Account-timezone-aware today reporting, documented because `--today` follows the WakaTime
  account's timezone rather than the PC's.
- Pure-helper unit tests for line changes, heartbeat arguments, summaries, credential masking and
  tool-result gating.
- Report sub-minute durations accurately when wakatime-cli formats the dashboard total as
  "0 secs".
