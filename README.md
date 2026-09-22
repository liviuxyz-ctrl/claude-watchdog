# Claude Watchdog 🐕

> **Autonomous Agent Supervisor, Sleep Inhibitor & Auto-Resumer for Claude Code**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python: 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)
[![Platform: Linux | macOS](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-green.svg)]()

`claude-watchdog` is a lightweight, zero-dependency daemon designed to keep long-running, overnight, and autonomous [Claude Code](https://docs.anthropic.com/en/docs/agents-and-tools/claude-code) sessions alive, healthy, and uninterrupted.

---

## ⚡ Why Claude Watchdog?

When running autonomous multi-hour or overnight tasks in Claude Code:
1. **OS Sleep / Idle Standby**: Laptops and workstations automatically suspend on inactivity, killing ongoing agent runs.
2. **Session Crashes / Interruptions**: Transient network drops, memory pressure, or uncaught terminal exits can silently terminate the agent.
3. **Usage & Rate Limits**: Hitting a 5-hour usage window or 429 limit shouldn't crash the supervisor; it should pause, monitor the reset window, and resume immediately once capacity clears.
4. **Model Tier Enforcement**: Ensure subagents use heavy-duty reasoning models (e.g. `claude-opus-5-5`) instead of degrading to less capable models during parallel task fan-outs.

---

## 🛠️ Architecture

```
                    ┌─────────────────────────────────┐
                    │       claude-watchdog           │
                    │   (Supervisor Daemon / PID)     │
                    └───────┬─────────────────┬───────┘
                            │                 │
              prevents sleep│                 │supervises / heartbeats
                            ▼                 ▼
   ┌───────────────────────────────┐   ┌───────────────────────────────┐
   │    OS Sleep Inhibitor         │   │      Claude Code Session      │
   │  Linux: systemd-inhibit       │   │  claude --resume <session_id> │
   │  macOS: caffeinate            │   │  --dangerously-skip-perms     │
   └───────────────────────────────┘   └──────────────┬────────────────┘
                                                      │ reads transcript & telemetry
                                                      ▼
                                       ┌───────────────────────────────┐
                                       │    Transcript & Limits        │
                                       │  ~/.claude/projects/          │
                                       │  • 429 / Rate Limit Detection │
                                       │  • Quota Reset Timestamps     │
                                       │  • Model Enforcement          │
                                       └───────────────────────────────┘
```

---

## 🚀 Quick Start

### 1. Installation

Clone and install directly into `~/.local/bin`:

```bash
git clone https://github.com/liviuxyz-ctrl/claude-watchdog.git
cd claude-watchdog
./install.sh
```

Or install in editable mode with pip:

```bash
pip install -e .
```

Verify the installation:

```bash
claude-watchdog --version
```

---

## 📖 CLI Usage

### Check Environment & Active Sessions

Inspect all running Claude Code processes, active watchdogs, OS sleep inhibitors, and system memory/swap metrics:

```bash
claude-watchdog status
```

Output:
```text
======================================================================
 Claude Watchdog v1.0.0 - Environment Status
======================================================================

[ Claude Code Processes ] (1 active)
  PID 3594502 liviuxyz 4.5% 0.4% Sl+ claude --resume 97b9ad84-23c6-4648...

[ Active Watchdog Daemons ]
  3678229 systemd-inhibit --what=idle:sleep ... watchdog-claude-97b9ad84.sh

[ System Sleep Inhibitors ]
  3678229 systemd-inhibit --what=idle:sleep ...

[ Host Memory & Swap ]
  Mem: 62Gi total, 54Gi used, 7.9Gi available
  Swap: 62Gi total, 62Gi used
======================================================================
```

---

### Supervise an Existing Claude Session

Keep a running Claude Code session alive indefinitely with automated crash recovery, sleep inhibition, and heartbeat logging:

```bash
claude-watchdog watch 97b9ad84-23c6-4648-95ba-33516091d243 \
  --project-dir /path/to/project \
  --interval 30 \
  --model claude-opus-5-5
```

#### Flags:
- `session_id` *(required)*: The UUID of the Claude Code conversation session.
- `-p, --project-dir`: Working directory of the project (defaults to `$PWD`).
- `-l, --log`: Log file path (defaults to `<project-dir>/watchdog-claude.log`).
- `-i, --interval`: Polling interval in seconds (defaults to `30`).
- `--model`: Enforces model override for subagents (defaults to `claude-opus-5-5`).
- `--no-auto-resume`: Monitor session health without automatically relaunching on exit.
- `--no-inhibit`: Disable system sleep inhibition.

---

### Stop Running Watchdogs

```bash
claude-watchdog stop
```

---

## 🛡️ Sleep Inhibitor Integration

On Linux, `claude-watchdog` utilizes `systemd-inhibit` to block both `idle` and `sleep` transitions:

```bash
systemd-inhibit --what=idle:sleep --who="Claude-Watchdog" --why="Overnight autonomous agent" --mode=block ...
```

On macOS, it automatically engages `caffeinate -disu` to keep the display, system, and disk active while the agent works.

---

## 📄 License

MIT License © 2026 Liviu Staniloiu (`liviuxyz-ctrl`).
