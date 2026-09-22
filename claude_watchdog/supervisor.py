"""
Supervisor daemon logic.
Monitors Claude Code processes, logs health metrics, and recovers from interruptions.
"""

import os
import sys
import time
import signal
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List

from .inhibitor import SleepInhibitor
from .transcript import find_transcript_file, inspect_last_transcript_events


def get_process_stats(pid: int) -> Dict[str, Any]:
    """Retrieves CPU and Memory percentage for a PID."""
    try:
        out = subprocess.check_output(
            ["ps", "-p", str(pid), "-o", "%cpu=,%mem=,stat="],
            stderr=subprocess.DEVNULL,
            text=True
        ).strip()
        parts = out.split()
        if len(parts) >= 2:
            return {
                "cpu": float(parts[0]),
                "mem": float(parts[1]),
                "stat": parts[2] if len(parts) > 2 else "running"
            }
    except Exception:
        pass
    return {"cpu": 0.0, "mem": 0.0, "stat": "dead"}


def find_claude_pids(session_id: Optional[str] = None) -> List[int]:
    """Finds running Claude process PIDs matching a session_id or any claude instance."""
    pids = []
    try:
        cmd = ["pgrep", "-f", f"claude.*{session_id}"] if session_id else ["pgrep", "-f", "claude"]
        out = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True).strip()
        for line in out.splitlines():
            line = line.strip()
            if line.isdigit() and int(line) != os.getpid():
                pids.append(int(line))
    except Exception:
        pass
    return pids


class WatchdogSupervisor:
    """
    Watches an active or background Claude Code session.
    """
    def __init__(
        self,
        session_id: str,
        project_dir: Path,
        log_file: Optional[Path] = None,
        check_interval: int = 30,
        auto_resume: bool = True,
        inhibit_sleep: bool = True,
        opus_model: Optional[str] = None,
    ):
        self.session_id = session_id
        self.project_dir = Path(project_dir).resolve()
        self.log_file = log_file or (self.project_dir / "watchdog-claude.log")
        self.check_interval = check_interval
        self.auto_resume = auto_resume
        self.inhibit_sleep = inhibit_sleep
        self.opus_model = opus_model or "claude-opus-5-5"
        self.inhibitor = SleepInhibitor(f"Claude agent session {session_id}")
        self._running = False

    def log(self, message: str, level: str = "INFO") -> None:
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{timestamp}] [{level}] {message}\n"
        print(entry, end="", flush=True)
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(entry)
        except Exception:
            pass

    def run(self) -> None:
        self._running = True

        # Signal handlers for clean shutdown
        def _handle_exit(sig, frame):
            self.log(f"Received signal {sig}. Stopping watchdog...", level="SHUTDOWN")
            self._running = False

        signal.signal(signal.SIGINT, _handle_exit)
        signal.signal(signal.SIGTERM, _handle_exit)

        if self.inhibit_sleep:
            if self.inhibitor.start():
                self.log("OS sleep & idle inhibitor successfully engaged", level="INHIBIT")
            else:
                self.log("Failed or unsupported sleep inhibitor on this platform", level="WARN")

        self.log(f"Started monitoring session: {self.session_id} in {self.project_dir}", level="INIT")
        transcript_file = find_transcript_file(self.session_id, self.project_dir)
        if transcript_file:
            self.log(f"Found transcript file: {transcript_file}", level="INIT")

        while self._running:
            pids = find_claude_pids(self.session_id)

            if pids:
                main_pid = pids[0]
                stats = get_process_stats(main_pid)
                self.log(
                    f"Session {self.session_id} active (PID: {main_pid}, CPU: {stats['cpu']}%, MEM: {stats['mem']}%)",
                    level="HEARTBEAT"
                )
            else:
                self.log(f"Session {self.session_id} is NOT running!", level="WARNING")

                if not self.auto_resume:
                    self.log("Auto-resume is disabled. Exiting watchdog.", level="EXIT")
                    break

                # Inspect transcript for limits
                if transcript_file and transcript_file.exists():
                    events = inspect_last_transcript_events(transcript_file)
                    if events.get("rate_limited"):
                        hint = events.get("reset_time_hint") or "unknown"
                        self.log(f"Rate/usage limit detected in transcript (Reset hint: {hint}). Pausing for 5 min...", level="WAIT")
                        time.sleep(300)
                        continue

                # Relaunch / Resume
                self.log(f"Relaunching Claude with --resume {self.session_id}...", level="RESTART")
                try:
                    env = os.environ.copy()
                    env["CLAUDE_CODE_SUBAGENT_MODEL"] = self.opus_model

                    cmd = [
                        "claude",
                        "--resume", self.session_id,
                        "--dangerously-skip-permissions"
                    ]
                    out_log = self.project_dir / f"claude-session-{self.session_id}.out"
                    with open(out_log, "a", encoding="utf-8") as out_f:
                        subprocess.Popen(
                            cmd,
                            cwd=str(self.project_dir),
                            stdout=out_f,
                            stderr=out_f,
                            env=env,
                            start_new_session=True
                        )

                    time.sleep(10)
                    new_pids = find_claude_pids(self.session_id)
                    if new_pids:
                        self.log(f"Recovery successful! Claude resumed with PID: {new_pids[0]}", level="SUCCESS")
                    else:
                        self.log("Restart attempted, waiting next loop to confirm PID...", level="WARN")
                except Exception as e:
                    self.log(f"Restart failed: {e}", level="ERROR")

            time.sleep(self.check_interval)

        # Teardown
        if self.inhibit_sleep:
            self.inhibitor.stop()
            self.log("Sleep inhibitor released", level="TEARDOWN")
