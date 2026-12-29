<p align="center">
  <img src="docs/hero-banner.svg" width="100%" alt="claude-watchdog — PID supervisor, sleep inhibitor, rate-limit backoff, and auto-resumer for Claude Code">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">Control loop</a> ·
  <a href="#cli-reference">CLI reference</a> ·
  <a href="#safety-and-limitations">Safety &amp; limits</a>
</p>

---

`claude-watchdog` is a zero-dependency Python 3.8+ supervisor daemon for long-running and overnight [Claude Code](https://docs.anthropic.com/en/docs/agents-and-tools/claude-code) sessions. It holds an OS sleep lock (`systemd-inhibit` / `caffeinate`), logs process heartbeats, backs off when the transcript reports a 429 or usage limit, and relaunches exited sessions automatically.

## Quick start

Requires Python 3.8+ (standard library only) and the `claude` CLI on `PATH`.

1. Clone and symlink `claude-watchdog` into `~/.local/bin`:

   ```bash
   git clone https://github.com/liviuxyz-ctrl/claude-watchdog.git
   cd claude-watchdog
   ./install.sh
   ```

   Or install in editable mode with pip:

   ```bash
   pip install -e .
   ```

2. Verify the binary and inspect active Claude Code processes:

   ```bash
   claude-watchdog --version
   claude-watchdog status
   ```

3. Supervise an existing session by UUID:

   ```bash
   claude-watchdog watch <session-id>      --project-dir /path/to/project      --model <subagent-model-id>
   ```

4. Stop running watchdogs when finished:

   ```bash
   claude-watchdog stop
   ```

## How it works

<p align="center">
  <a href="docs/architecture.svg"><img src="docs/architecture.svg" width="100%" alt="claude-watchdog closed-loop supervisor state machine showing sleep inhibitor rail, 30-second PID probe, heartbeat logging, 50-line JSONL transcript tail, 300-second rate-limit backoff, and detached auto-resume"></a>
</p>

| Component | Source | Behavior |
| --- | --- | --- |
| Process heartbeat | [`supervisor.py`](claude_watchdog/supervisor.py) | Polls `pgrep -f "claude.*<session_id>"` every `--interval` seconds (default `30`), records PID, CPU%, MEM%, and process state via `ps` to `--log`. |
| Sleep inhibitor | [`inhibitor.py`](claude_watchdog/inhibitor.py) | Spawns `systemd-inhibit --what=idle:sleep --who=Claude-Watchdog --mode=block sleep infinity` on Linux or `caffeinate -disu` on macOS, and terminates it on `SIGINT`/`SIGTERM`. |
| Transcript inspection | [`transcript.py`](claude_watchdog/transcript.py) | Locates `~/.claude/projects/<project-slug>/<session_id>.jsonl` (falling back across all project directories) and scans the last 50 JSONL lines for `rate_limit`, `usage limit`, `resets at`, `overloaded`, or `429`. |
| Rate-limit backoff | [`supervisor.py`](claude_watchdog/supervisor.py) | When the watched process is gone and a limit signal is present in the transcript, logs the extracted reset hint and waits `300` seconds before re-checking instead of crash-looping. |
| Auto-resume | [`supervisor.py`](claude_watchdog/supervisor.py) | Relaunches `claude --resume <session_id> --dangerously-skip-permissions` in a new session (`start_new_session=True`), sets `CLAUDE_CODE_SUBAGENT_MODEL` to `--model`, and appends stdout/stderr to `<project-dir>/claude-session-<session_id>.out`. |

## CLI reference

### Subcommands

| Command | Purpose |
| --- | --- |
| `claude-watchdog status` | Lists active Claude Code processes, running watchdogs, active sleep inhibitors, and host memory/swap. |
| `claude-watchdog watch <session_id>` | Engages the sleep inhibitor and runs the heartbeat/recovery loop for a session UUID. |
| `claude-watchdog stop` | Terminates running `claude-watchdog watch` processes via `pkill`. |

### `watch` flags

| Flag | Default | Description |
| --- | --- | --- |
| `session_id` | *(required)* | Claude Code session UUID to supervise. |
| `-p`, `--project-dir` | Current working directory | Working directory used to resolve the transcript slug, default log paths, and relaunch `cwd`. |
| `-l`, `--log` | `<project-dir>/watchdog-claude.log` | Heartbeat and recovery log file path. |
| `-i`, `--interval` | `30` | Polling interval in seconds. |
| `--model` | `claude-opus-5-5` | Value exported to `CLAUDE_CODE_SUBAGENT_MODEL` when relaunching. Override with a valid model ID for your Claude Code setup. |
| `--no-auto-resume` | `false` | Log exit and stop the watchdog instead of relaunching Claude Code. |
| `--no-inhibit` | `false` | Skip engaging the OS sleep inhibitor. |

### Example `status` output

```text
======================================================================
 Claude Watchdog v1.0.0 - Environment Status
======================================================================

[ Claude Code Processes ] (1 active)
  48120 user  3.2  0.4 Sl+  claude --resume 00000000-0000-0000-0000-000000000000

[ Active Watchdog Daemons ]
  48215 python3 /home/user/.local/bin/claude-watchdog watch 00000000-...

[ System Sleep Inhibitors ]
  48219 systemd-inhibit --what=idle:sleep --who=Claude-Watchdog ... sleep infinity

[ Host Memory & Swap ]
  Mem:  32Gi total, 14Gi used, 18Gi available
  Swap:  8Gi total,  0B used
======================================================================
```

## Safety and limitations

- **Unattended permission bypass on resume:** Auto-resume launches Claude Code with `--dangerously-skip-permissions` so recovered sessions do not stall on interactive prompts. Run auto-resume only in trusted repositories or isolated environments, or pass `--no-auto-resume` to monitor without relaunching.
- **Subagent model default:** `--model` defaults to `claude-opus-5-5` in [`cli.py`](claude_watchdog/cli.py) and [`supervisor.py`](claude_watchdog/supervisor.py). Pass `--model <model-id>` explicitly to match an active Claude model identifier.
- **Platform notes:** Sleep inhibition supports Linux (`systemd-inhibit`) and macOS (`caffeinate`). The `status` command relies on `ps`, `pgrep`, and `free -h` — on macOS, memory reporting falls back to `"Unable to query host memory."` because `free` is Linux-specific. Windows is unsupported.
- **Process stopping scope:** `claude-watchdog stop` runs `pkill -f "claude-watchdog watch"`, which stops every active watchdog instance on the host rather than a single session.
- **Local files touched:** Reads `~/.claude/projects/<slug>/<session_id>.jsonl`; appends to `watchdog-claude.log` and `claude-session-<session_id>.out` under `--project-dir`. Nothing is sent over the network by `claude-watchdog` itself.

## Licence

[MIT](LICENSE)
